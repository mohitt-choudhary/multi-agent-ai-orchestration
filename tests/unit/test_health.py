"""Unit tests for the FastAPI health endpoint."""

from unittest.mock import AsyncMock, patch

from httpx import AsyncClient


async def test_health_endpoint_db_connected(async_client: AsyncClient):
    """Health endpoint returns ok and connected when DB check succeeds."""
    with patch("app.api.routes.health.check_db_connection", new=AsyncMock(return_value=True)):
        response = await async_client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert "app_name" in data


async def test_health_endpoint_db_unavailable(async_client: AsyncClient):
    """Health endpoint returns ok and unavailable when DB check fails."""
    with patch("app.api.routes.health.check_db_connection", new=AsyncMock(return_value=False)):
        response = await async_client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "unavailable"
