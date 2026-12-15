from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import AppError

_settings = get_settings()


def _make_engine(url: str, echo: bool):
    kwargs: dict = {"echo": echo, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs.update(
            pool_size=_settings.db_pool_size,
            max_overflow=_settings.db_max_overflow,
            pool_recycle=_settings.db_pool_recycle,
        )
    return create_engine(url, **kwargs)


engine = _make_engine(_settings.database_url, _settings.db_echo)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Session:
    with SessionLocal() as session:
        try:
            yield session
            session.commit()
        except Exception as exc:
            if isinstance(exc, AppError):
                # A business error is a *successful* request: keep whatever the
                # service already committed (e.g. a failed-login counter) and
                # only undo its uncommitted scratch work.
                session.commit()
            else:
                session.rollback()
            raise