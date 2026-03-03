"""Confirmation gate — blocks non-read-only tools until user approves."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from rag.agents.memory import AgentMemoryStore

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 300  # 5 minutes


class ConfirmationGate:
    """Manages confirmation flow for non-read-only tool executions.

    Flow:
    1. Executor detects non-read-only tool → calls request_confirmation()
    2. Pending action serialized to memory store
    3. WebSocket/SSE event pushed to frontend
    4. Frontend shows confirmation dialog
    5. User approves/rejects → calls resolve()
    6. Agent resumes or aborts
    """

    def __init__(
        self,
        memory: AgentMemoryStore,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.memory = memory
        self.timeout_seconds = timeout_seconds
        self._pending: dict[str, asyncio.Event] = {}
        self._results: dict[str, bool] = {}

    async def request_confirmation(
        self,
        agent_id: str,
        tool_name: str,
        tool_args: dict[str, Any],
        description: str = "",
    ) -> bool:
        """Request confirmation and wait for response.

        Returns True if approved, False if rejected or timed out.
        """
        confirmation_data = {
            "agent_id": agent_id,
            "tool_name": tool_name,
            "tool_args": tool_args,
            "description": description or f"Execute {tool_name}",
        }

        await self.memory.set_confirmation(agent_id, confirmation_data)

        # Publish event for WebSocket listeners
        await self.memory.publish(
            f"agent:{agent_id}:events",
            {"type": "confirmation_required", **confirmation_data},
        )

        # Wait for resolution
        event = asyncio.Event()
        self._pending[agent_id] = event

        try:
            await asyncio.wait_for(event.wait(), timeout=self.timeout_seconds)
            approved = self._results.pop(agent_id, False)
        except asyncio.TimeoutError:
            logger.warning("Confirmation timed out for agent=%s, tool=%s", agent_id, tool_name)
            approved = False
        finally:
            self._pending.pop(agent_id, None)
            await self.memory.clear_confirmation(agent_id)

        logger.info(
            "Confirmation %s for agent=%s, tool=%s",
            "approved" if approved else "rejected",
            agent_id,
            tool_name,
        )
        return approved

    async def resolve(self, agent_id: str, approved: bool) -> bool:
        """Resolve a pending confirmation."""
        event = self._pending.get(agent_id)
        if not event:
            logger.warning("No pending confirmation for agent=%s", agent_id)
            return False

        self._results[agent_id] = approved
        event.set()
        return True

    async def get_pending(self, agent_id: str) -> dict[str, Any] | None:
        """Get pending confirmation details."""
        return await self.memory.get_confirmation(agent_id)
