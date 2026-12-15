import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class DeepHealth(BaseModel):
    status: str
    version: str
    database: str
    uptime_seconds: float


class SystemStats(BaseModel):
    users_total: int
    users_active: int
    projects_total: int
    projects_by_status: dict[str, int]
    episodes_total: int
    assets_total: int
    characters_total: int
    scenes_total: int


class OperationLogRead(ORMModel):
    id: int
    actor_user_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    entity_type: str
    entity_id: str | None = None
    action: str
    detail: dict
    request_id: str | None = None
    ip_address: str | None = None
    created_at: datetime


class ServiceProbe(BaseModel):
    name: str
    base_url: str
    reachable: bool
    detail: dict = {}


class ConfigRead(ORMModel):
    id: uuid.UUID
    key: str
    value: dict
    description: str | None = None


class ConfigSet(BaseModel):
    value: dict
    description: str | None = None