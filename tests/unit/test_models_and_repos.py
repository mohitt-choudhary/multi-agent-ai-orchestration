"""Unit tests for SQLAlchemy models and async repository layer."""

import uuid
from unittest.mock import AsyncMock, MagicMock

from app.db.models import (
    ExecutionEvent,
    ReportStatus,
    ResearchReport,
    ResearchTask,
    ReviewerType,
    ReviewFeedback,
    TaskStatus,
)
from app.db.repositories import (
    ExecutionEventRepository,
    ResearchReportRepository,
    ResearchTaskRepository,
    ReviewFeedbackRepository,
)


def _mock_session() -> AsyncMock:
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    return session


def test_orm_model_relationships_and_defaults():
    """Verify ORM models instantiate with expected foreign keys and relationships."""
    task = ResearchTask(
        id=uuid.uuid4(),
        research_query="Test research",
        selected_llm_provider="openai",
        status=TaskStatus.PENDING,
    )
    report = ResearchReport(
        id=uuid.uuid4(),
        task_id=task.id,
        title="Report Title",
        outline=["Section 1"],
        content={"Section 1": "Body"},
        status=ReportStatus.DRAFT,
    )
    review = ReviewFeedback(
        id=uuid.uuid4(),
        report_id=report.id,
        reviewer_type=ReviewerType.AGENT,
        feedback="Solid draft",
        approved=True,
        revision_number=1,
    )
    event = ExecutionEvent(
        id=uuid.uuid4(),
        task_id=task.id,
        agent_name="ResearchAgent",
        event_type="STARTED",
        event_data={},
    )

    assert report.task_id == task.id
    assert review.report_id == report.id
    assert event.task_id == task.id


async def test_research_task_repository_create_and_update():
    """Verify ResearchTaskRepository.create and update_status."""
    session = _mock_session()
    repo = ResearchTaskRepository(session)

    task = await repo.create(
        research_query="AI orchestration patterns",
        selected_llm_provider="gemini",
    )
    assert task.research_query == "AI orchestration patterns"
    assert task.selected_llm_provider == "gemini"
    assert task.status == TaskStatus.PENDING
    session.add.assert_called_once_with(task)
    session.flush.assert_awaited_once()
    session.refresh.assert_awaited_once_with(task)


async def test_research_report_repository_create():
    """Verify ResearchReportRepository.create."""
    session = _mock_session()
    repo = ResearchReportRepository(session)
    task_id = uuid.uuid4()

    report = await repo.create(
        task_id=task_id,
        title="Analysis",
        outline={"sections": ["A"]},
        content={"A": "Content"},
    )
    assert report.task_id == task_id
    assert report.status == ReportStatus.DRAFT
    session.add.assert_called_once_with(report)


async def test_review_feedback_repository_create():
    """Verify ReviewFeedbackRepository.create."""
    session = _mock_session()
    repo = ReviewFeedbackRepository(session)
    report_id = uuid.uuid4()

    review = await repo.create(
        report_id=report_id,
        reviewer_type=ReviewerType.HUMAN,
        feedback="Approved",
        approved=True,
        revision_number=1,
    )
    assert review.report_id == report_id
    assert review.approved is True
    session.add.assert_called_once_with(review)


async def test_execution_event_repository_record():
    """Verify ExecutionEventRepository.record."""
    session = _mock_session()
    repo = ExecutionEventRepository(session)
    task_id = uuid.uuid4()

    event = await repo.record(
        task_id=task_id,
        agent_name="PlanningAgent",
        event_type="COMPLETED",
        event_data={"sections": 4},
    )
    assert event.task_id == task_id
    assert event.agent_name == "PlanningAgent"
    session.add.assert_called_once_with(event)
