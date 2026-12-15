import time

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.responses import ErrorCode
from app.models.asset import Asset
from app.models.character import Character
from app.models.episode import Episode
from app.models.operation_log import OperationLog
from app.models.project import Project
from app.models.scene import Scene
from app.models.system_config import SystemConfig
from app.models.user import User


def deep_health(db: Session, started_at: float) -> dict:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(select(func.now()))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "version": settings.app_version,
        "database": "up" if db_ok else "down",
        "uptime_seconds": round(time.monotonic() - started_at, 1),
    }


def system_stats(db: Session) -> dict:
    users_total = db.query(func.count(User.id)).filter(User.deleted_at.is_(None)).scalar()
    users_active = (
        db.query(func.count(User.id))
        .filter(User.deleted_at.is_(None), User.is_active.is_(True))
        .scalar()
    )
    projects_total = db.query(func.count(Project.id)).filter(Project.deleted_at.is_(None)).scalar()
    rows = (
        db.query(Project.status, func.count(Project.id))
        .filter(Project.deleted_at.is_(None))
        .group_by(Project.status)
        .all()
    )
    return {
        "users_total": users_total,
        "users_active": users_active,
        "projects_total": projects_total,
        "projects_by_status": {status: count for status, count in rows},
        "episodes_total": db.query(func.count(Episode.id)).filter(Episode.deleted_at.is_(None)).scalar(),
        "assets_total": db.query(func.count(Asset.id)).filter(Asset.deleted_at.is_(None)).scalar(),
        "characters_total": db.query(func.count(Character.id)).filter(Character.deleted_at.is_(None)).scalar(),
        "scenes_total": db.query(func.count(Scene.id)).filter(Scene.deleted_at.is_(None)).scalar(),
    }


def list_operation_logs(
    db: Session,
    *,
    page: int,
    page_size: int,
    actor_user_id=None,
    project_id=None,
    entity_type: str | None = None,
    action: str | None = None,
) -> tuple[list[OperationLog], int]:
    q = db.query(OperationLog)
    if actor_user_id:
        q = q.filter(OperationLog.actor_user_id == actor_user_id)
    if project_id:
        q = q.filter(OperationLog.project_id == project_id)
    if entity_type:
        q = q.filter(OperationLog.entity_type == entity_type)
    if action:
        q = q.filter(OperationLog.action == action)
    total = q.count()
    items = q.order_by(OperationLog.created_at.desc(), OperationLog.id.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    return items, total


def write_log(
    db: Session,
    *,
    actor_user_id,
    project_id,
    entity_type: str,
    entity_id,
    action: str,
    detail: dict | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> OperationLog:
    log = OperationLog(
        actor_user_id=actor_user_id,
        project_id=project_id,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        action=action,
        detail=detail or {},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.add(log)
    db.flush()
    return log


# --- config ---

def list_configs(db: Session) -> list[SystemConfig]:
    return db.query(SystemConfig).order_by(SystemConfig.key).all()


def set_config(db: Session, key: str, value: dict, description: str | None = None) -> SystemConfig:
    cfg = db.query(SystemConfig).filter_by(key=key).one_or_none()
    if cfg is None:
        cfg = SystemConfig(key=key, value=value, description=description)
        db.add(cfg)
    else:
        cfg.value = value
        if description is not None:
            cfg.description = description
    db.flush()
    return cfg


# --- service probes (read-only) ---

def probe_service(db: Session, name: str) -> dict:
    settings = get_settings()
    timeout = settings.service_probe_timeout
    if name == "comfyui":
        base = settings.comfyui_base_url.rstrip("/")
        url, path = base, "/system_stats"
    elif name == "qwen":
        base = settings.qwen_base_url.rstrip("/")
        url, path = base, "/v1/models"
    else:
        raise AppError(ErrorCode.NOT_FOUND, f"Unknown service: {name}")

    detail: dict = {"name": name, "base_url": base, "reachable": False}
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(f"{url}{path}")
            detail["reachable"] = r.status_code < 500
            detail["status_code"] = r.status_code
            if name == "qwen":
                try:
                    models = r.json().get("data", [])
                    detail["models"] = [m.get("id") for m in models][:5]
                except Exception:
                    pass
            elif name == "comfyui":
                try:
                    js = r.json()
                    detail["system"] = {
                        d.get("name"): {"vram_total": d.get("vram_total")}
                        for d in js.get("devices", [])
                    }
                except Exception:
                    pass
    except httpx.HTTPError as exc:
        detail["error"] = str(exc)[:200]
    return detail