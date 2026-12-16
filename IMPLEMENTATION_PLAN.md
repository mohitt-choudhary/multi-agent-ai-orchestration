# Multi-Agent AI Orchestration System — Architecture & Implementation Plan (Phase 0)

## 1. System Overview & Architectural Goals

The **Multi-Agent AI Orchestration System** is a production-oriented backend platform where specialized AI agents collaborate via a stateful, checkpointed **LangGraph** workflow to research topics, plan structured outlines, draft evidence-backed reports, review quality, and pause for **human-in-the-loop (HITL)** approval before final publication.

### Core Design Principles
- **Separation of Concerns**: Clear boundaries between API transport (FastAPI), workflow orchestration (LangGraph), agent logic & LLM providers (OpenAI / Google Gemini), persistence (PostgreSQL + SQLAlchemy), and research tools.
- **Resumability & Durability**: LangGraph checkpointing backed by PostgreSQL (`langgraph-checkpoint-postgres`) paired with application-level task/report state in PostgreSQL.
- **Controlled Execution**: Bounded retries, explicit `max_revisions` guards, structured Pydantic outputs for every LLM call, and timeout/backoff policies.
- **Configurability**: Environment-driven configuration (`pydantic-settings`) supporting seamless switching between OpenAI and Google Gemini.

---

## 2. Proposed Project Directory Structure

```text
multi-agent-ai-orchestration/
├── alembic/                      # Database migrations
│   ├── versions/
│   └── env.py
├── app/
│   ├── __init__.py
│   ├── main.py                   # FastAPI app entrypoint & lifespan
│   ├── core/
│   │   ├── config.py             # Pydantic Settings (env vars, provider config)
│   │   ├── logging.py            # Structured JSON logging
│   │   └── exceptions.py         # Custom domain & HTTP exceptions
│   ├── db/
│   │   ├── session.py            # Async/sync SQLAlchemy engine & session factory
│   │   ├── base.py               # Declarative base
│   │   └── models.py             # ORM models (ResearchTask, Report, ReviewFeedback, ExecutionEvent)
│   ├── schemas/
│   │   ├── api.py                # FastAPI request/response Pydantic schemas
│   │   ├── agents.py             # Structured LLM output schemas
│   │   └── state.py              # LangGraph TypedDict shared state
│   ├── llm/
│   │   ├── factory.py            # Provider-agnostic LLM factory (OpenAI / Gemini)
│   │   └── retry.py              # Retry, timeout, and rate-limit policies
│   ├── tools/
│   │   ├── search.py             # Web/research search tool wrapper (e.g., Tavily/DuckDuckGo)
│   │   └── scraper.py            # Content extraction & source normalization
│   ├── agents/
│   │   ├── research.py           # Research Agent node
│   │   ├── planning.py           # Planning Agent node
│   │   ├── writing.py            # Writing Agent node
│   │   └── review.py             # Review Agent node
│   ├── orchestration/
│   │   ├── graph.py              # LangGraph StateGraph definition & conditional routing
│   │   ├── checkpointer.py       # PostgreSQL checkpointer setup
│   │   └── runner.py             # Workflow execution & HITL resumption service
│   └── api/
│       ├── deps.py               # Dependency injection (DB session, settings)
│       └── routes/
│           ├── health.py         # Health & readiness probes
│           └── tasks.py          # Research task, status, report, and approval endpoints
├── tests/
│   ├── conftest.py               # Pytest fixtures (test DB, mock LLM, FastAPI TestClient)
│   ├── unit/                     # Agent, schema, routing, and factory unit tests
│   └── integration/              # End-to-end graph & API tests
├── .env.example                  # Template for environment variables
├── .gitignore
├── alembic.ini
├── Dockerfile
├── docker-compose.yml            # App + PostgreSQL services
├── pyproject.toml                # Dependencies & tooling config
└── README.md
```

---

## 3. Major Components & Responsibilities

| Component | Responsibility |
| :--- | :--- |
| **FastAPI Layer (`app/api/`)** | Exposes REST endpoints for task submission, status polling, report retrieval, and human approval/rejection. Validates inputs via Pydantic. |
| **Orchestration Layer (`app/orchestration/`)** | Defines the LangGraph `StateGraph`, conditional edges, revision counters, `interrupt_before` / `interrupt()` HITL pause, and PostgreSQL checkpointer. |
| **Agent Layer (`app/agents/`)** | Four specialized nodes (`Research`, `Planning`, `Writing`, `Review`). Each receives `ResearchState`, invokes its LLM with structured output, and returns state updates. |
| **LLM Factory (`app/llm/`)** | Abstracts OpenAI (`langchain-openai`) and Google Gemini (`langchain-google-genai`) behind a unified interface with configurable model names, temperatures, timeouts, and retries. |
| **Research Tools (`app/tools/`)** | Executes live web/document searches, extracts clean text, and preserves URLs/metadata for citation tracking. |
| **Database Layer (`app/db/`)** | Persists tasks, workflow statuses, generated reports, review feedback, and execution metadata in PostgreSQL via SQLAlchemy + Alembic. |

---

## 4. Dependencies & Purpose

### Core Runtime Dependencies
- `fastapi` & `uvicorn[standard]`: High-performance async REST API framework and ASGI server.
- `pydantic` & `pydantic-settings`: Request/response validation, structured LLM output schemas, and environment-based configuration.
- `langgraph`: Stateful multi-agent graph orchestration, conditional routing, and human-in-the-loop interrupts.
- `langgraph-checkpoint-postgres`: Durable PostgreSQL checkpointer for saving and resuming graph state across requests/restarts.
- `langchain-core`: Base message/runnable abstractions.
- `langchain-openai` & `langchain-google-genai`: Configurable LLM provider integrations.
- `sqlalchemy[asyncio]` & `asyncpg` (or `psycopg[binary]`): PostgreSQL ORM and driver.
- `alembic`: Database schema migrations.
- `httpx` / `tavily-python` (or `duckduckgo-search`): Real research tool integration for live information retrieval.
- `tenacity`: Controlled retry with exponential backoff for transient LLM/tool failures.

### Development & Testing Dependencies
- `pytest` & `pytest-asyncio`: Automated unit and integration testing.
- `httpx`: Async `TestClient` for FastAPI endpoint testing.
- `ruff`: Fast linting and formatting.

---

## 5. End-to-End Workflow (User Request → Final Report)

1. **Task Submission (`POST /api/v1/tasks`)**:
   - User submits a `query` (and optional `max_revisions`, `provider`).
   - API creates a `ResearchTask` record (`status = PENDING`, `thread_id = uuid`) in PostgreSQL and triggers the LangGraph workflow asynchronously (background task).
2. **Research Node**:
   - Analyzes the query, executes search queries via research tools, extracts key findings, and records source URLs/titles.
   - Outputs structured `ResearchFindings` into shared state.
3. **Planning Node**:
   - Analyzes `ResearchFindings`, identifies core themes/subtopics, and generates a structured `ReportOutline` (sections, objectives, key points).
4. **Writing Node**:
   - Drafts a detailed report following `ReportOutline` and grounded *only* in `ResearchFindings` with inline source citations.
   - Outputs structured `DraftReport`.
5. **Review Node**:
   - Evaluates `DraftReport` against the original query, `ReportOutline`, and `ResearchFindings`.
   - Checks relevance, completeness, consistency, and unsupported claims.
   - Outputs structured `ReviewResult` (`approved: bool`, `feedback: str`, `unsupported_claims: list[str]`, `score: float`).
6. **Conditional Routing (Post-Review)**:
   - If `review.approved == False` **AND** `revision_count < max_revisions`: increment `revision_count` and route back to **Writing Node** with `review.feedback`.
   - If `review.approved == True` **OR** `revision_count >= max_revisions`: route to **Human Approval Gate**.
7. **Human-in-the-Loop (HITL) Pause**:
   - Workflow hits a LangGraph interrupt before finalization.
   - Task status updates to `AWAITING_APPROVAL` in PostgreSQL; draft report and review feedback are persisted.
8. **Human Decision (`POST /api/v1/tasks/{task_id}/approve`)**:
   - **Approve**: Workflow resumes from checkpoint, marks report as `FINAL`, updates task status to `COMPLETED`, and saves final metadata.
   - **Reject (with feedback)**: If `revision_count < max_revisions`, injects human feedback into state, routes back to **Writing Node** for controlled revision, and repeats Review → HITL Gate. Otherwise, marks task `REJECTED` / `FAILED` per policy.

---

## 6. Shared LangGraph State Structure

```python
from typing import TypedDict, Annotated, Literal
from operator import add


class SourceReference(TypedDict):
    title: str
    url: str
    snippet: str


class ResearchFinding(TypedDict):
    topic: str
    summary: str
    sources: list[SourceReference]


class ReportSectionOutline(TypedDict):
    title: str
    description: str
    key_points: list[str]


class ReviewResult(TypedDict):
    approved: bool
    score: float
    feedback: str
    unsupported_claims: list[str]


class ResearchState(TypedDict):
    task_id: str
    thread_id: str
    query: str
    provider: Literal["openai", "gemini"]

    # Agent outputs
    research_findings: list[ResearchFinding]
    outline: list[ReportSectionOutline]
    draft_report: str
    review_result: ReviewResult | None

    # Control & HITL
    revision_count: int
    max_revisions: int
    human_decision: Literal["approved", "rejected"] | None
    human_feedback: str | None
    status: str
    error: str | None
```

---

## 7. Database Schema & Relationships (PostgreSQL)

1. **`research_tasks`**
   - `id` (UUID, PK)
   - `thread_id` (String, Unique, Indexed — maps to LangGraph checkpoint thread)
   - `query` (Text, Not Null)
   - `provider` (String — `openai` | `gemini`)
   - `status` (Enum: `PENDING`, `RUNNING`, `AWAITING_APPROVAL`, `COMPLETED`, `REJECTED`, `FAILED`)
   - `revision_count` (Integer, default 0)
   - `max_revisions` (Integer, default 3)
   - `error_message` (Text, Nullable)
   - `created_at`, `updated_at` (Timestamps)

2. **`reports`**
   - `id` (UUID, PK)
   - `task_id` (UUID, FK → `research_tasks.id`, Indexed)
   - `version` (Integer, Not Null)
   - `outline_json` (JSONB)
   - `content` (Text, Not Null)
   - `sources_json` (JSONB)
   - `is_final` (Boolean, default False)
   - `created_at` (Timestamp)

3. **`review_feedback`**
   - `id` (UUID, PK)
   - `task_id` (UUID, FK → `research_tasks.id`, Indexed)
   - `report_id` (UUID, FK → `reports.id`)
   - `reviewer_type` (Enum: `AGENT`, `HUMAN`)
   - `approved` (Boolean, Not Null)
   - `score` (Float, Nullable)
   - `feedback` (Text)
   - `unsupported_claims_json` (JSONB, Nullable)
   - `created_at` (Timestamp)

4. **`execution_events`**
   - `id` (UUID, PK)
   - `task_id` (UUID, FK → `research_tasks.id`, Indexed)
   - `node_name` (String)
   - `status` (String)
   - `duration_ms` (Integer)
   - `metadata_json` (JSONB)
   - `created_at` (Timestamp)

---

## 8. FastAPI REST Endpoints & Schemas

| Method | Endpoint | Purpose | Request Schema | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | Liveness & DB readiness | — | `HealthResponse` |
| `POST` | `/api/v1/tasks` | Submit new research task | `CreateTaskRequest(query, provider?, max_revisions?)` | `TaskResponse(task_id, status, thread_id)` |
| `GET` | `/api/v1/tasks/{task_id}` | Check task status & metadata | — | `TaskStatusResponse` |
| `GET` | `/api/v1/tasks/{task_id}/report` | Retrieve latest/final report & sources | — | `ReportResponse` |
| `POST` | `/api/v1/tasks/{task_id}/decision` | Human approve or reject | `HumanDecisionRequest(decision, feedback?)` | `TaskStatusResponse` |
| `GET` | `/api/v1/reports` | List previous completed reports | Query params: `limit`, `offset` | `PaginatedReportsResponse` |

---

## 9. Human Approval & Checkpoint Resumption

- **Checkpointing**: LangGraph's `PostgresSaver` stores the serialized `ResearchState` keyed by `thread_id` in PostgreSQL.
- **Interrupt**: The graph compiles with `interrupt_before=["finalize"]` (or an explicit `human_approval` node using `interrupt()`).
- **Resumption**:
  - When `POST /api/v1/tasks/{task_id}/decision` is called, the service validates that the task is in `AWAITING_APPROVAL`.
  - It updates the graph state with `human_decision` and `human_feedback` via `graph.update_state(config, ...)` and resumes execution with `graph.ainvoke(None, config)`.
  - If `approved`, the `finalize` node persists the final report (`is_final=True`) and marks the task `COMPLETED`.
  - If `rejected` and `revision_count < max_revisions`, the graph routes back to `writing` with the human feedback, increments `revision_count`, and pauses again after review.

---

## 10. Security & Reliability Considerations

- **No Hardcoded Secrets**: All API keys (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `TAVILY_API_KEY`, `DATABASE_URL`) loaded strictly via environment variables.
- **Input Validation**: Strict Pydantic bounds on `query` length, `max_revisions` (e.g., `1..5`), and `provider` enum.
- **Loop Prevention**: Hard `max_revisions` cap enforced in conditional routing.
- **Resilience**: `tenacity` retries with exponential backoff + jitter for LLM/tool calls; per-call timeouts; graceful error capture into `ResearchState.error` and `research_tasks.status = FAILED`.
- **Logging**: Structured JSON logs with `task_id` and `thread_id` correlation IDs; API keys redacted.

---

## 11. Testing Strategy

- **Unit Tests (`tests/unit/`)**:
  - Pydantic schema validation & structured output parsing.
  - Conditional routing logic (approval, rejection, max_revisions cap).
  - LLM factory provider selection (OpenAI vs. Gemini).
  - Individual agent nodes with mocked LLM responses.
- **Integration Tests (`tests/integration/`)**:
  - Full LangGraph execution with mocked LLM + in-memory/test PostgreSQL checkpointer, verifying state transitions and HITL pause/resume.
  - FastAPI endpoint tests (`POST /tasks`, `GET /tasks/{id}`, `POST /tasks/{id}/decision`, `GET /reports`).

---

## 12. Deployment Strategy

- **Containerization**: Multi-stage `Dockerfile` running `uvicorn app.main:app` as a non-root user.
- **Local / Staging Stack**: `docker-compose.yml` orchestrating the FastAPI service and PostgreSQL 16 with healthchecks and persistent volumes.
- **Migrations**: Alembic migrations executed on startup or via dedicated release command (`alembic upgrade head`).

---

## 13. Phased Implementation Roadmap

- **Phase 1 — Project Foundation & Configuration** *(Completed)*: `pyproject.toml`, directory structure, `config.py`, logging, SQLAlchemy/Alembic foundation, FastAPI `/health` endpoint, `Dockerfile`, `docker-compose.yml`, and initial Pytest suite.
- **Phase 2 — Database & Schemas** *(Completed — migration file generated; live DB upgrade pending local PostgreSQL)*: SQLAlchemy ORM models (`ResearchTask`, `ResearchReport`, `ReviewFeedback`, `ExecutionEvent`), Pydantic persistence schemas, async repository layer, Alembic initial migration (`0001_initial`), and unit tests.
- **Phase 3 — LLM Factory & Research Tools** *(Completed)*: Provider-independent `BaseLLMProvider`, `OpenAIProvider`, `GeminiProvider`, `get_llm_provider` factory, `tenacity` retries/timeouts, structured JSON output parsing & retries, `PromptTemplate`, `ToolRegistry`, `TavilySearchTool`, `URLContentExtractorTool`, and unit tests.
- **Phase 4 — Agents & LangGraph Orchestration** *(Completed)*: `ResearchState`, agent Pydantic schemas, Research/Planning/Writing/Review agents, `StateGraph` with conditional routing & `interrupt()` HITL, `AsyncPostgresSaver`/`MemorySaver` checkpointer, `WorkflowService`, architecture docs, and unit tests.
- **Phase 5 — FastAPI Endpoints** *(Completed)*: Modular `/api/v1/research/tasks` routes (submit, status, list, report, human decision), CORS middleware, OpenAPI docs, background task execution, and integration tests.
- **Phase 6 — Automated Testing & Verification** *(Completed)*: SSRF hardening on URL extractor, Ruff lint/format pass, comprehensive `README.md`, and full 49-test Pytest suite verification.
- **Phase 7 — Dockerization, Cloud Deployment & Production Launch** *(Completed — code & configs ready; live Docker/Render execution pending Docker Desktop & GitHub push)*: `render.yaml`, `.github/workflows/ci.yml`, updated `README.md`, `ruff format --check .`, and 49/49 passing tests.
