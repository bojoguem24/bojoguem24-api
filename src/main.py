from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from src.domain.exceptions import (
    CategoryNotFoundError,
    DomainError,
    ExternalApiError,
    InvalidSearchFilterError,
    SubsidyNotFoundError,
    SubsidySyncError,
)
from src.infrastructure.cache.redis_cache import RedisCache
from src.infrastructure.config import get_settings
from src.infrastructure.persistence.database import close_db, get_session_factory, init_db
from src.infrastructure.scheduler.sync_scheduler import create_scheduler
from src.presentation.api.v1 import admin, categories, stats, subsidies
from src.presentation.dependencies import create_sync_use_case_for_scheduler, get_cache, set_cache
from src.presentation.middleware import LoggingMiddleware

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()

    await init_db()

    cache = RedisCache.create()
    set_cache(cache)

    sync_uc = create_sync_use_case_for_scheduler()
    scheduler = create_scheduler(sync_uc)
    scheduler.start()

    logger.info("startup", env=settings.ENV)
    yield

    scheduler.shutdown(wait=False)
    await close_db()
    await cache.close()
    logger.info("shutdown")


def _register_error_handlers(app: FastAPI) -> None:
    async def _not_found(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    async def _unprocessable(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    async def _bad_gateway(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=502)

    async def _internal(request: Request, exc: Exception) -> JSONResponse:
        logger.error("domain.error", error=str(exc), exc_info=True)
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    app.add_exception_handler(SubsidyNotFoundError, _not_found)  # type: ignore[arg-type]
    app.add_exception_handler(CategoryNotFoundError, _not_found)  # type: ignore[arg-type]
    app.add_exception_handler(InvalidSearchFilterError, _unprocessable)  # type: ignore[arg-type]
    app.add_exception_handler(ExternalApiError, _bad_gateway)  # type: ignore[arg-type]
    app.add_exception_handler(SubsidySyncError, _internal)  # type: ignore[arg-type]
    app.add_exception_handler(DomainError, _internal)  # type: ignore[arg-type]


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="보조금24 API",
        description="Government subsidy information matching service",
        version="0.1.0",
        docs_url="/docs" if settings.ENV != "production" else None,
        lifespan=lifespan,
    )

    # Middleware is applied in reverse registration order; LoggingMiddleware wraps all requests
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    _register_error_handlers(app)

    app.include_router(subsidies.router, prefix="/api/v1")
    app.include_router(categories.router, prefix="/api/v1")
    app.include_router(stats.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")

    @app.get("/health", tags=["ops"])
    async def health_check() -> JSONResponse:
        cache = get_cache()
        db_ok = True
        redis_ok = True

        try:
            factory = get_session_factory()
            async with factory() as session:
                await session.execute(text("SELECT 1"))
        except Exception:
            db_ok = False

        redis_ok = await cache.is_reachable() if cache else False

        overall = "ok" if (db_ok and redis_ok) else "degraded"
        return JSONResponse(
            {
                "status": overall,
                "db": "ok" if db_ok else "error",
                "redis": "ok" if redis_ok else "error",
            },
            status_code=200 if overall == "ok" else 503,
        )

    return app


app = create_app()
