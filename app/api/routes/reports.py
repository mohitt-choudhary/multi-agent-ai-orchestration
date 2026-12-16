"""Research report retrieval endpoints."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_workflow_service
from app.core.exceptions import ResourceNotFoundError
from app.db.repositories import ResearchReportRepository, ResearchTaskRepository
from app.db.session import get_db_session
from app.orchestration.service import WorkflowService
from app.schemas.api import ErrorResponse, ReportDetailResponse

router = APIRouter(prefix="/research/tasks", tags=["Research Reports"])


@router.get(
    "/{task_id}/report",
    response_model=ReportDetailResponse,
    summary="Retrieve generated research report for a task",
    responses={404: {"model": ErrorResponse}},
)
async def get_task_report(
    task_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> ReportDetailResponse:
    """Return the latest generated report, outline, Markdown, and sources for a task."""
    task_repo = ResearchTaskRepository(session)
    task = await task_repo.get_by_id(task_id)
    if task is None:
        raise ResourceNotFoundError(f"Research task {task_id} not found")

    report_repo = ResearchReportRepository(session)
    reports = await report_repo.get_by_task_id(task_id)
    if not reports:
        raise ResourceNotFoundError(f"Report for task {task_id} is not available yet")

    latest = reports[-1]
    state = await workflow_service.get_state(task_id)
    return ReportDetailResponse(
        report_id=latest.id,
        task_id=latest.task_id,
        title=latest.title,
        outline=latest.outline,
        content=latest.content,
        final_markdown=latest.final_markdown,
        version=latest.version or 1,
        status=latest.status,
        approval_status=state.get("approval_status") if state else None,
        sources=state.get("research_sources", []) if state else [],
        created_at=latest.created_at,
        updated_at=latest.updated_at,
    )
