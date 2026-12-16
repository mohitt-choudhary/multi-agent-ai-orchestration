"""Integration tests for FastAPI REST endpoints (tasks, reports, decisions, OpenAPI)."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient

from app.api.deps import get_workflow_service
from app.db.models import ReportStatus, ResearchReport, ResearchTask, TaskStatus
from app.db.session import get_db_session
from app.main import app


def _make_task(status: TaskStatus = TaskStatus.PENDING) -> ResearchTask:
    now = datetime.now(UTC)
    return ResearchTask(
        id=uuid.uuid4(),
        research_query="Compare LangGraph and AutoGen",
        status=status,
        selected_llm_provider="openai",
        created_at=now,
        updated_at=now,
    )


def _override_deps(mock_session: AsyncMock, mock_workflow: AsyncMock):
    async def _db_override():
        yield mock_session

    app.dependency_overrides[get_db_session] = _db_override
    app.dependency_overrides[get_workflow_service] = lambda: mock_workflow


async def test_openapi_and_docs_load(async_client: AsyncClient):
    """OpenAPI schema and Swagger UI load cleanly."""
    openapi_resp = await async_client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    assert "/api/v1/research/tasks" in openapi_resp.json()["paths"]

    docs_resp = await async_client.get("/docs")
    assert docs_resp.status_code == 200


async def test_create_research_task_returns_202(async_client: AsyncClient):
    """POST /api/v1/research/tasks creates task and returns 202 Accepted."""
    task = _make_task()
    mock_session = AsyncMock()
    mock_workflow = AsyncMock()
    _override_deps(mock_session, mock_workflow)

    try:
        with patch("app.api.routes.tasks.ResearchTaskRepository") as repo_cls:
            repo_cls.return_value.create = AsyncMock(return_value=task)
            resp = await async_client.post(
                "/api/v1/research/tasks",
                json={
                    "research_query": "Compare LangGraph and AutoGen",
                    "selected_provider": "openai",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 202
    data = resp.json()
    assert data["task_id"] == str(task.id)
    assert data["status"] == "PENDING"


async def test_create_research_task_validation_error(async_client: AsyncClient):
    """POST /api/v1/research/tasks rejects too-short query with 422."""
    resp = await async_client.post(
        "/api/v1/research/tasks",
        json={"research_query": "hi"},
    )
    assert resp.status_code == 422


async def test_get_task_and_not_found(async_client: AsyncClient):
    """GET /api/v1/research/tasks/{id} returns task details or 404."""
    task = _make_task(TaskStatus.AWAITING_APPROVAL)
    mock_session = AsyncMock()
    mock_workflow = AsyncMock()
    mock_workflow.get_state = AsyncMock(
        return_value={"workflow_status": "REVIEW_COMPLETED", "revision_count": 1}
    )
    _override_deps(mock_session, mock_workflow)

    try:
        with patch("app.api.routes.tasks.ResearchTaskRepository") as repo_cls:
            repo_cls.return_value.get_by_id = AsyncMock(return_value=task)
            resp = await async_client.get(f"/api/v1/research/tasks/{task.id}")
            assert resp.status_code == 200
            assert resp.json()["workflow_status"] == "REVIEW_COMPLETED"

            repo_cls.return_value.get_by_id = AsyncMock(return_value=None)
            not_found = await async_client.get(f"/api/v1/research/tasks/{uuid.uuid4()}")
            assert not_found.status_code == 404
    finally:
        app.dependency_overrides.clear()


async def test_list_tasks_pagination(async_client: AsyncClient):
    """GET /api/v1/research/tasks returns paginated items."""
    tasks = [_make_task(), _make_task(TaskStatus.COMPLETED)]
    mock_session = AsyncMock()
    mock_workflow = AsyncMock()
    _override_deps(mock_session, mock_workflow)

    try:
        with patch("app.api.routes.tasks.ResearchTaskRepository") as repo_cls:
            repo_cls.return_value.list_tasks = AsyncMock(return_value=(tasks, 2))
            resp = await async_client.get("/api/v1/research/tasks?limit=10&offset=0")
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2


async def test_get_report_and_missing_report(async_client: AsyncClient):
    """GET /api/v1/research/tasks/{id}/report returns report or 404."""
    task = _make_task(TaskStatus.COMPLETED)
    now = datetime.now(UTC)
    report = ResearchReport(
        id=uuid.uuid4(),
        task_id=task.id,
        title="Comparison Report",
        outline={"sections": ["Intro"]},
        content={"markdown": "# Report"},
        final_markdown="# Report",
        status=ReportStatus.FINAL,
        created_at=now,
        updated_at=now,
    )
    mock_session = AsyncMock()
    mock_workflow = AsyncMock()
    mock_workflow.get_state = AsyncMock(
        return_value={"approval_status": "approved", "research_sources": [{"url": "https://a.com"}]}
    )
    _override_deps(mock_session, mock_workflow)

    try:
        with (
            patch("app.api.routes.reports.ResearchTaskRepository") as task_repo_cls,
            patch("app.api.routes.reports.ResearchReportRepository") as report_repo_cls,
        ):
            task_repo_cls.return_value.get_by_id = AsyncMock(return_value=task)
            report_repo_cls.return_value.get_by_task_id = AsyncMock(return_value=[report])
            resp = await async_client.get(f"/api/v1/research/tasks/{task.id}/report")
            assert resp.status_code == 200
            assert resp.json()["title"] == "Comparison Report"

            report_repo_cls.return_value.get_by_task_id = AsyncMock(return_value=[])
            missing = await async_client.get(f"/api/v1/research/tasks/{task.id}/report")
            assert missing.status_code == 404
    finally:
        app.dependency_overrides.clear()


async def test_human_decision_approve_reject_and_conflict(async_client: AsyncClient):
    """POST /api/v1/research/tasks/{id}/decision handles approve, reject, and 409 conflict."""
    task_awaiting = _make_task(TaskStatus.AWAITING_APPROVAL)
    task_completed = _make_task(TaskStatus.COMPLETED)
    task_completed.id = task_awaiting.id

    mock_session = AsyncMock()
    mock_workflow = AsyncMock()
    mock_workflow.resume_with_decision = AsyncMock(
        return_value={"workflow_status": "COMPLETED", "revision_count": 0}
    )
    _override_deps(mock_session, mock_workflow)

    try:
        with patch("app.api.routes.decisions.ResearchTaskRepository") as repo_cls:
            repo_cls.return_value.get_by_id = AsyncMock(side_effect=[task_awaiting, task_completed])
            approve_resp = await async_client.post(
                f"/api/v1/research/tasks/{task_awaiting.id}/decision",
                json={"decision": "approve"},
            )
            assert approve_resp.status_code == 200
            assert approve_resp.json()["workflow_status"] == "COMPLETED"

            # Conflict when task is not AWAITING_APPROVAL
            repo_cls.return_value.get_by_id = AsyncMock(return_value=task_completed)
            conflict_resp = await async_client.post(
                f"/api/v1/research/tasks/{task_completed.id}/decision",
                json={"decision": "reject", "feedback": "Too late"},
            )
            assert conflict_resp.status_code == 409
    finally:
        app.dependency_overrides.clear()


async def test_lifespan_initializes_postgres_checkpointer():
    """FastAPI lifespan initializes app.state.checkpointer and cleans up on shutdown."""
    from contextlib import asynccontextmanager
    from unittest.mock import MagicMock

    from app.main import lifespan

    fake_cp = MagicMock()

    @asynccontextmanager
    async def _fake_pg_cp(_settings):
        yield fake_cp

    with patch("app.main.get_postgres_checkpointer", side_effect=_fake_pg_cp):
        async with lifespan(app):
            assert app.state.checkpointer is fake_cp
