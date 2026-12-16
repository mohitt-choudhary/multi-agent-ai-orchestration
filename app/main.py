"""FastAPI application entrypoint and lifespan configuration."""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.deps import require_api_key
from app.core.rate_limit import limiter

from app.api.routes.decisions import router as decisions_router
from app.api.routes.health import router as health_router
from app.api.routes.reports import router as reports_router
from app.api.routes.tasks import router as tasks_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.db.session import dispose_engine, get_session_factory
from app.orchestration.checkpointer import get_postgres_checkpointer
from app.orchestration.recovery import recover_interrupted_workflows

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown lifecycle."""
    settings = get_settings()
    settings.validate_production_security()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    async with get_postgres_checkpointer(settings) as checkpointer:
        app.state.checkpointer = checkpointer
        try:
            async with get_session_factory()() as recovery_session:
                recovered = await recover_interrupted_workflows(
                    session=recovery_session,
                    checkpointer=checkpointer,
                    settings=settings,
                )
                if recovered:
                    logger.info("Recovered %d interrupted workflow(s) on startup", recovered)
        except Exception as exc:
            logger.warning("Startup workflow recovery skipped: %s", exc)
        yield
    logger.info("Shutting down %s", settings.app_name)
    await dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    allow_credentials = "*" not in settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    auth_deps = [Depends(require_api_key)]
    app.include_router(tasks_router, prefix=settings.api_v1_prefix, dependencies=auth_deps)
    app.include_router(reports_router, prefix=settings.api_v1_prefix, dependencies=auth_deps)
    app.include_router(decisions_router, prefix=settings.api_v1_prefix, dependencies=auth_deps)
    return app


app = create_app()
