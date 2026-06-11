"""SearchSubsidiesUseCase — two-phase DB query + in-memory re-ranking."""
from __future__ import annotations

import structlog

from src.application.dto.subsidy_dto import (
    SearchSubsidiesRequest,
    SearchSubsidiesResponse,
    SubsidyListItemResponse,
)
from src.domain.entities.subsidy import Subsidy
from src.domain.exceptions import InvalidSearchFilterError
from src.domain.repositories.subsidy_repository import SubsidyRepository
from src.domain.services.subsidy_matching_service import SubsidyMatchingService

logger = structlog.get_logger()


def _to_list_item(s: Subsidy) -> SubsidyListItemResponse:
    """Map a Subsidy domain entity to the compact list-item DTO.

    Args:
        s: The Subsidy entity to convert.

    Returns:
        Populated SubsidyListItemResponse.
    """
    return SubsidyListItemResponse(
        id=s.id,
        external_id=s.external_id,
        slug=s.slug,
        name=s.name,
        description=s.description,
        ministry=s.ministry_name,
        category=s.category,
        target_audience=s.target_audience,
        benefit_amount=s.benefit_amount,
        application_url=s.application_url,
        status=s.status,
        income_level=s.income_level,
        family_status=s.family_status,
        employment_status=s.employment_status,
        is_active=s.is_active(),
        start_date=s.start_date,
        end_date=s.end_date,
    )


class SearchSubsidiesUseCase:
    """Two-phase subsidy search.

    Phase 1 — DB (SubsidyRepository.search):
        Filters by keyword / category_id and paginates.
        Returns one page of results and the total match count.

    Phase 2 — Domain (SubsidyMatchingService.match):
        Applied only when user-profile fields are present (age, region, …).
        Re-ranks the current page by eligibility-text relevance score.
        Zero-score items are excluded from this page; ``total`` still reflects
        the DB count so pagination navigation remains consistent.
    """

    def __init__(
        self,
        subsidy_repository: SubsidyRepository,
        matching_service: SubsidyMatchingService,
    ) -> None:
        """Initialise with required collaborators.

        Args:
            subsidy_repository: Persistence port for subsidy queries.
            matching_service: Domain service for eligibility scoring.
        """
        self._repo = subsidy_repository
        self._matching = matching_service

    async def execute(self, request: SearchSubsidiesRequest) -> SearchSubsidiesResponse:
        """Run the two-phase search and return a paginated response.

        Args:
            request: Validated search request DTO from the API layer.

        Returns:
            SearchSubsidiesResponse with items, total, and pagination metadata.

        Raises:
            InvalidSearchFilterError: When the request fails domain validation.
        """
        try:
            search_filter = request.to_domain()
        except ValueError as exc:
            raise InvalidSearchFilterError(str(exc)) from exc

        subsidies, total = await self._repo.search(search_filter)

        if search_filter.has_profile_filters() and subsidies:
            subsidies = self._matching.match(subsidies, search_filter)

        total_pages = max(1, (total + search_filter.page_size - 1) // search_filter.page_size)

        logger.debug(
            "search_subsidies.done",
            keyword=search_filter.keyword,
            total=total,
            page=search_filter.page,
            has_profile=search_filter.has_profile_filters(),
            result_count=len(subsidies),
        )

        return SearchSubsidiesResponse(
            items=[_to_list_item(s) for s in subsidies],
            total=total,
            page=search_filter.page,
            page_size=search_filter.page_size,
            total_pages=total_pages,
            has_next=search_filter.page < total_pages,
            has_prev=search_filter.page > 1,
        )
