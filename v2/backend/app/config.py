"""
Daily AI Scholar v2.0 - Configuration Management
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ==========================================================================
    # Application Settings
    # ==========================================================================
    app_name: str = "Knowledge OS"
    app_version: str = "2.0.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = Field(default=False)

    # ==========================================================================
    # Database Settings
    # ==========================================================================
    database_url: str = Field(
        default="postgresql+asyncpg://knowledge_os:knowledge_os_secret@localhost:5432/knowledge_os"
    )
    db_pool_size: int = Field(default=5)
    db_max_overflow: int = Field(default=10)

    # ==========================================================================
    # Redis Settings
    # ==========================================================================
    redis_url: str = Field(default="redis://localhost:6379/0")

    # ==========================================================================
    # Celery Settings
    # ==========================================================================
    celery_broker_url: str = Field(default="redis://localhost:6379/0")
    celery_result_backend: str = Field(default="redis://localhost:6379/1")

    # ==========================================================================
    # AI API Keys
    # ==========================================================================
    gemini_api_key: SecretStr = Field(default=SecretStr(""))
    semantic_scholar_api_key: str = Field(default="")

    # ==========================================================================
    # Email Settings
    # ==========================================================================
    gmail_user: str = Field(default="")
    gmail_password: SecretStr = Field(default=SecretStr(""))

    # ==========================================================================
    # Security Settings
    # ==========================================================================
    jwt_secret: SecretStr = Field(default=SecretStr("change-me-in-production"))
    jwt_algorithm: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(default=60 * 24 * 7)  # 7 days

    # ==========================================================================
    # Storage Settings
    # ==========================================================================
    uploads_dir: str = Field(default="/code/uploads")
    summaries_dir: str = Field(default="/code/summaries")
    max_upload_size_mb: int = Field(default=100)

    # ==========================================================================
    # Embedding Settings
    # ==========================================================================
    embedding_model: str = Field(default="text-embedding-004")
    embedding_dimension: int = Field(default=768)

    # ==========================================================================
    # Properties
    # ==========================================================================
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.environment == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export singleton instance
settings = get_settings()
