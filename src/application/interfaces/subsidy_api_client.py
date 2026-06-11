from abc import ABC, abstractmethod

from src.domain.entities.category import Category
from src.domain.entities.subsidy import Subsidy


class SubsidyApiClient(ABC):
    @abstractmethod
    async def fetch_subsidies(self, page: int = 1, page_size: int = 100) -> list[Subsidy]: ...

    @abstractmethod
    async def fetch_categories(self) -> list[Category]: ...

    @abstractmethod
    async def fetch_total_count(self) -> int: ...
