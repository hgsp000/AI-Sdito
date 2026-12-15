from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, DbSession
from app.core.responses import ApiResponse
from app.schemas.common import paged  # noqa: F401
from app.schemas.user import (
    LoginRequest,
    LoginResponse,
    MeRead,
    RefreshRequest,
    RegisterRequest,
    UserRead,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=ApiResponse[UserRead], status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> ApiResponse:
    user = auth_service.register_user(
        db,
        username=payload.username,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
    )
    db.commit()
    return ApiResponse(data=UserRead.model_validate(user))


@router.post("/login", response_model=ApiResponse[LoginResponse])
def login(payload: LoginRequest, request: Request, db: DbSession) -> ApiResponse:
    user, tokens = auth_service.login(db, username=payload.username, password=payload.password)
    db.commit()
    auth_service.write_login_log(db, request, user)
    db.commit()
    return ApiResponse(
        data=LoginResponse(tokens=tokens, user=UserRead.model_validate(user))
    )


@router.post("/refresh", response_model=ApiResponse[dict])
def refresh(payload: RefreshRequest, db: DbSession) -> ApiResponse:
    tokens = auth_service.refresh(db, payload.refresh_token)
    db.commit()
    return ApiResponse(data=tokens)


@router.post("/logout", response_model=ApiResponse[dict])
def logout(payload: RefreshRequest, db: DbSession) -> ApiResponse:
    auth_service.logout(db, payload.refresh_token)
    db.commit()
    return ApiResponse(data={"logged_out": True})


@router.get("/me", response_model=ApiResponse[MeRead])
def me(user: CurrentUser) -> ApiResponse:
    data = MeRead.model_validate(user)
    return ApiResponse(data=data.model_copy(update={"permissions": auth_service.effective_permissions(user)}))