# ruff: noqa: E402 -- configure the isolated database before importing the app
import os
from tempfile import TemporaryDirectory

import pytest

logs = TemporaryDirectory()
os.environ.update(
    APP_ENV="test", DATABASE_URL="sqlite://", LOG_DIR=logs.name, TELEGRAM_DRY_RUN="true"
)

from fastapi.testclient import TestClient
from werkzeug.security import generate_password_hash

from app.db.base import Base
from app.db.models import User
from app.db.session import SessionLocal, engine
from app.main import app


@pytest.fixture
def db():
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        password = generate_password_hash("old-password", method="pbkdf2:sha256:1000")
        session.add_all(
            [User(username=name, password_hash=password) for name in ("admin", "member")]
        )
        session.commit()
        yield session
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(db):
    with TestClient(app) as client:
        yield client


def sign_in(client, name):
    return client.post("/api/auth/login", json={"username": name, "password": "old-password"})
