"""Shared LangGraph workflow state definition."""

from typing import Any, Literal, TypedDict


class ResearchState(TypedDict):
    """Checkpoint-friendly shared state for the multi-agent research workflow."""

    task_id: str
    research_query: str
    selected_provider: Literal["openai", "gemini"]

    research_sources: list[dict[str, Any]]
    research_findings: dict[str, Any] | None
    report_outline: dict[str, Any] | None
    draft_report: dict[str, Any] | None

    review_result: dict[str, Any] | None
    review_feedback: str | None

    revision_count: int
    max_revisions: int

    approval_status: Literal["pending", "approved", "rejected"]
    final_report: dict[str, Any] | None
    workflow_status: str
    error_message: str | None
