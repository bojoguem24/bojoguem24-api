"""Ministry entity — a government ministry or agency that administers subsidies."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Ministry:
    """A government ministry or agency that administers subsidies.

    Attributes:
        id: Unique identifier (UUID string).
        name: Official Korean ministry name (e.g. 보건복지부).
        code: Machine-readable short code (may be empty until populated).
        created_at: UTC timestamp of first insertion.
        updated_at: UTC timestamp of last update.
    """

    id: str
    name: str
    code: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_code_assigned(self) -> bool:
        """Return True if this ministry has a machine-readable code set."""
        return bool(self.code)
