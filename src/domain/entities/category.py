"""Category entity — service domain classification for subsidies."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Category:
    """A service-domain category used to classify subsidies.

    Categories form an optional two-level hierarchy (root → leaf).
    The slug field enables URL-safe navigation.

    Attributes:
        id: Unique identifier (MD5 of the category name, first 16 hex chars).
        name: Korean category name (e.g. 보육·교육).
        slug: URL-safe version of the name (e.g. 보육-교육).
        parent_id: ID of the parent category, or None for root categories.
    """

    id: str
    name: str
    slug: str
    parent_id: str | None = None

    def is_root(self) -> bool:
        """Return True if this category has no parent (top-level)."""
        return self.parent_id is None

    def is_child_of(self, parent_id: str) -> bool:
        """Return True if this category directly belongs to the given parent.

        Args:
            parent_id: The parent category ID to check against.

        Returns:
            True when self.parent_id equals the supplied id.
        """
        return self.parent_id == parent_id

    def build_full_path(self, ancestors: list[Category]) -> str:
        """Build a display path from a list of ancestor categories.

        Args:
            ancestors: Ancestor categories ordered from root to direct parent.

        Returns:
            Slash-separated path string, e.g. '복지 > 보육·교육 > 양육지원'.
        """
        parts = [a.name for a in ancestors] + [self.name]
        return " > ".join(parts)
