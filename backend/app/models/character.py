import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, new_uuid
from app.db.types import JSONType


class Character(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "characters"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    role_type: Mapped[str] = mapped_column(String(32), default="supporting")
    gender: Mapped[str | None] = mapped_column(String(16))
    description: Mapped[str | None] = mapped_column(Text)
    appearance: Mapped[dict] = mapped_column(JSONType, default=dict)
    reference_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assets.id", name="fk_character_reference_asset", use_alter=True)
    )

    project: Mapped["Project"] = relationship(back_populates="characters")  # noqa: F821
    reference_asset: Mapped["Asset | None"] = relationship(  # noqa: F821
        foreign_keys=[reference_asset_id], post_update=True
    )