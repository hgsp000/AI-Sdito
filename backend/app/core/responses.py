from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorCode:
    OK = 0

    # 1xxx generic
    VALIDATION_ERROR = 1001
    NOT_FOUND = 1002
    INVALID_PAGINATION = 1003
    CONFLICT = 1004

    # 2xxx auth
    NOT_AUTHENTICATED = 2001
    TOKEN_EXPIRED = 2002
    TOKEN_INVALID = 2003
    INVALID_CREDENTIALS = 2004
    ACCOUNT_LOCKED = 2005
    INACTIVE_USER = 2006

    # 3xxx permissions
    PERMISSION_DENIED = 3001
    PROJECT_ACCESS_DENIED = 3002

    # 4xxx business
    ALREADY_EXISTS = 4001
    INVALID_STATE_TRANSITION = 4002
    ARCHIVE_CONFLICT = 4003

    # 5xxx system
    INTERNAL_ERROR = 5001
    DATABASE_UNAVAILABLE = 5002


_ERROR_HTTP_STATUS = {
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.INVALID_PAGINATION: 422,
    ErrorCode.CONFLICT: 409,
    ErrorCode.NOT_AUTHENTICATED: 401,
    ErrorCode.TOKEN_EXPIRED: 401,
    ErrorCode.TOKEN_INVALID: 401,
    ErrorCode.INVALID_CREDENTIALS: 401,
    ErrorCode.ACCOUNT_LOCKED: 423,
    ErrorCode.INACTIVE_USER: 403,
    ErrorCode.PERMISSION_DENIED: 403,
    ErrorCode.PROJECT_ACCESS_DENIED: 403,
    ErrorCode.ALREADY_EXISTS: 409,
    ErrorCode.INVALID_STATE_TRANSITION: 409,
    ErrorCode.ARCHIVE_CONFLICT: 409,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.DATABASE_UNAVAILABLE: 503,
}

_DEFAULT_MESSAGES = {
    ErrorCode.OK: "ok",
    ErrorCode.VALIDATION_ERROR: "Validation error",
    ErrorCode.NOT_FOUND: "Resource not found",
    ErrorCode.INVALID_PAGINATION: "Invalid pagination parameters",
    ErrorCode.CONFLICT: "Resource conflict",
    ErrorCode.NOT_AUTHENTICATED: "Not authenticated",
    ErrorCode.TOKEN_EXPIRED: "Access token expired",
    ErrorCode.TOKEN_INVALID: "Invalid or revoked token",
    ErrorCode.INVALID_CREDENTIALS: "Invalid credentials",
    ErrorCode.ACCOUNT_LOCKED: "Account temporarily locked",
    ErrorCode.INACTIVE_USER: "User account is inactive",
    ErrorCode.PERMISSION_DENIED: "Permission denied",
    ErrorCode.PROJECT_ACCESS_DENIED: "Project access denied",
    ErrorCode.ALREADY_EXISTS: "Resource already exists",
    ErrorCode.INVALID_STATE_TRANSITION: "Invalid state transition",
    ErrorCode.ARCHIVE_CONFLICT: "Archive state conflict",
    ErrorCode.INTERNAL_ERROR: "Internal server error",
    ErrorCode.DATABASE_UNAVAILABLE: "Database unavailable",
}


def http_status_for(code: int) -> int:
    return _ERROR_HTTP_STATUS.get(code, 500)


class ApiResponse(BaseModel, Generic[T]):
    code: int = ErrorCode.OK
    message: str = "ok"
    data: T | None = None
    request_id: str | None = None


class ErrorDetail(BaseModel):
    code: int
    message: str
    errors: list[Any] | None = None
    request_id: str | None = None


class PageMeta(BaseModel):
    total: int
    page: int
    page_size: int
    pages: int


class PagedData(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int

    @classmethod
    def create(cls, items: list[T], total: int, page: int, page_size: int) -> "PagedData[T]":
        pages = (total + page_size - 1) // page_size if page_size else 0
        return cls(items=items, total=total, page=page, page_size=page_size, pages=pages)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="access token TTL seconds")