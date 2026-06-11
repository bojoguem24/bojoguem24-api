"""SyncLog entity — records the outcome of a subsidy synchronisation run."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class SyncStatus(str, Enum):
    """Lifecycle status of a synchronisation run."""

    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


@dataclass
class SyncLog:
    """Immutable record of one subsidy synchronisation operation.

    Attributes:
        id: Unique identifier (UUID string).
        started_at: When the sync started (UTC).
        status: Current lifecycle status.
        finished_at: When the sync completed or failed (UTC).
        total_fetched: Total records fetched from the external API.
        total_created: New records inserted into the DB.
        total_updated: Existing records updated in the DB.
        error_message: Error details when status is FAILED.
        created_at: UTC timestamp of row creation.
    """

    id: str
    started_at: datetime
    status: SyncStatus = SyncStatus.RUNNING
    finished_at: datetime | None = None
    total_fetched: int = 0
    total_created: int = 0
    total_updated: int = 0
    error_message: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_complete(self) -> bool:
        """Return True if the sync run has finished (success or failure)."""
        return self.status in (SyncStatus.SUCCESS, SyncStatus.FAILED)

    def has_error(self) -> bool:
        """Return True if the sync run ended with an error."""
        return self.status == SyncStatus.FAILED

    def mark_success(
        self,
        *,
        total_fetched: int,
        total_created: int,
        total_updated: int,
    ) -> None:
        """Record a successful completion.

        Args:
            total_fetched: Total records pulled from the API.
            total_created: New rows written to the DB.
            total_updated: Existing rows updated in the DB.
        """
        self.status = SyncStatus.SUCCESS
        self.finished_at = datetime.now(timezone.utc)
        self.total_fetched = total_fetched
        self.total_created = total_created
        self.total_updated = total_updated

    def mark_failed(self, error_message: str) -> None:
        """Record a failure with an error description.

        Args:
            error_message: Human-readable description of the failure cause.
        """
        self.status = SyncStatus.FAILED
        self.finished_at = datetime.now(timezone.utc)
        self.error_message = error_message
