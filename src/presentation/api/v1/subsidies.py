from typing import Annotated

from fastapi import APIRouter, Depends

from src.application.dto.subsidy_dto import (
    SearchSubsidiesRequest,
    SearchSubsidiesResponse,
    SubsidyDetailResponse,
)
from src.application.use_cases.get_subsidy_detail import GetSubsidyDetailUseCase
from src.application.use_cases.search_subsidies import SearchSubsidiesUseCase
from src.presentation.dependencies import get_detail_use_case, get_search_use_case

router = APIRouter(prefix="/subsidies", tags=["subsidies"])


@router.get("", response_model=SearchSubsidiesResponse)
async def search_subsidies(
    request: Annotated[SearchSubsidiesRequest, Depends()],
    use_case: Annotated[SearchSubsidiesUseCase, Depends(get_search_use_case)],
) -> SearchSubsidiesResponse:
    return await use_case.execute(request)


@router.get("/{subsidy_id}", response_model=SubsidyDetailResponse)
async def get_subsidy(
    subsidy_id: str,
    use_case: Annotated[GetSubsidyDetailUseCase, Depends(get_detail_use_case)],
) -> SubsidyDetailResponse:
    return await use_case.execute(subsidy_id)
