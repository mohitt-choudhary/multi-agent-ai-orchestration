"""FastAPI dependency injection providers."""

import secrets

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.orchestration.checkpointer import get_memory_checkpointer
from app.orchestration.graph import build_research_graph
from app.orchestration.service import WorkflowService

# Fallback checkpointer for isolated tests that do not run FastAPI lifespan.
_fallback_checkpointer = get_memory_checkpointer()

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    api_key: str | None = Security(_api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    """Verify X-API-Key header using constant-time comparison."""
    if not settings.api_auth_enabled and settings.app_env != "production":
        return

    expected = settings.api_key.get_secret_value().strip()
    if not expected or not api_key or not secrets.compare_digest(api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


def get_workflow_service(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> WorkflowService:
    """Provide a WorkflowService instance wired to the lifespan Postgres checkpointer."""
    checkpointer = getattr(request.app.state, "checkpointer", None) or _fallback_checkpointer
    graph = build_research_graph(checkpointer=checkpointer)
    return WorkflowService(graph=graph, session=session, settings=settings)
