import uuid
from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.schemas.common import ORMModel, ReadBase


class ProjectRead(ReadBase):
    model_config = ConfigDict(populate_by_name=True)

    name: str
    description: str | None = None
    cover_path: str | None = None
    project_type: str
    status: str
    created_by: uuid.UUID
    archived_at: datetime | None = None
    metadata: dict = Field(default_factory=dict, alias="_meta", serialization_alias="metadata")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    cover_path: str | None = Field(default=None, max_length=512)
    project_type: str = "vertical_drama"
    metadata: dict = Field(default_factory=dict)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    cover_path: str | None = Field(default=None, max_length=512)
    project_type: str | None = None
    metadata: dict | None = None


class MemberRead(ReadBase):
    project_id: uuid.UUID
    user_id: uuid.UUID
    role: str
    username: str | None = None


class MemberCreate(BaseModel):
    user_id: uuid.UUID
    role: str = "member"


class MemberUpdate(BaseModel):
    role: str


class ProjectStats(BaseModel):
    episodes: int
    characters: int
    scenes: int
    assets: int
    members: int