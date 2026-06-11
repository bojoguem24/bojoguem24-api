from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"), env_file_encoding="utf-8", extra="ignore"
    )

    # ── database ───────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://bojoguem:bojoguem123@localhost:5432/bojoguem24"

    # ── redis ──────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL_SEARCH: int = 3600  # 1 hour

    # ── external api ──────────────────────────────────────────────────────────
    GOV_API_KEY: str = ""
    GOV_API_BASE_URL: str = "https://api.odcloud.kr/api/gov24/v3"
    GOV_API_PAGE_SIZE: int = 100
    GOV_API_MAX_RETRIES: int = 3
    GOV_API_TIMEOUT: float = 30.0

    # ── app ────────────────────────────────────────────────────────────────────
    ADMIN_API_KEY: str = "change-me-in-production"
    ENV: str = "development"
    LOG_LEVEL: str = "DEBUG"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
