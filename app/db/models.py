"""SQLAlchemy ORM models for the Multi-Agent AI Orchestration System."""

import enum
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TaskStatus(str, enum.Enum):
    """Lifecycle states of a research task."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class ReportStatus(str, enum.Enum):
    """Lifecycle states of a generated research report."""

    DRAFT = "DRAFT"
    UNDER_REVIEW = "UNDER_REVIEW"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    APPROVED = "APPROVED"
    FINAL = "FINAL"


class ReviewerType(str, enum.Enum):
    """Origin of review feedback."""

    AGENT = "AGENT"
    HUMAN = "HUMAN"


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ResearchTask(Base):
    """Represents a user-submitted research task and its workflow state."""

    __tablename__ = "research_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    research_query: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus, name="task_status_enum"),
        nullable=False,
        default=TaskStatus.PENDING,
        index=True,
    )
    selected_llm_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="openai")
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    reports: Mapped[list["ResearchReport"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="ResearchReport.created_at",
    )
    execution_events: Mapped[list["ExecutionEvent"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="ExecutionEvent.created_at",
    )


class ResearchReport(Base):
    """Represents a generated research report (draft or final) for a task."""

    __tablename__ = "research_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("research_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    outline: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONB, nullable=False, default=dict)
    content: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONB, nullable=False, default=dict)
    final_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, name="report_status_enum"),
        nullable=False,
        default=ReportStatus.DRAFT,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    task: Mapped["ResearchTask"] = relationship(back_populates="reports")
    reviews: Mapped[list["ReviewFeedback"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ReviewFeedback.revision_number",
    )


class ReviewFeedback(Base):
    """Represents agent or human review feedback on a research report."""

    __tablename__ = "review_feedback"
    __table_args__ = (Index("ix_review_feedback_report_revision", "report_id", "revision_number"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("research_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_type: Mapped[ReviewerType] = mapped_column(
        Enum(ReviewerType, name="reviewer_type_enum"),
        nullable=False,
    )
    feedback: Mapped[str] = mapped_column(Text, nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    report: Mapped["ResearchReport"] = relationship(back_populates="reviews")


class ExecutionEvent(Base):
    """Audit trail of agent execution events for a research task."""

    __tablename__ = "execution_events"
    __table_args__ = (Index("ix_execution_events_task_created", "task_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("research_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    event_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    task: Mapped["ResearchTask"] = relationship(back_populates="execution_events")
