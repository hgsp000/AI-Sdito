import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, new_uuid
from app.db.types import JSONType

EPISODE_STATUSES = ("draft", "writing", "producing", "review", "done")


class Episode(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "episodes"
    __table_args__ = (
        UniqueConstraint("project_id", "episode_number", name="uq_episode_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    episode_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str | None] = mapped_column(String(255))
    synopsis: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONType, default=dict)

    project: Mapped["Project"] = relationship(back_populates="episodes")  # noqa: F821
    script: Mapped["Script | None"] = relationship(  # noqa: F821
        back_populates="episode", cascade="all, delete-orphan", uselist=False
    )