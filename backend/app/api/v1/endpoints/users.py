import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, DbSession, require_permission
from app.core.pagination import Pagination, get_pagination
from app.core.responses import ApiResponse
from app.models.user import User
from app.schemas.common import paged
from app.schemas.user import (
    PasswordChange,
    PasswordReset,
    RoleAssign,
    RoleRead,
    UserCreate,
    UserDetail,
    UserRead,
    UserUpdate,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])

ManageUsers = Annotated[User, Depends(require_permission("user:manage"))]


@router.get("", response_model=ApiResponse)
def list_users(
    db: DbSession,
    _: ManageUsers,
    pg: Annotated[Pagination, Depends(get_pagination)],
    search: Annotated[str | None, Query(max_length=128)] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> ApiResponse:
    items, total = user_service.list_users(db, page=pg.page, page_size=pg.page_size, search=search, is_active=is_active)
    return ApiResponse(data=paged([UserDetail.model_validate(u) for u in items], total, pg.page, pg.page_size))


@router.post("", response_model=ApiResponse[UserRead], status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: DbSession, _: ManageUsers) -> ApiResponse:
    user = user_service.create_user(db, payload)
    db.commit()
    return ApiResponse(data=UserRead.model_validate(user))


@router.get("/{user_id}", response_model=ApiResponse[UserDetail])
def get_user(user_id: uuid.UUID, db: DbSession, _: ManageUsers) -> ApiResponse:
    user = user_service.get_user(db, user_id)
    return ApiResponse(data=UserDetail.model_validate(user))


@router.patch("/{user_id}", response_model=ApiResponse[UserRead])
def update_user(user_id: uuid.UUID, payload: UserUpdate, db: DbSession, _: ManageUsers) -> ApiResponse:
    user = user_service.get_user(db, user_id)
    user = user_service.update_user(db, user, payload)
    db.commit()
    return ApiResponse(data=UserRead.model_validate(user))


@router.delete("/{user_id}", response_model=ApiResponse[dict])
def delete_user(user_id: uuid.UUID, db: DbSession, admin: ManageUsers) -> ApiResponse:
    user = user_service.get_user(db, user_id)
    if user.id == admin.id:
        from app.core.exceptions import AppError
        from app.core.responses import ErrorCode

        raise AppError(ErrorCode.INVALID_STATE_TRANSITION, "Cannot delete yourself")
    user_service.soft_delete_user(db, user)
    db.commit()
    return ApiResponse(data={"deleted": True})


@router.put("/{user_id}/roles", response_model=ApiResponse[UserRead])
def set_roles(user_id: uuid.UUID, payload: RoleAssign, db: DbSession, _: ManageUsers) -> ApiResponse:
    user = user_service.get_user(db, user_id)
    user = user_service.set_roles(db, user, payload.role_ids)
    db.commit()
    return ApiResponse(data=UserRead.model_validate(user))


@router.post("/{user_id}/unlock", response_model=ApiResponse[UserRead])
def unlock(user_id: uuid.UUID, db: DbSession, _: ManageUsers) -> ApiResponse:
    user = user_service.get_user(db, user_id)
    user = user_service.unlock_user(db, user)
    db.commit()
    return ApiResponse(data=UserRead.model_validate(user))


@router.put("/me/password", response_model=ApiResponse[dict])
def change_my_password(payload: PasswordChange, db: DbSession, user: CurrentUser) -> ApiResponse:
    user_service.change_password(db, user, payload.old_password, payload.new_password)
    db.commit()
    return ApiResponse(data={"updated": True})


@router.put("/{user_id}/password", response_model=ApiResponse[dict])
def admin_reset_password(user_id: uuid.UUID, payload: PasswordReset, db: DbSession, _: ManageUsers) -> ApiResponse:
    user = user_service.get_user(db, user_id)
    user_service.reset_password(db, user, payload.new_password)
    db.commit()
    return ApiResponse(data={"updated": True})