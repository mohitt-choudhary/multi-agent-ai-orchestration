"""Review Agent: evaluates draft quality, completeness, consistency, and evidence grounding."""

import json
import logging
from typing import Any

from app.llm.base import BaseLLMProvider
from app.llm.factory import get_llm_provider
from app.llm.prompts import PromptTemplate
from app.llm.structured_output import generate_validated_json
from app.schemas.agents import ReviewResultOutput
from app.schemas.state import ResearchState

logger = logging.getLogger(__name__)

_REVIEW_PROMPT = PromptTemplate(
    role_name="Review Agent",
    system_instruction=(
        "You are a strict Quality Review Agent. Evaluate the draft report against the "
        "original query, the approved outline, and the research findings. "
        "Check relevance, completeness, logical consistency, missing sections, and "
        "flag any unsupported claims not backed by the research findings."
    ),
    user_template=(
        "Research Query:\n{query}\n\n"
        "Approved Outline (JSON):\n{outline_json}\n\n"
        "Research Findings (JSON):\n{findings_json}\n\n"
        "Draft Report (JSON):\n{draft_json}\n\n"
        "Provide a structured review evaluation."
    ),
)


async def review_node(
    state: ResearchState,
    *,
    llm_provider: BaseLLMProvider | None = None,
) -> dict[str, Any]:
    """Execute the Review Agent node."""
    logger.info("Review Agent started (task_id=%s)", state["task_id"])
    try:
        provider = llm_provider or get_llm_provider(state["selected_provider"])
        messages = _REVIEW_PROMPT.format_messages(
            variables={
                "query": state["research_query"],
                "outline_json": json.dumps(state.get("report_outline") or {}, indent=2),
                "findings_json": json.dumps(state.get("research_findings") or {}, indent=2),
                "draft_json": json.dumps(state.get("draft_report") or {}, indent=2),
            },
            output_schema=ReviewResultOutput,
        )
        review = await generate_validated_json(provider, messages, ReviewResultOutput)
        feedback_text = review.revision_instructions or "; ".join(review.issues) or "Approved."

        return {
            "review_result": review.model_dump(),
            "review_feedback": feedback_text,
            "workflow_status": "REVIEW_COMPLETED",
            "error_message": None,
        }
    except Exception as exc:
        logger.error("Review Agent failed (task_id=%s): %s", state["task_id"], exc)
        return {
            "workflow_status": "FAILED",
            "error_message": f"Review Agent error: {exc}",
        }
