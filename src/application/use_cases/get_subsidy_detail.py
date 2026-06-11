"""GetSubsidyDetailUseCase — fetch a single subsidy by ID."""
from __future__ import annotations

from src.application.dto.subsidy_dto import SubsidyDetailResponse
from src.domain.exceptions import SubsidyNotFoundError
from src.domain.repositories.subsidy_repository import SubsidyRepository


class GetSubsidyDetailUseCase:
    """Retrieve the full detail record for a single subsidy.

    Attributes:
        _repo: Repository used to fetch the subsidy by its UUID.
    """

    def __init__(self, subsidy_repository: SubsidyRepository) -> None:
        """Initialise with a subsidy repository.

        Args:
            subsidy_repository: Persistence port for subsidy lookups.
        """
        self._repo = subsidy_repository

    async def execute(self, subsidy_id: str) -> SubsidyDetailResponse:
        """Fetch a subsidy and return its full detail DTO.

        Args:
            subsidy_id: UUID string of the requested subsidy.

        Returns:
            SubsidyDetailResponse with all subsidy fields populated.

        Raises:
            SubsidyNotFoundError: When no subsidy with that ID exists.
        """
        subsidy = await self._repo.find_by_id(subsidy_id)
        if subsidy is None:
            raise SubsidyNotFoundError(subsidy_id)

        return SubsidyDetailResponse(
            id=subsidy.id,
            external_id=subsidy.external_id,
            slug=subsidy.slug,
            name=subsidy.name,
            description=subsidy.description,
            ministry=subsidy.ministry_name,
            category=subsidy.category,
            target_audience=subsidy.target_audience,
            benefit_amount=subsidy.benefit_amount,
            application_url=subsidy.application_url,
            status=subsidy.status,
            income_level=subsidy.income_level,
            family_status=subsidy.family_status,
            employment_status=subsidy.employment_status,
            is_active=subsidy.is_active(),
            start_date=subsidy.start_date,
            end_date=subsidy.end_date,
            eligibility_criteria=subsidy.eligibility_criteria,
            application_method=subsidy.application_method,
            source_url=subsidy.source_url,
            min_age=subsidy.min_age,
            max_age=subsidy.max_age,
        )
