"""Redis response cache implementation using redis.asyncio."""

import json
import logging
from typing import Any, Dict, Optional

import redis.asyncio as aioredis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class RedisCache:
    """Async JSON cache backed by Redis with graceful degradation on failures."""

    def __init__(self, redis_url: str, client: Optional[aioredis.Redis] = None) -> None:
        self._client = client or aioredis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
        )

    async def ping(self) -> bool:
        """Verify Redis connectivity without raising on connection failure."""
        try:
            return bool(await self._client.ping())
        except (RedisError, OSError) as exc:
            logger.warning("Redis ping failed (%s); continuing with graceful fallback.", type(exc).__name__)
            return False

    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """Fetch and deserialize a cached JSON entry, or return None on miss/failure."""
        try:
            raw = await self._client.get(key)
        except (RedisError, OSError) as exc:
            logger.warning("Redis GET failed for key=%s (%s); treating as cache MISS.", key, type(exc).__name__)
            return None

        if raw is None:
            logger.info("Redis CACHE MISS key=%s", key)
            return None

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Corrupted JSON in Redis for key=%s; treating as cache MISS.", key)
            return None

        if not isinstance(data, dict):
            logger.warning("Unexpected non-dict cache value for key=%s; treating as cache MISS.", key)
            return None

        logger.info("Redis CACHE HIT key=%s", key)
        return data

    async def set(self, key: str, value: Dict[str, Any], ttl_seconds: int) -> None:
        """Serialize value to JSON and store in Redis with TTL, ignoring Redis errors."""
        try:
            payload = json.dumps(value, ensure_ascii=False)
            await self._client.setex(key, ttl_seconds, payload)
            logger.info("Redis CACHE STORE key=%s ttl=%ss", key, ttl_seconds)
        except (RedisError, OSError, TypeError) as exc:
            logger.warning("Redis SETEX failed for key=%s (%s); skipping cache write.", key, type(exc).__name__)

    async def increment_counter(self, key: str, window_seconds: int) -> Optional[int]:
        """Increment a rate-limit counter in Redis with TTL, or return None on Redis error."""
        try:
            count = await self._client.incr(key)
            if count == 1:
                await self._client.expire(key, window_seconds)
            return int(count)
        except (RedisError, OSError) as exc:
            logger.warning("Redis INCR failed for key=%s (%s); using fallback limiter.", key, type(exc).__name__)
            return None

    async def close(self) -> None:
        """Close underlying Redis connections cleanly."""
        try:
            await self._client.aclose()
        except (RedisError, OSError) as exc:
            logger.warning("Error closing Redis client (%s).", type(exc).__name__)
