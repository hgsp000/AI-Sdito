import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import DbSession, require_permission
from app.core.exceptions import AppError
from app.core.responses import ApiResponse, ErrorCode
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User
from app.schemas.user import (
    PermissionRead,
    RoleCreate,
    RolePermissionsSet,
    RoleRead,
    RoleReadFull,
    RoleUpdate,
)

router = APIRouter(prefix="/roles", tags=["roles"])

ManageRoles = Annotated[User, Depends(require_permission("role:manage"))]


@router.get("", response_model=ApiResponse)
def list_roles(db: DbSession, _: ManageRoles) -> ApiResponse:
    roles = db.query(Role).filter(Role.deleted_at.is_(None)).order_by(Role.name).all()
    return ApiResponse(data={"items": [RoleReadFull.model_validate(r) for r in roles], "total": len(roles)})


@router.post("", response_model=ApiResponse[RoleRead], status_code=status.HTTP_201_CREATED)
def create_role(payload: RoleCreate, db: DbSession, _: ManageRoles) -> ApiResponse:
    if db.query(Role).filter_by(name=payload.name, deleted_at=None).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "Role name already exists")
    role = Role(name=payload.name, description=payload.description)
    db.add(role)
    db.commit()
    return ApiResponse(data=RoleRead.model_validate(role))


@router.patch("/{role_id}", response_model=ApiResponse[RoleRead])
def update_role(role_id: uuid.UUID, payload: RoleUpdate, db: DbSession, _: ManageRoles) -> ApiResponse:
    role = _get_role(db, role_id)
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is not None:
            setattr(role, k, v)
    db.commit()
    return ApiResponse(data=RoleRead.model_validate(role))


@router.delete("/{role_id}", response_model=ApiResponse[dict])
def delete_role(role_id: uuid.UUID, db: DbSession, _: ManageRoles) -> ApiResponse:
    from app.core.security import utcnow

    role = _get_role(db, role_id)
    if role.is_system:
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION, "System role cannot be deleted")
    role.deleted_at = utcnow()
    db.commit()
    return ApiResponse(data={"deleted": True})


@router.put("/{role_id}/permissions", response_model=ApiResponse[RoleReadFull])
def set_permissions(role_id: uuid.UUID, payload: RolePermissionsSet, db: DbSession, _: ManageRoles) -> ApiResponse:
    role = _get_role(db, role_id)
    perms = db.query(Permission).filter(Permission.id.in_(payload.permission_ids)).all()
    found = {str(p.id) for p in perms}
    missing = [str(x) for x in payload.permission_ids if str(x) not in found]
    if missing:
        raise AppError(ErrorCode.NOT_FOUND, f"Permissions not found: {missing}")
    role.permissions = perms
    db.commit()
    return ApiResponse(data=RoleReadFull.model_validate(role))


def _get_role(db: Session, role_id: uuid.UUID) -> Role:
    role = db.get(Role, role_id)
    if role is None or role.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, "Role not found")
    return role