"""LangGraph StateGraph definition, conditional routing, and HITL interrupt."""

from functools import partial
from typing import Any, Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.planning import planning_node
from app.agents.research import research_node
from app.agents.review import review_node
from app.agents.writing import writing_node
from app.llm.base import BaseLLMProvider
from app.schemas.state import ResearchState
from app.tools.research import TavilySearchTool


def _route_on_failure(next_node: str):
    def _router(state: ResearchState) -> str:
        if state.get("workflow_status") == "FAILED":
            return END
        return next_node

    return _router


def route_after_review(
    state: ResearchState,
) -> Literal["human_approval", "increment_revision", "review_failed", "__end__"]:
    """Determine next step after Review Agent evaluation."""
    if state.get("workflow_status") == "FAILED":
        return END

    review = state.get("review_result") or {}
    if review.get("approved", False):
        return "human_approval"

    if state.get("revision_count", 0) < state.get("max_revisions", 3):
        return "increment_revision"

    return "review_failed"


async def increment_revision_node(state: ResearchState) -> dict[str, Any]:
    """Increment revision counter before returning to Writing Agent."""
    return {
        "revision_count": state.get("revision_count", 0) + 1,
        "workflow_status": "REVISION_REQUESTED",
    }


async def review_failed_node(state: ResearchState) -> dict[str, Any]:
    """Mark workflow as failed when max revisions are exhausted."""
    return {
        "workflow_status": "REVIEW_FAILED",
        "error_message": (
            f"Report failed review after {state.get('revision_count', 0)} "
            f"of {state.get('max_revisions', 3)} allowed revisions."
        ),
    }


async def human_approval_node(state: ResearchState) -> dict[str, Any]:
    """Pause workflow via LangGraph interrupt for human approval or rejection."""
    human_input: dict[str, Any] = interrupt(
        {
            "task_id": state["task_id"],
            "draft_report": state.get("draft_report"),
            "review_result": state.get("review_result"),
            "revision_count": state.get("revision_count", 0),
        }
    )

    decision = str(human_input.get("decision", "rejected")).lower()
    feedback = human_input.get("feedback") or "Human reviewer requested revisions."

    if decision == "approved":
        return {
            "approval_status": "approved",
            "workflow_status": "HUMAN_APPROVED",
        }

    if state.get("revision_count", 0) < state.get("max_revisions", 3):
        return {
            "approval_status": "rejected",
            "review_feedback": feedback,
            "revision_count": state.get("revision_count", 0) + 1,
            "workflow_status": "HUMAN_REVISION_REQUESTED",
        }

    return {
        "approval_status": "rejected",
        "review_feedback": feedback,
        "workflow_status": "REJECTED",
    }


def route_after_human_approval(state: ResearchState) -> Literal["finalize", "writing", "__end__"]:
    """Route based on human approval decision."""
    if state.get("approval_status") == "approved":
        return "finalize"
    if state.get("workflow_status") == "HUMAN_REVISION_REQUESTED":
        return "writing"
    return END


async def finalize_node(state: ResearchState) -> dict[str, Any]:
    """Finalize and publish the approved report."""
    return {
        "final_report": state.get("draft_report"),
        "workflow_status": "COMPLETED",
    }


def build_research_graph(
    checkpointer: BaseCheckpointSaver | None = None,
    llm_provider: BaseLLMProvider | None = None,
    search_tool: TavilySearchTool | None = None,
):
    """Compile and return the multi-agent LangGraph StateGraph."""
    graph = StateGraph(ResearchState)

    graph.add_node(
        "research",
        partial(research_node, llm_provider=llm_provider, search_tool=search_tool),
    )
    graph.add_node("planning", partial(planning_node, llm_provider=llm_provider))
    graph.add_node("writing", partial(writing_node, llm_provider=llm_provider))
    graph.add_node("review", partial(review_node, llm_provider=llm_provider))
    graph.add_node("increment_revision", increment_revision_node)
    graph.add_node("review_failed", review_failed_node)
    graph.add_node("human_approval", human_approval_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "research")
    graph.add_conditional_edges("research", _route_on_failure("planning"))
    graph.add_conditional_edges("planning", _route_on_failure("writing"))
    graph.add_conditional_edges("writing", _route_on_failure("review"))
    graph.add_conditional_edges("review", route_after_review)
    graph.add_edge("increment_revision", "writing")
    graph.add_edge("review_failed", END)
    graph.add_conditional_edges("human_approval", route_after_human_approval)
    graph.add_edge("finalize", END)

    return graph.compile(checkpointer=checkpointer)
