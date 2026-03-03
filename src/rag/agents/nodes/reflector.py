"""Reflector node — evaluates tool results and updates working memory."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from rag.agents.models import AgentState, AgentStatus
from rag.agents.prompts import REFLECTOR_PROMPT
from rag.agents.verticals import build_prompt_context

logger = logging.getLogger(__name__)


class ReflectorNode:
    """Evaluates tool results, updates working memory, decides need_more/sufficient."""

    async def run(self, state: AgentState, llm: Any) -> AgentState:
        state.set_status(AgentStatus.REFLECTING)

        last_result = state.structured_data.get("last_tool_result", {})
        if not last_result:
            state.add_step(node="reflector", error="No tool result to reflect on")
            return state

        prompt = REFLECTOR_PROMPT.format(
            vertical_context=build_prompt_context(state.vertical),
            query=state.query,
            tool_name=last_result.get("tool_name", "unknown"),
            tool_args=json.dumps(last_result.get("tool_args", {})),
            tool_result=json.dumps(last_result.get("data", ""), indent=2)[:3000],
            working_memory="\n".join(state.working_memory) or "(empty)",
        )

        t0 = time.perf_counter()
        response = await llm.generate_raw(prompt)
        latency_ms = (time.perf_counter() - t0) * 1000

        reflection = _parse_reflection(response.text)
        state.tokens_total += getattr(response, "tokens_in", 0) + getattr(response, "tokens_out", 0)

        # Update working memory with summary
        if reflection.get("summary"):
            state.add_working_memory(
                f"[Step {state.step_count}] {last_result.get('tool_name')}: {reflection['summary']}"
            )

        # Add key facts
        for fact in reflection.get("key_facts", []):
            state.add_working_memory(f"  - {fact}")

        verdict = reflection.get("verdict", "need_more")

        state.add_step(
            node="reflector",
            verdict=verdict,
            summary=reflection.get("summary", ""),
            key_facts=reflection.get("key_facts", []),
            reasoning=reflection.get("reasoning", ""),
            latency_ms=round(latency_ms, 1),
        )

        # Store verdict for engine to route next step
        state.structured_data["last_reflection_verdict"] = verdict

        logger.info(
            "Reflector: %s (agent=%s, step=%d)",
            verdict,
            state.agent_id,
            state.step_count,
        )

        return state


def _parse_reflection(text: str) -> dict[str, Any]:
    """Parse LLM reflection response."""
    try:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        return json.loads(cleaned)
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("Failed to parse reflector response: %s", e)
        return {
            "verdict": "need_more",
            "summary": text[:300],
            "key_facts": [],
            "reasoning": f"Parse error: {e}",
        }
