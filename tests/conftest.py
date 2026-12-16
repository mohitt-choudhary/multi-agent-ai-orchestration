"""Shared Pytest fixtures."""

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import Settings, get_settings
from app.main import app

TEST_API_KEY = "test-suite-api-key"


@pytest.fixture
async def async_client() -> AsyncClient:
    """Provide an authenticated async HTTP client for testing FastAPI endpoints."""
    test_settings = Settings(
        _env_file=None,
        app_env="test",
        api_auth_enabled=True,
        api_key=SecretStr(TEST_API_KEY),
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            headers={"X-API-Key": TEST_API_KEY},
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_settings, None)
