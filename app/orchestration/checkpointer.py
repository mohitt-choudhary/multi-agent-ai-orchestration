"""LangGraph checkpointer utilities (PostgreSQL for production, MemorySaver for unit tests)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import Settings, get_settings


def get_memory_checkpointer() -> MemorySaver:
    """Return an in-memory checkpointer for isolated unit tests."""
    return MemorySaver()


def _to_psycopg_conn_string(url: str) -> str:
    """Convert SQLAlchemy PostgreSQL URL to standard psycopg connection string."""
    return url.replace("postgresql+psycopg://", "postgresql://").replace(
        "postgresql+asyncpg://", "postgresql://"
    )


@asynccontextmanager
async def get_postgres_checkpointer(
    settings: Settings | None = None,
) -> AsyncIterator[AsyncPostgresSaver]:
    """Yield an initialized AsyncPostgresSaver backed by PostgreSQL."""
    cfg = settings or get_settings()
    conn_str = _to_psycopg_conn_string(cfg.sync_database_url)
    async with AsyncPostgresSaver.from_conn_string(conn_str) as checkpointer:
        await checkpointer.setup()
        yield checkpointer
