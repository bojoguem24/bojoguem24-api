"""Category-related response DTOs (no request DTO needed — no query params)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class CategoryResponse(BaseModel):
    """
    Single category node.  The `children` list is populated only when the
    full tree is returned (GetCategoriesUseCase).
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    parent_id: str | None = None
    children: list[CategoryResponse] = []


# Required because CategoryResponse references itself
CategoryResponse.model_rebuild()


class CategoryTreeResponse(BaseModel):
    """
    Root-level categories with nested children.

    `total` counts all categories (root + children) for client bookkeeping.
    """

    items: list[CategoryResponse]
    total: int
