import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from app.core.responses import ErrorCode, ErrorDetail, http_status_for

logger = logging.getLogger("drama.exceptions")


class AppError(Exception):
    """Business exception base. Carries an ErrorCode and optional payload."""

    def __init__(
        self,
        code: int,
        message: str | None = None,
        *,
        data: dict | None = None,
        http_status: int | None = None,
    ) -> None:
        self.code = code
        self.message = message or _default_message(code)
        self.data = data
        self.http_status = http_status or http_status_for(code)
        super().__init__(self.message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", **kw) -> None:
        super().__init__(ErrorCode.NOT_FOUND, message, **kw)


class AlreadyExistsError(AppError):
    def __init__(self, message: str = "Resource already exists", **kw) -> None:
        super().__init__(ErrorCode.ALREADY_EXISTS, message, **kw)


class PermissionDeniedError(AppError):
    def __init__(self, code: int | str = ErrorCode.PERMISSION_DENIED, message: str | None = None, **kw) -> None:
        if isinstance(code, str):
            # called as PermissionDeniedError("message") or (ErrorCode.X, "message")
            if message is None:
                code, message = ErrorCode.PERMISSION_DENIED, code
        super().__init__(code, message, **kw)


class AuthenticationError(AppError):
    def __init__(self, code: int = ErrorCode.NOT_AUTHENTICATED, message: str | None = None, **kw) -> None:
        super().__init__(code, message, **kw)


def _default_message(code: int) -> str:
    from app.core.responses import _DEFAULT_MESSAGES

    return _DEFAULT_MESSAGES.get(code, "Error")


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        body = ErrorDetail(
            code=exc.code,
            message=exc.message,
            errors=exc.data,
            request_id=_request_id(request),
        )
        return JSONResponse(status_code=exc.http_status, content=body.model_dump(exclude_none=True))

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        body = ErrorDetail(
            code=ErrorCode.VALIDATION_ERROR,
            message="Validation error",
            errors=[
                {"loc": [str(x) for x in e.get("loc", [])], "msg": e.get("msg"), "type": e.get("type")}
                for e in exc.errors()
            ],
            request_id=_request_id(request),
        )
        return JSONResponse(status_code=422, content=body.model_dump(exclude_none=True))

    @app.exception_handler(IntegrityError)
    async def integrity_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("IntegrityError: %s", exc.orig)
        body = ErrorDetail(
            code=ErrorCode.ALREADY_EXISTS,
            message="Resource already exists",
            request_id=_request_id(request),
        )
        return JSONResponse(status_code=409, content=body.model_dump(exclude_none=True))

    @app.exception_handler(OperationalError)
    async def db_unavailable_handler(request: Request, exc: OperationalError) -> JSONResponse:
        logger.error("Database operational error: %s", exc.orig)
        body = ErrorDetail(
            code=ErrorCode.DATABASE_UNAVAILABLE,
            message="Database unavailable",
            request_id=_request_id(request),
        )
        return JSONResponse(status_code=503, content=body.model_dump(exclude_none=True))

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("SQLAlchemyError")
        body = ErrorDetail(
            code=ErrorCode.INTERNAL_ERROR,
            message="Internal server error",
            request_id=_request_id(request),
        )
        return JSONResponse(status_code=500, content=body.model_dump(exclude_none=True))

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error")
        body = ErrorDetail(
            code=ErrorCode.INTERNAL_ERROR,
            message="Internal server error",
            request_id=_request_id(request),
        )
        return JSONResponse(status_code=500, content=body.model_dump(exclude_none=True))