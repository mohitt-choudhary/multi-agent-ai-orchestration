# Multi-Agent AI Orchestration System

> Production-oriented multi-agent research automation platform with LangGraph, FastAPI, React, Gemini/OpenAI, Tavily Search, and PostgreSQL checkpointing.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

- **Live Frontend (Vercel)**: https://multi-agent-ai-orchestration.vercel.app
- **Live Backend API (Render)**: https://multi-agent-ai-orchestration.onrender.com
- **API Docs (Swagger UI)**: https://multi-agent-ai-orchestration.onrender.com/docs
- **GitHub Repository**: https://github.com/mohitt-choudhary/multi-agent-ai-orchestration

---

## Overview & Problem Statement

Single-prompt LLM wrappers often hallucinate facts, lose structure on long-form outputs, and lack human oversight before publication. This system solves those gaps by coordinating **four specialized AI agents** inside a stateful, checkpointed **LangGraph `StateGraph`** with:
- **Live Web Grounding**: Real-time search and source citation tracking via Tavily.
- **Structured Outputs**: Pydantic-validated JSON schemas with controlled retries on malformed outputs.
- **Quality Control Loops**: Automated Review Agent evaluation with bounded `max_revisions` to prevent infinite loops.
- **Human-in-the-Loop (HITL)**: Durable LangGraph `interrupt()` pause before final publication, allowing human approval or rejection with feedback.
- **Crash Recovery**: PostgreSQL-backed `AsyncPostgresSaver` checkpoints and startup recovery for interrupted `RUNNING` tasks.

---

## System Architecture

```mermaid
flowchart LR
    U["User / Reviewer"] --> FE["React + TypeScript Dashboard (Vercel)"]
    FE -->|"HTTPS + X-API-Key"| API["FastAPI REST API (Render)"]
    API --> LG["LangGraph StateGraph"]
    LG --> R["Research Agent"]
    LG --> P["Planning Agent"]
    LG --> W["Writing Agent"]
    LG --> V["Review Agent"]
    R -->|"Live Search"| TV["Tavily API"]
    R & P & W & V -->|"Structured JSON"| LLM["Gemini / OpenAI"]
    LG <-->|"Checkpoints"| PG["Neon PostgreSQL"]
    API <-->|"Tasks, Reports, Reviews"| PG
```

---

## Multi-Agent Workflow & Human-in-the-Loop

```mermaid
flowchart TD
    S(["POST /api/v1/research/tasks"]) --> R["Research Agent (Tavily + LLM)"]
    R --> P["Planning Agent (Outline)"]
    P --> W["Writing Agent (Draft + Citations)"]
    W --> V["Review Agent (Quality Check)"]
    V -->|"Rejected & revisions left"| W
    V -->|"Max revisions reached"| RF(["REVIEW_FAILED"])
    V -->|"Approved"| H{"Human Approval Gate (interrupt)"}
    H -->|"Approve"| F["Finalize Report (version, FINAL)"]
    F --> C(["COMPLETED"])
    H -->|"Reject + Feedback"| W
```

---

## Key Features

- **Four-Agent Pipeline**:
  - **Research Agent**: Queries Tavily, extracts normalized sources, and synthesizes factual findings with evidence gaps.
  - **Planning Agent**: Organizes findings into a structured `ReportOutlineOutput` with section objectives.
  - **Writing Agent**: Drafts citation-backed sections and Markdown strictly from available findings.
  - **Review Agent**: Evaluates relevance, completeness, and unsupported claims via `ReviewResultOutput`.
- **PostgreSQL Persistence & Checkpointing**:
  - Application tables (`research_tasks`, `research_reports`, `review_feedback`, `execution_events`) managed via SQLAlchemy + Alembic.
  - LangGraph state persisted via `AsyncPostgresSaver` (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`).
- **Report Versioning**: `ResearchReport.version` increments only when revised content changes, preserving final approved reports.
- **Security & Reliability**:
  - Constant-time `X-API-Key` authentication on all `/api/v1/research/*` endpoints (`GET /health` is public).
  - `slowapi` rate limiting (`10/minute` per IP on task creation).
  - SSRF protection on URL content extraction (blocks private/loopback IPs and non-HTTP schemes).
  - Configurable `tenacity` retries with exponential backoff and timeouts.
- **Modern React Dashboard (`frontend/`)**:
  - Overview metrics, New Research form, Task History with pagination & status filter, live 3-second polling on active tasks, 4-stage `AgentPipeline`, Markdown report viewer with Copy & `.md` Download, and in-memory `X-API-Key` settings.

---

## Technology Stack

- **Backend**: Python 3.11+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy (async), Alembic, Tenacity, SlowAPI
- **AI & Orchestration**: LangGraph, `langgraph-checkpoint-postgres`, Google Gemini (`langchain-google-genai`), OpenAI (`langchain-openai`), Tavily Search API
- **Database**: PostgreSQL 16 (Docker locally, Neon serverless PostgreSQL in production)
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Markdown
- **DevOps & CI**: Docker, Docker Compose, GitHub Actions (`ruff`, `pytest`, `docker build`), Render, Vercel

---

## Local Setup Instructions

### 1. Backend (Docker Compose)
```bash
git clone https://github.com/mohitt-choudhary/multi-agent-ai-orchestration.git
cd multi-agent-ai-orchestration
cp .env.example .env
# Populate API_KEY, GEMINI_API_KEY (or OPENAI_API_KEY), and TAVILY_API_KEY in .env
docker compose up --build -d
docker compose exec app python -m alembic upgrade head
```
Backend will be available at `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`).

### 2. Frontend (Vite)
```bash
cd frontend
npm install
cp .env.example .env.local
# Set VITE_API_BASE_URL=http://localhost:8000 in .env.local
npm run dev
```
Frontend will be available at `http://localhost:5173`.

---

## Environment Variables (Names Only)

- **App & Security**: `APP_NAME`, `APP_ENV`, `DEBUG`, `API_V1_PREFIX`, `CORS_ORIGINS`, `API_AUTH_ENABLED`, `API_KEY`, `RATE_LIMIT_ENABLED`, `TASK_CREATE_RATE_LIMIT`
- **Database**: `DATABASE_URL`, `SYNC_DATABASE_URL`
- **LLM & Search**: `LLM_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `LLM_TEMPERATURE`, `TAVILY_API_KEY`
- **Policies**: `MAX_REVISIONS`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `RETRY_BACKOFF_SECONDS`
- **Frontend**: `VITE_API_BASE_URL`

---

## Testing & CI/CD

- **Backend**: `pytest -v` (**62 unit & integration tests passing**), `ruff check .`, `ruff format --check .`
- **Frontend**: `cd frontend && npm run build` (`tsc -b && vite build`)
- **CI**: GitHub Actions (`.github/workflows/ci.yml`) runs Ruff format/lint, Pytest, and Docker build verification on every push to `master`.
