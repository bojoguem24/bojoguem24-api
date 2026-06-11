from abc import ABC, abstractmethod

from src.domain.entities.category import Category


class CategoryRepository(ABC):
    @abstractmethod
    async def find_by_id(self, category_id: str) -> Category | None: ...

    @abstractmethod
    async def find_by_slug(self, slug: str) -> Category | None: ...

    @abstractmethod
    async def find_all(self) -> list[Category]: ...

    @abstractmethod
    async def find_children(self, parent_id: str) -> list[Category]:
        """Return direct children of the given parent category."""
        ...

    @abstractmethod
    async def save(self, category: Category) -> None: ...

    @abstractmethod
    async def save_batch(self, categories: list[Category]) -> None: ...
