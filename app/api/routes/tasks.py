"""Research task submission, status, and listing endpoints."""

import logging
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_workflow_service
from app.core.config import Settings, get_settings
from app.core.exceptions import ResourceNotFoundError
from app.core.rate_limit import limiter
from app.db.models import TaskStatus
from app.db.repositories import ResearchTaskRepository
from app.db.session import get_db_session, get_session_factory
from app.orchestration.checkpointer import get_memory_checkpointer
from app.orchestration.graph import build_research_graph
from app.orchestration.service import WorkflowService
from app.schemas.api import (
    CreateResearchTaskRequest,
    ErrorResponse,
    PaginatedTasksResponse,
    ResearchTaskAcceptedResponse,
    ResearchTaskDetailResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/research/tasks", tags=["Research Tasks"])


async def _run_workflow_background(
    checkpointer: object,
    settings: Settings,
    task_id: uuid.UUID,
    research_query: str,
    provider: str,
    max_revisions: int | None,
) -> None:
    """Execute workflow in-process background task with a dedicated DB session."""
    try:
        async with get_session_factory()() as bg_session:
            graph = build_research_graph(checkpointer=checkpointer)  # type: ignore[arg-type]
            service = WorkflowService(graph=graph, session=bg_session, settings=settings)
            await service.start_workflow(
                task_id=task_id,
                research_query=research_query,
                provider=provider,  # type: ignore[arg-type]
                max_revisions=max_revisions,
            )
            await bg_session.commit()
    except Exception as exc:
        logger.exception("Background workflow failed (task_id=%s): %s", task_id, exc)


@router.post(
    "",
    response_model=ResearchTaskAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit a new research task",
    responses={422: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
)
@limiter.limit(lambda: get_settings().task_create_rate_limit)
async def create_research_task(
    request: Request,
    response: Response,
    payload: CreateResearchTaskRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> ResearchTaskAcceptedResponse:
    """Create a research task and start the LangGraph multi-agent workflow asynchronously."""
    provider = payload.selected_provider or settings.llm_provider
    repo = ResearchTaskRepository(session)
    task = await repo.create(
        research_query=payload.research_query,
        selected_llm_provider=provider,
    )
    await session.commit()

    background_tasks.add_task(
        _run_workflow_background,
        workflow_service.graph.checkpointer or get_memory_checkpointer(),
        settings,
        task.id,
        payload.research_query,
        provider,
        payload.max_revisions,
    )

    return ResearchTaskAcceptedResponse(
        task_id=task.id,
        status=task.status,
        selected_provider=task.selected_llm_provider,
    )


@router.get(
    "/{task_id}",
    response_model=ResearchTaskDetailResponse,
    summary="Get research task status and progress",
    responses={404: {"model": ErrorResponse}},
)
async def get_research_task(
    task_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> ResearchTaskDetailResponse:
    """Retrieve task metadata, database status, and live checkpointed workflow progress."""
    repo = ResearchTaskRepository(session)
    task = await repo.get_by_id(task_id)
    if task is None:
        raise ResourceNotFoundError(f"Research task {task_id} not found")

    state = await workflow_service.get_state(task_id)
    return ResearchTaskDetailResponse(
        task_id=task.id,
        research_query=task.research_query,
        status=task.status,
        selected_provider=task.selected_llm_provider,
        workflow_status=state.get("workflow_status") if state else None,
        revision_count=int(state.get("revision_count", 0)) if state else 0,
        error_message=task.error_message,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.get(
    "",
    response_model=PaginatedTasksResponse,
    summary="List research tasks with pagination and optional status filter",
)
async def list_research_tasks(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedTasksResponse:
    """Return a paginated list of research tasks."""
    repo = ResearchTaskRepository(session)
    tasks, total = await repo.list_tasks(status=status_filter, limit=limit, offset=offset)
    items = [
        ResearchTaskDetailResponse(
            task_id=t.id,
            research_query=t.research_query,
            status=t.status,
            selected_provider=t.selected_llm_provider,
            error_message=t.error_message,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in tasks
    ]
    return PaginatedTasksResponse(items=items, total=total, limit=limit, offset=offset)
