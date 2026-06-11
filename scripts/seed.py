"""
Seed script — fetches up to N subsidies from 보조금24 Open API and writes them
to the configured PostgreSQL database.

Usage (inside Docker container):
    python scripts/seed.py                   # fetch 50 subsidies (default)
    python scripts/seed.py --page-size 100   # fetch up to 100

Prerequisites:
    DATABASE_URL and GOV_API_KEY must be set in the environment (or .env file).
    The DB schema must already exist (run alembic upgrade head first).
"""
from __future__ import annotations

import argparse
import asyncio
import sys

import structlog

from src.infrastructure.cache.redis_cache import RedisCache
from src.infrastructure.config import get_settings
from src.infrastructure.external.gov_subsidy_api_client import GovSubsidyApiClient
from src.infrastructure.persistence.database import close_db, get_session_factory, init_db
from src.infrastructure.persistence.repositories.category_repository_impl import SqlAlchemyCategoryRepository
from src.infrastructure.persistence.repositories.subsidy_repository_impl import SqlAlchemySubsidyRepository

logger = structlog.get_logger()


async def seed(page_size: int = 50) -> None:
    settings = get_settings()

    if not settings.GOV_API_KEY:
        logger.error("seed.aborted", reason="GOV_API_KEY is not set")
        sys.exit(1)

    await init_db()
    cache = RedisCache.create()

    try:
        session_factory = get_session_factory()
        subsidy_repo = SqlAlchemySubsidyRepository(session_factory, cache, settings.CACHE_TTL_SEARCH)
        category_repo = SqlAlchemyCategoryRepository(session_factory)
        api_client = GovSubsidyApiClient()

        logger.info("seed.start", page_size=page_size, env=settings.ENV)

        # Step 1 — categories
        categories = await api_client.fetch_categories()
        await category_repo.save_batch(categories)
        logger.info("seed.categories_saved", count=len(categories))

        # Step 2 — one page of subsidies
        subsidies = await api_client.fetch_subsidies(page=1, page_size=page_size)
        await subsidy_repo.save_batch(subsidies)
        logger.info("seed.subsidies_saved", count=len(subsidies))

        logger.info(
            "seed.done",
            categories=len(categories),
            subsidies=len(subsidies),
        )
    finally:
        await cache.close()
        await close_db()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Seed the DB with sample data from 보조금24 Open API"
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=50,
        metavar="N",
        help="Number of subsidies to fetch (1–100, default: 50)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    if not 1 <= args.page_size <= 100:
        print(
            f"Error: --page-size must be between 1 and 100 (got {args.page_size})",
            file=sys.stderr,
        )
        sys.exit(1)
    asyncio.run(seed(page_size=args.page_size))
