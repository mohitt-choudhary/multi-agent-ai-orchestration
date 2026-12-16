# Multi-Agent AI Orchestration System

A production-oriented multi-agent research automation system built with **Python**, **FastAPI**, **LangGraph**, **PostgreSQL**, **SQLAlchemy**, **Alembic**, and **OpenAI / Google Gemini**.

## Architecture

- **API Layer (`app/api/`)**: Versioned REST endpoints (`/api/v1/research/tasks`) with OpenAPI/Swagger UI at `/docs`, CORS middleware, and Pydantic validation.
- **Orchestration (`app/orchestration/`)**: LangGraph `StateGraph` coordinating four specialized agents (`Research` → `Planning` → `Writing` → `Review`) with conditional routing, `max_revisions` loop guards, `interrupt()` human-in-the-loop (HITL) approval, and `AsyncPostgresSaver` checkpointing.
- **Agents (`app/agents/`)**: Specialized async nodes using `PromptTemplate` and `generate_validated_json()` for schema-validated outputs.
- **LLM Factory (`app/llm/`)**: Provider-independent `BaseLLMProvider` supporting `OpenAIProvider` and `GeminiProvider` with `tenacity` retries, exponential backoff, and timeouts.
- **Research Tools (`app/tools/`)**: `ToolRegistry`, `TavilySearchTool`, and `URLContentExtractorTool` (with SSRF protection).
- **Persistence (`app/db/`)**: Async SQLAlchemy ORM models (`ResearchTask`, `ResearchReport`, `ReviewFeedback`, `ExecutionEvent`), repositories, and Alembic migrations.

## Setup Instructions

1. **Create & activate virtual environment**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   pip install -e ".[dev]"
   ```
2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Populate OPENAI_API_KEY / GEMINI_API_KEY, TAVILY_API_KEY, and DATABASE_URL
   ```
3. **Start PostgreSQL & run migrations**:
   ```bash
   docker compose up -d postgres
   alembic upgrade head
   ```
4. **Run the API server**:
   ```bash
   uvicorn app.main:app --reload
   ```
   Open Swagger UI at `http://localhost:8000/docs`.

## API Endpoints

All `/api/v1/research/*` endpoints require the `X-API-Key` HTTP header (configured via `API_KEY` and `API_AUTH_ENABLED=true`). `GET /health` remains public.

- `GET /health` — Liveness and PostgreSQL connectivity check.
- `POST /api/v1/research/tasks` — Submit a research task (`202 Accepted`).
- `GET /api/v1/research/tasks/{task_id}` — Get task status and checkpointed progress.
- `GET /api/v1/research/tasks` — Paginated task list with optional `?status=` filter.
- `GET /api/v1/research/tasks/{task_id}/report` — Retrieve generated report, outline, Markdown, and sources.
- `POST /api/v1/research/tasks/{task_id}/decision` — Submit human `approve` or `reject` decision to resume the checkpoint.

## Testing

```bash
pytest -v
ruff check .
ruff format --check .
```

## Docker & Cloud Deployment (Render)

### Local Docker Compose
```bash
docker compose up --build -d
docker compose exec app alembic upgrade head
```

### Render Deployment
1. Push this repository to GitHub.
2. Create a new **Blueprint** on Render pointing to `render.yaml`.
3. Set secret environment variables in the Render dashboard: `OPENAI_API_KEY`, `GEMINI_API_KEY`, `TAVILY_API_KEY`.
4. Render will provision PostgreSQL, run `alembic upgrade head`, and start `uvicorn app.main:app` with `/health` monitoring.

## Known Limitations

- **In-Process Background Execution**: `POST /api/v1/research/tasks` uses FastAPI `BackgroundTasks`; if the server process restarts mid-execution before reaching a checkpoint, in-flight tasks will not automatically resume.
- **Authentication**: No user authentication or RBAC is implemented in this version.
