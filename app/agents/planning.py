"""Planning Agent: analyzes research findings and creates a structured report outline."""

import json
import logging
from typing import Any

from app.llm.base import BaseLLMProvider
from app.llm.factory import get_llm_provider
from app.llm.prompts import PromptTemplate
from app.llm.structured_output import generate_validated_json
from app.schemas.agents import ReportOutlineOutput
from app.schemas.state import ResearchState

logger = logging.getLogger(__name__)

_PLANNING_PROMPT = PromptTemplate(
    role_name="Planning Agent",
    system_instruction=(
        "You are a Senior Research Strategist and Planning Agent. "
        "Analyze the structured research findings, identify key themes, "
        "and design a logical, comprehensive report outline with clear section objectives."
    ),
    user_template=(
        "Research Query:\n{query}\n\n"
        "Research Findings (JSON):\n{findings_json}\n\n"
        "Create a structured report outline."
    ),
)


async def planning_node(
    state: ResearchState,
    *,
    llm_provider: BaseLLMProvider | None = None,
) -> dict[str, Any]:
    """Execute the Planning Agent node."""
    logger.info("Planning Agent started (task_id=%s)", state["task_id"])
    try:
        provider = llm_provider or get_llm_provider(state["selected_provider"])
        messages = _PLANNING_PROMPT.format_messages(
            variables={
                "query": state["research_query"],
                "findings_json": json.dumps(state.get("research_findings") or {}, indent=2),
            },
            output_schema=ReportOutlineOutput,
        )
        outline = await generate_validated_json(provider, messages, ReportOutlineOutput)

        return {
            "report_outline": outline.model_dump(),
            "workflow_status": "PLANNING_COMPLETED",
            "error_message": None,
        }
    except Exception as exc:
        logger.error("Planning Agent failed (task_id=%s): %s", state["task_id"], exc)
        return {
            "workflow_status": "FAILED",
            "error_message": f"Planning Agent error: {exc}",
        }
