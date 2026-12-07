"""Application settings loaded safely from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for SROTIVA backend.

    All secrets (such as GEMINI_API_KEY and DATABASE_URL) must be supplied
    via environment variables or Secret Manager in production.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SROTIVA"
    app_tagline: str = "Keeping Essential Medicines in Motion."
    app_version: str = "0.1.0"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    currency: str = "INR"

    # Database: SQLite is strictly for local development/testing.
    # Production deployments on Cloud Run must configure a persistent PostgreSQL DATABASE_URL.
    database_url: str = "sqlite:///./srotiva_local.db"

    # Gemini API configuration (backend-only; deterministic analytics work without it)
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-2.5-flash"

    # Deployment target metadata
    cloud_run_region: str = "asia-south1"

    # Allowed CORS origins (comma-separated string)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Seed behavior
    auto_seed_on_startup: bool = True

    # Optional built frontend dist directory for unified Cloud Run serving
    frontend_dist_dir: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.lower().startswith("sqlite")

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
