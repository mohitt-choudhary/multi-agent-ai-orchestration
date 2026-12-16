# Multi-Agent LangGraph Orchestration Architecture

## 1. Agent Responsibilities
- **Research Agent (`app/agents/research.py`)**: Executes live web search via `TavilySearchTool`, synthesizes factual findings into `ResearchFindingsOutput`, and preserves exact source URLs, evidence gaps, and conflicting claims.
- **Planning Agent (`app/agents/planning.py`)**: Analyzes `research_findings` and produces a structured `ReportOutlineOutput` with key themes, sections, subsections, and objectives.
- **Writing Agent (`app/agents/writing.py`)**: Drafts `DraftReportOutput` (structured sections + Markdown) strictly grounded in `research_findings` and `report_outline`, incorporating `review_feedback` during revisions.
- **Review Agent (`app/agents/review.py`)**: Evaluates `draft_report` against the query, outline, and findings, returning `ReviewResultOutput` (`approved`, `quality_score`, `issues`, `unsupported_claims`, `revision_instructions`).

## 2. LangGraph Workflow & Conditional Routing
`START` → `research` → `planning` → `writing` → `review`
- **Failure Guard**: Any agent setting `workflow_status = "FAILED"` routes directly to `END`.
- **Post-Review (`route_after_review`)**:
  - `approved == True` → `human_approval`
  - `approved == False` and `revision_count < max_revisions` → `increment_revision` → `writing`
  - `revision_count >= max_revisions` → `review_failed` → `END`

## 3. Shared State (`ResearchState`)
Defined in `app/schemas/state.py` as a checkpoint-friendly `TypedDict` containing `task_id`, `research_query`, `selected_provider`, `research_sources`, `research_findings`, `report_outline`, `draft_report`, `review_result`, `review_feedback`, `revision_count`, `max_revisions`, `approval_status`, `final_report`, `workflow_status`, and `error_message`.

## 4. Human-in-the-Loop & Checkpointing
- `human_approval_node` calls LangGraph `interrupt(...)` to pause before `finalize` and persist state via `AsyncPostgresSaver` (`MemorySaver` in unit tests) keyed by `thread_id = str(task_id)`.
- `WorkflowService.resume_with_decision()` resumes the same `thread_id` with `Command(resume={"decision": ..., "feedback": ...})`:
  - `approved` → `finalize` → `END` (`workflow_status = "COMPLETED"`).
  - `rejected` (with revisions remaining) → increments `revision_count`, injects `feedback`, and routes back to `writing`.
