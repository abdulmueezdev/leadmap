import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str
    SUPABASE_JWT_SECRET: str
    REDIS_URL: str

    ENCRYPTION_KEY: str = Field(..., min_length=64, max_length=64)
    GOOGLE_PLACES_API_KEY: str = ""
    MOCK_DATA_MODE: bool = False # Forced to false for live testing

    SENTRY_DSN: str | None = None

    @property
    def cors_origins_list(self) -> List[str]:
        cors_origins_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173")
        if "," in cors_origins_raw:
            return [origin.strip() for origin in cors_origins_raw.split(",")]
        else:
            return [cors_origins_raw.strip()]

settings = Settings()
