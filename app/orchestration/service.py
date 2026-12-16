"""Reusable workflow service for starting, inspecting, and resuming research workflows."""

import uuid
from typing import Any, Literal

from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.models import ReportStatus, ReviewerType, TaskStatus
from app.db.repositories import (
    ExecutionEventRepository,
    ResearchReportRepository,
    ResearchTaskRepository,
    ReviewFeedbackRepository,
)
from app.schemas.state import ResearchState


class WorkflowService:
    """Coordinates LangGraph execution with PostgreSQL application repositories."""

    def __init__(
        self,
        graph: Any,
        session: AsyncSession | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.graph = graph
        self.session = session
        self.settings = settings or get_settings()

    def _config(self, thread_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": thread_id}}

    async def start_workflow(
        self,
        task_id: uuid.UUID,
        research_query: str,
        provider: Literal["openai", "gemini"] = "openai",
        max_revisions: int | None = None,
    ) -> dict[str, Any]:
        """Start a new research workflow and run until completion or HITL interrupt."""
        thread_id = str(task_id)
        initial_state: ResearchState = {
            "task_id": thread_id,
            "research_query": research_query,
            "selected_provider": provider,
            "research_sources": [],
            "research_findings": None,
            "report_outline": None,
            "draft_report": None,
            "review_result": None,
            "review_feedback": None,
            "revision_count": 0,
            "max_revisions": max_revisions or self.settings.max_revisions,
            "approval_status": "pending",
            "final_report": None,
            "workflow_status": "RUNNING",
            "error_message": None,
        }

        if self.session is not None:
            task_repo = ResearchTaskRepository(self.session)
            event_repo = ExecutionEventRepository(self.session)
            await task_repo.update_status(task_id, TaskStatus.RUNNING)
            await event_repo.record(
                task_id, "Orchestrator", "WORKFLOW_STARTED", {"provider": provider}
            )

        result = await self.graph.ainvoke(initial_state, config=self._config(thread_id))
        await self._sync_post_run(task_id, result)
        return result

    async def get_state(self, task_id: uuid.UUID) -> dict[str, Any] | None:
        """Retrieve the current checkpointed state for a task."""
        snapshot = await self.graph.aget_state(self._config(str(task_id)))
        if snapshot is None or not snapshot.values:
            return None
        return dict(snapshot.values)

    async def resume_with_decision(
        self,
        task_id: uuid.UUID,
        decision: Literal["approved", "rejected"],
        feedback: str | None = None,
    ) -> dict[str, Any]:
        """Resume an interrupted workflow with a human approval or rejection decision."""
        thread_id = str(task_id)
        resume_payload = {"decision": decision, "feedback": feedback}

        if self.session is not None:
            event_repo = ExecutionEventRepository(self.session)
            await event_repo.record(
                task_id,
                "HumanReviewer",
                f"HUMAN_{decision.upper()}",
                {"feedback": feedback or ""},
            )

        result = await self.graph.ainvoke(
            Command(resume=resume_payload),
            config=self._config(thread_id),
        )
        await self._sync_post_run(task_id, result)
        return result

    async def _sync_post_run(self, task_id: uuid.UUID, state: dict[str, Any]) -> None:
        """Persist task status, draft/final report, and review feedback without duplicates."""
        if self.session is None:
            return

        task_repo = ResearchTaskRepository(self.session)
        report_repo = ResearchReportRepository(self.session)
        review_repo = ReviewFeedbackRepository(self.session)

        wf_status = state.get("workflow_status", "")
        if wf_status == "COMPLETED":
            await task_repo.update_status(task_id, TaskStatus.COMPLETED)
        elif wf_status in ("FAILED", "REVIEW_FAILED"):
            await task_repo.update_status(
                task_id, TaskStatus.FAILED, error_message=state.get("error_message")
            )
        elif wf_status == "REJECTED":
            await task_repo.update_status(task_id, TaskStatus.REJECTED)
        else:
            # Interrupted at human_approval
            await task_repo.update_status(task_id, TaskStatus.AWAITING_APPROVAL)

        draft = state.get("draft_report")
        if draft:
            existing_reports = await report_repo.get_by_task_id(task_id)
            report_status = (
                ReportStatus.FINAL if wf_status == "COMPLETED" else ReportStatus.UNDER_REVIEW
            )
            if not existing_reports:
                report = await report_repo.create(
                    task_id=task_id,
                    title=draft.get("title", "Research Report"),
                    outline=state.get("report_outline") or {},
                    content=draft,
                    final_markdown=draft.get("markdown"),
                    status=report_status,
                )
                review = state.get("review_result")
                if review:
                    await review_repo.create(
                        report_id=report.id,
                        reviewer_type=ReviewerType.AGENT,
                        feedback=state.get("review_feedback") or "",
                        approved=bool(review.get("approved", False)),
                        revision_number=max(1, state.get("revision_count", 0) + 1),
                    )
            else:
                latest_report = existing_reports[-1]
                await report_repo.update_revision(
                    latest_report,
                    title=draft.get("title", latest_report.title),
                    outline=state.get("report_outline") or latest_report.outline,
                    content=draft,
                    final_markdown=draft.get("markdown"),
                    status=report_status,
                )
