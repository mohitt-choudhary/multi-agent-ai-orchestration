"""Async repository layer for database CRUD operations."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    ExecutionEvent,
    ReportStatus,
    ResearchReport,
    ResearchTask,
    ReviewerType,
    ReviewFeedback,
    TaskStatus,
)


class ResearchTaskRepository:
    """Repository for ResearchTask persistence operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        research_query: str,
        selected_llm_provider: str = "openai",
    ) -> ResearchTask:
        """Create and persist a new ResearchTask."""
        task = ResearchTask(
            research_query=research_query,
            selected_llm_provider=selected_llm_provider,
            status=TaskStatus.PENDING,
        )
        self.session.add(task)
        await self.session.flush()
        await self.session.refresh(task)
        return task

    async def get_by_id(
        self, task_id: uuid.UUID, include_relations: bool = False
    ) -> ResearchTask | None:
        """Fetch a ResearchTask by its UUID."""
        stmt = select(ResearchTask).where(ResearchTask.id == task_id)
        if include_relations:
            stmt = stmt.options(
                selectinload(ResearchTask.reports).selectinload(ResearchReport.reviews),
                selectinload(ResearchTask.execution_events),
            )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_status(
        self,
        task_id: uuid.UUID,
        status: TaskStatus,
        error_message: str | None = None,
    ) -> ResearchTask | None:
        """Update the status (and optional error message) of a ResearchTask."""
        task = await self.get_by_id(task_id)
        if task is None:
            return None
        task.status = status
        if error_message is not None:
            task.error_message = error_message
        await self.session.flush()
        await self.session.refresh(task)
        return task

    async def list_tasks(
        self,
        status: TaskStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ResearchTask], int]:
        """Return paginated ResearchTasks and total count, optionally filtered by status."""
        base_stmt = select(ResearchTask)
        count_stmt = select(func.count()).select_from(ResearchTask)
        if status is not None:
            base_stmt = base_stmt.where(ResearchTask.status == status)
            count_stmt = count_stmt.where(ResearchTask.status == status)

        total_result = await self.session.execute(count_stmt)
        total = int(total_result.scalar_one())

        stmt = base_stmt.order_by(ResearchTask.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total

    async def claim_next_task(self, worker_id: str) -> ResearchTask | None:
        """Atomically claim the next PENDING task using FOR UPDATE SKIP LOCKED."""
        from datetime import UTC, datetime

        stmt = (
            select(ResearchTask)
            .where(ResearchTask.status == TaskStatus.PENDING)
            .order_by(ResearchTask.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()
        if task is None:
            return None
        task.status = TaskStatus.RUNNING
        task.worker_id = worker_id
        task.claimed_at = datetime.now(UTC)
        await self.session.flush()
        await self.session.refresh(task)
        return task

    async def list_interrupted_running_tasks(self) -> list[ResearchTask]:
        """Return tasks left in RUNNING state (e.g., after an unexpected process restart)."""
        stmt = (
            select(ResearchTask)
            .where(ResearchTask.status == TaskStatus.RUNNING)
            .order_by(ResearchTask.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_revision(
        self,
        report: ResearchReport,
        *,
        title: str,
        outline: dict[str, Any] | list[Any],
        content: dict[str, Any] | list[Any],
        final_markdown: str | None,
        status: ReportStatus,
    ) -> ResearchReport:
        """Update report content/status and increment version only when content changes."""
        content_changed = (
            report.content != content
            or report.final_markdown != final_markdown
            or report.title != title
        )
        if content_changed:
            report.title = title
            report.outline = outline
            report.content = content
            report.final_markdown = final_markdown
            report.version += 1

        report.status = status
        await self.session.flush()
        await self.session.refresh(report)
        return report, total


class ResearchReportRepository:
    """Repository for ResearchReport persistence operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        task_id: uuid.UUID,
        title: str,
        outline: dict[str, Any] | list[Any],
        content: dict[str, Any] | list[Any],
        final_markdown: str | None = None,
        status: ReportStatus = ReportStatus.DRAFT,
    ) -> ResearchReport:
        """Create and persist a new ResearchReport."""
        report = ResearchReport(
            task_id=task_id,
            title=title,
            outline=outline,
            content=content,
            final_markdown=final_markdown,
            status=status,
        )
        self.session.add(report)
        await self.session.flush()
        await self.session.refresh(report)
        return report

    async def get_by_id(self, report_id: uuid.UUID) -> ResearchReport | None:
        """Fetch a ResearchReport by its UUID."""
        stmt = select(ResearchReport).where(ResearchReport.id == report_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_task_id(self, task_id: uuid.UUID) -> list[ResearchReport]:
        """Fetch all ResearchReports for a given task, ordered by creation time."""
        stmt = (
            select(ResearchReport)
            .where(ResearchReport.task_id == task_id)
            .order_by(ResearchReport.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_revision(
        self,
        report: ResearchReport,
        *,
        title: str,
        outline: dict[str, Any] | list[Any],
        content: dict[str, Any] | list[Any],
        final_markdown: str | None,
        status: ReportStatus,
    ) -> ResearchReport:
        """Update report content/status and increment version only when content changes."""
        content_changed = (
            report.content != content
            or report.final_markdown != final_markdown
            or report.title != title
        )
        if content_changed:
            report.title = title
            report.outline = outline
            report.content = content
            report.final_markdown = final_markdown
            report.version += 1

        report.status = status
        await self.session.flush()
        await self.session.refresh(report)
        return report


class ReviewFeedbackRepository:
    """Repository for ReviewFeedback persistence operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        report_id: uuid.UUID,
        reviewer_type: ReviewerType,
        feedback: str,
        approved: bool,
        revision_number: int = 1,
    ) -> ReviewFeedback:
        """Save a new ReviewFeedback entry for a report."""
        review = ReviewFeedback(
            report_id=report_id,
            reviewer_type=reviewer_type,
            feedback=feedback,
            approved=approved,
            revision_number=revision_number,
        )
        self.session.add(review)
        await self.session.flush()
        await self.session.refresh(review)
        return review

    async def get_by_report_id(self, report_id: uuid.UUID) -> list[ReviewFeedback]:
        """Fetch all ReviewFeedback entries for a report."""
        stmt = (
            select(ReviewFeedback)
            .where(ReviewFeedback.report_id == report_id)
            .order_by(ReviewFeedback.revision_number)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_revision(
        self,
        report: ResearchReport,
        *,
        title: str,
        outline: dict[str, Any] | list[Any],
        content: dict[str, Any] | list[Any],
        final_markdown: str | None,
        status: ReportStatus,
    ) -> ResearchReport:
        """Update report content/status and increment version only when content changes."""
        content_changed = (
            report.content != content
            or report.final_markdown != final_markdown
            or report.title != title
        )
        if content_changed:
            report.title = title
            report.outline = outline
            report.content = content
            report.final_markdown = final_markdown
            report.version += 1

        report.status = status
        await self.session.flush()
        await self.session.refresh(report)
        return report


class ExecutionEventRepository:
    """Repository for ExecutionEvent audit trail persistence."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self,
        task_id: uuid.UUID,
        agent_name: str,
        event_type: str,
        event_data: dict[str, Any] | None = None,
    ) -> ExecutionEvent:
        """Record an agent execution event."""
        event = ExecutionEvent(
            task_id=task_id,
            agent_name=agent_name,
            event_type=event_type,
            event_data=event_data or {},
        )
        self.session.add(event)
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def get_by_task_id(self, task_id: uuid.UUID) -> list[ExecutionEvent]:
        """Fetch all ExecutionEvents for a task."""
        stmt = (
            select(ExecutionEvent)
            .where(ExecutionEvent.task_id == task_id)
            .order_by(ExecutionEvent.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_revision(
        self,
        report: ResearchReport,
        *,
        title: str,
        outline: dict[str, Any] | list[Any],
        content: dict[str, Any] | list[Any],
        final_markdown: str | None,
        status: ReportStatus,
    ) -> ResearchReport:
        """Update report content/status and increment version only when content changes."""
        content_changed = (
            report.content != content
            or report.final_markdown != final_markdown
            or report.title != title
        )
        if content_changed:
            report.title = title
            report.outline = outline
            report.content = content
            report.final_markdown = final_markdown
            report.version += 1

        report.status = status
        await self.session.flush()
        await self.session.refresh(report)
        return report
