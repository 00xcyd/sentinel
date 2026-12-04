from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Sentinel"
    environment: str = "development"
    secret_key: str = "dev-only-change-me"
    database_url: str = "sqlite+aiosqlite:///./sentinel.db"
    responder_email: str = "responder@example.com"
    responder_password: str = "change-me"
    viewer_email: str = "viewer@example.com"
    viewer_password: str = "change-me"
    session_cookie: str = "sentinel_session"
    secure_cookies: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
