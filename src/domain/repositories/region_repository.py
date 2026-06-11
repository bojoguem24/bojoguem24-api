"""Abstract repository interface for Region persistence."""
from abc import ABC, abstractmethod

from src.domain.entities.region import Region


class RegionRepository(ABC):
    """Port (interface) for Region persistence operations."""

    @abstractmethod
    async def find_by_id(self, region_id: str) -> Region | None:
        """Find a region by its unique identifier.

        Args:
            region_id: UUID string of the region.

        Returns:
            The region, or None if not found.
        """
        ...

    @abstractmethod
    async def find_by_name(self, name: str) -> Region | None:
        """Find a region by its exact Korean name.

        Args:
            name: Exact region name (e.g. 서울특별시).

        Returns:
            The region, or None if not found.
        """
        ...

    @abstractmethod
    async def find_roots(self) -> list[Region]:
        """Return all top-level (province-level) regions."""
        ...

    @abstractmethod
    async def find_children(self, parent_id: str) -> list[Region]:
        """Return all direct child regions of the given parent.

        Args:
            parent_id: UUID string of the parent region.

        Returns:
            List of child regions (may be empty).
        """
        ...

    @abstractmethod
    async def find_all(self) -> list[Region]:
        """Return all regions ordered by name."""
        ...

    @abstractmethod
    async def save_batch(self, regions: list[Region]) -> None:
        """Upsert a batch of regions.

        Args:
            regions: Regions to insert or update.
        """
        ...
