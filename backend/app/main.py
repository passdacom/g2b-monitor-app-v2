from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import DB
from app.api.routes import admin, auth, bids, favorites, keywords
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import SystemSetting


def origin(value):
    try:
        parts = urlsplit(value)
        if (
            parts.scheme in {"http", "https"}
            and parts.hostname
            and parts.username is None
            and parts.password is None
        ):
            return (
                parts.scheme,
                parts.hostname,
                parts.port or (443 if parts.scheme == "https" else 80),
            )
    except ValueError:
        pass
    return None


@asynccontextmanager
async def lifespan(app):
    get_logger("g2b.app", "app.log").info("G2B Monitor API started")
    yield


def create_app():
    settings = get_settings()
    app = FastAPI(title="G2B Monitor", version="2.0.0", lifespan=lifespan)
    trusted = {o for url in settings.CORS_ORIGINS if (o := origin(url))}

    @app.get("/api/health")
    def health(db: DB):
        try:
            db.execute(text("SELECT 1"))
            heartbeat = None
            if inspect(db.connection()).has_table(SystemSetting.__tablename__):
                heartbeat = db.get(SystemSetting, "worker_heartbeat")
        except SQLAlchemyError:
            return JSONResponse({"status": "error"}, status_code=503)
        return {
            "status": "ok",
            "database": "ok",
            "workerHeartbeat": heartbeat.value if heartbeat else None,
        }

    @app.middleware("http")
    async def check_csrf(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            host = origin(str(request.base_url))
            for key in ("origin", "referer"):
                for header in request.headers.getlist(key):
                    source = origin(header)
                    if source is None or (source != host and source not in trusted):
                        return JSONResponse({"detail": "Untrusted request origin"}, status_code=403)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        expose_headers=[
            "X-Participation-Actual",
            "X-Participation-Expected",
            "X-Participation-Incomplete",
        ],
    )
    for module in (auth, bids, keywords, favorites, admin):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
