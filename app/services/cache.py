"""Redis-backed completed-response cache.

Keyed by ``sha256(prompt + model)``. TTL defaults to 24h.

This does NOT replay streams token-by-token — when there's a cache hit we emit
the cached text as a single chunk. The contract from the client's perspective
is still "stream of tokens, terminated by [DONE]".
"""

from __future__ import annotations

import hashlib
import logging
from typing import TYPE_CHECKING

from app import config as _config_module

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = logging.getLogger(__name__)

_client: "Redis | None" = None


def _make_key(prompt: str, model: str) -> str:
    """sha256(prompt + model) — stable across instances."""
    digest = hashlib.sha256(f"{model}\x00{prompt}".encode()).hexdigest()
    return f"llm:cache:{digest}"


async def _get_client() -> "Redis | None":
    """Lazily build the Redis client. Returns ``None`` if cache is disabled
    or Redis is unreachable — callers must treat the cache as best-effort."""
    global _client
    settings = _config_module.settings
    if not settings.cache_enabled:
        return None
    if _client is not None:
        return _client
    try:
        from redis.asyncio import Redis

        _client = Redis.from_url(settings.redis_url, decode_responses=True)
        # Ping eagerly so we fail fast when Redis is misconfigured.
        await _client.ping()
        return _client
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable — running without cache (%s)", exc)
        _client = None
        return None


async def get(prompt: str, model: str) -> str | None:
    """Return the cached response for (prompt, model) or ``None``."""
    client = await _get_client()
    if client is None:
        return None
    try:
        return await client.get(_make_key(prompt, model))
    except Exception:  # noqa: BLE001
        logger.exception("Redis GET failed")
        return None


async def set(prompt: str, model: str, value: str) -> None:  # noqa: A001 - mirror redis API
    """Store a completed response under (prompt, model) with the configured TTL."""
    client = await _get_client()
    if client is None or not value:
        return
    try:
        await client.set(
            _make_key(prompt, model), value, ex=_config_module.settings.cache_ttl_seconds
        )
    except Exception:  # noqa: BLE001
        logger.exception("Redis SET failed")


async def close() -> None:
    """Close the underlying Redis connection (used on app shutdown)."""
    global _client
    if _client is not None:
        try:
            await _client.aclose()
        finally:
            _client = None
