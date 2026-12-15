import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import new_request_id, request_id_ctx, setup_logging
from app.core.responses import ApiResponse, ErrorCode

_started_at = time.monotonic()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = app.state.settings
    if settings.seed_on_start:
        from app.db.seed import run_seed

        run_seed()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_dir, settings.log_level, settings.log_json)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI Short Drama Studio — core business backend API",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.state.settings = settings

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("x-request-id") or new_request_id()
        request.state.request_id = rid
        token = request_id_ctx.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        response.headers["x-request-id"] = rid
        return response

    register_exception_handlers(app)

    @app.get("/health", tags=["system"], response_model=ApiResponse[dict], summary="Shallow health check")
    async def health(request: Request) -> ApiResponse[dict]:
        return ApiResponse(data={"status": "ok", "version": settings.app_version})

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()