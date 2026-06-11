"""FastAPI dependency providers for all application-layer components."""
from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import Depends, Header, HTTPException, status

from src.application.use_cases.get_categories import GetCategoriesUseCase
from src.application.use_cases.get_stats import GetStatsUseCase
from src.application.use_cases.get_subsidy_detail import GetSubsidyDetailUseCase
from src.application.use_cases.search_subsidies import SearchSubsidiesUseCase
from src.application.use_cases.sync_subsidies import SyncSubsidiesUseCase
from src.domain.services.subsidy_matching_service import SubsidyMatchingService
from src.infrastructure.cache.redis_cache import RedisCache
from src.infrastructure.config import Settings, get_settings
from src.infrastructure.external.gov_subsidy_api_client import GovSubsidyApiClient
from src.infrastructure.persistence.database import get_session_factory
from src.infrastructure.persistence.repositories.category_repository_impl import SqlAlchemyCategoryRepository
from src.infrastructure.persistence.repositories.ministry_repository_impl import SqlAlchemyMinistryRepository
from src.infrastructure.persistence.repositories.subsidy_repository_impl import SqlAlchemySubsidyRepository
from src.infrastructure.persistence.repositories.sync_log_repository_impl import SqlAlchemySyncLogRepository

logger = structlog.get_logger()

# ── module-level singletons (initialised during app lifespan) ─────────────────
_cache: RedisCache | None = None
_matching_service: SubsidyMatchingService = SubsidyMatchingService()


def get_cache() -> RedisCache | None:
    """Return the module-level RedisCache singleton."""
    return _cache


def set_cache(cache: RedisCache) -> None:
    """Store the RedisCache singleton (called once during lifespan startup).

    Args:
        cache: The initialised RedisCache instance.
    """
    global _cache
    _cache = cache


def get_matching_service() -> SubsidyMatchingService:
    """Return the module-level SubsidyMatchingService singleton."""
    return _matching_service


# ── per-request repository factories ──────────────────────────────────────────

def get_subsidy_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> SqlAlchemySubsidyRepository:
    """Build a SubsidyRepository for the current request.

    Args:
        settings: Application settings (injected by FastAPI).

    Returns:
        SqlAlchemySubsidyRepository wired to the session factory and cache.
    """
    return SqlAlchemySubsidyRepository(get_session_factory(), _cache, settings.CACHE_TTL_SEARCH)


def get_category_repository() -> SqlAlchemyCategoryRepository:
    """Build a CategoryRepository for the current request."""
    return SqlAlchemyCategoryRepository(get_session_factory())


def get_ministry_repository() -> SqlAlchemyMinistryRepository:
    """Build a MinistryRepository for the current request."""
    return SqlAlchemyMinistryRepository(get_session_factory())


def get_sync_log_repository() -> SqlAlchemySyncLogRepository:
    """Build a SyncLogRepository for the current request."""
    return SqlAlchemySyncLogRepository(get_session_factory())


# ── per-request use case factories ────────────────────────────────────────────

def get_search_use_case(
    repo: Annotated[SqlAlchemySubsidyRepository, Depends(get_subsidy_repository)],
    matching: Annotated[SubsidyMatchingService, Depends(get_matching_service)],
) -> SearchSubsidiesUseCase:
    """Build a SearchSubsidiesUseCase for the current request.

    Args:
        repo: Subsidy repository (injected by FastAPI).
        matching: Subsidy matching service singleton (injected by FastAPI).

    Returns:
        Configured SearchSubsidiesUseCase.
    """
    return SearchSubsidiesUseCase(repo, matching)


def get_detail_use_case(
    repo: Annotated[SqlAlchemySubsidyRepository, Depends(get_subsidy_repository)],
) -> GetSubsidyDetailUseCase:
    """Build a GetSubsidyDetailUseCase for the current request.

    Args:
        repo: Subsidy repository (injected by FastAPI).

    Returns:
        Configured GetSubsidyDetailUseCase.
    """
    return GetSubsidyDetailUseCase(repo)


def get_categories_use_case(
    repo: Annotated[SqlAlchemyCategoryRepository, Depends(get_category_repository)],
) -> GetCategoriesUseCase:
    """Build a GetCategoriesUseCase for the current request.

    Args:
        repo: Category repository (injected by FastAPI).

    Returns:
        Configured GetCategoriesUseCase.
    """
    return GetCategoriesUseCase(repo)


def get_stats_use_case(
    subsidy_repo: Annotated[SqlAlchemySubsidyRepository, Depends(get_subsidy_repository)],
    category_repo: Annotated[SqlAlchemyCategoryRepository, Depends(get_category_repository)],
) -> GetStatsUseCase:
    """Build a GetStatsUseCase for the current request.

    Args:
        subsidy_repo: Subsidy repository (injected by FastAPI).
        category_repo: Category repository (injected by FastAPI).

    Returns:
        Configured GetStatsUseCase.
    """
    return GetStatsUseCase(subsidy_repo, category_repo)


def get_sync_use_case(
    subsidy_repo: Annotated[SqlAlchemySubsidyRepository, Depends(get_subsidy_repository)],
    category_repo: Annotated[SqlAlchemyCategoryRepository, Depends(get_category_repository)],
    ministry_repo: Annotated[SqlAlchemyMinistryRepository, Depends(get_ministry_repository)],
    sync_log_repo: Annotated[SqlAlchemySyncLogRepository, Depends(get_sync_log_repository)],
) -> SyncSubsidiesUseCase:
    """Build a SyncSubsidiesUseCase for the current request.

    Args:
        subsidy_repo: Subsidy repository (injected by FastAPI).
        category_repo: Category repository (injected by FastAPI).
        ministry_repo: Ministry repository (injected by FastAPI).
        sync_log_repo: SyncLog repository (injected by FastAPI).

    Returns:
        Configured SyncSubsidiesUseCase with all optional repos wired.
    """
    return SyncSubsidiesUseCase(
        subsidy_repo,
        category_repo,
        GovSubsidyApiClient(),
        ministry_repository=ministry_repo,
        sync_log_repository=sync_log_repo,
    )


# ── auth ───────────────────────────────────────────────────────────────────────

async def verify_admin_key(
    x_admin_key: Annotated[str, Header()],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Verify the X-Admin-Key header against the configured admin API key.

    Args:
        x_admin_key: Value of the X-Admin-Key request header.
        settings: Application settings (injected by FastAPI).

    Raises:
        HTTPException: 403 Forbidden when the key does not match.
    """
    if x_admin_key != settings.ADMIN_API_KEY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid admin key")


# ── scheduler-scope factory (outside FastAPI DI) ──────────────────────────────

def create_sync_use_case_for_scheduler() -> SyncSubsidiesUseCase:
    """Build a SyncSubsidiesUseCase for the APScheduler job (no request context).

    Returns:
        Fully wired SyncSubsidiesUseCase including ministry and sync_log repos.
    """
    settings = get_settings()
    session_factory = get_session_factory()
    subsidy_repo = SqlAlchemySubsidyRepository(session_factory, _cache, settings.CACHE_TTL_SEARCH)
    category_repo = SqlAlchemyCategoryRepository(session_factory)
    ministry_repo = SqlAlchemyMinistryRepository(session_factory)
    sync_log_repo = SqlAlchemySyncLogRepository(session_factory)
    return SyncSubsidiesUseCase(
        subsidy_repo,
        category_repo,
        GovSubsidyApiClient(),
        ministry_repository=ministry_repo,
        sync_log_repository=sync_log_repo,
    )
