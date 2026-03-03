"""UC1 — Multi-Step Voice Query Resolution.

Configures AgentEngine with the UC1 planner prompt and reflector logic.
Entry point: run(query, session_id) -> AgentState
"""

from __future__ import annotations

import logging

from rag.agents.engine import AgentEngine
from rag.agents.llm import AgentLLM
from rag.agents.models import AgentState
from rag.agents.tools import create_default_registry

logger = logging.getLogger(__name__)

DEFAULT_MAX_STEPS = 5


class QueryResolutionUseCase:
    """UC1: Multi-step query resolution with plan→execute→reflect loop."""

    def __init__(
        self,
        llm: AgentLLM | None = None,
        max_steps: int = DEFAULT_MAX_STEPS,
        token_budget: int = 50_000,
    ) -> None:
        self.llm = llm or AgentLLM()
        self.registry = create_default_registry()
        self.engine = AgentEngine(
            llm=self.llm,
            tool_registry=self.registry,
            max_steps=max_steps,
            token_budget=token_budget,
        )

    async def run(
        self,
        query: str,
        session_id: str = "",
        history: list[dict[str, str]] | None = None,
        vertical: str = "",
    ) -> AgentState:
        """Run a multi-step query resolution."""
        state = AgentState(
            query=query,
            session_id=session_id,
            use_case="query_resolution",
            vertical=vertical,
            history=history or [],
        )

        logger.info("UC1 starting (agent=%s, query=%s)", state.agent_id, query[:80])
        state = await self.engine.run(state)
        logger.info(
            "UC1 finished (agent=%s, status=%s, steps=%d)",
            state.agent_id,
            state.status.value,
            state.step_count,
        )
        return state

    async def run_stream(self, query: str, session_id: str = "", history: list[dict[str, str]] | None = None, vertical: str = ""):
        """Run with streaming step events."""
        state = AgentState(
            query=query,
            session_id=session_id,
            use_case="query_resolution",
            vertical=vertical,
            history=history or [],
        )

        async for event in self.engine.run_stream(state):
            yield event
