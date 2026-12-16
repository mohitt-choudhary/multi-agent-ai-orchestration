"""FastAPI request and response schemas with OpenAPI documentation."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.db.models import ReportStatus, TaskStatus


class ErrorResponse(BaseModel):
    """Standardized API error response."""

    detail: str


class CreateResearchTaskRequest(BaseModel):
    """Request payload for submitting a new research task."""

    research_query: str = Field(
        ...,
        min_length=5,
        max_length=5000,
        description="The research question or topic to investigate.",
        examples=["Compare LangGraph and AutoGen for enterprise multi-agent orchestration"],
    )
    selected_provider: Literal["openai", "gemini"] | None = Field(
        default=None,
        description="Optional LLM provider override ('openai' or 'gemini').",
        examples=["openai"],
    )
    max_revisions: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Optional maximum revision cycles before failing review.",
        examples=[3],
    )


class ResearchTaskAcceptedResponse(BaseModel):
    """Response returned when a research task is accepted for async execution."""

    task_id: uuid.UUID
    status: TaskStatus
    selected_provider: str
    message: str = "Research task accepted for background execution."


class ResearchTaskDetailResponse(BaseModel):
    """Detailed status and progress information for a research task."""

    task_id: uuid.UUID
    research_query: str
    status: TaskStatus
    selected_provider: str
    workflow_status: str | None = None
    revision_count: int = 0
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginatedTasksResponse(BaseModel):
    """Paginated list of research tasks."""

    items: list[ResearchTaskDetailResponse]
    total: int
    limit: int
    offset: int


class ReportDetailResponse(BaseModel):
    """Generated research report with outline, content, Markdown, and review metadata."""

    report_id: uuid.UUID
    task_id: uuid.UUID
    title: str
    outline: dict[str, Any] | list[Any]
    content: dict[str, Any] | list[Any]
    final_markdown: str | None = None
    version: int = 1
    status: ReportStatus
    approval_status: str | None = None
    sources: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class HumanDecisionRequest(BaseModel):
    """Request payload for approving or rejecting a paused research report."""

    decision: Literal["approve", "reject"] = Field(
        ...,
        description="Human decision: 'approve' to finalize or 'reject' to request revision.",
        examples=["approve"],
    )
    feedback: str | None = Field(
        default=None,
        max_length=5000,
        description="Optional feedback (recommended when rejecting).",
        examples=["Please add more quantitative benchmarks in Section 2."],
    )


class HumanDecisionResponse(BaseModel):
    """Response returned after resuming the workflow with a human decision."""

    task_id: uuid.UUID
    decision: Literal["approve", "reject"]
    status: TaskStatus
    workflow_status: str
    revision_count: int = 0
