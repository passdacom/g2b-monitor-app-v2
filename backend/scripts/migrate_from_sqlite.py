"""Import a read-only v1 snapshot into a target upgraded with alembic upgrade head."""

import argparse
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import Boolean, DateTime, String, func, select, text

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.models import Base
from app.db.session import engine, insert_for

TABLES = (
    "users",
    "keyword_groups",
    "filter_keywords",
    "user_settings",
    "favorites",
    "system_settings",
    "bid_notices",
    "successful_bids",
    "bid_participations",
)


def parse_timestamp(value):
    if value:
        try:
            dt = datetime.fromisoformat(value)
            return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt
        except (TypeError, ValueError):
            pass
    return None


def parse_date(value):
    if value:
        try:
            return date.fromisoformat(str(value).strip()).isoformat()
        except ValueError:
            pass
    return None


def migrate(sqlite_path, target=engine, batch_size=2000):
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    uri = Path(sqlite_path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as source, target.begin() as dest:
        source.execute("BEGIN")
        counts = {}
        for name in TABLES:
            table = Base.metadata.tables[name]
            cursor = source.execute(f'SELECT * FROM "{name}"')
            columns = [
                (i, table.c[col[0]])
                for i, col in enumerate(cursor.description)
                if col[0] in table.c
            ]
            timestamps = [col.name for _, col in columns if isinstance(col.type, DateTime)]
            dates = [
                col.name
                for _, col in columns
                if col.name.endswith("_date") and isinstance(col.type, String)
            ]
            bools = [col.name for _, col in columns if isinstance(col.type, Boolean)]
            lengths = {
                col.name: col.type.length
                for _, col in columns
                if isinstance(col.type, String) and col.type.length
            }
            shortened = Counter()
            total = 0
            insert = insert_for(dest, table).on_conflict_do_nothing()
            while batch := cursor.fetchmany(batch_size):
                rows = []
                for record in batch:
                    row = {col.name: record[i] for i, col in columns}
                    for key in timestamps:
                        row[key] = parse_timestamp(row[key])
                    for key in dates:
                        row[key] = parse_date(row[key])
                    for key in bools:
                        if row[key] is not None:
                            row[key] = str(row[key]).lower() in {"1", "true"}
                    for key, length in lengths.items():
                        if row[key] is not None and len(row[key]) > length:
                            shortened[key] += 1
                            row[key] = row[key][:length]
                    if name == "users":
                        row["role"] = "admin" if row["username"] == "admin" else "user"
                    rows.append(row)
                dest.execute(insert, rows)
                total += len(rows)
            actual = dest.scalar(select(func.count()).select_from(table))
            counts[name] = total, actual
            print(f"{name}: source={total} target={actual} shortened={dict(shortened)}", flush=True)
            if total != actual:
                raise ValueError(f"Row count mismatch in {name}: {total} != {actual}")
        if dest.dialect.name == "postgresql":
            for table in Base.metadata.sorted_tables:
                if "id" in table.c:
                    dest.execute(
                        text(f"""
                        SELECT setval(pg_get_serial_sequence(:name, 'id'),
                                      COALESCE(MAX(id), 1), MAX(id) IS NOT NULL)
                        FROM "{table.name}"
                    """),
                        {"name": table.name},
                    )
            for name in ("bid_notices", "successful_bids", "bid_participations"):
                dest.execute(text(f"ANALYZE {name}"))
        return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite-path", required=True, type=Path)
    parser.add_argument("--batch-size", type=int, default=2000)
    args = parser.parse_args()
    migrate(args.sqlite_path, batch_size=args.batch_size)
