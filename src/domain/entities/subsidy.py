"""Subsidy aggregate root — core business entity of the bojoguem24 domain."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum

from src.domain.value_objects.search_filter import EmploymentStatus, FamilyStatus, IncomeLevel


class SubsidyStatus(str, Enum):
    """Lifecycle status of a subsidy record."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    DRAFT = "draft"


@dataclass
class Subsidy:
    """Aggregate root representing a government subsidy programme.

    Core fields mirror the 보조금24 Open API schema.  Structured eligibility
    columns (income_level, family_status, employment_status) are populated
    during sync and enable fast DB-level filtering alongside text scoring.

    Attributes:
        id: Stable UUID derived from the API's 서비스ID.
        external_id: Raw 서비스ID from the 보조금24 API.
        slug: URL-safe identifier derived from the subsidy name.
        name: Official subsidy name (서비스명).
        description: Purpose summary (서비스목적요약).
        ministry_id: FK to the ministries table (resolved during sync).
        ministry_name: Denormalised ministry name for display.
        category: Service domain (서비스분야), maps to categories.slug.
        target_audience: Eligible population description.
        eligibility_criteria: Selection criteria text.
        benefit_amount: Benefit description or amount.
        application_method: How to apply.
        application_url: Direct application URL when available.
        status: Lifecycle status (active / inactive / draft).
        source_url: Link to the official detail page.
        raw_data: Original API response preserved for auditability.
        start_date: First day subsidies can be applied for.
        end_date: Last day subsidies can be applied for.
        min_age: Minimum applicant age (structured, nullable).
        max_age: Maximum applicant age (structured, nullable).
        income_level: Structured income eligibility.
        family_status: Structured family-type eligibility.
        employment_status: Structured employment-type eligibility.
        region_ids: IDs of regions this subsidy targets (from subsidy_regions).
        is_deleted: Soft-delete flag.
        view_count: Number of times the detail page was viewed.
    """

    # Identity
    id: str
    external_id: str | None = None
    slug: str | None = None

    # Core info
    name: str = ""
    description: str = ""
    ministry_id: str | None = None
    ministry_name: str = ""
    category: str = ""
    target_audience: str = ""
    eligibility_criteria: str = ""
    benefit_amount: str = ""
    application_method: str = ""
    application_url: str | None = None

    # Status & dates
    status: SubsidyStatus = SubsidyStatus.ACTIVE
    source_url: str = ""
    start_date: date | None = None
    end_date: date | None = None

    # Structured eligibility (populated after 3NF sync)
    min_age: int | None = None
    max_age: int | None = None
    income_level: IncomeLevel | None = None
    family_status: FamilyStatus | None = None
    employment_status: EmploymentStatus | None = None

    # Relations
    region_ids: list[str] = field(default_factory=list)

    # Metadata
    raw_data: dict = field(default_factory=dict)
    is_deleted: bool = False
    view_count: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # ── domain logic ──────────────────────────────────────────────────────────

    def is_active(self) -> bool:
        """Return True when not deleted, status is ACTIVE, and date window is open."""
        if self.is_deleted:
            return False
        if self.status != SubsidyStatus.ACTIVE:
            return False
        return self.is_open_at(date.today())

    def is_open_at(self, check_date: date) -> bool:
        """Return True when check_date falls within the application window.

        A None boundary is treated as open-ended (no restriction on that side).

        Args:
            check_date: The date to test against the application window.

        Returns:
            True if check_date is within [start_date, end_date].
        """
        if self.start_date and check_date < self.start_date:
            return False
        if self.end_date and check_date > self.end_date:
            return False
        return True

    def has_region(self, region_id: str) -> bool:
        """Return True if this subsidy targets the given region.

        Args:
            region_id: UUID string of the region to check.

        Returns:
            True when region_id is in the subsidy's region_ids list.
        """
        return region_id in self.region_ids

    def mark_inactive(self) -> None:
        """Transition status to INACTIVE and record the update time."""
        self.status = SubsidyStatus.INACTIVE
        self.updated_at = datetime.now(timezone.utc)

    def mark_active(self) -> None:
        """Transition status to ACTIVE and record the update time."""
        self.status = SubsidyStatus.ACTIVE
        self.updated_at = datetime.now(timezone.utc)

    def soft_delete(self) -> None:
        """Mark this subsidy as deleted without removing the DB row."""
        self.is_deleted = True
        self.updated_at = datetime.now(timezone.utc)
