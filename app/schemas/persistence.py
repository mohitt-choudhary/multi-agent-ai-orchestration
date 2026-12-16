"""Pydantic schemas for database entities and persistence validation."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import ReportStatus, ReviewerType, TaskStatus


class ResearchTaskCreate(BaseModel):
    """Schema for creating a new research task."""

    research_query: str = Field(..., min_length=3, max_length=5000)
    selected_llm_provider: Literal["openai", "gemini"] = "openai"


class ResearchTaskStatus(BaseModel):
    """Lightweight status representation for a research task."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: TaskStatus
    error_message: str | None = None
    updated_at: datetime


class ResearchTaskResponse(BaseModel):
    """Full response schema for a research task."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    research_query: str
    status: TaskStatus
    selected_llm_provider: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class ResearchReportResponse(BaseModel):
    """Response schema for a generated research report."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    title: str
    outline: dict[str, Any] | list[Any]
    content: dict[str, Any] | list[Any]
    final_markdown: str | None = None
    version: int = 1
    status: ReportStatus
    created_at: datetime
    updated_at: datetime


class ReviewFeedbackCreate(BaseModel):
    """Schema for submitting review feedback on a report."""

    report_id: uuid.UUID
    reviewer_type: ReviewerType
    feedback: str = Field(..., min_length=1, max_length=10000)
    approved: bool
    revision_number: int = Field(default=1, ge=1)


class ReviewFeedbackResponse(BaseModel):
    """Response schema for review feedback."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_id: uuid.UUID
    reviewer_type: ReviewerType
    feedback: str
    approved: bool
    revision_number: int
    created_at: datetime


class ExecutionEventResponse(BaseModel):
    """Response schema for an agent execution event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    agent_name: str
    event_type: str
    event_data: dict[str, Any]
    created_at: datetime
