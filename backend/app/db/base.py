import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy import CHAR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator
import sqlalchemy as sa


class GUID(TypeDecorator):
    """UUID stored as CHAR(36) on SQLite, native UUID on PostgreSQL."""

    impl = CHAR(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(sa.Uuid(as_uuid=True))
        return dialect.type_descriptor(sa.CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))


class TZDateTime(TypeDecorator):
    """TIMESTAMPTZ on PG, naive-but-UTC DATETIME on SQLite."""

    impl = DateTime
    cache_ok = True

    def __init__(self, timezone=True):
        super().__init__(timezone=timezone)

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(DateTime(timezone=True))
        return dialect.type_descriptor(DateTime())

    def process_bind_param(self, value, dialect):
        if value is not None and dialect.name != "postgresql" and value.tzinfo is not None:
            return value.astimezone(tz=None).replace(tzinfo=None) if value.tzinfo else value
        return value

    def process_result_value(self, value, dialect):
        if value is not None and dialect.name == "postgresql" and value.tzinfo is None:
            from datetime import timezone as _tz

            return value.replace(tzinfo=_tz.UTC)
        return value


class Base(DeclarativeBase):
    type_annotation_map = {
        uuid.UUID: GUID,
        datetime: TZDateTime,
    }


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True, default=None)


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()