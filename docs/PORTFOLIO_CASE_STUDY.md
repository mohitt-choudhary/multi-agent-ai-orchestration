# Portfolio Case Study: Multi-Agent AI Orchestration System

- **Live Frontend (Vercel)**: https://multi-agent-ai-orchestration.vercel.app
- **Live Backend API (Render)**: https://multi-agent-ai-orchestration.onrender.com
- **API Documentation (Swagger UI)**: https://multi-agent-ai-orchestration.onrender.com/docs
- **GitHub Repository**: https://github.com/mohitt-choudhary/multi-agent-ai-orchestration

---

## 1. Problem Statement

Single-prompt LLM applications struggle with complex research tasks: they frequently hallucinate unsupported claims, lose structural coherence on long-form reports, and provide no mechanism for human review or crash recovery. Production AI systems require **specialized agent roles**, **live source grounding**, **bounded quality loops**, and **durable human-in-the-loop (HITL) approval**.

---

## 2. Solution Overview

I designed, built, and deployed a full-stack **Multi-Agent AI Orchestration System** where four specialized AI agents collaborate inside a stateful **LangGraph `StateGraph`** backed by **FastAPI**, **Neon PostgreSQL**, and a **React + TypeScript** dashboard.

---

## 3. System Architecture

```mermaid
flowchart LR
    U["Reviewer / User"] --> FE["React + TypeScript Dashboard (Vercel)"]
    FE -->|"HTTPS + X-API-Key"| API["FastAPI Backend (Render)"]
    API --> LG["LangGraph StateGraph"]
    LG --> R["Research Agent"]
    LG --> P["Planning Agent"]
    LG --> W["Writing Agent"]
    LG --> V["Review Agent"]
    R -->|"Live Web Search"| TV["Tavily API"]
    R & P & W & V -->|"Structured JSON"| LLM["Google Gemini / OpenAI"]
    LG <-->|"AsyncPostgresSaver"| PG["Neon PostgreSQL"]
    API <-->|"SQLAlchemy + Alembic"| PG
```

---

## 4. The Four Specialized Agents

1. **Research Agent (`app/agents/research.py`)**: Queries Tavily Search, normalizes source URLs/metadata, and synthesizes factual findings (`ResearchFindingsOutput`) while flagging evidence gaps.
2. **Planning Agent (`app/agents/planning.py`)**: Analyzes findings and generates a structured `ReportOutlineOutput` with key themes, sections, and objectives.
3. **Writing Agent (`app/agents/writing.py`)**: Drafts a citation-backed report (`DraftReportOutput`, structured sections + Markdown) strictly grounded in available findings.
4. **Review Agent (`app/agents/review.py`)**: Evaluates relevance, completeness, and unsupported claims (`ReviewResultOutput`), routing back to Writing if revisions remain (`revision_count < max_revisions`).

---

## 5. End-to-End Workflow & Human-in-the-Loop

1. Client submits a research query via `POST /api/v1/research/tasks` (`202 Accepted`).
2. `Research → Planning → Writing → Review` executes asynchronously.
3. Upon passing review, `human_approval_node` pauses execution via LangGraph `interrupt()`, persisting state in PostgreSQL and setting task status to `AWAITING_APPROVAL`.
4. A human reviewer inspects the Markdown report in the React dashboard and submits `approve` or `reject` (with optional feedback) via `POST /api/v1/research/tasks/{task_id}/decision`.
5. `WorkflowService` resumes the **same `thread_id`** via `Command(resume=...)`—finalizing the report (`status: FINAL`) on approval or routing back to `Writing` on rejection.

---

## 6. Technology Stack & Rationale

- **LangGraph + `langgraph-checkpoint-postgres`**: Enables cyclic multi-agent routing, `interrupt()`/`Command(resume=...)` HITL pauses, and durable PostgreSQL checkpointing.
- **FastAPI + Pydantic v2**: High-performance async REST API with strict schema validation and automatic OpenAPI/Swagger docs.
- **SQLAlchemy (Async) + Alembic + Neon PostgreSQL**: Clean repository pattern, cascading relational integrity, and backward-safe schema migrations (`0001_initial` → `0003_task_claims`).
- **Google Gemini & OpenAI (Configurable Factory)**: Provider-independent `BaseLLMProvider` with `tenacity` retries, exponential backoff, and structured JSON validation.
- **React 18 + TypeScript + Vite + Tailwind CSS**: Responsive dark-mode SaaS dashboard with live 3-second polling, Markdown rendering, and in-memory `X-API-Key` handling.

---

## 7. Key Engineering Challenges & Solutions

| Challenge | Implemented Solution |
| :--- | :--- |
| **Neon `asyncpg` SSL & `channel_binding`** | Normalized `postgres://`/`postgresql://` → `postgresql+asyncpg://`, converted `sslmode=require` → `ssl=require`, and stripped `channel_binding` for `asyncpg` while preserving `psycopg` parameters. |
| **Background Task Durability** | Added `worker_id`/`claimed_at` with `FOR UPDATE SKIP LOCKED` atomic claiming and `recover_interrupted_workflows()` in FastAPI `lifespan()` to reconcile `RUNNING` tasks on restart. |
| **Report Versioning** | Added `ResearchReport.version` and `update_revision()` so version increments only when content changes, preserving final approved reports. |
| **API Security & Abuse Protection** | Enforced constant-time `X-API-Key` auth, `slowapi` rate limiting (`10/min` per IP), SSRF IP/scheme checks on URL extraction, and strict production CORS validation. |
| **Render Docker Startup** | Moved startup to `Dockerfile` `CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn ..."]` to respect Render's dynamic `PORT`. |

---

## 8. Testing & Verification Results

- **Automated Test Suite**: `62 passed` in Pytest (unit & integration tests covering agents, LangGraph routing/HITL, LLM factory/retries, SSRF/rate-limiting/auth, repositories, and FastAPI endpoints).
- **CI/CD**: GitHub Actions (`.github/workflows/ci.yml`) passes Ruff format, Ruff lint, Pytest, and Docker build.
- **Live Production Verification**: Executed an end-to-end research task on Render + Neon + Gemini (`gemini-3.5-flash-lite`) + Tavily, paused at `AWAITING_APPROVAL`, and completed via human approval (`status: COMPLETED`, `report.status: FINAL`, `version: 1`).

---

## 9. Role & Key Learnings

- **Role**: Sole Architect, Backend/AI Engineer, DevOps, and Frontend Developer.
- **Key Learnings**:
  - Separating LangGraph checkpoint storage (`AsyncPostgresSaver`) from application repositories keeps state recovery clean.
  - Testing against real managed services (Neon, Render, Vercel) surfaces subtle driver differences (`asyncpg` vs `psycopg` SSL/query params) early.

---

## 10. Interview Talking Points

- How LangGraph `interrupt()` and `Command(resume=...)` enable durable human-in-the-loop workflows without restarting from scratch.
- Preventing infinite agent loops with bounded `max_revisions` and structured Pydantic output retries.
- Designing a zero-cost production architecture (Vercel + Render Free + Neon Free) with startup crash recovery.
