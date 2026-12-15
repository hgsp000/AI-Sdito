import uuid

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, new_uuid
from app.db.types import JSONType

ASSET_TYPES = ("image", "video", "audio", "text", "model", "workflow")
SOURCE_TYPES = ("upload", "comfy", "qwen", "manual")


class Asset(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "assets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    episode_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("episodes.id", ondelete="SET NULL"), index=True
    )
    character_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("characters.id", ondelete="SET NULL"), index=True
    )
    scene_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("scenes.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str | None] = mapped_column(String(255))
    asset_type: Mapped[str] = mapped_column(String(32), default="image")
    mime_type: Mapped[str | None] = mapped_column(String(128))
    file_path: Mapped[str | None] = mapped_column(String(1024))
    file_size: Mapped[int | None] = mapped_column(BigInteger)
    thumbnail_path: Mapped[str | None] = mapped_column(String(1024))
    source_type: Mapped[str] = mapped_column(String(32), default="upload")
    workflow_id: Mapped[str | None] = mapped_column(String(128))
    workflow_node_id: Mapped[str | None] = mapped_column(String(128))
    generation_params: Mapped[dict] = mapped_column(JSONType, default=dict)
    external_ref: Mapped[str | None] = mapped_column(String(255))
    tags: Mapped[list] = mapped_column(JSONType, default=list)

    project: Mapped["Project"] = relationship(back_populates="assets")  # noqa: F821
    episode: Mapped["Episode | None"] = relationship()  # noqa: F821