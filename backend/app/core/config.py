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
    MOCK_DATA_MODE: bool = False

    SENTRY_DSN: str | None = None

    @property
    def cors_origins_list(self) -> List[str]:
        origins = os.getenv("CORS_ORIGINS", "https://leadmap-seven.vercel.app,http://localhost:5500,http://localhost:3000")
        return [origin.strip() for origin in origins.split(",") if origin.strip()]

settings = Settings()
