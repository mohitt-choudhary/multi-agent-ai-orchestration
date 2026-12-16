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
