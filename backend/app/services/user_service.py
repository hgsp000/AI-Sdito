from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.responses import ErrorCode
from app.core.security import hash_password
from app.models.role import Role
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate


def list_users(
    db: Session, *, page: int, page_size: int, search: str | None = None, is_active: bool | None = None
) -> tuple[list[User], int]:
    q = db.query(User).filter(User.deleted_at.is_(None))
    if search:
        like = f"%{search}%"
        q = q.filter(User.username.ilike(like) | User.email.ilike(like) | User.full_name.ilike(like))
    if is_active is not None:
        q = q.filter(User.is_active.is_(is_active))
    total = q.count()
    items = q.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def get_user(db: Session, user_id) -> User:
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, "User not found")
    return user


def create_user(db: Session, payload: UserCreate) -> User:
    if db.query(User).filter(User.username == payload.username, User.deleted_at.is_(None)).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "Username already exists")
    if db.query(User).filter(User.email == payload.email, User.deleted_at.is_(None)).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "Email already exists")
    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        is_active=payload.is_active,
    )
    if payload.role_ids:
        roles = db.query(Role).filter(Role.id.in_(payload.role_ids)).all()
        found = {str(r.id) for r in roles}
        missing = [str(x) for x in payload.role_ids if str(x) not in found]
        if missing:
            raise AppError(ErrorCode.NOT_FOUND, f"Roles not found: {missing}")
        user.roles = roles
    db.add(user)
    db.flush()
    return user


def update_user(db: Session, user: User, payload: UserUpdate) -> User:
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"] != user.email:
        clash = (
            db.query(User)
            .filter(User.email == data["email"], User.id != user.id, User.deleted_at.is_(None))
            .first()
        )
        if clash:
            raise AppError(ErrorCode.ALREADY_EXISTS, "Email already exists")
    for key, value in data.items():
        setattr(user, key, value)
    db.flush()
    return user


def soft_delete_user(db: Session, user: User) -> None:
    from app.core.security import utcnow

    user.deleted_at = utcnow()
    for token in user.refresh_tokens:
        if token.revoked_at is None:
            token.revoked_at = utcnow()
    db.flush()


def set_roles(db: Session, user: User, role_ids: list) -> User:
    roles = db.query(Role).filter(Role.id.in_(role_ids)).all()
    found = {str(r.id) for r in roles}
    missing = [str(x) for x in role_ids if str(x) not in found]
    if missing:
        raise AppError(ErrorCode.NOT_FOUND, f"Roles not found: {missing}")
    user.roles = roles
    db.flush()
    return user


def change_password(db: Session, user: User, old_password: str, new_password: str) -> None:
    from app.core.security import verify_password

    if not verify_password(old_password, user.hashed_password):
        raise AppError(ErrorCode.INVALID_CREDENTIALS, "Invalid current password")
    user.hashed_password = hash_password(new_password)
    db.flush()


def reset_password(db: Session, user: User, new_password: str) -> None:
    user.hashed_password = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    db.flush()


def unlock_user(db: Session, user: User) -> User:
    user.failed_login_count = 0
    user.locked_until = None
    db.flush()
    return user