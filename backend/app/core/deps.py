"""Common FastAPI dependencies: db session, current user, permission gates."""

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, AuthenticationError
from app.core.logging import request_id_ctx
from app.core.responses import ErrorCode
from app.db.session import get_session
from app.models.refresh_token import RefreshToken
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_session)]


def get_request_id() -> str | None:
    """F10: expose the request id resolved by the middleware for envelope stamping."""
    return request_id_ctx.get()


RequestId = Annotated[str | None, Depends(get_request_id)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    if credentials is None:
        raise AuthenticationError(ErrorCode.NOT_AUTHENTICATED, "Not authenticated")
    return resolve_user(db, credentials.credentials)


def resolve_user(db: Session, raw_token: str) -> User:
    from app.core.security import decode_token

    try:
        payload = decode_token(raw_token)
    except jwt.ExpiredSignatureError:
        raise AuthenticationError(ErrorCode.TOKEN_EXPIRED, "Access token expired")
    except jwt.InvalidTokenError:
        raise AuthenticationError(ErrorCode.TOKEN_INVALID, "Invalid token")
    if payload.get("type") != "access":
        raise AuthenticationError(ErrorCode.TOKEN_INVALID, "Invalid token type")
    user = db.get(User, uuid.UUID(payload["sub"]))
    if user is None or user.deleted_at is not None:
        raise AuthenticationError(ErrorCode.NOT_AUTHENTICATED, "User not found")
    if not user.is_active:
        raise AuthenticationError(ErrorCode.INACTIVE_USER, "User account is inactive")
    return user


def require_permission(code: str):
    def dependency(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if user.is_superuser:
            return user
        if any(p.code == code for r in user.roles for p in r.permissions):
            return user
        raise AppError(ErrorCode.PERMISSION_DENIED, f"Missing permission: {code}")

    return dependency


RequirePermission = lambda code: Annotated[User, Depends(require_permission(code))]

CurrentUser = Annotated[User, Depends(get_current_user)]
