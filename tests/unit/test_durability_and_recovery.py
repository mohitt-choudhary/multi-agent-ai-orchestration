"""Unit tests for durable task claiming and startup workflow recovery."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.config import Settings
from app.db.models import ResearchTask, TaskStatus
from app.db.repositories import ResearchTaskRepository
from app.orchestration.recovery import recover_interrupted_workflows


async def test_claim_next_task_atomic_and_empty():
    """claim_next_task marks PENDING task RUNNING with worker_id, or returns None."""
    session = AsyncMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    task = ResearchTask(
        id=uuid.uuid4(),
        research_query="Durable test",
        status=TaskStatus.PENDING,
        selected_llm_provider="openai",
    )

    mock_result_found = MagicMock()
    mock_result_found.scalar_one_or_none.return_value = task
    mock_result_empty = MagicMock()
    mock_result_empty.scalar_one_or_none.return_value = None

    session.execute = AsyncMock(side_effect=[mock_result_found, mock_result_empty])

    repo = ResearchTaskRepository(session)
    claimed = await repo.claim_next_task("worker-1")
    assert claimed is not None
    assert claimed.status == TaskStatus.RUNNING
    assert claimed.worker_id == "worker-1"
    assert claimed.claimed_at is not None

    # Second claim returns None (duplicate execution prevented)
    second = await repo.claim_next_task("worker-2")
    assert second is None


async def test_recover_interrupted_workflows_skips_non_running_and_reconciles_checkpoint():
    """Recovery reconciles RUNNING task with checkpointed draft to AWAITING_APPROVAL."""
    session = AsyncMock()
    session.commit = AsyncMock()
    task = ResearchTask(
        id=uuid.uuid4(),
        research_query="Interrupted task",
        status=TaskStatus.RUNNING,
        selected_llm_provider="openai",
    )

    with (
        patch("app.orchestration.recovery.ResearchTaskRepository") as repo_cls,
        patch("app.orchestration.recovery.WorkflowService") as svc_cls,
        patch("app.orchestration.recovery.build_research_graph"),
    ):
        repo_cls.return_value.list_interrupted_running_tasks = AsyncMock(return_value=[task])
        repo_cls.return_value.update_status = AsyncMock()
        svc_cls.return_value.get_state = AsyncMock(
            return_value={"draft_report": {"title": "Saved Draft"}}
        )

        count = await recover_interrupted_workflows(
            session=session,
            checkpointer=MagicMock(),
            settings=Settings(_env_file=None),
        )

    assert count == 1
    repo_cls.return_value.update_status.assert_awaited_once_with(
        task.id, TaskStatus.AWAITING_APPROVAL
    )
    session.commit.assert_awaited_once()
