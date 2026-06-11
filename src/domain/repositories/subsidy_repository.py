from abc import ABC, abstractmethod
from datetime import date

from src.domain.entities.subsidy import Subsidy, SubsidyStatus
from src.domain.value_objects.search_filter import SearchFilter


class SubsidyRepository(ABC):
    @abstractmethod
    async def find_by_id(self, subsidy_id: str) -> Subsidy | None: ...

    @abstractmethod
    async def search(self, search_filter: SearchFilter) -> tuple[list[Subsidy], int]:
        """Return (page of results, total matching count)."""
        ...

    @abstractmethod
    async def find_by_status(self, status: SubsidyStatus) -> list[Subsidy]: ...

    @abstractmethod
    async def find_expiring_between(self, start: date, end: date) -> list[Subsidy]:
        """Return subsidies whose end_date falls within [start, end]."""
        ...

    @abstractmethod
    async def save(self, subsidy: Subsidy) -> None: ...

    @abstractmethod
    async def save_batch(self, subsidies: list[Subsidy]) -> None: ...

    @abstractmethod
    async def delete(self, subsidy_id: str) -> None: ...

    @abstractmethod
    async def count(self) -> int: ...

    @abstractmethod
    async def count_by_status(self, status: SubsidyStatus) -> int: ...
