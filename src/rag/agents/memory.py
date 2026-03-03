"""Agent memory store — Redis-backed with in-memory fallback."""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


class AgentMemoryStore:
    """Persistent agent state and working memory.

    Uses Redis when available, falls back to in-memory dict for dev/testing.
    """

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis = None
        self._fallback: dict[str, str] = {}
        self._pubsub = None
        self._redis_url = redis_url

        if redis_url:
            try:
                import redis.asyncio as aioredis

                self._redis = aioredis.from_url(redis_url, decode_responses=True)
                logger.info("Agent memory: Redis connected (%s)", redis_url)
            except Exception as e:
                logger.warning("Agent memory: Redis unavailable (%s), using in-memory fallback", e)
                self._redis = None

    @property
    def is_redis(self) -> bool:
        return self._redis is not None

    async def save_state(self, agent_id: str, state_data: dict[str, Any]) -> None:
        """Save agent state."""
        key = f"agent:{agent_id}:state"
        value = json.dumps(state_data, default=str)

        if self._redis:
            await self._redis.set(key, value, ex=3600)  # 1hr TTL
        else:
            self._fallback[key] = value

    async def load_state(self, agent_id: str) -> dict[str, Any] | None:
        """Load agent state."""
        key = f"agent:{agent_id}:state"

        if self._redis:
            raw = await self._redis.get(key)
        else:
            raw = self._fallback.get(key)

        if raw:
            return json.loads(raw)
        return None

    async def save_session_agents(self, session_id: str, agent_ids: list[str]) -> None:
        """Track which agents belong to a session."""
        key = f"session:{session_id}:agents"
        value = json.dumps(agent_ids)

        if self._redis:
            await self._redis.set(key, value, ex=3600)
        else:
            self._fallback[key] = value

    async def get_session_agents(self, session_id: str) -> list[str]:
        """Get agent IDs for a session."""
        key = f"session:{session_id}:agents"

        if self._redis:
            raw = await self._redis.get(key)
        else:
            raw = self._fallback.get(key)

        return json.loads(raw) if raw else []

    async def save_working_memory(self, session_id: str, memory: list[str]) -> None:
        """Save session-level working memory."""
        key = f"session:{session_id}:working_memory"
        value = json.dumps(memory)

        if self._redis:
            await self._redis.set(key, value, ex=3600)
        else:
            self._fallback[key] = value

    async def get_working_memory(self, session_id: str) -> list[str]:
        """Load session-level working memory."""
        key = f"session:{session_id}:working_memory"

        if self._redis:
            raw = await self._redis.get(key)
        else:
            raw = self._fallback.get(key)

        return json.loads(raw) if raw else []

    async def set_confirmation(self, agent_id: str, data: dict[str, Any]) -> None:
        """Store a pending confirmation for an agent."""
        key = f"confirmation:{agent_id}"
        value = json.dumps(data, default=str)

        if self._redis:
            await self._redis.set(key, value, ex=300)  # 5min TTL
        else:
            self._fallback[key] = value

    async def get_confirmation(self, agent_id: str) -> dict[str, Any] | None:
        """Get pending confirmation."""
        key = f"confirmation:{agent_id}"

        if self._redis:
            raw = await self._redis.get(key)
        else:
            raw = self._fallback.get(key)

        return json.loads(raw) if raw else None

    async def clear_confirmation(self, agent_id: str) -> None:
        """Clear a pending confirmation."""
        key = f"confirmation:{agent_id}"

        if self._redis:
            await self._redis.delete(key)
        else:
            self._fallback.pop(key, None)

    async def publish(self, channel: str, data: dict[str, Any]) -> None:
        """Publish an event (Redis pub/sub)."""
        if self._redis:
            await self._redis.publish(channel, json.dumps(data, default=str))

    async def subscribe(self, channel: str):
        """Subscribe to events. Returns an async iterator."""
        if not self._redis:
            return None

        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        return pubsub

    async def close(self) -> None:
        """Clean up connections."""
        if self._redis:
            await self._redis.close()
            logger.info("Agent memory: Redis connection closed")
