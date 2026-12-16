"""Unit tests for Research, Planning, Writing, and Review agents."""

import json
from unittest.mock import AsyncMock

from app.agents.planning import planning_node
from app.agents.research import research_node
from app.agents.review import review_node
from app.agents.writing import writing_node
from app.llm.base import LLMResponse
from app.schemas.state import ResearchState
from app.tools.base import ToolResult


def _base_state() -> ResearchState:
    return {
        "task_id": "11111111-1111-1111-1111-111111111111",
        "research_query": "LangGraph multi-agent orchestration",
        "selected_provider": "openai",
        "research_sources": [],
        "research_findings": None,
        "report_outline": None,
        "draft_report": None,
        "review_result": None,
        "review_feedback": None,
        "revision_count": 0,
        "max_revisions": 3,
        "approval_status": "pending",
        "final_report": None,
        "workflow_status": "RUNNING",
        "error_message": None,
    }


async def test_research_agent_success():
    """Research Agent collects sources and produces structured findings."""
    mock_tool = AsyncMock()
    mock_tool.aexecute = AsyncMock(
        return_value=ToolResult(
            tool_name="web_search",
            success=True,
            data=[{"title": "LangGraph", "url": "https://langchain.com", "snippet": "StateGraph"}],
        )
    )
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        return_value=LLMResponse(
            content=json.dumps(
                {
                    "findings": [
                        {
                            "topic": "StateGraph",
                            "summary": "Supports cyclic multi-agent workflows.",
                            "source_urls": ["https://langchain.com"],
                            "confidence": "high",
                        }
                    ],
                    "evidence_gaps": [],
                    "conflicting_claims": [],
                }
            ),
            model="gpt-4o-mini",
            provider="openai",
        )
    )

    update = await research_node(_base_state(), llm_provider=mock_llm, search_tool=mock_tool)
    assert update["workflow_status"] == "RESEARCH_COMPLETED"
    assert len(update["research_sources"]) == 1
    assert update["research_findings"]["findings"][0]["topic"] == "StateGraph"


async def test_research_agent_tool_failure_sets_failed():
    """Research Agent sets FAILED status when search tool fails."""
    mock_tool = AsyncMock()
    mock_tool.aexecute = AsyncMock(
        return_value=ToolResult(tool_name="web_search", success=False, error="API down")
    )
    update = await research_node(_base_state(), search_tool=mock_tool)
    assert update["workflow_status"] == "FAILED"
    assert "API down" in update["error_message"]


async def test_planning_agent_success():
    """Planning Agent produces a structured report outline."""
    state = _base_state()
    state["research_findings"] = {"findings": [{"topic": "A", "summary": "B"}]}
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        return_value=LLMResponse(
            content=json.dumps(
                {
                    "report_title": "Orchestration Report",
                    "key_themes": ["Statefulness"],
                    "sections": [
                        {
                            "title": "Introduction",
                            "objective": "Introduce LangGraph",
                            "subsections": ["Overview"],
                            "key_points": ["Cycles"],
                        }
                    ],
                }
            ),
            model="gpt-4o-mini",
            provider="openai",
        )
    )

    update = await planning_node(state, llm_provider=mock_llm)
    assert update["workflow_status"] == "PLANNING_COMPLETED"
    assert update["report_outline"]["report_title"] == "Orchestration Report"


async def test_writing_agent_success():
    """Writing Agent generates structured report content and Markdown."""
    state = _base_state()
    state["report_outline"] = {"report_title": "Orchestration Report", "sections": []}
    state["research_findings"] = {"findings": []}
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        return_value=LLMResponse(
            content=json.dumps(
                {
                    "title": "Orchestration Report",
                    "executive_summary": "Summary",
                    "sections": [
                        {
                            "title": "Intro",
                            "body": "Content",
                            "citations": ["https://langchain.com"],
                        }
                    ],
                    "references": ["https://langchain.com"],
                    "markdown": "# Orchestration Report\n\nContent",
                }
            ),
            model="gpt-4o-mini",
            provider="openai",
        )
    )

    update = await writing_node(state, llm_provider=mock_llm)
    assert update["workflow_status"] == "WRITING_COMPLETED"
    assert "# Orchestration Report" in update["draft_report"]["markdown"]


async def test_review_agent_success():
    """Review Agent returns structured ReviewResultOutput."""
    state = _base_state()
    state["draft_report"] = {"title": "Orchestration Report", "markdown": "# Report"}
    mock_llm = AsyncMock()
    mock_llm.agenerate = AsyncMock(
        return_value=LLMResponse(
            content=json.dumps(
                {
                    "approved": True,
                    "quality_score": 9.0,
                    "strengths": ["Well cited"],
                    "issues": [],
                    "unsupported_claims": [],
                    "suggestions": [],
                    "revision_instructions": "",
                }
            ),
            model="gpt-4o-mini",
            provider="openai",
        )
    )

    update = await review_node(state, llm_provider=mock_llm)
    assert update["workflow_status"] == "REVIEW_COMPLETED"
    assert update["review_result"]["approved"] is True
    assert update["review_result"]["quality_score"] == 9.0
