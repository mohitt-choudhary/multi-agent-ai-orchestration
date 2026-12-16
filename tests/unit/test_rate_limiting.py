"""Unit tests for API rate limiting on POST /api/v1/research/tasks."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.api.deps import get_workflow_service
from app.core.config import Settings, get_settings
from app.core.rate_limit import limiter
from app.db.models import ResearchTask, TaskStatus
from app.db.session import get_db_session
from app.main import app


def _make_task() -> ResearchTask:
    now = datetime.now(UTC)
    return ResearchTask(
        id=uuid.uuid4(),
        research_query="Rate limit test query",
        status=TaskStatus.PENDING,
        selected_llm_provider="openai",
        created_at=now,
        updated_at=now,
    )


async def test_rate_limit_enforced_and_health_unaffected():
    """Exceeding task_create_rate_limit returns 429 with Retry-After; /health is unaffected."""
    limiter.reset()
    test_settings = Settings(
        _env_file=None,
        app_env="test",
        api_auth_enabled=True,
        api_key=SecretStr("rl-key"),
        rate_limit_enabled=True,
        task_create_rate_limit="2/minute",
    )
    mock_session = AsyncMock()
    mock_workflow = AsyncMock()

    async def _db_override():
        yield mock_session

    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_session] = _db_override
    app.dependency_overrides[get_workflow_service] = lambda: mock_workflow

    try:
        with (
            patch("app.api.routes.tasks.ResearchTaskRepository") as repo_cls,
            patch("app.api.routes.tasks.get_settings", return_value=test_settings),
        ):
            repo_cls.return_value.create = AsyncMock(return_value=_make_task())
            async with AsyncClient(
                transport=ASGITransport(app=app, client=("10.0.0.1", 1234)),
                base_url="http://test",
                headers={"X-API-Key": "rl-key"},
            ) as client1:
                r1 = await client1.post(
                    "/api/v1/research/tasks", json={"research_query": "Query one"}
                )
                r2 = await client1.post(
                    "/api/v1/research/tasks", json={"research_query": "Query two"}
                )
                r3 = await client1.post(
                    "/api/v1/research/tasks", json={"research_query": "Query three"}
                )
                assert r1.status_code == 202
                assert r2.status_code == 202
                assert r3.status_code == 429
                assert "retry-after" in {k.lower() for k in r3.headers.keys()}

                # /health remains unrestricted
                health = await client1.get("/health")
                assert health.status_code == 200

            # Different client IP is tracked independently
            async with AsyncClient(
                transport=ASGITransport(app=app, client=("10.0.0.2", 1234)),
                base_url="http://test",
                headers={"X-API-Key": "rl-key"},
            ) as client2:
                r_other = await client2.post(
                    "/api/v1/research/tasks", json={"research_query": "Other IP"}
                )
                assert r_other.status_code == 202
    finally:
        app.dependency_overrides.clear()
        limiter.reset()
