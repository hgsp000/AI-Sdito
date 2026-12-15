import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401  — register all mappers


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def session(engine) -> Session:
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    with TestingSession() as s:
        yield s


@pytest.fixture()
def client(engine, monkeypatch, tmp_path) -> TestClient:
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)

    from app.db import session as db_session

    monkeypatch.setattr(db_session, "SessionLocal", TestingSession)
    monkeypatch.setattr(db_session, "engine", engine)

    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", "sqlite://")
    monkeypatch.setattr(settings, "log_dir", str(tmp_path / "logs"))
    monkeypatch.setattr(settings, "seed_on_start", False)

    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        c.session_factory = TestingSession
        yield c