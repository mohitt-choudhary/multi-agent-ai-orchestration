"""Human-in-the-loop approval and rejection endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_workflow_service
from app.core.exceptions import ResourceNotFoundError
from app.db.models import TaskStatus
from app.db.repositories import ResearchTaskRepository
from app.db.session import get_db_session
from app.orchestration.service import WorkflowService
from app.schemas.api import ErrorResponse, HumanDecisionRequest, HumanDecisionResponse

router = APIRouter(prefix="/research/tasks", tags=["Human Approval"])


@router.post(
    "/{task_id}/decision",
    response_model=HumanDecisionResponse,
    summary="Approve or reject a paused research report",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def submit_human_decision(
    task_id: uuid.UUID,
    payload: HumanDecisionRequest,
    session: AsyncSession = Depends(get_db_session),
    workflow_service: WorkflowService = Depends(get_workflow_service),
) -> HumanDecisionResponse:
    """Resume an interrupted workflow with human approval or rejection feedback."""
    repo = ResearchTaskRepository(session)
    task = await repo.get_by_id(task_id)
    if task is None:
        raise ResourceNotFoundError(f"Research task {task_id} not found")

    if task.status != TaskStatus.AWAITING_APPROVAL:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Task {task_id} is in status '{task.status.value}', not awaiting approval.",
        )

    mapped_decision = "approved" if payload.decision == "approve" else "rejected"
    result = await workflow_service.resume_with_decision(
        task_id=task_id,
        decision=mapped_decision,  # type: ignore[arg-type]
        feedback=payload.feedback,
    )
    await session.commit()

    updated_task = await repo.get_by_id(task_id)
    return HumanDecisionResponse(
        task_id=task_id,
        decision=payload.decision,
        status=updated_task.status if updated_task else task.status,
        workflow_status=str(result.get("workflow_status", "")),
        revision_count=int(result.get("revision_count", 0)),
    )
