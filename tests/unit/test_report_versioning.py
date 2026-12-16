"""Unit tests for research report revision and versioning."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.db.models import ReportStatus, ResearchReport
from app.db.repositories import ResearchReportRepository
from app.orchestration.service import WorkflowService


def _mock_session() -> AsyncMock:
    session = AsyncMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    return session


async def test_update_revision_increments_version_on_changed_content():
    """Updating with changed content increments version."""
    session = _mock_session()
    repo = ResearchReportRepository(session)
    report = ResearchReport(
        id=uuid.uuid4(),
        task_id=uuid.uuid4(),
        title="Draft 1",
        outline={},
        content={"markdown": "v1"},
        final_markdown="v1",
        version=1,
        status=ReportStatus.UNDER_REVIEW,
    )

    updated = await repo.update_revision(
        report,
        title="Draft 2",
        outline={"sections": ["A"]},
        content={"markdown": "v2"},
        final_markdown="v2",
        status=ReportStatus.UNDER_REVIEW,
    )
    assert updated.version == 2
    assert updated.final_markdown == "v2"


async def test_update_revision_unchanged_content_does_not_increment_version():
    """Approving unchanged content updates status to FINAL without incrementing version."""
    session = _mock_session()
    repo = ResearchReportRepository(session)
    report = ResearchReport(
        id=uuid.uuid4(),
        task_id=uuid.uuid4(),
        title="Draft 1",
        outline={},
        content={"markdown": "v1"},
        final_markdown="v1",
        version=1,
        status=ReportStatus.UNDER_REVIEW,
    )

    updated = await repo.update_revision(
        report,
        title="Draft 1",
        outline={},
        content={"markdown": "v1"},
        final_markdown="v1",
        status=ReportStatus.FINAL,
    )
    assert updated.version == 1
    assert updated.status == ReportStatus.FINAL


async def test_sync_post_run_updates_existing_report_on_revision():
    """_sync_post_run calls update_revision when a report already exists."""
    session = _mock_session()
    service = WorkflowService(graph=MagicMock(), session=session)
    task_id = uuid.uuid4()
    existing = ResearchReport(
        id=uuid.uuid4(),
        task_id=task_id,
        title="Old",
        outline={},
        content={"markdown": "old"},
        final_markdown="old",
        version=1,
        status=ReportStatus.UNDER_REVIEW,
    )

    with (
        patch("app.orchestration.service.ResearchTaskRepository") as task_repo_cls,
        patch("app.orchestration.service.ResearchReportRepository") as report_repo_cls,
        patch("app.orchestration.service.ReviewFeedbackRepository"),
    ):
        task_repo_cls.return_value.update_status = AsyncMock()
        report_repo_cls.return_value.get_by_task_id = AsyncMock(return_value=[existing])
        report_repo_cls.return_value.update_revision = AsyncMock(return_value=existing)

        await service._sync_post_run(
            task_id,
            {
                "workflow_status": "COMPLETED",
                "draft_report": {"title": "New", "markdown": "new"},
                "report_outline": {},
            },
        )
        report_repo_cls.return_value.update_revision.assert_awaited_once()
