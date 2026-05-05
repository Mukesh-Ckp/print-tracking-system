from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://postgres:root@localhost:5432/print_app"
    cors_origins: str = "*"

    admin_username: str = "admin"
    admin_password: str = "PrintAdmin2026"
    jwt_secret_key: str = "dev-only-change-JWT_SECRET_KEY-in-production"
    jwt_expire_minutes: int = 60 * 24 * 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
