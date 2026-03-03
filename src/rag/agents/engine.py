"""AgentEngine — main loop that dispatches to nodes based on state."""

from __future__ import annotations

import logging
import time
from typing import Any, AsyncIterator

from rag.agents.models import AgentState, AgentStatus, PlannerAction
from rag.agents.nodes.clarify import ClarifyNode
from rag.agents.nodes.executor import ExecutorNode
from rag.agents.nodes.planner import PlannerNode
from rag.agents.nodes.reflector import ReflectorNode
from rag.agents.nodes.synthesizer import SynthesizerNode
from rag.agents.safety import should_force_synthesis

logger = logging.getLogger(__name__)


class AgentEngine:
    """Async agent engine — runs the plan→execute→reflect loop.

    Usage:
        engine = AgentEngine(llm=llm, tool_registry=registry)
        state = AgentState(query="...", use_case="query_resolution")
        state = await engine.run(state)
        print(state.final_answer)
    """

    def __init__(
        self,
        llm: Any,
        tool_registry: Any,
        max_steps: int = 10,
        token_budget: int = 50_000,
    ):
        self.llm = llm
        self.tool_registry = tool_registry
        self.max_steps = max_steps
        self.token_budget = token_budget

        # Nodes
        self.planner = PlannerNode()
        self.executor = ExecutorNode()
        self.reflector = ReflectorNode()
        self.clarifier = ClarifyNode()
        self.synthesizer = SynthesizerNode()

    async def run(self, state: AgentState) -> AgentState:
        """Run the agent to completion (or until paused for clarification)."""
        logger.info("Agent run started (agent=%s, use_case=%s)", state.agent_id, state.use_case)
        t0 = time.perf_counter()

        while state.status not in (AgentStatus.DONE, AgentStatus.ERROR, AgentStatus.CLARIFYING):
            state = await self.step(state)

        elapsed_ms = (time.perf_counter() - t0) * 1000
        logger.info(
            "Agent run finished (agent=%s, status=%s, steps=%d, %.1fms)",
            state.agent_id,
            state.status.value,
            state.step_count,
            elapsed_ms,
        )
        return state

    async def step(self, state: AgentState) -> AgentState:
        """Execute a single agent step."""
        # Safety check
        forced, reason = should_force_synthesis(state, self.max_steps, self.token_budget)
        if forced:
            logger.warning("Forcing synthesis: %s (agent=%s)", reason, state.agent_id)
            state.add_working_memory(f"[Safety] Forced synthesis: {reason}")
            return await self.synthesizer.run(state, self.llm)

        try:
            return await self._dispatch(state)
        except Exception as e:
            logger.error("Agent step error: %s (agent=%s)", e, state.agent_id, exc_info=True)
            state.set_status(AgentStatus.ERROR)
            state.error = str(e)
            return state

    async def _dispatch(self, state: AgentState) -> AgentState:
        """Route to the appropriate node based on current state."""
        status = state.status

        if status in (AgentStatus.IDLE, AgentStatus.REFLECTING):
            # Need a new plan (or first step)
            tool_desc = self.tool_registry.describe_all()
            state = await self.planner.run(state, self.llm, tool_desc, self.max_steps)
            return await self._handle_plan(state)

        if status == AgentStatus.PLANNING:
            return await self._handle_plan(state)

        if status == AgentStatus.EXECUTING:
            # Executor already ran; reflect on result
            return await self.reflector.run(state, self.llm)

        if status == AgentStatus.SYNTHESIZING:
            return await self.synthesizer.run(state, self.llm)

        # Fallback — synthesize
        return await self.synthesizer.run(state, self.llm)

    async def _handle_plan(self, state: AgentState) -> AgentState:
        """Act on the planner's decision."""
        plan = state.current_plan
        if not plan:
            return await self.synthesizer.run(state, self.llm)

        if plan.action == PlannerAction.TOOL_CALL:
            state = await self.executor.run(state, self.tool_registry)
            # If executor paused for confirmation, don't reflect yet
            if state.status == AgentStatus.CLARIFYING:
                return state
            # Reflect on result
            return await self.reflector.run(state, self.llm)

        if plan.action == PlannerAction.CLARIFY:
            return await self.clarifier.run(state)

        if plan.action == PlannerAction.SYNTHESIZE:
            return await self.synthesizer.run(state, self.llm)

        return await self.synthesizer.run(state, self.llm)

    async def run_stream(self, state: AgentState) -> AsyncIterator[dict]:
        """Run agent with streaming step events."""
        logger.info("Agent stream started (agent=%s)", state.agent_id)

        while state.status not in (AgentStatus.DONE, AgentStatus.ERROR, AgentStatus.CLARIFYING):
            prev_step_count = state.step_count
            state = await self.step(state)

            # Emit new step events
            for step in state.steps[prev_step_count:]:
                yield {"type": "step", "data": step}

        # Emit final events
        if state.status == AgentStatus.DONE:
            yield {"type": "done", "data": {"answer": state.final_answer, "steps": state.step_count}}
        elif state.status == AgentStatus.ERROR:
            yield {"type": "error", "data": {"error": state.error}}
        elif state.status == AgentStatus.CLARIFYING:
            yield {"type": "clarify", "data": {"question": state.steps[-1].get("question", "")}}

    def resume(self, state: AgentState, user_input: str) -> AgentState:
        """Resume a paused agent with user input."""
        if state.status != AgentStatus.CLARIFYING:
            return state

        state.add_working_memory(f"[User clarification] {user_input}")
        state.history.append({"role": "user", "content": user_input})
        state.set_status(AgentStatus.IDLE)
        state.pending_confirmation = None

        return state
