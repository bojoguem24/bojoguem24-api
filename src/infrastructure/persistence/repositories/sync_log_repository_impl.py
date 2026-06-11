"""SQLAlchemy implementation of SyncLogRepository."""
from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.domain.entities.sync_log import SyncLog, SyncStatus
from src.domain.repositories.sync_log_repository import SyncLogRepository
from src.infrastructure.persistence.models.sync_log_model import SyncLogModel

logger = structlog.get_logger()

_DEFAULT_RECENT_LIMIT = 10


def _model_to_entity(m: SyncLogModel) -> SyncLog:
    """Convert a SyncLogModel row to a SyncLog domain entity.

    Args:
        m: The ORM model instance.

    Returns:
        Populated SyncLog domain object.
    """
    return SyncLog(
        id=m.id,
        status=SyncStatus(m.status),
        started_at=m.started_at,
        finished_at=m.finished_at,
        total_fetched=m.total_fetched,
        total_created=m.total_created,
        total_updated=m.total_updated,
        error_message=m.error_message,
        created_at=m.created_at,
    )


class SqlAlchemySyncLogRepository(SyncLogRepository):
    """PostgreSQL-backed SyncLogRepository."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialise with a session factory.

        Args:
            session_factory: AsyncSession factory from the database module.
        """
        self._session_factory = session_factory

    async def save(self, sync_log: SyncLog) -> None:
        """Insert a new sync log entry.

        Args:
            sync_log: The SyncLog entity to persist.
        """
        async with self._session_factory() as session:
            async with session.begin():
                model = SyncLogModel(
                    id=sync_log.id,
                    status=sync_log.status.value,
                    started_at=sync_log.started_at,
                    finished_at=sync_log.finished_at,
                    total_fetched=sync_log.total_fetched,
                    total_created=sync_log.total_created,
                    total_updated=sync_log.total_updated,
                    error_message=sync_log.error_message,
                    created_at=sync_log.created_at,
                )
                session.add(model)
        logger.debug("sync_log_repo.saved", sync_log_id=sync_log.id)

    async def update(self, sync_log: SyncLog) -> None:
        """Update an existing sync log entry (status, counts, timestamps).

        Args:
            sync_log: The SyncLog with updated fields.
        """
        async with self._session_factory() as session:
            async with session.begin():
                model = await session.get(SyncLogModel, sync_log.id)
                if model is None:
                    logger.warning("sync_log_repo.update.not_found", sync_log_id=sync_log.id)
                    return
                model.status = sync_log.status.value
                model.finished_at = sync_log.finished_at
                model.total_fetched = sync_log.total_fetched
                model.total_created = sync_log.total_created
                model.total_updated = sync_log.total_updated
                model.error_message = sync_log.error_message
        logger.debug("sync_log_repo.updated", sync_log_id=sync_log.id, status=sync_log.status.value)

    async def find_latest(self, limit: int = _DEFAULT_RECENT_LIMIT) -> list[SyncLog]:
        """Return the most recent sync logs ordered by started_at DESC.

        Args:
            limit: Maximum number of records to return.

        Returns:
            List of SyncLog entities, newest first.
        """
        async with self._session_factory() as session:
            stmt = (
                select(SyncLogModel)
                .order_by(SyncLogModel.started_at.desc())
                .limit(limit)
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]
