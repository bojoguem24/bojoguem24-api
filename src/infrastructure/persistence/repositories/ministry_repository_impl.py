"""SQLAlchemy implementation of MinistryRepository."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.domain.entities.ministry import Ministry
from src.domain.repositories.ministry_repository import MinistryRepository
from src.infrastructure.persistence.models.ministry_model import MinistryModel

logger = structlog.get_logger()


def _model_to_entity(m: MinistryModel) -> Ministry:
    """Convert a MinistryModel row to a Ministry domain entity.

    Args:
        m: The ORM model instance.

    Returns:
        Populated Ministry domain object.
    """
    return Ministry(
        id=m.id,
        name=m.name,
        code=m.code,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


class SqlAlchemyMinistryRepository(MinistryRepository):
    """PostgreSQL-backed MinistryRepository."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialise with a session factory.

        Args:
            session_factory: AsyncSession factory from the database module.
        """
        self._session_factory = session_factory

    async def find_by_id(self, ministry_id: str) -> Ministry | None:
        """Find a ministry by its UUID.

        Args:
            ministry_id: UUID string of the ministry.

        Returns:
            The Ministry entity, or None if not found.
        """
        async with self._session_factory() as session:
            model = await session.get(MinistryModel, ministry_id)
            return _model_to_entity(model) if model else None

    async def find_by_name(self, name: str) -> Ministry | None:
        """Find a ministry by its exact Korean name.

        Args:
            name: Ministry name to look up (e.g. 보건복지부).

        Returns:
            The Ministry entity, or None if not found.
        """
        async with self._session_factory() as session:
            stmt = select(MinistryModel).where(MinistryModel.name == name)
            model = (await session.execute(stmt)).scalar_one_or_none()
            return _model_to_entity(model) if model else None

    async def find_all(self) -> list[Ministry]:
        """Return all ministry entities ordered by name."""
        async with self._session_factory() as session:
            stmt = select(MinistryModel).order_by(MinistryModel.name)
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]

    async def upsert_by_names(self, names: list[str]) -> dict[str, str]:
        """Ensure all named ministries exist, returning a name→id mapping.

        Uses INSERT … ON CONFLICT (name) DO UPDATE to upsert in one round-trip.
        Ministry IDs are stable UUIDs derived from the name.

        Args:
            names: List of ministry names to upsert (duplicates are ignored).

        Returns:
            Dict mapping each unique name to its ministry UUID.
        """
        unique_names = list(dict.fromkeys(n for n in names if n))
        if not unique_names:
            return {}

        now = datetime.now(timezone.utc)
        rows = [
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, name)),
                "name": name,
                "created_at": now,
                "updated_at": now,
            }
            for name in unique_names
        ]

        async with self._session_factory() as session:
            async with session.begin():
                stmt = (
                    pg_insert(MinistryModel)
                    .values(rows)
                    .on_conflict_do_update(
                        index_elements=["name"],
                        set_={"updated_at": now},
                    )
                    .returning(MinistryModel.id, MinistryModel.name)
                )
                result = await session.execute(stmt)
                return {row.name: row.id for row in result.fetchall()}

    async def save(self, ministry: Ministry) -> None:
        """Insert or update a single ministry record.

        Args:
            ministry: The Ministry entity to persist.
        """
        async with self._session_factory() as session:
            async with session.begin():
                await session.merge(
                    MinistryModel(
                        id=ministry.id,
                        name=ministry.name,
                        code=ministry.code,
                        created_at=ministry.created_at,
                        updated_at=ministry.updated_at,
                    )
                )
        logger.info("ministry_repo.saved", ministry_id=ministry.id, name=ministry.name)
