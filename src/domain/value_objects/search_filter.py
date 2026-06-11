"""SearchFilter value object — immutable query descriptor for subsidy search."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

_MIN_PAGE = 1
_MIN_PAGE_SIZE = 1
_MAX_PAGE_SIZE = 100
_MIN_AGE = 0
_MAX_AGE = 150


class IncomeLevel(str, Enum):
    """User income level used for eligibility scoring and DB filtering."""

    LOW = "low"                    # 기초수급·차상위계층
    LOWER_MIDDLE = "lower_middle"  # 중위소득 50 % 이하
    MIDDLE = "middle"              # 중위소득 100 % 이하
    UPPER_MIDDLE = "upper_middle"  # 중위소득 150 % 이하
    HIGH = "high"                  # 소득 제한 없음


class FamilyStatus(str, Enum):
    """Household type used for eligibility scoring and DB filtering."""

    SINGLE = "single"                  # 1인 가구
    MARRIED = "married"                # 기혼 가구
    SINGLE_PARENT = "single_parent"    # 한부모 가족
    MULTI_CHILD = "multi_child"        # 다자녀 가구
    NEWLYWED = "newlywed"              # 신혼부부
    SENIOR_ALONE = "senior_alone"      # 독거노인


class EmploymentStatus(str, Enum):
    """Employment type used for eligibility scoring and DB filtering."""

    EMPLOYED = "employed"              # 재직자
    UNEMPLOYED = "unemployed"          # 실업자·구직자
    SELF_EMPLOYED = "self_employed"    # 자영업자·소상공인
    STUDENT = "student"                # 학생
    FREELANCE = "freelance"            # 프리랜서·특수형태근로


@dataclass(frozen=True)
class SearchFilter:
    """Immutable value object that encapsulates a subsidy search request.

    Carries both DB-level query modifiers (keyword, category_id, pagination)
    and user-profile fields that are consumed by SubsidyMatchingService for
    in-memory re-ranking.

    Attributes:
        age: User's age (0–150).
        region: Korean region name (e.g. 서울).
        income_level: User income tier.
        family_status: Household type.
        employment_status: Employment type.
        keyword: Free-text search term applied to name, description, criteria.
        category_id: Filter results to this category.
        page: 1-based page number.
        page_size: Records per page (1–100).
    """

    # User profile (drives SubsidyMatchingService scoring)
    age: int | None = None
    region: str | None = None
    income_level: IncomeLevel | None = None
    family_status: FamilyStatus | None = None
    employment_status: EmploymentStatus | None = None

    # Query modifiers (applied at DB layer)
    keyword: str = ""
    category_id: str | None = None
    page: int = _MIN_PAGE
    page_size: int = 20

    def __post_init__(self) -> None:
        """Validate field constraints after construction.

        Raises:
            ValueError: When page, page_size, or age are out of valid range.
        """
        if self.page < _MIN_PAGE:
            raise ValueError(f"page must be >= {_MIN_PAGE}")
        if not (_MIN_PAGE_SIZE <= self.page_size <= _MAX_PAGE_SIZE):
            raise ValueError(f"page_size must be between {_MIN_PAGE_SIZE} and {_MAX_PAGE_SIZE}")
        if self.age is not None and not (_MIN_AGE <= self.age <= _MAX_AGE):
            raise ValueError(f"age must be between {_MIN_AGE} and {_MAX_AGE}")

    @property
    def offset(self) -> int:
        """Return the zero-based row offset for SQL OFFSET clauses."""
        return (self.page - 1) * self.page_size

    def has_profile_filters(self) -> bool:
        """Return True when at least one user-profile dimension is specified.

        Profile fields trigger SubsidyMatchingService re-ranking and zero-score
        filtering on the current results page.
        """
        return any(
            v is not None
            for v in (self.age, self.region, self.income_level, self.family_status, self.employment_status)
        )
