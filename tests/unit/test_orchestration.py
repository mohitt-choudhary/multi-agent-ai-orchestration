"""Unit tests for LangGraph orchestration, conditional routing, HITL, and checkpointing."""

import json
import uuid
from unittest.mock import AsyncMock

from app.llm.base import LLMResponse
from app.orchestration.checkpointer import get_memory_checkpointer
from app.orchestration.graph import build_research_graph, route_after_review
from app.orchestration.service import WorkflowService
from app.tools.base import ToolResult


def _make_mock_tool() -> AsyncMock:
    tool = AsyncMock()
    tool.aexecute = AsyncMock(
        return_value=ToolResult(
            tool_name="web_search",
            success=True,
            data=[{"title": "Source", "url": "https://example.com", "snippet": "Fact"}],
        )
    )
    return tool


def _findings_json() -> str:
    return json.dumps(
        {
            "findings": [
                {
                    "topic": "Topic",
                    "summary": "Fact",
                    "source_urls": ["https://example.com"],
                    "confidence": "high",
                }
            ],
            "evidence_gaps": [],
            "conflicting_claims": [],
        }
    )


def _outline_json() -> str:
    return json.dumps(
        {
            "report_title": "Report",
            "key_themes": ["Theme"],
            "sections": [
                {"title": "Sec 1", "objective": "Obj", "subsections": [], "key_points": ["P1"]}
            ],
        }
    )


def _draft_json() -> str:
    return json.dumps(
        {
            "title": "Report",
            "executive_summary": "Exec",
            "sections": [{"title": "Sec 1", "body": "Body", "citations": ["https://example.com"]}],
            "references": ["https://example.com"],
            "markdown": "# Report\n\nBody",
        }
    )


def _review_json(approved: bool) -> str:
    return json.dumps(
        {
            "approved": approved,
            "quality_score": 9.0 if approved else 5.0,
            "strengths": ["Clear"] if approved else [],
            "issues": [] if approved else ["Needs more detail"],
            "unsupported_claims": [],
            "suggestions": [],
            "revision_instructions": "" if approved else "Expand Sec 1",
        }
    )


def test_route_after_review_logic():
    """Verify conditional routing after review for approve, revise, and max_revisions."""
    assert route_after_review({"review_result": {"approved": True}}) == "human_approval"
    assert (
        route_after_review(
            {"review_result": {"approved": False}, "revision_count": 1, "max_revisions": 3}
        )
        == "increment_revision"
    )
    assert (
        route_after_review(
            {"review_result": {"approved": False}, "revision_count": 3, "max_revisions": 3}
        )
        == "review_failed"
    )


async def test_workflow_hitl_interrupt_and_approval_resume():
    """Full graph pauses at human_approval and completes upon approval."""
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        side_effect=[
            LLMResponse(content=_findings_json(), model="m", provider="openai"),
            LLMResponse(content=_outline_json(), model="m", provider="openai"),
            LLMResponse(content=_draft_json(), model="m", provider="openai"),
            LLMResponse(content=_review_json(approved=True), model="m", provider="openai"),
        ]
    )

    graph = build_research_graph(
        checkpointer=get_memory_checkpointer(),
        llm_provider=mock_llm,
        search_tool=_make_mock_tool(),
    )
    service = WorkflowService(graph=graph)
    task_id = uuid.uuid4()

    paused_state = await service.start_workflow(task_id=task_id, research_query="Test HITL")
    assert paused_state["workflow_status"] == "REVIEW_COMPLETED"
    assert "__interrupt__" in paused_state

    saved = await service.get_state(task_id)
    assert saved is not None
    assert saved["draft_report"]["title"] == "Report"

    final_state = await service.resume_with_decision(task_id=task_id, decision="approved")
    assert final_state["workflow_status"] == "COMPLETED"
    assert final_state["approval_status"] == "approved"
    assert final_state["final_report"]["title"] == "Report"


async def test_workflow_review_rejection_and_human_rejection_resume():
    """Review rejection loops back to Writing; human rejection also loops back to Writing."""
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        side_effect=[
            LLMResponse(content=_findings_json(), model="m", provider="openai"),
            LLMResponse(content=_outline_json(), model="m", provider="openai"),
            LLMResponse(content=_draft_json(), model="m", provider="openai"),
            LLMResponse(content=_review_json(approved=False), model="m", provider="openai"),
            # Revision 1 (from review rejection)
            LLMResponse(content=_draft_json(), model="m", provider="openai"),
            LLMResponse(content=_review_json(approved=True), model="m", provider="openai"),
            # Revision 2 (from human rejection)
            LLMResponse(content=_draft_json(), model="m", provider="openai"),
            LLMResponse(content=_review_json(approved=True), model="m", provider="openai"),
        ]
    )

    graph = build_research_graph(
        checkpointer=get_memory_checkpointer(),
        llm_provider=mock_llm,
        search_tool=_make_mock_tool(),
    )
    service = WorkflowService(graph=graph)
    task_id = uuid.uuid4()

    paused = await service.start_workflow(
        task_id=task_id, research_query="Test Revisions", max_revisions=3
    )
    assert paused["revision_count"] == 1
    assert "__interrupt__" in paused

    paused_again = await service.resume_with_decision(
        task_id=task_id, decision="rejected", feedback="Add executive metrics"
    )
    assert paused_again["revision_count"] == 2
    assert "__interrupt__" in paused_again

    completed = await service.resume_with_decision(task_id=task_id, decision="approved")
    assert completed["workflow_status"] == "COMPLETED"


async def test_workflow_max_revisions_stops_with_review_failed():
    """Workflow stops with REVIEW_FAILED when max_revisions is exhausted."""
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        side_effect=[
            LLMResponse(content=_findings_json(), model="m", provider="openai"),
            LLMResponse(content=_outline_json(), model="m", provider="openai"),
            LLMResponse(content=_draft_json(), model="m", provider="openai"),
            LLMResponse(content=_review_json(approved=False), model="m", provider="openai"),
            LLMResponse(content=_draft_json(), model="m", provider="openai"),
            LLMResponse(content=_review_json(approved=False), model="m", provider="openai"),
        ]
    )

    graph = build_research_graph(
        checkpointer=get_memory_checkpointer(),
        llm_provider=mock_llm,
        search_tool=_make_mock_tool(),
    )
    service = WorkflowService(graph=graph)
    task_id = uuid.uuid4()

    result = await service.start_workflow(
        task_id=task_id, research_query="Test Max Revisions", max_revisions=1
    )
    assert result["workflow_status"] == "REVIEW_FAILED"
    assert result["revision_count"] == 1
