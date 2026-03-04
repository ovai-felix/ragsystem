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
        """Run agent with streaming step events — yields after each node."""
        logger.info("Agent stream started (agent=%s)", state.agent_id)

        while state.status not in (AgentStatus.DONE, AgentStatus.ERROR, AgentStatus.CLARIFYING):
            # Safety check
            forced, reason = should_force_synthesis(state, self.max_steps, self.token_budget)
            if forced:
                logger.warning("Forcing synthesis: %s (agent=%s)", reason, state.agent_id)
                state.add_working_memory(f"[Safety] Forced synthesis: {reason}")
                async for event in self.synthesizer.run_stream(state, self.llm):
                    yield event
                break

            try:
                async for event in self._dispatch_stream(state):
                    if event["type"] == "_state":
                        state = event["state"]
                    else:
                        yield event
            except Exception as e:
                logger.error("Agent step error: %s (agent=%s)", e, state.agent_id, exc_info=True)
                state.set_status(AgentStatus.ERROR)
                state.error = str(e)
                break

        # Emit final events
        if state.status == AgentStatus.DONE:
            yield {"type": "done", "data": {"answer": state.final_answer, "steps": state.step_count}}
        elif state.status == AgentStatus.ERROR:
            yield {"type": "error", "data": {"error": state.error}}
        elif state.status == AgentStatus.CLARIFYING:
            yield {"type": "clarify", "data": {"question": state.steps[-1].get("question", "")}}

    async def _dispatch_stream(self, state: AgentState) -> AsyncIterator[dict]:
        """Route to nodes one at a time, yielding step events between each."""
        status = state.status

        if status in (AgentStatus.IDLE, AgentStatus.REFLECTING):
            prev = state.step_count
            tool_desc = self.tool_registry.describe_all()
            state = await self.planner.run(state, self.llm, tool_desc, self.max_steps)
            for step in state.steps[prev:]:
                yield {"type": "step", "data": step}

            # Now handle the plan
            async for event in self._handle_plan_stream(state):
                if event["type"] == "_state":
                    state = event["state"]
                else:
                    yield event
            yield {"type": "_state", "state": state}
            return

        if status == AgentStatus.PLANNING:
            async for event in self._handle_plan_stream(state):
                if event["type"] == "_state":
                    state = event["state"]
                else:
                    yield event
            yield {"type": "_state", "state": state}
            return

        if status == AgentStatus.EXECUTING:
            prev = state.step_count
            state = await self.reflector.run(state, self.llm)
            for step in state.steps[prev:]:
                yield {"type": "step", "data": step}
            yield {"type": "_state", "state": state}
            return

        if status == AgentStatus.SYNTHESIZING:
            async for event in self.synthesizer.run_stream(state, self.llm):
                yield event
            yield {"type": "_state", "state": state}
            return

        # Fallback
        async for event in self.synthesizer.run_stream(state, self.llm):
            yield event
        yield {"type": "_state", "state": state}

    async def _handle_plan_stream(self, state: AgentState) -> AsyncIterator[dict]:
        """Act on the planner's decision, yielding step events between nodes."""
        plan = state.current_plan
        if not plan:
            async for event in self.synthesizer.run_stream(state, self.llm):
                yield event
            yield {"type": "_state", "state": state}
            return

        if plan.action == PlannerAction.TOOL_CALL:
            prev = state.step_count
            state = await self.executor.run(state, self.tool_registry)
            for step in state.steps[prev:]:
                yield {"type": "step", "data": step}

            if state.status == AgentStatus.CLARIFYING:
                yield {"type": "_state", "state": state}
                return

            prev = state.step_count
            state = await self.reflector.run(state, self.llm)
            for step in state.steps[prev:]:
                yield {"type": "step", "data": step}
            yield {"type": "_state", "state": state}
            return

        if plan.action == PlannerAction.CLARIFY:
            prev = state.step_count
            state = await self.clarifier.run(state)
            for step in state.steps[prev:]:
                yield {"type": "step", "data": step}
            yield {"type": "_state", "state": state}
            return

        if plan.action == PlannerAction.SYNTHESIZE:
            async for event in self.synthesizer.run_stream(state, self.llm):
                yield event
            yield {"type": "_state", "state": state}
            return

        async for event in self.synthesizer.run_stream(state, self.llm):
            yield event
        yield {"type": "_state", "state": state}

    def resume(self, state: AgentState, user_input: str) -> AgentState:
        """Resume a paused agent with user input."""
        if state.status != AgentStatus.CLARIFYING:
            return state

        state.add_working_memory(f"[User clarification] {user_input}")
        state.history.append({"role": "user", "content": user_input})
        state.set_status(AgentStatus.IDLE)
        state.pending_confirmation = None

        return state
