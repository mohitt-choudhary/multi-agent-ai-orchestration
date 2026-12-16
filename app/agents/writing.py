"""Writing Agent: generates a citation-backed research report from outline and findings."""

import json
import logging
from typing import Any

from app.llm.base import BaseLLMProvider
from app.llm.factory import get_llm_provider
from app.llm.prompts import PromptTemplate
from app.llm.structured_output import generate_validated_json
from app.schemas.agents import DraftReportOutput
from app.schemas.state import ResearchState

logger = logging.getLogger(__name__)

_WRITING_PROMPT = PromptTemplate(
    role_name="Writing Agent",
    system_instruction=(
        "You are an expert Technical Research Writer. "
        "Draft a thorough, well-structured research report following the approved outline "
        "and using ONLY the provided research findings and source URLs. "
        "Do NOT invent citations or unsupported claims. "
        "If revision feedback is provided, address every point directly."
    ),
    user_template=(
        "Research Query:\n{query}\n\n"
        "Approved Outline (JSON):\n{outline_json}\n\n"
        "Research Findings (JSON):\n{findings_json}\n\n"
        "Revision Feedback (if any):\n{feedback}\n\n"
        "Generate the complete structured report and Markdown."
    ),
)


async def writing_node(
    state: ResearchState,
    *,
    llm_provider: BaseLLMProvider | None = None,
) -> dict[str, Any]:
    """Execute the Writing Agent node."""
    logger.info(
        "Writing Agent started (task_id=%s, revision=%d)",
        state["task_id"],
        state.get("revision_count", 0),
    )
    try:
        provider = llm_provider or get_llm_provider(state["selected_provider"])
        messages = _WRITING_PROMPT.format_messages(
            variables={
                "query": state["research_query"],
                "outline_json": json.dumps(state.get("report_outline") or {}, indent=2),
                "findings_json": json.dumps(state.get("research_findings") or {}, indent=2),
                "feedback": state.get("review_feedback") or "None",
            },
            output_schema=DraftReportOutput,
        )
        draft = await generate_validated_json(provider, messages, DraftReportOutput)

        return {
            "draft_report": draft.model_dump(),
            "workflow_status": "WRITING_COMPLETED",
            "error_message": None,
        }
    except Exception as exc:
        logger.error("Writing Agent failed (task_id=%s): %s", state["task_id"], exc)
        return {
            "workflow_status": "FAILED",
            "error_message": f"Writing Agent error: {exc}",
        }
