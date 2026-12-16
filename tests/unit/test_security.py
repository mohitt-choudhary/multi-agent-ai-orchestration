"""Unit and integration tests for API key authentication and CORS security."""

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import Settings, get_settings
from app.main import app


async def test_missing_api_key_returns_401():
    """Research endpoints reject requests missing X-API-Key with 401."""
    test_settings = Settings(_env_file=None, api_auth_enabled=True, api_key=SecretStr("secret-123"))
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/v1/research/tasks")
        assert resp.status_code == 401
    finally:
        app.dependency_overrides.pop(get_settings, None)


async def test_invalid_api_key_returns_401():
    """Research endpoints reject requests with wrong X-API-Key with 401."""
    test_settings = Settings(_env_file=None, api_auth_enabled=True, api_key=SecretStr("secret-123"))
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"X-API-Key": "wrong-key"},
        ) as client:
            resp = await client.get("/api/v1/research/tasks")
        assert resp.status_code == 401
    finally:
        app.dependency_overrides.pop(get_settings, None)


async def test_health_endpoint_remains_public():
    """GET /health succeeds without X-API-Key."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200


def test_production_startup_fails_without_api_key():
    """Production security validation fails if API_KEY is missing."""
    cfg = Settings(
        _env_file=None,
        app_env="production",
        api_auth_enabled=True,
        api_key=SecretStr(""),
        cors_origins=["https://app.example.com"],
    )
    with pytest.raises(ValueError, match="API_KEY"):
        cfg.validate_production_security()


def test_production_rejects_wildcard_cors_and_default_has_no_wildcard():
    """Default CORS has no wildcard and production rejects '*'."""
    default_cfg = Settings(_env_file=None)
    assert "*" not in default_cfg.cors_origins

    prod_cfg = Settings(
        _env_file=None,
        app_env="production",
        api_auth_enabled=True,
        api_key=SecretStr("prod-key"),
        cors_origins=["*"],
    )
    with pytest.raises(ValueError, match="Wildcard"):
        prod_cfg.validate_production_security()
