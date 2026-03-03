"""Clarify node — pauses execution and requests user input."""

from __future__ import annotations

import logging

from rag.agents.models import AgentState, AgentStatus

logger = logging.getLogger(__name__)


class ClarifyNode:
    """Pauses agent execution and sets a clarifying question for the user."""

    async def run(self, state: AgentState) -> AgentState:
        state.set_status(AgentStatus.CLARIFYING)

        question = ""
        if state.current_plan and state.current_plan.clarify_question:
            question = state.current_plan.clarify_question

        state.add_step(
            node="clarify",
            question=question,
        )

        logger.info(
            "Clarify: paused for user input (agent=%s, question=%s)",
            state.agent_id,
            question[:80],
        )

        return state
