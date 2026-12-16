"""Centralized application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Multi-Agent AI Orchestration System"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Security
    api_auth_enabled: bool = True
    api_key: SecretStr = SecretStr("")
    rate_limit_enabled: bool = True
    task_create_rate_limit: str = "10/minute"

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "text"] = "json"

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/multi_agent_db",
        description="Async SQLAlchemy PostgreSQL connection URL.",
    )
    sync_database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/multi_agent_db",
        description="Sync SQLAlchemy/Alembic PostgreSQL connection URL.",
    )

    # LLM Provider
    llm_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0)

    # Research Tools
    tavily_api_key: SecretStr = SecretStr("")

    # Workflow & Retry Policies
    max_revisions: int = Field(default=3, ge=1, le=10)
    llm_timeout_seconds: int = Field(default=60, ge=5, le=300)
    llm_max_retries: int = Field(default=3, ge=0, le=10)
    retry_backoff_seconds: float = Field(default=2.0, ge=0.5, le=60.0)

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalize_async_database_url(cls, value: str) -> str:
        if value.startswith("postgres://"):
            value = "postgresql+asyncpg://" + value[len("postgres://") :]
        elif value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value[len("postgresql://") :]

        if value.startswith("postgresql+asyncpg://"):
            parts = urlsplit(value)
            if parts.query:
                params = parse_qsl(parts.query, keep_blank_values=True)
                has_ssl = any(k == "ssl" for k, _ in params)
                new_params = []
                for k, v in params:
                    if k == "channel_binding":
                        continue
                    if k == "sslmode":
                        if not has_ssl and v in ("require", "verify-ca", "verify-full"):
                            new_params.append(("ssl", "require"))
                    else:
                        new_params.append((k, v))
                value = urlunsplit(parts._replace(query=urlencode(new_params)))
        return value

    @field_validator("sync_database_url", mode="after")
    @classmethod
    def _normalize_sync_database_url(cls, value: str) -> str:
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    def validate_production_security(self) -> None:
        """Enforce strict security settings when running in production."""
        if self.app_env == "production":
            if not self.api_auth_enabled:
                raise ValueError("API_AUTH_ENABLED must be True in production.")
            if not self.api_key.get_secret_value().strip():
                raise ValueError("API_KEY must be configured in production.")
            if "*" in self.cors_origins:
                raise ValueError("Wildcard '*' CORS origin is not allowed in production.")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
