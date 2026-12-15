import logging
from datetime import timedelta

import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.responses import ErrorCode
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    token_hash,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.role import Role
from app.models.user import User

logger = logging.getLogger("drama.auth")

LOCKOUT_ERROR_CODE = ErrorCode.ACCOUNT_LOCKED


def register_user(
    db: Session,
    *,
    username: str,
    email: str,
    password: str,
    full_name: str | None = None,
) -> User:
    settings = get_settings()
    if db.query(User).filter(User.username == username, User.deleted_at.is_(None)).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "Username already exists")
    if db.query(User).filter(User.email == email, User.deleted_at.is_(None)).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "Email already exists")

    is_first = db.query(User).filter(User.deleted_at.is_(None)).first() is None
    if not is_first and not settings.allow_open_registration:
        raise AppError(ErrorCode.PERMISSION_DENIED, "Open registration disabled")

    user = User(
        username=username,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        is_active=True,
        is_superuser=is_first,
    )
    db.add(user)
    db.flush()

    if is_first:
        admin_role = db.query(Role).filter_by(name="admin").one_or_none()
        if admin_role:
            user.roles.append(admin_role)
        editor_role = db.query(Role).filter_by(name="editor").one_or_none()
        if editor_role and admin_role is None:
            user.roles.append(editor_role)
    elif not user.roles:
        editor_role = db.query(Role).filter_by(name="editor").one_or_none()
        if editor_role:
            user.roles.append(editor_role)
    db.flush()
    return user


def issue_tokens(db: Session, user: User) -> dict:
    access, expires_in = create_access_token(user.id, user.is_superuser)
    refresh, jti, expires_at = create_refresh_token(user.id)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash(jti),
            expires_at=expires_at,
        )
    )
    db.flush()
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": expires_in,
    }


def login(db: Session, *, username: str, password: str) -> tuple[User, dict]:
    settings = get_settings()
    user = _find_user(db, username)

    now = _utcnow()
    if user is not None and user.locked_until is not None:
        if _naive(user.locked_until) < now.replace(tzinfo=None):
            user.locked_until = None
            user.failed_login_count = 0
            db.flush()
        else:
            raise AppError(LOCKOUT_ERROR_CODE, "Account temporarily locked")

    if user is None or not verify_password(password, user.hashed_password):
        if user is not None:
            user.failed_login_count = (user.failed_login_count or 0) + 1
            if user.failed_login_count >= settings.max_login_attempts:
                user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
                user.failed_login_count = 0
                db.flush()
                raise AppError(LOCKOUT_ERROR_CODE, "Account temporarily locked")
            db.flush()
        raise AppError(ErrorCode.INVALID_CREDENTIALS, "Invalid credentials")

    if not user.is_active:
        raise AppError(ErrorCode.INACTIVE_USER, "User account is inactive")

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = _utcnow()
    tokens = issue_tokens(db, user)
    db.flush()
    return user, tokens


def _find_user(db: Session, username: str) -> User | None:
    user = (
        db.query(User)
        .filter(User.username == username, User.deleted_at.is_(None))
        .one_or_none()
    )
    if user is None:
        user = (
            db.query(User)
            .filter(User.email == username, User.deleted_at.is_(None))
            .one_or_none()
        )
    return user


def refresh(db: Session, raw_refresh_token: str) -> dict:
    try:
        payload = decode_token(raw_refresh_token)
    except jwt.ExpiredSignatureError:
        raise AppError(ErrorCode.TOKEN_EXPIRED, "Refresh token expired")
    except jwt.InvalidTokenError:
        raise AppError(ErrorCode.TOKEN_INVALID, "Invalid refresh token")

    if payload.get("type") != "refresh":
        raise AppError(ErrorCode.TOKEN_INVALID, "Invalid refresh token")

    record = (
        db.query(RefreshToken)
        .filter_by(token_hash=token_hash(payload["jti"]))
        .one_or_none()
    )
    now = _utcnow()
    expired = record is None or record.revoked_at is not None or _naive(record.expires_at) < now.replace(tzinfo=None)
    if expired:
        raise AppError(ErrorCode.TOKEN_INVALID, "Refresh token revoked or expired")

    user = db.get(User, record.user_id)
    if user is None or user.deleted_at is not None:
        raise AppError(ErrorCode.TOKEN_INVALID, "User not found")
    if not user.is_active:
        raise AppError(ErrorCode.INACTIVE_USER, "User account is inactive")

    record.revoked_at = now
    tokens = issue_tokens(db, user)
    record.replaced_by = tokens["access_token"][:64]
    db.flush()
    return tokens


def logout(db: Session, raw_refresh_token: str) -> None:
    try:
        payload = decode_token(raw_refresh_token)
        record = (
            db.query(RefreshToken)
            .filter_by(token_hash=token_hash(payload["jti"]))
            .one_or_none()
        )
        if record and record.revoked_at is None:
            record.revoked_at = _utcnow()
            db.flush()
    except jwt.InvalidTokenError:
        pass


def effective_permissions(user: User) -> list[str]:
    codes = set()
    for role in user.roles:
        for perm in role.permissions:
            codes.add(perm.code)
    return sorted(codes)


def _utcnow():
    from app.core.security import utcnow

    return utcnow()


def _naive(dt):
    return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt

def write_login_log(db: Session, request, user: User) -> None:
    from app.services.system_service import write_log

    client = request.client.host if request.client else None
    write_log(
        db,
        actor_user_id=user.id,
        project_id=None,
        entity_type="user",
        entity_id=user.id,
        action="login",
        detail={"username": user.username},
        request_id=getattr(request.state, "request_id", None),
        ip_address=client,
    )
