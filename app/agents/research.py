"""Research Agent: gathers live sources via Tavily/URL tools and synthesizes structured findings."""

import json
import logging
from typing import Any

from app.llm.base import BaseLLMProvider
from app.llm.factory import get_llm_provider
from app.llm.prompts import PromptTemplate
from app.llm.structured_output import generate_validated_json
from app.schemas.agents import ResearchFindingsOutput
from app.schemas.state import ResearchState
from app.tools.research import TavilySearchTool

logger = logging.getLogger(__name__)

_RESEARCH_PROMPT = PromptTemplate(
    role_name="Research Agent",
    system_instruction=(
        "You are a rigorous Research Agent. Analyze the user's research query and the "
        "collected search sources. Extract factual findings, preserve exact source URLs, "
        "and explicitly note any evidence gaps or conflicting claims. "
        "NEVER fabricate sources, URLs, or facts not present in the provided search results."
    ),
    user_template=(
        "Research Query:\n{query}\n\n"
        "Collected Sources (JSON):\n{sources_json}\n\n"
        "Synthesize structured research findings strictly from these sources."
    ),
)


async def research_node(
    state: ResearchState,
    *,
    llm_provider: BaseLLMProvider | None = None,
    search_tool: TavilySearchTool | None = None,
) -> dict[str, Any]:
    """Execute the Research Agent node."""
    logger.info("Research Agent started (task_id=%s)", state["task_id"])
    try:
        tool = search_tool or TavilySearchTool()
        tool_result = await tool.aexecute(query=state["research_query"], max_results=5)
        if not tool_result.success:
            raise RuntimeError(tool_result.error or "Web search failed")

        sources: list[dict[str, Any]] = tool_result.data or []
        provider = llm_provider or get_llm_provider(state["selected_provider"])
        messages = _RESEARCH_PROMPT.format_messages(
            variables={
                "query": state["research_query"],
                "sources_json": json.dumps(sources, indent=2),
            },
            output_schema=ResearchFindingsOutput,
        )
        findings = await generate_validated_json(provider, messages, ResearchFindingsOutput)

        return {
            "research_sources": sources,
            "research_findings": findings.model_dump(),
            "workflow_status": "RESEARCH_COMPLETED",
            "error_message": None,
        }
    except Exception as exc:
        logger.error("Research Agent failed (task_id=%s): %s", state["task_id"], exc)
        return {
            "workflow_status": "FAILED",
            "error_message": f"Research Agent error: {exc}",
        }
