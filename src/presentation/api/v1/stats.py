from typing import Annotated

from fastapi import APIRouter, Depends

from src.application.dto.stats_dto import StatsResponse
from src.application.use_cases.get_stats import GetStatsUseCase
from src.presentation.dependencies import get_stats_use_case

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("", response_model=StatsResponse)
async def get_stats(
    use_case: Annotated[GetStatsUseCase, Depends(get_stats_use_case)],
) -> StatsResponse:
    return await use_case.execute()
