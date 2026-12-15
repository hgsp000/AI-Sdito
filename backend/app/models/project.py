import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, TZDateTime, new_uuid
from app.db.types import JSONType


class Project(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    cover_path: Mapped[str | None] = mapped_column(String(512))
    project_type: Mapped[str] = mapped_column(String(32), default="vertical_drama")
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONType, default=dict)
    archived_at: Mapped[datetime | None] = mapped_column(TZDateTime)

    creator: Mapped["User"] = relationship(lazy="selectin")  # noqa: F821
    members: Mapped[list["ProjectMember"]] = relationship(  # noqa: F821
        back_populates="project", cascade="all, delete-orphan", lazy="selectin"
    )
    episodes: Mapped[list["Episode"]] = relationship(  # noqa: F821
        back_populates="project", cascade="all, delete-orphan"
    )
    characters: Mapped[list["Character"]] = relationship(  # noqa: F821
        back_populates="project", cascade="all, delete-orphan"
    )
    scenes: Mapped[list["Scene"]] = relationship(  # noqa: F821
        back_populates="project", cascade="all, delete-orphan"
    )
    assets: Mapped[list["Asset"]] = relationship(  # noqa: F821
        back_populates="project", cascade="all, delete-orphan"
    )