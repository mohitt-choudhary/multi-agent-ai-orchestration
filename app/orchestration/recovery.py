"""Startup recovery for workflows interrupted by process restarts."""

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import TaskStatus
from app.db.repositories import ResearchTaskRepository
from app.orchestration.graph import build_research_graph
from app.orchestration.service import WorkflowService

logger = logging.getLogger(__name__)


async def recover_interrupted_workflows(
    session: AsyncSession,
    checkpointer: Any,
    settings: Settings,
) -> int:
    """Inspect RUNNING tasks on startup and recover them using PostgreSQL checkpoints.

    - AWAITING_APPROVAL, COMPLETED, REJECTED, and FAILED tasks are never touched.
    - If a RUNNING task already reached a checkpoint with a draft_report, it is
      reconciled to AWAITING_APPROVAL without re-executing agents.
    - Otherwise, the workflow is re-invoked with the same thread_id.
    """
    repo = ResearchTaskRepository(session)
    interrupted = await repo.list_interrupted_running_tasks()
    if not interrupted:
        return 0

    graph = build_research_graph(checkpointer=checkpointer)
    service = WorkflowService(graph=graph, session=session, settings=settings)
    recovered_count = 0

    for task in interrupted:
        logger.warning("Recovering interrupted RUNNING task (task_id=%s)", task.id)
        try:
            saved_state = await service.get_state(task.id)
            if saved_state and saved_state.get("draft_report"):
                await repo.update_status(task.id, TaskStatus.AWAITING_APPROVAL)
            else:
                await service.start_workflow(
                    task_id=task.id,
                    research_query=task.research_query,
                    provider=task.selected_llm_provider,  # type: ignore[arg-type]
                )
            recovered_count += 1
        except Exception as exc:
            logger.error("Failed to recover task %s: %s", task.id, exc)
            await repo.update_status(
                task.id, TaskStatus.FAILED, error_message=f"Recovery failed: {exc}"
            )

    await session.commit()
    return recovered_count
