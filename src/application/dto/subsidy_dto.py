"""Subsidy-related request / response DTOs for the application layer.

Naming convention
-----------------
*Request  – input from the caller (API query params / body → use case)
*Response – output returned to the caller (use case → API)
"""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from src.domain.entities.subsidy import SubsidyStatus
from src.domain.value_objects.search_filter import (
    EmploymentStatus,
    FamilyStatus,
    IncomeLevel,
    SearchFilter,
)


# ── Requests ───────────────────────────────────────────────────────────────────

class SearchSubsidiesRequest(BaseModel):
    """Unified search request carrying both a text / category filter and a user profile.

    The user-profile fields (age, region, income_level, family_status,
    employment_status) are forwarded to SubsidyMatchingService for in-page
    re-ranking after the DB query returns.
    """

    # user profile ─ drives SubsidyMatchingService re-ranking
    age: int | None = Field(None, ge=0, le=150, description="사용자 나이")
    region: str | None = Field(None, description="거주 지역 (예: 서울, 경기)")
    income_level: IncomeLevel | None = Field(None, description="소득 수준")
    family_status: FamilyStatus | None = Field(None, description="가구 형태")
    employment_status: EmploymentStatus | None = Field(None, description="취업 상태")

    # query modifiers ─ applied at the DB layer
    keyword: str = Field("", description="검색 키워드")
    category_id: str | None = Field(None, description="카테고리 ID")
    page: int = Field(1, ge=1, description="페이지 번호 (1부터)")
    page_size: int = Field(20, ge=1, le=100, description="페이지당 결과 수")

    def to_domain(self) -> SearchFilter:
        """Convert to the domain SearchFilter value object.

        Returns:
            SearchFilter with all fields mapped from this DTO.
        """
        return SearchFilter(
            keyword=self.keyword,
            age=self.age,
            region=self.region,
            income_level=self.income_level,
            family_status=self.family_status,
            employment_status=self.employment_status,
            category_id=self.category_id,
            page=self.page,
            page_size=self.page_size,
        )


# ── Response items ─────────────────────────────────────────────────────────────

class SubsidyListItemResponse(BaseModel):
    """Compact subsidy representation used in list / search results."""

    id: str
    external_id: str | None
    slug: str | None
    name: str
    description: str
    ministry: str
    category: str
    target_audience: str
    benefit_amount: str
    application_url: str | None
    status: SubsidyStatus
    income_level: IncomeLevel | None
    family_status: FamilyStatus | None
    employment_status: EmploymentStatus | None
    is_active: bool
    start_date: date | None
    end_date: date | None


class SubsidyDetailResponse(SubsidyListItemResponse):
    """Full subsidy representation including eligibility and application details."""

    eligibility_criteria: str
    application_method: str
    source_url: str
    min_age: int | None
    max_age: int | None


# ── Response envelopes ─────────────────────────────────────────────────────────

class SearchSubsidiesResponse(BaseModel):
    """Paginated search result envelope."""

    items: list[SubsidyListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool


class SyncResponse(BaseModel):
    """Result of a subsidy synchronisation run."""

    synced_subsidies: int
    synced_categories: int
    total_api_pages: int
    elapsed_seconds: float
