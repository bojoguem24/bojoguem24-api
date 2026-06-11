"""SQLAlchemy implementation of RegionRepository."""
from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.domain.entities.region import Region
from src.domain.repositories.region_repository import RegionRepository
from src.infrastructure.persistence.models.region_model import RegionModel

logger = structlog.get_logger()


def _model_to_entity(m: RegionModel) -> Region:
    """Convert a RegionModel row to a Region domain entity.

    Args:
        m: The ORM model instance.

    Returns:
        Populated Region domain object.
    """
    return Region(
        id=m.id,
        name=m.name,
        code=m.code,
        parent_id=m.parent_id,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


class SqlAlchemyRegionRepository(RegionRepository):
    """PostgreSQL-backed RegionRepository."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialise with a session factory.

        Args:
            session_factory: AsyncSession factory from the database module.
        """
        self._session_factory = session_factory

    async def find_by_id(self, region_id: str) -> Region | None:
        """Find a region by its UUID.

        Args:
            region_id: UUID string of the region.

        Returns:
            The Region entity, or None if not found.
        """
        async with self._session_factory() as session:
            model = await session.get(RegionModel, region_id)
            return _model_to_entity(model) if model else None

    async def find_by_name(self, name: str) -> Region | None:
        """Find a region by exact Korean name.

        Args:
            name: Region name (e.g. 서울특별시).

        Returns:
            The Region entity, or None if not found.
        """
        async with self._session_factory() as session:
            stmt = select(RegionModel).where(RegionModel.name == name)
            model = (await session.execute(stmt)).scalar_one_or_none()
            return _model_to_entity(model) if model else None

    async def find_roots(self) -> list[Region]:
        """Return all top-level (province-level) regions ordered by name."""
        async with self._session_factory() as session:
            stmt = select(RegionModel).where(RegionModel.parent_id.is_(None)).order_by(RegionModel.name)
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]

    async def find_children(self, parent_id: str) -> list[Region]:
        """Return all direct child regions of the given parent.

        Args:
            parent_id: UUID of the parent region.

        Returns:
            List of child Region entities ordered by name.
        """
        async with self._session_factory() as session:
            stmt = (
                select(RegionModel)
                .where(RegionModel.parent_id == parent_id)
                .order_by(RegionModel.name)
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]

    async def find_all(self) -> list[Region]:
        """Return all regions ordered by name."""
        async with self._session_factory() as session:
            stmt = select(RegionModel).order_by(RegionModel.name)
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]

    async def save_batch(self, regions: list[Region]) -> None:
        """Upsert a batch of regions, skipping duplicates by id.

        Args:
            regions: List of Region entities to upsert.
        """
        if not regions:
            return
        rows = [
            {
                "id": r.id,
                "name": r.name,
                "code": r.code,
                "parent_id": r.parent_id,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
            for r in regions
        ]
        async with self._session_factory() as session:
            async with session.begin():
                stmt = (
                    pg_insert(RegionModel)
                    .values(rows)
                    .on_conflict_do_update(
                        index_elements=["id"],
                        set_={"name": pg_insert(RegionModel).excluded.name},
                    )
                )
                await session.execute(stmt)
        logger.info("region_repo.batch_saved", count=len(regions))
