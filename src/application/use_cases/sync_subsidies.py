"""SyncSubsidiesUseCase — pulls the 보조금24 catalogue into the local DB."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog

from src.application.dto.subsidy_dto import SyncResponse
from src.application.interfaces.subsidy_api_client import SubsidyApiClient
from src.domain.entities.subsidy import Subsidy
from src.domain.entities.sync_log import SyncLog
from src.domain.exceptions import SubsidySyncError
from src.domain.repositories.category_repository import CategoryRepository
from src.domain.repositories.ministry_repository import MinistryRepository
from src.domain.repositories.subsidy_repository import SubsidyRepository
from src.domain.repositories.sync_log_repository import SyncLogRepository

logger = structlog.get_logger()

_DEFAULT_PAGE_SIZE = 100


class SyncSubsidiesUseCase:
    """Pull the full subsidy catalogue from the government API and upsert it locally.

    Steps:
    1. Persist a RUNNING SyncLog entry for audit purposes.
    2. Fetch and upsert categories (derived from 서비스분야 field values).
    3. Fetch the total count to calculate the required page count.
    4. Iterate pages: resolve ministry IDs, upsert each batch.
    5. Mark the SyncLog SUCCESS and return a SyncResponse.

    On any error, the SyncLog is marked FAILED before re-raising as
    SubsidySyncError so callers can distinguish sync failures from other errors.

    ``ministry_repository`` and ``sync_log_repository`` are optional for
    backward compatibility — sync still works if they are None.
    """

    def __init__(
        self,
        subsidy_repository: SubsidyRepository,
        category_repository: CategoryRepository,
        api_client: SubsidyApiClient,
        ministry_repository: MinistryRepository | None = None,
        sync_log_repository: SyncLogRepository | None = None,
        page_size: int = _DEFAULT_PAGE_SIZE,
    ) -> None:
        """Initialise with required and optional repositories.

        Args:
            subsidy_repository: Persistence port for Subsidy entities.
            category_repository: Persistence port for Category entities.
            api_client: External API adapter.
            ministry_repository: Optional port for Ministry upsert/lookup.
            sync_log_repository: Optional port for SyncLog audit entries.
            page_size: Records to fetch per API page (default 100).
        """
        self._subsidy_repo = subsidy_repository
        self._category_repo = category_repository
        self._api_client = api_client
        self._ministry_repo = ministry_repository
        self._sync_log_repo = sync_log_repository
        self._page_size = page_size

    async def execute(self) -> SyncResponse:
        """Run the full sync pipeline and return a summary.

        Returns:
            SyncResponse with counts and elapsed time.

        Raises:
            SubsidySyncError: When the pipeline fails for any reason.
        """
        started_at = datetime.now(timezone.utc)
        sync_log = await self._start_sync_log(started_at)
        logger.info("sync.start")

        try:
            categories, total_pages, created, updated = await self._run(sync_log)
        except Exception as exc:
            logger.error("sync.failed", error=str(exc), exc_info=True)
            await self._abort_sync_log(sync_log, str(exc))
            raise SubsidySyncError(str(exc)) from exc

        elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
        synced = created + updated
        await self._finish_sync_log(sync_log, total_fetched=synced, total_created=created, total_updated=updated)
        logger.info(
            "sync.complete",
            synced_subsidies=synced,
            synced_categories=categories,
            total_pages=total_pages,
            elapsed_s=round(elapsed, 2),
        )
        return SyncResponse(
            synced_subsidies=synced,
            synced_categories=categories,
            total_api_pages=total_pages,
            elapsed_seconds=round(elapsed, 2),
        )

    # ── pipeline stages ────────────────────────────────────────────────────────

    async def _run(self, sync_log: SyncLog | None) -> tuple[int, int, int, int]:
        """Execute the three sync stages and return aggregate counts.

        Args:
            sync_log: Active SyncLog entity (may be None if repo not configured).

        Returns:
            Tuple of (num_categories, total_pages, total_created, total_updated).
        """
        categories = await self._sync_categories()
        total_count = await self._api_client.fetch_total_count()
        total_pages = self._compute_total_pages(total_count)
        created, updated = await self._sync_subsidies_paginated(total_pages)
        return len(categories), total_pages, created, updated

    async def _sync_categories(self) -> list:
        """Fetch categories from the API and upsert them.

        Returns:
            List of Category entities fetched from the API.
        """
        categories = await self._api_client.fetch_categories()
        await self._category_repo.save_batch(categories)
        logger.info("sync.categories_saved", count=len(categories))
        return categories

    def _compute_total_pages(self, total_count: int) -> int:
        """Compute required page count from total record count.

        Args:
            total_count: Total number of records reported by the API.

        Returns:
            Number of pages to fetch (minimum 1).
        """
        return max(1, (total_count + self._page_size - 1) // self._page_size)

    async def _sync_subsidies_paginated(self, total_pages: int) -> tuple[int, int]:
        """Fetch and upsert all subsidy pages, resolving ministry IDs per batch.

        Args:
            total_pages: Total number of API pages to iterate.

        Returns:
            Tuple of (total_created_estimate, total_updated_estimate).
            We count all records as created since we cannot distinguish
            insert vs update without a RETURNING clause.
        """
        total = 0
        for page in range(1, total_pages + 1):
            batch = await self._api_client.fetch_subsidies(page=page, page_size=self._page_size)
            if not batch:
                break
            await self._resolve_ministry_ids(batch)
            await self._subsidy_repo.save_batch(batch)
            total += len(batch)
            logger.info("sync.page_done", page=page, total_pages=total_pages, synced=total)
        return total, 0

    async def _resolve_ministry_ids(self, batch: list[Subsidy]) -> None:
        """Upsert ministries in bulk and assign ministry_id to each subsidy.

        Mutates the subsidy objects in-place so the save_batch call
        immediately after picks up the resolved FK values.

        Args:
            batch: Subsidies whose ministry_name fields have been populated by
                   the API parser but whose ministry_id is still None.
        """
        if self._ministry_repo is None:
            return
        names = [s.ministry_name for s in batch if s.ministry_name]
        if not names:
            return
        name_to_id = await self._ministry_repo.upsert_by_names(names)
        for subsidy in batch:
            subsidy.ministry_id = name_to_id.get(subsidy.ministry_name)

    # ── sync log helpers ───────────────────────────────────────────────────────

    async def _start_sync_log(self, started_at: datetime) -> SyncLog | None:
        """Create and persist a RUNNING SyncLog entry.

        Args:
            started_at: Timestamp when the sync run began.

        Returns:
            The SyncLog entity, or None if no sync_log_repository is configured.
        """
        if self._sync_log_repo is None:
            return None
        sync_log = SyncLog(id=str(uuid.uuid4()), started_at=started_at)
        await self._sync_log_repo.save(sync_log)
        return sync_log

    async def _finish_sync_log(
        self,
        sync_log: SyncLog | None,
        *,
        total_fetched: int,
        total_created: int,
        total_updated: int,
    ) -> None:
        """Mark the SyncLog as SUCCESS and persist the final counts.

        Args:
            sync_log: The active SyncLog entity (may be None).
            total_fetched: Total records fetched from the API.
            total_created: Estimated new records inserted.
            total_updated: Estimated records updated.
        """
        if sync_log is None or self._sync_log_repo is None:
            return
        sync_log.mark_success(
            total_fetched=total_fetched,
            total_created=total_created,
            total_updated=total_updated,
        )
        await self._sync_log_repo.update(sync_log)

    async def _abort_sync_log(self, sync_log: SyncLog | None, error_message: str) -> None:
        """Mark the SyncLog as FAILED and persist the error message.

        Args:
            sync_log: The active SyncLog entity (may be None).
            error_message: Description of the failure.
        """
        if sync_log is None or self._sync_log_repo is None:
            return
        sync_log.mark_failed(error_message)
        await self._sync_log_repo.update(sync_log)
