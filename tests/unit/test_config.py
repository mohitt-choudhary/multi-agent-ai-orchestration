"""Unit tests for application configuration validation."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_default_settings_load():
    """Verify default settings load with expected values."""
    settings = Settings(_env_file=None)
    assert settings.app_name == "Multi-Agent AI Orchestration System"
    assert settings.llm_provider == "openai"
    assert settings.max_revisions == 3
    assert settings.llm_timeout_seconds == 60


def test_settings_env_override(monkeypatch: pytest.MonkeyPatch):
    """Verify environment variables override default settings."""
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("MAX_REVISIONS", "5")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)
    assert settings.llm_provider == "gemini"
    assert settings.max_revisions == 5
    assert settings.log_level == "DEBUG"


def test_settings_invalid_provider(monkeypatch: pytest.MonkeyPatch):
    """Verify invalid LLM provider raises ValidationError."""
    monkeypatch.setenv("LLM_PROVIDER", "invalid_provider")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_invalid_max_revisions(monkeypatch: pytest.MonkeyPatch):
    """Verify out-of-bounds max_revisions raises ValidationError."""
    monkeypatch.setenv("MAX_REVISIONS", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_database_url_normalization():
    """Verify Render/Neon postgres:// and postgresql:// URLs normalize to asyncpg/psycopg."""
    cfg = Settings(
        _env_file=None,
        database_url="postgres://user:pass@ep-cool-pooler.us-east-2.aws.neon.tech:5432/db?sslmode=require&channel_binding=require&application_name=app",
        sync_database_url="postgresql://user:pass@ep-cool.us-east-2.aws.neon.tech:5432/db?sslmode=require&channel_binding=require",
    )
    assert (
        cfg.database_url
        == "postgresql+asyncpg://user:pass@ep-cool-pooler.us-east-2.aws.neon.tech:5432/db?ssl=require&application_name=app"
    )
    assert (
        cfg.sync_database_url
        == "postgresql+psycopg://user:pass@ep-cool.us-east-2.aws.neon.tech:5432/db?sslmode=require&channel_binding=require"
    )

    # Explicit drivers, existing ssl=require, and SQLite URLs remain unchanged
    cfg2 = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://u:p@h:5432/d?ssl=require",
        sync_database_url="sqlite:///./test.db",
    )
    assert cfg2.database_url == "postgresql+asyncpg://u:p@h:5432/d?ssl=require"
    assert cfg2.sync_database_url == "sqlite:///./test.db"
