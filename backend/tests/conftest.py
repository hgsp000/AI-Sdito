from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db import session as db_session
from app.db.base import Base
from app.db.seed import run_seed
from app.main import create_app


@pytest.fixture
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(bind=db_engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
def _bind_test_db(db_engine, session_factory) -> None:
    """Rebind the module-level SessionLocal the app uses by default."""
    original = db_session.SessionLocal
    db_session.SessionLocal = session_factory
    db_session.engine = db_engine
    yield
    db_session.SessionLocal = original


@pytest.fixture
def client(db_engine, session_factory) -> TestClient:
    with session_factory() as s:
        run_seed(s, demo=False)
    return TestClient(create_app())


@pytest.fixture
def auth(client: TestClient) -> dict:
    client.post(
        "/api/v1/auth/register",
        json={"username": "alice", "email": "alice@example.com", "password": "secret123"},
    )
    r = client.post("/api/v1/auth/login", json={"username": "alice", "password": "secret123"})
    data = r.json()["data"]
    return {
        "access_token": data["tokens"]["access_token"],
        "refresh_token": data["tokens"]["refresh_token"],
        "headers": {"Authorization": f"Bearer {data['tokens']['access_token']}"},
        "user_id": data["user"]["id"],
    }


@pytest.fixture
def admin_headers(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123456"})
    return {"Authorization": f"Bearer {r.json()['data']['tokens']['access_token']}"}


@pytest.fixture
def project_id(client: TestClient, auth: dict) -> str:
    r = client.post("/api/v1/projects", json={"name": "测试短剧"}, headers=auth["headers"])
    return r.json()["data"]["id"]
