"""Unit tests for Pydantic persistence schemas."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.db.models import ReportStatus, ReviewerType, TaskStatus
from app.schemas.persistence import (
    ExecutionEventResponse,
    ResearchReportResponse,
    ResearchTaskCreate,
    ResearchTaskResponse,
    ResearchTaskStatus,
    ReviewFeedbackCreate,
    ReviewFeedbackResponse,
)


def test_research_task_create_valid():
    """Valid ResearchTaskCreate passes validation."""
    payload = ResearchTaskCreate(
        research_query="Impact of multi-agent AI on software engineering",
        selected_llm_provider="gemini",
    )
    assert payload.selected_llm_provider == "gemini"


def test_research_task_create_invalid_query_too_short():
    """Query shorter than 3 chars raises ValidationError."""
    with pytest.raises(ValidationError):
        ResearchTaskCreate(research_query="ab")


def test_research_task_create_invalid_provider():
    """Unsupported LLM provider raises ValidationError."""
    with pytest.raises(ValidationError):
        ResearchTaskCreate(research_query="Valid query", selected_llm_provider="anthropic")


def test_review_feedback_create_validation():
    """ReviewFeedbackCreate validates revision_number >= 1."""
    report_id = uuid.uuid4()
    valid = ReviewFeedbackCreate(
        report_id=report_id,
        reviewer_type=ReviewerType.AGENT,
        feedback="Needs more citations.",
        approved=False,
        revision_number=1,
    )
    assert valid.approved is False

    with pytest.raises(ValidationError):
        ReviewFeedbackCreate(
            report_id=report_id,
            reviewer_type=ReviewerType.HUMAN,
            feedback="Bad revision",
            approved=True,
            revision_number=0,
        )


def test_response_schemas_serialization():
    """Response schemas serialize ORM-like dicts cleanly."""
    now = datetime.now(UTC)
    task_id = uuid.uuid4()
    report_id = uuid.uuid4()

    task_resp = ResearchTaskResponse(
        id=task_id,
        research_query="Test query",
        status=TaskStatus.PENDING,
        selected_llm_provider="openai",
        created_at=now,
        updated_at=now,
    )
    assert task_resp.status == TaskStatus.PENDING

    status_resp = ResearchTaskStatus(id=task_id, status=TaskStatus.RUNNING, updated_at=now)
    assert status_resp.error_message is None

    report_resp = ResearchReportResponse(
        id=report_id,
        task_id=task_id,
        title="Test Report",
        outline={"sections": ["Intro"]},
        content={"Intro": "Hello"},
        final_markdown="# Test Report",
        status=ReportStatus.DRAFT,
        created_at=now,
        updated_at=now,
    )
    assert report_resp.title == "Test Report"

    review_resp = ReviewFeedbackResponse(
        id=uuid.uuid4(),
        report_id=report_id,
        reviewer_type=ReviewerType.HUMAN,
        feedback="Looks good",
        approved=True,
        revision_number=1,
        created_at=now,
    )
    assert review_resp.approved is True

    event_resp = ExecutionEventResponse(
        id=uuid.uuid4(),
        task_id=task_id,
        agent_name="ResearchAgent",
        event_type="COMPLETED",
        event_data={"sources": 5},
        created_at=now,
    )
    assert event_resp.agent_name == "ResearchAgent"
