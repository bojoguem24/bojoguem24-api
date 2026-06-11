"""Integration test fixtures.

The test app is built fresh for each test function using a no-op lifespan so
that no real DB, Redis, or scheduler connections are attempted. All use case
dependencies are replaced with AsyncMock objects so tests exercise only the
FastAPI routing layer (serialisation, status codes, error handlers, auth).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from httpx import ASGITransport, AsyncClient

from src.application.dto.category_dto import CategoryResponse, CategoryTreeResponse
from src.application.dto.stats_dto import StatsResponse
from src.application.dto.subsidy_dto import (
    SearchSubsidiesResponse,
    SubsidyDetailResponse,
    SubsidyListItemResponse,
    SyncResponse,
)
from src.domain.entities.subsidy import SubsidyStatus
from src.domain.exceptions import SubsidyNotFoundError
from src.presentation.api.v1 import admin, categories, stats, subsidies
from src.presentation.dependencies import (
    get_categories_use_case,
    get_detail_use_case,
    get_search_use_case,
    get_stats_use_case,
    get_sync_use_case,
)

# Matches the default Settings.ADMIN_API_KEY so we don't need env-var manipulation.
ADMIN_KEY = "change-me-in-production"


@asynccontextmanager
async def _noop_lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield


def _list_item(subsidy_id: str = "sub-1") -> SubsidyListItemResponse:
    return SubsidyListItemResponse(
        id=subsidy_id,
        external_id=None,
        slug=None,
        name="테스트 지원금",
        description="설명",
        ministry="보건복지부",
        category="복지",
        target_audience="저소득층",
        benefit_amount="월 50만원",
        application_url=None,
        status=SubsidyStatus.ACTIVE,
        income_level=None,
        family_status=None,
        employment_status=None,
        is_active=True,
        start_date=None,
        end_date=None,
    )


def _detail(subsidy_id: str = "sub-1") -> SubsidyDetailResponse:
    return SubsidyDetailResponse(
        id=subsidy_id,
        external_id=None,
        slug=None,
        name="테스트 지원금",
        description="설명",
        ministry="보건복지부",
        category="복지",
        target_audience="저소득층",
        benefit_amount="월 50만원",
        application_url=None,
        status=SubsidyStatus.ACTIVE,
        income_level=None,
        family_status=None,
        employment_status=None,
        is_active=True,
        start_date=None,
        end_date=None,
        eligibility_criteria="기초생활수급자",
        application_method="온라인 신청",
        source_url="https://example.com",
        min_age=None,
        max_age=None,
    )


# ── mock use case fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def mock_search_uc() -> AsyncMock:
    uc = AsyncMock()
    uc.execute.return_value = SearchSubsidiesResponse(
        items=[_list_item()],
        total=1,
        page=1,
        page_size=20,
        total_pages=1,
        has_next=False,
        has_prev=False,
    )
    return uc


@pytest.fixture
def mock_detail_uc() -> AsyncMock:
    uc = AsyncMock()
    uc.execute.return_value = _detail()
    return uc


@pytest.fixture
def mock_categories_uc() -> AsyncMock:
    uc = AsyncMock()
    uc.execute.return_value = CategoryTreeResponse(
        items=[CategoryResponse(id="cat-1", name="복지", slug="welfare")],
        total=1,
    )
    return uc


@pytest.fixture
def mock_stats_uc() -> AsyncMock:
    uc = AsyncMock()
    uc.execute.return_value = StatsResponse(
        total_subsidies=100,
        active_subsidies=80,
        inactive_subsidies=15,
        draft_subsidies=5,
        total_categories=10,
    )
    return uc


@pytest.fixture
def mock_sync_uc() -> AsyncMock:
    uc = AsyncMock()
    uc.execute.return_value = SyncResponse(
        synced_subsidies=50,
        synced_categories=10,
        total_api_pages=1,
        elapsed_seconds=1.5,
    )
    return uc


# ── test app + client ──────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(
    mock_search_uc: AsyncMock,
    mock_detail_uc: AsyncMock,
    mock_categories_uc: AsyncMock,
    mock_stats_uc: AsyncMock,
    mock_sync_uc: AsyncMock,
) -> AsyncIterator[AsyncClient]:
    app = FastAPI(lifespan=_noop_lifespan)

    @app.exception_handler(SubsidyNotFoundError)
    async def _not_found(req: Request, exc: SubsidyNotFoundError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    app.include_router(subsidies.router, prefix="/api/v1")
    app.include_router(categories.router, prefix="/api/v1")
    app.include_router(stats.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")

    app.dependency_overrides[get_search_use_case] = lambda: mock_search_uc
    app.dependency_overrides[get_detail_use_case] = lambda: mock_detail_uc
    app.dependency_overrides[get_categories_use_case] = lambda: mock_categories_uc
    app.dependency_overrides[get_stats_use_case] = lambda: mock_stats_uc
    app.dependency_overrides[get_sync_use_case] = lambda: mock_sync_uc

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
