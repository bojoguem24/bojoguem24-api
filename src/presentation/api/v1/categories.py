from typing import Annotated

from fastapi import APIRouter, Depends

from src.application.dto.category_dto import CategoryTreeResponse
from src.application.use_cases.get_categories import GetCategoriesUseCase
from src.presentation.dependencies import get_categories_use_case

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=CategoryTreeResponse)
async def get_categories(
    use_case: Annotated[GetCategoriesUseCase, Depends(get_categories_use_case)],
) -> CategoryTreeResponse:
    return await use_case.execute()
