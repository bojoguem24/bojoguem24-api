"""Abstract repository interface for Ministry persistence."""
from abc import ABC, abstractmethod

from src.domain.entities.ministry import Ministry


class MinistryRepository(ABC):
    """Port (interface) for Ministry persistence operations."""

    @abstractmethod
    async def find_by_id(self, ministry_id: str) -> Ministry | None:
        """Find a ministry by its unique identifier.

        Args:
            ministry_id: UUID string of the ministry.

        Returns:
            The ministry, or None if not found.
        """
        ...

    @abstractmethod
    async def find_by_name(self, name: str) -> Ministry | None:
        """Find a ministry by its exact Korean name.

        Args:
            name: Exact ministry name (e.g. 보건복지부).

        Returns:
            The ministry, or None if not found.
        """
        ...

    @abstractmethod
    async def find_all(self) -> list[Ministry]:
        """Return all ministries ordered alphabetically by name."""
        ...

    @abstractmethod
    async def upsert_by_names(self, names: list[str]) -> dict[str, str]:
        """Insert new ministries by name, ignoring existing ones.

        Args:
            names: Ministry names to ensure exist in the DB.

        Returns:
            Mapping of ministry name → its database id for all supplied names.
        """
        ...

    @abstractmethod
    async def save(self, ministry: Ministry) -> None:
        """Persist a single ministry (insert or update).

        Args:
            ministry: The ministry entity to persist.
        """
        ...
