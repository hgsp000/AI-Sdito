import time
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, DbSession, require_permission
from app.core.pagination import Pagination, get_pagination
from app.core.responses import ApiResponse
from app.core.runtime import STARTED_AT
from app.models.user import User
from app.schemas.common import paged
from app.schemas.system import (
    ConfigRead,
    ConfigSet,
    DeepHealth,
    OperationLogRead,
    ServiceProbe,
    SystemStats,
)
from app.services import system_service

router = APIRouter(prefix="/system", tags=["system"])

ReadSystem = Annotated[User, Depends(require_permission("system:read"))]
ConfigSystem = Annotated[User, Depends(require_permission("system:config"))]


@router.get("/health", response_model=ApiResponse[DeepHealth])
def health(db: DbSession) -> ApiResponse:
    return ApiResponse(data=DeepHealth.model_validate(system_service.deep_health(db, STARTED_AT)))


@router.get("/stats", response_model=ApiResponse[SystemStats])
def stats(db: DbSession, _: ReadSystem) -> ApiResponse:
    return ApiResponse(data=SystemStats.model_validate(system_service.system_stats(db)))


@router.get("/operation-logs", response_model=ApiResponse)
def operation_logs(
    db: DbSession,
    _: ReadSystem,
    pg: Annotated[Pagination, Depends(get_pagination)],
    actor_user_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    action: str | None = None,
) -> ApiResponse:
    items, total = system_service.list_operation_logs(
        db, page=pg.page, page_size=pg.page_size,
        actor_user_id=actor_user_id, project_id=project_id,
        entity_type=entity_type, action=action,
    )
    return ApiResponse(data=paged([OperationLogRead.model_validate(i) for i in items], total, pg.page, pg.page_size))


@router.get("/config", response_model=ApiResponse)
def list_config(db: DbSession, _: ConfigSystem) -> ApiResponse:
    items = system_service.list_configs(db)
    return ApiResponse(data={"items": [ConfigRead.model_validate(c) for c in items], "total": len(items)})


@router.put("/config/{key}", response_model=ApiResponse[ConfigRead])
def set_config(key: str, payload: ConfigSet, db: DbSession, _: ConfigSystem) -> ApiResponse:
    cfg = system_service.set_config(db, key, payload.value, payload.description)
    db.commit()
    return ApiResponse(data=ConfigRead.model_validate(cfg))


@router.get("/services/comfyui", response_model=ApiResponse[ServiceProbe])
def probe_comfyui(db: DbSession, _: ReadSystem) -> ApiResponse:
    detail = system_service.probe_service(db, "comfyui")
    return ApiResponse(data=ServiceProbe.model_validate(detail))


@router.get("/services/qwen", response_model=ApiResponse[ServiceProbe])
def probe_qwen(db: DbSession, _: ReadSystem) -> ApiResponse:
    detail = system_service.probe_service(db, "qwen")
    return ApiResponse(data=ServiceProbe.model_validate(detail))