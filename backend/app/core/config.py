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
    seed_admin_password: str = "admin"

    # Auth
    secret_key: str = "change-me-in-production"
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

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def log_file(self) -> Path:
        return Path(self.log_dir) / "app.log"


@lru_cache
def get_settings() -> Settings:
    return Settings()