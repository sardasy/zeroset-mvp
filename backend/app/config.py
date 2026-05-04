"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_env: str = "development"
    app_debug: bool = True
    app_base_url: str = "http://localhost:8000"
    pwa_base_url: str = "http://localhost:5174"
    admin_base_url: str = "http://localhost:5173"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/zeroset"

    # JWT
    jwt_algorithm: str = "RS256"
    jwt_private_key_path: str = "/run/secrets/jwt_private.pem"
    jwt_public_key_path: str = "/run/secrets/jwt_public.pem"
    jwt_access_expire_minutes: int = 60
    jwt_refresh_expire_days: int = 30

    # Naver Works
    nw_domain: str = ""
    nw_client_id: str = ""
    nw_client_secret: str = ""
    nw_service_account: str = ""
    nw_private_key_path: str = ""
    nw_redirect_uri: str = ""
    nw_bot_id: str = ""
    nw_notification_channel_id: str = ""
    nw_dept_channels: str = "{}"
    # Phase 2-A: HMAC-SHA256 secret used to verify X-WORKS-Signature on
    # inbound bot callback events. Leaving this empty disables the callback
    # endpoint (every request is rejected with 503).
    nw_bot_secret: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
