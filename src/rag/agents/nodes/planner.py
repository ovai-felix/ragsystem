"""Planner node — LLM-driven next-step decision."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from rag.agents.models import AgentState, AgentStatus, PlannerAction, PlannerDecision
from rag.agents.prompts import PLANNER_PROMPT
from rag.agents.verticals import build_prompt_context

logger = logging.getLogger(__name__)


class PlannerNode:
    """Decides the next action: tool_call, clarify, or synthesize."""

    async def run(
        self,
        state: AgentState,
        llm: Any,
        tool_descriptions: str,
        max_steps: int = 10,
    ) -> AgentState:
        state.set_status(AgentStatus.PLANNING)

        prompt = PLANNER_PROMPT.format(
            vertical_context=build_prompt_context(state.vertical),
            tool_descriptions=tool_descriptions,
            working_memory="\n".join(state.working_memory) or "(empty)",
            structured_data=json.dumps(state.structured_data, indent=2) if state.structured_data else "(empty)",
            query=state.query,
            history=_format_history(state.history),
            max_steps=max_steps,
            current_step=state.step_count + 1,
        )

        t0 = time.perf_counter()
        response = await llm.generate_raw(prompt)
        latency_ms = (time.perf_counter() - t0) * 1000

        decision = _parse_decision(response.text)
        state.current_plan = decision
        state.tokens_total += getattr(response, "tokens_in", 0) + getattr(response, "tokens_out", 0)

        state.add_step(
            node="planner",
            action=decision.action.value,
            tool_name=decision.tool_name,
            tool_args=decision.tool_args,
            reasoning=decision.reasoning,
            latency_ms=round(latency_ms, 1),
        )

        logger.info(
            "Planner decision: %s (agent=%s, step=%d)",
            decision.action.value,
            state.agent_id,
            state.step_count,
        )

        return state


def _parse_decision(text: str) -> PlannerDecision:
    """Parse LLM response into a PlannerDecision."""
    try:
        # Extract JSON from response (handle markdown code blocks)
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        data = json.loads(cleaned)

        action = PlannerAction(data["action"])
        return PlannerDecision(
            action=action,
            tool_name=data.get("tool_name"),
            tool_args=data.get("tool_args", {}),
            clarify_question=data.get("clarify_question"),
            reasoning=data.get("reasoning", ""),
        )
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        logger.warning("Failed to parse planner response: %s — defaulting to synthesize", e)
        return PlannerDecision(
            action=PlannerAction.SYNTHESIZE,
            reasoning=f"Parse error: {e}. Raw: {text[:200]}",
        )


def _format_history(history: list[dict[str, str]]) -> str:
    if not history:
        return "(no history)"
    return "\n".join(f"{h.get('role', 'unknown')}: {h.get('content', '')}" for h in history)
