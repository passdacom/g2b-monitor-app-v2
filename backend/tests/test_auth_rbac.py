import pytest
from conftest import sign_in
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import SystemSetting


def test_health_reports_database_and_worker_heartbeat(client, db):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "workerHeartbeat": None}

    heartbeat = "2026-12-03T01:00:00Z"
    db.add(SystemSetting(key="worker_heartbeat", value=heartbeat))
    db.commit()
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["workerHeartbeat"] == heartbeat


def test_health_before_settings_table_exists(client, db):
    SystemSetting.__table__.drop(db.get_bind())
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "workerHeartbeat": None}


def test_health_reports_database_failure(client, monkeypatch):
    def unavailable(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, RuntimeError("database unavailable"))

    monkeypatch.setattr(Session, "execute", unavailable)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error"}


def test_admin_creation_keeps_session(client):
    assert sign_in(client, "admin").json()["username"] == "admin"
    cookie = client.cookies["g2b_session"]
    res = client.post("/api/admin/users", json={"username": "second", "password": "example-pass"})
    assert res.status_code == 201
    assert "set-cookie" not in res.headers and client.cookies["g2b_session"] == cookie
    assert client.get("/api/auth/me").json()["user"]["username"] == "admin"
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"username": "second", "password": "example-pass"})
    assert client.get("/api/groups").json()[0]["groupName"] == "전체"
    assert client.get("/api/auth/settings").json()["theme"] == "dark"


def test_access_and_csrf(client):
    for path in (
        "admin/stats",
        "admin/version",
        "keywords",
        "groups",
        "favorites/list",
        "auth/settings",
    ):
        assert client.get(f"/api/{path}").status_code == 401
    sign_in(client, "member")
    assert client.post("/api/bids/123/participations/fetch").status_code == 403
    assert client.get("/api/admin/stats").status_code == 403
    for header in ("Origin", "Referer"):
        assert (
            client.post(
                "/api/auth/logout", headers={header: "https://testserver.fake/path"}
            ).status_code
            == 403
        )
    assert (
        client.post("/api/auth/logout", headers={"Origin": "http://localhost:5173"}).status_code
        == 200
    )
    client.cookies.set("g2b_session", "invalid")
    assert client.get("/api/auth/me").json() == {"user": None}


@pytest.mark.parametrize("secret", ["", "changeme_in_production"])
def test_production_config(secret):
    with pytest.raises(ValueError):
        Settings(APP_ENV="production", SECRET_KEY=secret)


@pytest.mark.parametrize(
    "value", ["*", '["*"]', "https://app.example, *", ["https://app.example", "*"]]
)
def test_cors_rejects_wildcard(value):
    with pytest.raises(ValueError, match=r"CORS_ORIGINS cannot contain wildcard '\*'"):
        Settings(CORS_ORIGINS=value)


def test_all_administrative_methods_enforce_role(client):
    routes = [
        ("GET", "stats"),
        ("GET", "logs"),
        ("GET", "version"),
        ("POST", "logs/clear"),
        ("GET", "users"),
        ("POST", "users"),
        ("PUT", "users/1/password"),
        ("POST", "users/1/copy-keywords"),
        ("DELETE", "users/1"),
        ("GET", "settings"),
        ("POST", "settings"),
        ("GET", "jobs"),
        ("POST", "jobs/crawl"),
        ("POST", "jobs/1/stop"),
        ("GET", "batch/status"),
        ("POST", "batch/start"),
        ("POST", "batch/stop"),
    ]
    for expected in (401, 403):
        if expected == 403:
            sign_in(client, "member")
        for method, path in routes:
            assert client.request(method, f"/api/admin/{path}").status_code == expected


def test_settings_and_cookie_lifetime(client, monkeypatch):
    from itsdangerous.timed import TimestampSigner

    from app.core.config import get_settings

    response = sign_in(client, "member")
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "max-age=604800" in cookie
    update = {"theme": "light", "telegramChatId": "123", "defaultUseKeywords": False}
    assert client.put("/api/auth/settings", json=update).status_code == 200
    prefs = client.get("/api/auth/settings").json()
    assert {key: prefs[key] for key in update} == update
    assert prefs["defaultSort"] == "bid_clse_date"
    timestamp = TimestampSigner("test").get_timestamp()
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda self: timestamp + 8 * 86400)
    assert client.get("/api/auth/me").json() == {"user": None}
    monkeypatch.setattr(get_settings(), "COOKIE_SECURE", True)
    assert "secure" in sign_in(client, "member").headers["set-cookie"].lower()


def test_log_directory_and_admin_tail(client):
    from logging import StreamHandler
    from logging.handlers import RotatingFileHandler

    from app.core.logging import get_logger

    sign_in(client, "admin")
    for name in ("app", "worker", "crawl"):
        logger = get_logger(f"g2b.{name}", f"{name}.log")
        handlers = get_logger(f"g2b.{name}", f"{name}.log").handlers
        assert sum(isinstance(h, RotatingFileHandler) for h in handlers) == 1
        assert sum(type(h) is StreamHandler for h in handlers) == 1
        logger.info("test line %s", name)
        lines = (
            client.get("/api/admin/logs", params={"type": name, "lines": 1})
            .json()["content"]
            .splitlines()
        )
        assert len(lines) == 1 and lines[0].endswith("test line " + name)
        client.post("/api/admin/logs/clear", json={"type": name}).raise_for_status()
        assert client.get("/api/admin/logs", params={"type": name}).json()["content"] == ""
