from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Short Drama Studio"
    app_version: str = "0.1.0"
    environment: str = "development"  # development | production | testing
    debug: bool = False

    api_v1_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8090

    # Database
    database_url: str = "postgresql+psycopg://drama:drama@localhost:5432/drama_studio"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle: int = 1800
    db_echo: bool = False

    # Seed
    seed_on_start: bool = False
    seed_demo: bool = False
    seed_admin_username: str = "admin"
    seed_admin_email: str = "admin@drama-studio.local"
    seed_admin_password: str = "admin123456"

    # Auth
    secret_key: str = "change-me-in-production-please-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    max_login_attempts: int = 5
    lockout_minutes: int = 15
    allow_open_registration: bool = True

    # Logging
    log_dir: str = "logs"
    log_level: str = "INFO"
    log_json: bool = False

    # External AI services (read-only probes this phase)
    comfyui_base_url: str = "http://host.docker.internal:8188"
    qwen_base_url: str = "http://host.docker.internal:8082"
    qwen_model_id: str = "./Qwen4-35B-A3B-Uncensored-Q8_0/Qwen4-35B-A3B-Uncensored-Q8_0-00001-of-00002.gguf"
    service_probe_timeout: float = 5.0

    # CORS (desktop client / web admin may call the API cross-origin)
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "tauri://localhost",
    ]
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = ["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"]
    cors_allow_headers: list[str] = ["Authorization", "Content-Type", "X-Request-Id"]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def log_file(self) -> Path:
        return Path(self.log_dir) / "app.log"


@lru_cache
def get_settings() -> Settings:
    return Settings()


DEFAULT_SECRET_KEY = "change-me-in-production-please-0123456789abcdef"


def validate_settings(settings: Settings) -> None:
    """F3: fail fast when a production instance would run on the shipped
    default JWT secret (forgeable tokens) or the default seed admin password.

    Only `environment=production` is gated — development/testing keep the
    shipped defaults so a fresh checkout runs with zero config.

    Raises:
        ValueError: production with the default secret_key, or production with
            the default seed admin password.
    """
    if not settings.is_production:
        return
    if settings.secret_key == DEFAULT_SECRET_KEY:
        raise ValueError(
            "Settings validation failed: environment=production but SECRET_KEY is "
            "the shipped default. Set a strong SECRET_KEY (e.g. `openssl rand -hex 32`)."
        )
    if settings.seed_admin_password == "admin123456":
        raise ValueError(
            "Settings validation failed: environment=production but SEED_ADMIN_PASSWORD "
            "is the shipped default. Set a strong admin password."
        )