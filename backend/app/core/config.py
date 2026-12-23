from typing import List, Optional

from urllib.parse import urlsplit
import re

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = Field(min_length=1)
    SUPABASE_URL: str = ""
    SUPABASE_JWT_SECRET: str = ""
    REDIS_URL: str = "redis://127.0.0.1:56379/0"

    ENCRYPTION_KEY: str = ""
    GOOGLE_PLACES_API_KEY: str = ""
    # Google Places data may not be retained/exported by default. Set this only
    # after the product's data use has been reviewed against Google's terms.
    GOOGLE_PLACES_STORAGE_APPROVED: bool = False
    # Overture data is public and used only through its Places theme. Keep the
    # release pinned so query results and license review are reproducible.
    OVERTURE_RELEASE: str = "2026-11-18.0"
    OVERTURE_QUERY_TIMEOUT_SECONDS: float = Field(default=45.0, gt=0, le=90)
    OVERTURE_ENABLED: bool = True
    REGIONAL_INDEX_ENABLED: bool = True
    MAX_SCAN_RESULTS: int = Field(default=60, ge=1, le=60)
    SCAN_TIMEOUT_SECONDS: int = Field(default=1800, ge=60, le=3600)
    MAX_ENRICHMENT_BYTES: int = Field(default=200_000, ge=1_024, le=1_000_000)
    ENRICHMENT_TIMEOUT_SECONDS: float = Field(default=8.0, gt=0, le=30)
    WEBSITE_AUDIT_ENABLED: bool = True
    WEBSITE_AUDIT_FIXTURE_MODE: bool = False
    WEBSITE_MAX_PAGES: int = Field(default=5, ge=1, le=5)
    WEBSITE_AUDIT_TIMEOUT_SECONDS: int = Field(default=120, ge=10, le=240)
    WEBSITE_CONNECT_TIMEOUT_SECONDS: float = Field(default=4.0, gt=0, le=10)
    WEBSITE_READ_TIMEOUT_SECONDS: float = Field(default=6.0, gt=0, le=20)
    WEBSITE_REQUEST_TIMEOUT_SECONDS: float = Field(default=8.0, gt=0, le=20)
    WEBSITE_REQUEST_TOTAL_SECONDS: float = Field(default=15.0, gt=0, le=30)
    WEBSITE_MAX_RESPONSE_BYTES: int = Field(default=1_000_000, ge=1_024, le=1_000_000)
    WEBSITE_MAX_ROBOTS_BYTES: int = Field(default=512_000, ge=512_000, le=1_000_000)
    WEBSITE_MAX_REDIRECTS: int = Field(default=4, ge=0, le=5)
    WEBSITE_DOMAIN_MIN_INTERVAL_SECONDS: float = Field(default=1.0, ge=0.1, le=30)
    WEBSITE_AUDIT_MAX_QUEUED: int = Field(default=8, ge=1, le=50)
    WEBSITE_AUDIT_MAX_PER_USER: int = Field(default=3, ge=1, le=10)
    WEBSITE_AUDIT_RETENTION_DAYS: int = Field(default=365, ge=30, le=3650)
    WEBSITE_AUDIT_HISTORY_PER_PLACE: int = Field(default=20, ge=1, le=100)
    WEBSITE_AUDIT_HISTORY_PER_USER: int = Field(default=2000, ge=50, le=10000)
    MOCK_DATA_MODE: bool = False
    CORS_ORIGINS: str = "http://localhost:5173"

    SENTRY_DSN: Optional[str] = None

    @field_validator("SUPABASE_URL")
    @classmethod
    def validate_supabase_url(cls, value: str, info: ValidationInfo) -> str:
        value = value.rstrip("/")
        if not value:
            return value
        parsed = urlsplit(value)
        if parsed.scheme == "https" and parsed.hostname:
            return value
        local_integration = (
            info.data.get("ENVIRONMENT") == "integration"
            and parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        )
        if not local_integration:
            raise ValueError("SUPABASE_URL must use https:// except for loopback integration fixtures")
        return value

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith(("postgres://", "postgresql://", "postgresql+asyncpg://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL")
        return value

    @field_validator("OVERTURE_RELEASE")
    @classmethod
    def validate_overture_release(cls, value: str) -> str:
        if not re.fullmatch(r"20\d\d-\d\d-\d\d\.\d+", value):
            raise ValueError("OVERTURE_RELEASE must be a dated release identifier")
        return value

    @field_validator("WEBSITE_AUDIT_FIXTURE_MODE")
    @classmethod
    def fixture_audit_mode_only_in_integration(cls, value: bool, info: ValidationInfo) -> bool:
        if value and info.data.get("ENVIRONMENT") != "integration":
            raise ValueError("WEBSITE_AUDIT_FIXTURE_MODE is only available in integration")
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

settings = Settings()
