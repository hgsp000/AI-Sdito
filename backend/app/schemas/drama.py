import uuid

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.schemas.common import ReadBase


class EpisodeRead(ReadBase):
    model_config = ConfigDict(populate_by_name=True)

    project_id: uuid.UUID
    episode_number: int
    title: str | None = None
    synopsis: str | None = None
    status: str
    duration_seconds: int | None = None
    metadata: dict = Field(default_factory=dict, alias="_meta", serialization_alias="metadata")


class EpisodeCreate(BaseModel):
    episode_number: int = Field(ge=1)
    title: str | None = Field(default=None, max_length=255)
    synopsis: str | None = None
    status: str = "draft"
    duration_seconds: int | None = Field(default=None, ge=0)
    metadata: dict = Field(default_factory=dict, alias="_meta", serialization_alias="metadata")


class EpisodeUpdate(BaseModel):
    episode_number: int | None = Field(default=None, ge=1)
    title: str | None = None
    synopsis: str | None = None
    status: str | None = None
    duration_seconds: int | None = None
    metadata: dict | None = None


class ScriptRead(ReadBase):
    episode_id: uuid.UUID
    project_id: uuid.UUID
    title: str | None = None
    content: str | None = None
    format: str
    version: int
    word_count: int
    generated_by: str | None = None


class ScriptUpsert(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    content: str | None = None
    format: str = "text"
    generated_by: str | None = Field(default=None, max_length=64)


class CharacterRead(ReadBase):
    project_id: uuid.UUID
    name: str
    role_type: str
    gender: str | None = None
    description: str | None = None
    appearance: dict = Field(default_factory=dict)
    reference_asset_id: uuid.UUID | None = None


class CharacterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    role_type: str = "supporting"
    gender: str | None = Field(default=None, max_length=16)
    description: str | None = None
    appearance: dict = Field(default_factory=dict)
    reference_asset_id: uuid.UUID | None = None


class CharacterUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    role_type: str | None = None
    gender: str | None = None
    description: str | None = None
    appearance: dict | None = None
    reference_asset_id: uuid.UUID | None = None


class SceneRead(ReadBase):
    project_id: uuid.UUID
    name: str
    location_type: str | None = None
    description: str | None = None
    appearance: dict = Field(default_factory=dict)
    reference_asset_id: uuid.UUID | None = None


class SceneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    location_type: str | None = Field(default=None, max_length=32)
    description: str | None = None
    appearance: dict = Field(default_factory=dict)
    reference_asset_id: uuid.UUID | None = None


class SceneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    location_type: str | None = None
    description: str | None = None
    appearance: dict | None = None
    reference_asset_id: uuid.UUID | None = None


class AssetRead(ReadBase):
    project_id: uuid.UUID
    episode_id: uuid.UUID | None = None
    character_id: uuid.UUID | None = None
    scene_id: uuid.UUID | None = None
    name: str | None = None
    asset_type: str
    mime_type: str | None = None
    file_path: str | None = None
    file_size: int | None = None
    thumbnail_path: str | None = None
    source_type: str
    workflow_id: str | None = None
    workflow_node_id: str | None = None
    generation_params: dict = Field(default_factory=dict)
    external_ref: str | None = None
    tags: list = Field(default_factory=list)


class AssetCreate(BaseModel):
    episode_id: uuid.UUID | None = None
    character_id: uuid.UUID | None = None
    scene_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=255)
    asset_type: str = "image"
    mime_type: str | None = None
    file_path: str | None = Field(default=None, max_length=1024)
    file_size: int | None = None
    thumbnail_path: str | None = None
    source_type: str = "upload"
    workflow_id: str | None = None
    workflow_node_id: str | None = None
    generation_params: dict = Field(default_factory=dict)
    external_ref: str | None = None
    tags: list = Field(default_factory=list)


class AssetUpdate(BaseModel):
    episode_id: uuid.UUID | None = None
    character_id: uuid.UUID | None = None
    scene_id: uuid.UUID | None = None
    name: str | None = None
    asset_type: str | None = None
    mime_type: str | None = None
    file_path: str | None = None
    file_size: int | None = None
    thumbnail_path: str | None = None
    source_type: str | None = None
    workflow_id: str | None = None
    workflow_node_id: str | None = None
    generation_params: dict | None = None
    external_ref: str | None = None
    tags: list | None = None