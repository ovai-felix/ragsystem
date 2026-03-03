"""Synthesizer node — produces final answer from gathered information."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, AsyncIterator

from rag.agents.models import AgentState, AgentStatus
from rag.agents.prompts import SYNTHESIZER_PROMPT
from rag.agents.verticals import build_prompt_context

logger = logging.getLogger(__name__)


class SynthesizerNode:
    """Produces the final answer from working memory and structured data."""

    async def run(self, state: AgentState, llm: Any) -> AgentState:
        state.set_status(AgentStatus.SYNTHESIZING)

        prompt = SYNTHESIZER_PROMPT.format(
            vertical_context=build_prompt_context(state.vertical),
            query=state.query,
            working_memory="\n".join(state.working_memory) or "(no information gathered)",
            structured_data=json.dumps(state.structured_data, indent=2) if state.structured_data else "(empty)",
            history=_format_history(state.history),
        )

        t0 = time.perf_counter()
        response = await llm.generate_raw(prompt)
        latency_ms = (time.perf_counter() - t0) * 1000

        state.final_answer = response.text
        state.tokens_total += getattr(response, "tokens_in", 0) + getattr(response, "tokens_out", 0)
        state.set_status(AgentStatus.DONE)

        state.add_step(
            node="synthesizer",
            answer_length=len(response.text),
            latency_ms=round(latency_ms, 1),
        )

        logger.info(
            "Synthesizer: produced answer (%d chars, %.1fms, agent=%s)",
            len(response.text),
            latency_ms,
            state.agent_id,
        )

        return state

    async def run_stream(self, state: AgentState, llm: Any) -> AsyncIterator[dict]:
        """Stream the synthesizer's answer token-by-token."""
        state.set_status(AgentStatus.SYNTHESIZING)

        prompt = SYNTHESIZER_PROMPT.format(
            vertical_context=build_prompt_context(state.vertical),
            query=state.query,
            working_memory="\n".join(state.working_memory) or "(no information gathered)",
            structured_data=json.dumps(state.structured_data, indent=2) if state.structured_data else "(empty)",
            history=_format_history(state.history),
        )

        t0 = time.perf_counter()
        full_text = ""

        async for token in llm.stream_raw(prompt):
            full_text += token
            yield {"type": "token", "data": {"content": token}}

        latency_ms = (time.perf_counter() - t0) * 1000

        state.final_answer = full_text
        tokens_in = len(prompt) // 4
        tokens_out = len(full_text) // 4
        state.tokens_total += tokens_in + tokens_out
        state.set_status(AgentStatus.DONE)

        state.add_step(
            node="synthesizer",
            answer_length=len(full_text),
            latency_ms=round(latency_ms, 1),
        )

        # Yield the synthesizer step event
        yield {"type": "step", "data": state.steps[-1]}

        logger.info(
            "Synthesizer: streamed answer (%d chars, %.1fms, agent=%s)",
            len(full_text),
            latency_ms,
            state.agent_id,
        )


def _format_history(history: list[dict[str, str]]) -> str:
    if not history:
        return "(no history)"
    return "\n".join(f"{h.get('role', 'unknown')}: {h.get('content', '')}" for h in history)
