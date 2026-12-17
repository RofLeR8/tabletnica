from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Pill Reminder API"
    database_url: str = "postgresql+asyncpg://pill:pill@localhost:5432/pill"
    pharmcontrol_api_url: str = "https://www.pharmcontrol.ru/api"
    cors_origins: list[str] = ["http://localhost:5173"]
    jwt_secret_key: str = "development-only-change-before-deployment"
    jwt_expire_minutes: int = 1440
    auth_cookie_secure: bool = False
    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_subject: str = "mailto:admin@example.com"

    model_config = SettingsConfigDict(
        env_prefix="PILL_",
        env_file=".env",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
