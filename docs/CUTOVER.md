# G2B Monitor production cutover

The public host is `https://g2b.ttacom.net`. This procedure keeps its TLS certificate in Nginx Proxy Manager (NPM) and switches its upstream from the v1 host port `18080` to the v2 nginx port `18081`. Run the blocks in order in one Bash session on the Compose host. Keep the maintenance window open through the public HTTPS checks.

## Prepare while v1 serves traffic

- Record the current NPM scheme, forward host, port, access list and TLS settings. Arrange operator-only access during validation, including restriction of direct access to port 18081. Confirm a migrated user can be used for the login check.
- Verify Docker Compose v2, `sqlite3`, `jq`, `curl`, a protected backup location, and space for two SQLite snapshots, a fresh PostgreSQL database with indexes, and a rollback dump. The commands below assume the existing v2 staging PostgreSQL container is healthy.
- Back up the v1 deployment configuration and SQLite database. SQLite’s backup command includes committed WAL contents. Keep a protected copy off the host and verify it can be read before starting the outage.

```bash
set -euo pipefail
umask 077
# Use a clean shell so exported staging settings cannot override the production env file.
unset APP_ENV ENABLE_SCHEDULER TELEGRAM_DRY_RUN COOKIE_SECURE CORS_ORIGINS POSTGRES_DB
v1_dir=/opt/g2b-monitor
v2_dir=/root/project/g2b-monitor-app-v2
stamp=$(date -u +%Y%m%dT%H%M%SZ)
backup_dir=/var/backups/g2b-cutover/$stamp
prod_db=g2b_prod_$(date -u +%Y%m%d_%H%M%S)
mkdir -p "$backup_dir"
v1_project=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' g2b-monitor)
v2_project=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' g2b-v2-db)
v1() { docker compose -p "$v1_project" -f "$v1_dir/docker-compose.yml" "$@"; }
v2() { docker compose -p "$v2_project" --env-file "$v2_dir/.env" -f "$v2_dir/docker-compose.yml" "$@"; }

v1 ps
v2 ps
v1 images > "$backup_dir/v1-images.txt"
tar -C "$v1_dir" -czf "$backup_dir/v1-config.tgz" docker-compose.yml nginx backend/version.json
if test -f "$v1_dir/.env"; then cp "$v1_dir/.env" "$backup_dir/v1.env"; fi
cp "$v2_dir/.env" "$backup_dir/v2-staging.env"
snapshot() {
  sqlite3 -readonly "$v1_dir/data/g2b.db" ".backup '$1'"
  test "$(sqlite3 -readonly "$1" 'PRAGMA integrity_check;')" = ok
  sha256sum "$1" > "$1.sha256"
}
snapshot "$backup_dir/preflight.db"
```

Prepare a private production environment file. Retain the actual PostgreSQL role and password for the existing cluster. Confirm the production G2B service key, Telegram bot token and a strong private signing key with the credential owner.

```bash
prod_env="$backup_dir/v2-production.env"
cp "$backup_dir/v2-staging.env" "$prod_env"
sed -i "s/^POSTGRES_DB=.*/POSTGRES_DB=$prod_db/" "$prod_env"
"${EDITOR:-vi}" "$prod_env"
```

Set these values in that file. Keep staging services on their current configuration until the freeze.

```dotenv
APP_ENV=production
ENABLE_SCHEDULER=true
TELEGRAM_DRY_RUN=false
COOKIE_SECURE=true
CORS_ORIGINS=https://g2b.ttacom.net
```

```bash
grep -Fxq "POSTGRES_DB=$prod_db" "$prod_env"
for setting in APP_ENV=production ENABLE_SCHEDULER=true TELEGRAM_DRY_RUN=false \
    COOKIE_SECURE=true CORS_ORIGINS=https://g2b.ttacom.net; do
  grep -Fxq "$setting" "$prod_env"
done
docker compose --env-file "$prod_env" -f "$v2_dir/docker-compose.yml" config --quiet
v2 build migrate api worker nginx
v2 exec -T db sh -ec 'createdb -U "$POSTGRES_USER" --maintenance-db=postgres "$1"' sh "$prod_db"
```

Use a new database for each production import attempt. The importer skips conflicts and compares row counts. Reusing the rehearsal database can retain stale values for existing IDs even when counts match.

## Freeze v1 and import the final snapshot

1. Enable maintenance at the edge and allow only the cutover operators. Confirm any v1 crawl or notification batch has finished. Pause any external launcher that can restart the app or write its SQLite file.
2. Stop the v2 rehearsal services and the live v1 app and nginx. The v1 scheduler runs with the app. Leave the v1 data directory and analytics volumes in place.
3. Take the **final** snapshot now, after the last v1 writer stops. Install the prepared environment, upgrade the new database and import the final snapshot through a read-only bind mount.

```bash
v2 stop worker nginx api
v1 stop nginx app
test -z "$(v1 ps --status running -q app)"
snapshot "$backup_dir/final.db"
(cd "$backup_dir" && sha256sum -c final.db.sha256)

install -m 600 "$prod_env" "$v2_dir/.env"
v2 up -d --wait db
v2 run --rm --no-deps migrate python -c '
import sys
from sqlalchemy import inspect, text
from app.db.session import engine
with engine.connect() as db:
    if db.scalar(text("SELECT current_database()")) != sys.argv[1] or inspect(db).get_table_names():
        sys.exit("Check the Compose environment. The target must be the empty production database.")
' "$prod_db"
v2 run --rm --no-deps migrate alembic upgrade head
v2 run --rm --no-deps migrate alembic current
v2 run --rm --no-deps -v "$backup_dir/final.db:/input/final.db:ro" migrate \
  python scripts/migrate_from_sqlite.py --sqlite-path /input/final.db \
  | tee "$backup_dir/import.log"
```

Confirm Alembic reports the head revision and the importer exits successfully. Review all nine source/target counts and any `shortened` fields in the import log. Resolve discrepancies before opening traffic. The import runs in one transaction. If it fails, preserve the log and the final snapshot.

## Validate v2 and switch the proxy

Start the API and nginx first. Confirm database health and a representative Korean search locally. A worker heartbeat may be absent or inherited from the snapshot at this point.

```bash
v2 up -d --wait --no-deps api
v2 up -d --wait --no-deps nginx
local_url=http://127.0.0.1:18081
curl -fsS "$local_url/api/health" | jq -e '.status == "ok" and .database == "ok"'
check_search() {
  curl -fsSG "$1/api/bids" --data-urlencode 'search=화재보험' --data-urlencode 'status=' |
    jq -e '.total > 0 and (.items | length > 0) and (.items[0].bidNtceNo | length > 0)'
}
check_search "$local_url"
```

Start one production worker. From this point it can write to PostgreSQL and deliver real Telegram notifications. The worker updates its UTC heartbeat every three seconds. Check that two samples are fresh and advance.

```bash
v2 up -d --no-deps worker
heartbeat() {
  curl -fsS "$1/api/health" | jq -er '
    select(.status == "ok" and .database == "ok") | .workerHeartbeat
    | select(type == "string")
    | select((now - (sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601)) as $age
             | $age >= 0 and $age < 60)'
}
for attempt in {1..10}; do
  if first=$(heartbeat "$local_url"); then break; fi
  sleep 3
done
test -n "$first"
sleep 6
second=$(heartbeat "$local_url")
test "$first" != "$second"
v2 ps
v2 logs --tail 30 worker
```

Require two fresh, distinct values. In NPM, edit the existing `g2b.ttacom.net` proxy host. Set the scheme to **http**, keep the Docker-host address reachable from NPM, and set the forward port to **18081**. Save while operator-only access is still enabled. An NPM container reaches the Docker host through its configured host address.

```bash
public_url=https://g2b.ttacom.net
heartbeat "$public_url"
check_search "$public_url"
```

From an allowed browser on the public HTTPS origin, sign in with the migrated account, reload, and confirm `/api/auth/me` returns that user. Check the `g2b_session` cookie has Secure and HttpOnly set. Search for `화재보험`, open a notice and compare its number with the result. Confirm the active keyword group and favorites belong to the account. When the checks pass, restore the normal NPM access list and record the cutover time, final checksum and import log. Retain v1 and its final snapshot for the rollback window.

## Roll back to v1

Use rollback if the import counts disagree, health fails, the worker heartbeat stalls, or migrated login or search fails. Re-enable maintenance first. The final SQLite snapshot represents the last v1 write. After v2 has accepted writes, freeze it and account for changes before reopening v1.

If resuming in a new shell, recover `backup_dir` from this window’s timestamped directory, read `prod_db` from its `v2-production.env`, and re-establish the two Compose functions and project names from the preparation block. If the failure occurred before the final snapshot, v1’s original database is still the recovery point.

```bash
v2 stop nginx worker api
# Preserve the v2 state if the production database was created.
v2 exec -T db sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" "$1"' sh "$prod_db" \
  > "$backup_dir/v2-at-rollback.dump"
if test -f "$backup_dir/final.db.sha256"; then
  (cd "$backup_dir" && sha256sum -c final.db.sha256)
fi
```

Before the first v2 write, the original v1 database is ready to use. After v2 writes, use the dump, operator records and logs to reconcile changed users, settings, favorites, jobs and any notifications already delivered. Obtain the service owner’s decision on replay or the recovery point before lifting maintenance. The repository’s importer runs from SQLite to PostgreSQL only.

```bash
test "$(sqlite3 -readonly "$v1_dir/data/g2b.db" 'PRAGMA integrity_check;')" = ok
v1 up -d app nginx
v1 ps
curl -fsS -o /dev/null http://127.0.0.1:18080/
```

If the original SQLite file is damaged, keep v1 stopped, preserve it and any WAL/SHM files together, and restore the verified final snapshot with the original ownership and permissions before starting v1. Restore the recorded NPM scheme, host and **18080** port. Verify v1 login and search over public HTTPS, then lift maintenance and resume the v1 launcher. Leave v2 workers stopped and retain the import log, SQLite snapshots and PostgreSQL dump for reconciliation.
