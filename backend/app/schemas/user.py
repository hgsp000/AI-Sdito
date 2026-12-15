import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel, ReadBase


class RoleRead(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    is_system: bool


class PermissionRead(ORMModel):
    id: uuid.UUID
    code: str
    description: str | None = None


class UserRead(ReadBase):
    username: str
    email: str
    full_name: str | None = None
    is_active: bool
    is_superuser: bool
    last_login_at: datetime | None = None
    roles: list[RoleRead] = []


class UserDetail(UserRead):
    failed_login_count: int = 0
    locked_until: datetime | None = None


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str | None = Field(default=None, max_length=128)
    is_active: bool = True
    role_ids: list[uuid.UUID] = []


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, max_length=128)
    is_active: bool | None = None


class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6, max_length=128)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=6, max_length=128)


class RoleAssign(BaseModel):
    role_ids: list[uuid.UUID]


class MeRead(UserRead):
    permissions: list[str] = []


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str | None = Field(default=None, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPayload(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LoginResponse(BaseModel):
    tokens: TokenPayload
    user: UserRead


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    description: str | None = None


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=64)
    description: str | None = None


class RoleReadFull(RoleRead):
    permissions: list[PermissionRead] = []


class RolePermissionsSet(BaseModel):
    permission_ids: list[uuid.UUID]