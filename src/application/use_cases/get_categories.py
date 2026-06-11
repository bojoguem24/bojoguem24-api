from src.application.dto.category_dto import CategoryResponse, CategoryTreeResponse
from src.domain.entities.category import Category
from src.domain.repositories.category_repository import CategoryRepository


def _build_tree(categories: list[Category]) -> list[CategoryResponse]:
    """
    Convert a flat category list into a forest of CategoryResponse nodes.

    Complexity: O(n) — single pass to build nodes dict, second pass to wire children.
    Orphaned children (parent_id references a non-existent id) are promoted to roots
    so they are never silently dropped.
    """
    nodes: dict[str, CategoryResponse] = {
        c.id: CategoryResponse(id=c.id, name=c.name, slug=c.slug, parent_id=c.parent_id)
        for c in categories
    }

    roots: list[CategoryResponse] = []
    for c in categories:
        node = nodes[c.id]
        if c.parent_id is None or c.parent_id not in nodes:
            roots.append(node)
        else:
            nodes[c.parent_id].children.append(node)

    return roots


class GetCategoriesUseCase:
    def __init__(self, category_repository: CategoryRepository) -> None:
        self._repo = category_repository

    async def execute(self) -> CategoryTreeResponse:
        categories = await self._repo.find_all()
        tree = _build_tree(categories)
        return CategoryTreeResponse(items=tree, total=len(categories))
