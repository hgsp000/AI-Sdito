"""Dialect-friendly column types.

JSONType: JSONB on PostgreSQL, JSON on SQLite.
"""

from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator
import sqlalchemy as sa


class JSONType(TypeDecorator):
    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(sa.dialects.postgresql.JSONB())
        return dialect.type_descriptor(JSON())
