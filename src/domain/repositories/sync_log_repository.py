"""Abstract repository interface for SyncLog persistence."""
from abc import ABC, abstractmethod

from src.domain.entities.sync_log import SyncLog

_DEFAULT_RECENT_LIMIT = 10


class SyncLogRepository(ABC):
    """Port (interface) for SyncLog persistence operations."""

    @abstractmethod
    async def save(self, sync_log: SyncLog) -> None:
        """Insert a new sync log entry.

        Args:
            sync_log: The sync log to persist.
        """
        ...

    @abstractmethod
    async def update(self, sync_log: SyncLog) -> None:
        """Update an existing sync log entry (status, counts, timestamps).

        Args:
            sync_log: The sync log with updated fields.
        """
        ...

    @abstractmethod
    async def find_latest(self, limit: int = _DEFAULT_RECENT_LIMIT) -> list[SyncLog]:
        """Return the most recent sync logs ordered by started_at DESC.

        Args:
            limit: Maximum number of records to return.

        Returns:
            List of sync log entries, newest first.
        """
        ...
