"""Safety checks for the agent engine — prevents runaway loops."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rag.agents.models import AgentState

logger = logging.getLogger(__name__)

DEFAULT_MAX_STEPS = 10
DEFAULT_TOKEN_BUDGET = 50_000


def should_force_synthesis(
    state: AgentState,
    max_steps: int = DEFAULT_MAX_STEPS,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
) -> tuple[bool, str]:
    """Check if the agent should be forced to synthesize.

    Returns (should_force, reason) tuple.
    """
    # Step count limit
    if state.step_count >= max_steps:
        reason = f"Step limit reached ({state.step_count}/{max_steps})"
        logger.warning("Safety: %s (agent=%s)", reason, state.agent_id)
        return True, reason

    # Token budget limit
    if state.tokens_total > token_budget:
        reason = f"Token budget exceeded ({state.tokens_total}/{token_budget})"
        logger.warning("Safety: %s (agent=%s)", reason, state.agent_id)
        return True, reason

    # Cycle detection: same plan (tool_name + args) appearing twice
    if state.step_count >= 2 and _detect_cycle(state):
        reason = "Cycle detected — same tool call repeated"
        logger.warning("Safety: %s (agent=%s)", reason, state.agent_id)
        return True, reason

    return False, ""


def _detect_cycle(state: AgentState) -> bool:
    """Check if the last plan is a repeat of a previous plan."""
    if not state.current_plan or not state.current_plan.tool_name:
        return False

    current_key = (state.current_plan.tool_name, _stable_hash(state.current_plan.tool_args))

    for step in state.steps[:-1]:  # Exclude current step
        if step.get("node") == "planner":
            step_key = (step.get("tool_name"), _stable_hash(step.get("tool_args", {})))
            if step_key == current_key:
                return True

    return False


def _stable_hash(d: dict) -> str:
    """Produce a stable string representation for comparison."""
    try:
        return str(sorted(d.items()))
    except (TypeError, AttributeError):
        return str(d)
