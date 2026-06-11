"""SQLAlchemy implementation of SubsidyRepository (3NF schema)."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from typing import Any

import structlog
from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.domain.entities.subsidy import Subsidy, SubsidyStatus
from src.domain.repositories.subsidy_repository import SubsidyRepository
from src.domain.value_objects.search_filter import EmploymentStatus, FamilyStatus, IncomeLevel, SearchFilter
from src.infrastructure.cache.redis_cache import RedisCache
from src.infrastructure.persistence.models.subsidy_model import SubsidyModel

logger = structlog.get_logger()

_CACHE_KEY_PREFIX = "subsidies:search:"


# ── serialisation helpers ──────────────────────────────────────────────────────

def _make_cache_key(sf: SearchFilter) -> str:
    """Compute a deterministic cache key from all SearchFilter fields.

    Args:
        sf: The search filter to hash.

    Returns:
        Redis key string with the prefix and a 16-char SHA-256 hex digest.
    """
    parts = {
        "kw": sf.keyword,
        "age": sf.age,
        "region": sf.region,
        "income": sf.income_level.value if sf.income_level else None,
        "family": sf.family_status.value if sf.family_status else None,
        "employment": sf.employment_status.value if sf.employment_status else None,
        "cat": sf.category_id,
        "p": sf.page,
        "ps": sf.page_size,
    }
    digest = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16]
    return f"{_CACHE_KEY_PREFIX}{digest}"


def _model_to_entity(m: SubsidyModel) -> Subsidy:
    """Convert an ORM model row to a domain Subsidy entity.

    Args:
        m: The SQLAlchemy SubsidyModel instance (ministry_obj joined).

    Returns:
        A fully populated Subsidy domain object.
    """
    return Subsidy(
        id=m.id,
        external_id=m.external_id,
        slug=m.slug,
        name=m.name,
        description=m.description,
        ministry_id=m.ministry_id,
        ministry_name=m.ministry_obj.name if m.ministry_obj else "",
        category=m.category,
        target_audience=m.target_audience,
        eligibility_criteria=m.eligibility_criteria,
        benefit_amount=m.benefit_amount,
        application_method=m.application_method,
        application_url=m.application_url,
        status=SubsidyStatus(m.status),
        source_url=m.source_url,
        raw_data=m.raw_data,
        start_date=m.start_date,
        end_date=m.end_date,
        min_age=m.min_age,
        max_age=m.max_age,
        income_level=IncomeLevel(m.income_level) if m.income_level else None,
        family_status=FamilyStatus(m.family_status) if m.family_status else None,
        employment_status=EmploymentStatus(m.employment_status) if m.employment_status else None,
        is_deleted=m.is_deleted,
        view_count=m.view_count,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _entity_to_row(s: Subsidy) -> dict[str, Any]:
    """Convert a domain Subsidy entity to a flat dict for DB insertion.

    Args:
        s: The Subsidy domain object.

    Returns:
        Dict mapping column names to values (excludes relationship objects).
    """
    return {
        "id": s.id,
        "external_id": s.external_id,
        "slug": s.slug,
        "name": s.name,
        "description": s.description,
        "ministry_id": s.ministry_id,
        "category": s.category,
        "target_audience": s.target_audience,
        "eligibility_criteria": s.eligibility_criteria,
        "benefit_amount": s.benefit_amount,
        "application_method": s.application_method,
        "application_url": s.application_url,
        "source_url": s.source_url,
        "status": s.status.value,
        "is_deleted": s.is_deleted,
        "view_count": s.view_count,
        "start_date": s.start_date,
        "end_date": s.end_date,
        "min_age": s.min_age,
        "max_age": s.max_age,
        "income_level": s.income_level.value if s.income_level else None,
        "family_status": s.family_status.value if s.family_status else None,
        "employment_status": s.employment_status.value if s.employment_status else None,
        "raw_data": s.raw_data,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _entity_to_cache_dict(s: Subsidy) -> dict[str, Any]:
    """Serialise a Subsidy entity to a JSON-safe dict for Redis caching.

    Args:
        s: The Subsidy domain object.

    Returns:
        Dict with all scalar fields; dates/datetimes as ISO strings.
    """
    return {
        "id": s.id,
        "external_id": s.external_id,
        "slug": s.slug,
        "name": s.name,
        "description": s.description,
        "ministry_id": s.ministry_id,
        "ministry_name": s.ministry_name,
        "category": s.category,
        "target_audience": s.target_audience,
        "eligibility_criteria": s.eligibility_criteria,
        "benefit_amount": s.benefit_amount,
        "application_method": s.application_method,
        "application_url": s.application_url,
        "source_url": s.source_url,
        "status": s.status.value,
        "is_deleted": s.is_deleted,
        "view_count": s.view_count,
        "start_date": s.start_date.isoformat() if s.start_date else None,
        "end_date": s.end_date.isoformat() if s.end_date else None,
        "min_age": s.min_age,
        "max_age": s.max_age,
        "income_level": s.income_level.value if s.income_level else None,
        "family_status": s.family_status.value if s.family_status else None,
        "employment_status": s.employment_status.value if s.employment_status else None,
        "raw_data": s.raw_data,
        "created_at": s.created_at.isoformat(),
        "updated_at": s.updated_at.isoformat(),
    }


def _cache_dict_to_entity(d: dict[str, Any]) -> Subsidy:
    """Deserialise a cached dict back into a Subsidy domain entity.

    Args:
        d: Dict previously produced by _entity_to_cache_dict().

    Returns:
        Reconstructed Subsidy domain object.
    """
    return Subsidy(
        id=d["id"],
        external_id=d.get("external_id"),
        slug=d.get("slug"),
        name=d["name"],
        description=d["description"],
        ministry_id=d.get("ministry_id"),
        ministry_name=d.get("ministry_name", ""),
        category=d["category"],
        target_audience=d["target_audience"],
        eligibility_criteria=d["eligibility_criteria"],
        benefit_amount=d["benefit_amount"],
        application_method=d["application_method"],
        application_url=d.get("application_url"),
        source_url=d["source_url"],
        status=SubsidyStatus(d["status"]),
        is_deleted=d.get("is_deleted", False),
        view_count=d.get("view_count", 0),
        start_date=date.fromisoformat(d["start_date"]) if d.get("start_date") else None,
        end_date=date.fromisoformat(d["end_date"]) if d.get("end_date") else None,
        min_age=d.get("min_age"),
        max_age=d.get("max_age"),
        income_level=IncomeLevel(d["income_level"]) if d.get("income_level") else None,
        family_status=FamilyStatus(d["family_status"]) if d.get("family_status") else None,
        employment_status=EmploymentStatus(d["employment_status"]) if d.get("employment_status") else None,
        raw_data=d["raw_data"],
        created_at=datetime.fromisoformat(d["created_at"]),
        updated_at=datetime.fromisoformat(d["updated_at"]),
    )


# ── repository ─────────────────────────────────────────────────────────────────

class SqlAlchemySubsidyRepository(SubsidyRepository):
    """PostgreSQL-backed SubsidyRepository with optional Redis read-through cache."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        cache: RedisCache | None = None,
        cache_ttl: int = 3600,
    ) -> None:
        """Initialise with a session factory and optional cache.

        Args:
            session_factory: AsyncSession factory from database module.
            cache: Redis cache instance, or None to disable caching.
            cache_ttl: Cache entry TTL in seconds.
        """
        self._session_factory = session_factory
        self._cache = cache
        self._cache_ttl = cache_ttl

    # ── reads ──────────────────────────────────────────────────────────────────

    async def find_by_id(self, subsidy_id: str) -> Subsidy | None:
        """Fetch a single subsidy by primary key.

        Args:
            subsidy_id: UUID string of the subsidy.

        Returns:
            The Subsidy entity, or None if not found.
        """
        async with self._session_factory() as session:
            model = await session.get(SubsidyModel, subsidy_id)
            return _model_to_entity(model) if model else None

    async def search(self, search_filter: SearchFilter) -> tuple[list[Subsidy], int]:
        """Search subsidies with optional Redis read-through caching.

        Args:
            search_filter: Pagination, keyword, and profile filters.

        Returns:
            Tuple of (results page, total matching count).
        """
        cache_key = _make_cache_key(search_filter)

        if self._cache:
            cached = await self._cache.get(cache_key)
            if cached is not None:
                logger.debug("cache.hit", key=cache_key)
                items = [_cache_dict_to_entity(d) for d in cached["items"]]
                return items, cached["total"]

        result = await self._db_search(search_filter)

        if self._cache:
            payload = {
                "items": [_entity_to_cache_dict(s) for s in result[0]],
                "total": result[1],
            }
            await self._cache.set(cache_key, payload, ttl=self._cache_ttl)

        return result

    async def find_by_status(self, status: SubsidyStatus) -> list[Subsidy]:
        """Fetch all subsidies with the given status.

        Args:
            status: The lifecycle status to filter by.

        Returns:
            List of matching Subsidy entities.
        """
        async with self._session_factory() as session:
            stmt = select(SubsidyModel).where(
                SubsidyModel.status == status.value,
                SubsidyModel.is_deleted.is_(False),
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]

    async def find_expiring_between(self, start: date, end: date) -> list[Subsidy]:
        """Fetch subsidies whose end_date falls within [start, end].

        Args:
            start: Lower bound date (inclusive).
            end: Upper bound date (inclusive).

        Returns:
            List of subsidies expiring in the given window.
        """
        async with self._session_factory() as session:
            stmt = select(SubsidyModel).where(
                and_(
                    SubsidyModel.end_date >= start,
                    SubsidyModel.end_date <= end,
                    SubsidyModel.is_deleted.is_(False),
                )
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows]

    async def count(self) -> int:
        """Return the total number of non-deleted subsidy rows."""
        async with self._session_factory() as session:
            result = await session.execute(
                select(func.count()).select_from(SubsidyModel).where(SubsidyModel.is_deleted.is_(False))
            )
            return result.scalar_one()

    async def count_by_status(self, status: SubsidyStatus) -> int:
        """Return the count of non-deleted subsidies with the given status.

        Args:
            status: The lifecycle status to count.

        Returns:
            Integer row count.
        """
        async with self._session_factory() as session:
            result = await session.execute(
                select(func.count())
                .select_from(SubsidyModel)
                .where(SubsidyModel.status == status.value, SubsidyModel.is_deleted.is_(False))
            )
            return result.scalar_one()

    # ── writes ─────────────────────────────────────────────────────────────────

    async def save(self, subsidy: Subsidy) -> None:
        """Upsert a single subsidy and invalidate the search cache.

        Args:
            subsidy: The Subsidy entity to persist.
        """
        async with self._session_factory() as session:
            async with session.begin():
                await session.merge(SubsidyModel(**_entity_to_row(subsidy)))
        await self._bust_search_cache()

    async def save_batch(self, subsidies: list[Subsidy]) -> None:
        """Bulk upsert preserving created_at for existing rows.

        Uses PostgreSQL INSERT … ON CONFLICT DO UPDATE to update all columns
        except id and created_at, so re-syncing the same record is idempotent.

        Args:
            subsidies: List of Subsidy entities to upsert.
        """
        if not subsidies:
            return
        async with self._session_factory() as session:
            async with session.begin():
                rows = [_entity_to_row(s) for s in subsidies]
                stmt = pg_insert(SubsidyModel).values(rows)
                update_cols = {
                    col.name: col
                    for col in stmt.excluded
                    if col.name not in ("id", "created_at")
                }
                stmt = stmt.on_conflict_do_update(index_elements=["id"], set_=update_cols)
                await session.execute(stmt)
        await self._bust_search_cache()
        logger.info("subsidy_repo.batch_saved", count=len(subsidies))

    async def delete(self, subsidy_id: str) -> None:
        """Hard-delete a subsidy row (use soft_delete for audit preservation).

        Args:
            subsidy_id: UUID of the subsidy to delete.
        """
        async with self._session_factory() as session:
            async with session.begin():
                model = await session.get(SubsidyModel, subsidy_id)
                if model:
                    await session.delete(model)
        await self._bust_search_cache()

    # ── helpers ────────────────────────────────────────────────────────────────

    async def _db_search(self, sf: SearchFilter) -> tuple[list[Subsidy], int]:
        """Execute the DB-level search query for the given SearchFilter.

        Args:
            sf: The search filter to apply.

        Returns:
            Tuple of (results page, total count matching all filters).
        """
        async with self._session_factory() as session:
            base = select(SubsidyModel).where(SubsidyModel.is_deleted.is_(False))

            clauses = []
            if sf.keyword:
                kw = f"%{sf.keyword}%"
                clauses.append(
                    or_(
                        SubsidyModel.name.ilike(kw),
                        SubsidyModel.description.ilike(kw),
                        SubsidyModel.eligibility_criteria.ilike(kw),
                    )
                )
            if sf.category_id:
                clauses.append(SubsidyModel.category == sf.category_id)

            if clauses:
                base = base.where(and_(*clauses))

            total: int = (
                await session.execute(select(func.count()).select_from(base.subquery()))
            ).scalar_one()

            stmt = base.offset(sf.offset).limit(sf.page_size)
            rows = (await session.execute(stmt)).scalars().all()
            return [_model_to_entity(r) for r in rows], total

    async def _bust_search_cache(self) -> None:
        """Invalidate all Redis keys matching the search cache prefix."""
        if self._cache:
            await self._cache.invalidate_pattern(f"{_CACHE_KEY_PREFIX}*")
