from __future__ import annotations

import asyncio

from src.application.dto.stats_dto import StatsResponse
from src.domain.entities.subsidy import SubsidyStatus
from src.domain.repositories.category_repository import CategoryRepository
from src.domain.repositories.subsidy_repository import SubsidyRepository


class GetStatsUseCase:
    def __init__(
        self,
        subsidy_repository: SubsidyRepository,
        category_repository: CategoryRepository,
    ) -> None:
        self._subsidy_repo = subsidy_repository
        self._category_repo = category_repository

    async def execute(self) -> StatsResponse:
        total, active, inactive, draft, categories = await asyncio.gather(
            self._subsidy_repo.count(),
            self._subsidy_repo.count_by_status(SubsidyStatus.ACTIVE),
            self._subsidy_repo.count_by_status(SubsidyStatus.INACTIVE),
            self._subsidy_repo.count_by_status(SubsidyStatus.DRAFT),
            self._category_repo.find_all(),
        )
        return StatsResponse(
            total_subsidies=total,
            active_subsidies=active,
            inactive_subsidies=inactive,
            draft_subsidies=draft,
            total_categories=len(categories),
        )
