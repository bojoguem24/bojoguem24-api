"""Async Redis cache with JSON serialisation and pattern-based invalidation."""
from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis
import structlog

from src.infrastructure.config import get_settings

logger = structlog.get_logger()


class RedisCache:
    """Async Redis client with JSON serialisation and glob-pattern invalidation.

    Inject this class wherever caching is needed; don't share global state.
    """

    def __init__(self, client: aioredis.Redis) -> None:  # type: ignore[type-arg]
        """Wrap an existing aioredis client.

        Args:
            client: Configured aioredis.Redis instance (decode_responses=True).
        """
        self._client = client

    # ── factory ────────────────────────────────────────────────────────────────

    @classmethod
    def create(cls) -> "RedisCache":
        """Create a RedisCache instance from application settings."""
        client: aioredis.Redis = aioredis.from_url(  # type: ignore[type-arg]
            get_settings().REDIS_URL, decode_responses=True
        )
        return cls(client)

    async def is_reachable(self) -> bool:
        """Return True if a PING to Redis succeeds.

        Used by the /health endpoint to check Redis connectivity.

        Returns:
            True when Redis responds; False on any connection error.
        """
        try:
            await self._client.ping()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        """Close the underlying Redis connection pool."""
        await self._client.aclose()

    # ── core operations ────────────────────────────────────────────────────────

    async def get(self, key: str) -> Any:
        """Fetch and deserialise a JSON value from Redis.

        Args:
            key: Redis key to look up.

        Returns:
            Deserialised Python object, or None if the key is missing or corrupt.
        """
        raw = await self._client.get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("cache.decode_error", key=key)
            return None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Serialise a value to JSON and store it in Redis.

        Args:
            key: Redis key to store under.
            value: JSON-serialisable Python object.
            ttl: Optional expiry in seconds; None means no expiry.
        """
        serialised = json.dumps(value, ensure_ascii=False, default=str)
        if ttl:
            await self._client.setex(key, ttl, serialised)
        else:
            await self._client.set(key, serialised)

    async def delete(self, key: str) -> None:
        """Remove a single key from Redis.

        Args:
            key: Redis key to delete.
        """
        await self._client.delete(key)

    async def exists(self, key: str) -> bool:
        """Return True if the key exists in Redis.

        Args:
            key: Redis key to check.

        Returns:
            True when the key is present.
        """
        return bool(await self._client.exists(key))

    # ── bulk invalidation ──────────────────────────────────────────────────────

    async def invalidate_pattern(self, pattern: str) -> int:
        """Delete every key matching a glob pattern using SCAN (safe for production).

        Uses SCAN with count=200 rather than KEYS to avoid blocking the Redis
        event loop on large keyspaces.

        Args:
            pattern: Glob pattern (e.g. 'subsidies:search:*').

        Returns:
            Number of keys deleted.
        """
        deleted = 0
        async for key in self._client.scan_iter(match=pattern, count=200):
            await self._client.delete(key)
            deleted += 1
        if deleted:
            logger.debug("cache.invalidated", pattern=pattern, count=deleted)
        return deleted
