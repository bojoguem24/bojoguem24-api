"""Region entity — an administrative region for subsidy eligibility filtering."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Region:
    """An administrative region (province or city-level) used for subsidy filtering.

    Regions are self-referential: provinces are roots (parent_id=None) and
    cities/districts are children of a province.

    Attributes:
        id: Unique identifier (UUID string).
        name: Korean region name (e.g. 서울특별시, 경기도).
        code: Short code (e.g. 11, 41) — unique when set.
        parent_id: ID of the parent province, or None for top-level regions.
        created_at: UTC timestamp of first insertion.
        updated_at: UTC timestamp of last update.
    """

    id: str
    name: str
    code: str | None = None
    parent_id: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_root(self) -> bool:
        """Return True if this is a top-level (province-level) region."""
        return self.parent_id is None

    def is_child_of(self, parent_id: str) -> bool:
        """Return True if this region directly belongs to the given parent.

        Args:
            parent_id: The parent region ID to check against.

        Returns:
            True when self.parent_id matches the supplied id.
        """
        return self.parent_id == parent_id
