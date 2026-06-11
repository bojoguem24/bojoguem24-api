from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.domain.entities.category import Category
from src.domain.repositories.category_repository import CategoryRepository
from src.infrastructure.persistence.models.category_model import CategoryModel


class SqlAlchemyCategoryRepository(CategoryRepository):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    # ── reads ──────────────────────────────────────────────────────────────────

    async def find_by_id(self, category_id: str) -> Category | None:
        async with self._session_factory() as session:
            model = await session.get(CategoryModel, category_id)
            return self._to_entity(model) if model else None

    async def find_by_slug(self, slug: str) -> Category | None:
        async with self._session_factory() as session:
            stmt = select(CategoryModel).where(CategoryModel.slug == slug)
            model = (await session.execute(stmt)).scalar_one_or_none()
            return self._to_entity(model) if model else None

    async def find_all(self) -> list[Category]:
        async with self._session_factory() as session:
            rows = (await session.execute(select(CategoryModel))).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def find_children(self, parent_id: str) -> list[Category]:
        async with self._session_factory() as session:
            stmt = select(CategoryModel).where(CategoryModel.parent_id == parent_id)
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    # ── writes ─────────────────────────────────────────────────────────────────

    async def save(self, category: Category) -> None:
        async with self._session_factory() as session:
            async with session.begin():
                await session.merge(self._to_model(category))

    async def save_batch(self, categories: list[Category]) -> None:
        async with self._session_factory() as session:
            async with session.begin():
                for c in categories:
                    await session.merge(self._to_model(c))

    # ── helpers ────────────────────────────────────────────────────────────────

    @staticmethod
    def _to_entity(m: CategoryModel) -> Category:
        return Category(id=m.id, name=m.name, slug=m.slug, parent_id=m.parent_id)

    @staticmethod
    def _to_model(c: Category) -> CategoryModel:
        return CategoryModel(id=c.id, name=c.name, slug=c.slug, parent_id=c.parent_id)
