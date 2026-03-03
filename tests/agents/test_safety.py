"""Tests for agent safety module — budget enforcement and cycle detection."""

import pytest

from rag.agents.models import AgentState, PlannerAction, PlannerDecision
from rag.agents.safety import should_force_synthesis, _detect_cycle, _stable_hash


class TestShouldForceSynthesis:
    def test_under_limits(self):
        state = AgentState()
        forced, reason = should_force_synthesis(state, max_steps=5, token_budget=50_000)
        assert not forced
        assert reason == ""

    def test_step_limit(self):
        state = AgentState()
        for i in range(5):
            state.add_step("planner", action="tool_call")
        forced, reason = should_force_synthesis(state, max_steps=5, token_budget=50_000)
        assert forced
        assert "Step limit" in reason

    def test_token_budget(self):
        state = AgentState(tokens_total=51_000)
        forced, reason = should_force_synthesis(state, max_steps=10, token_budget=50_000)
        assert forced
        assert "Token budget" in reason

    def test_exact_step_boundary(self):
        state = AgentState()
        for i in range(4):
            state.add_step("planner", action="tool_call")
        forced, _ = should_force_synthesis(state, max_steps=5, token_budget=50_000)
        assert not forced

        state.add_step("planner", action="tool_call")
        forced, _ = should_force_synthesis(state, max_steps=5, token_budget=50_000)
        assert forced

    def test_cycle_detection(self):
        state = AgentState()
        # First call
        state.add_step("planner", action="tool_call", tool_name="rag_retrieve", tool_args={"query": "test"})
        state.add_step("executor", tool="rag_retrieve")
        # Same call again
        state.current_plan = PlannerDecision(
            action=PlannerAction.TOOL_CALL,
            tool_name="rag_retrieve",
            tool_args={"query": "test"},
        )
        forced, reason = should_force_synthesis(state, max_steps=10, token_budget=50_000)
        assert forced
        assert "Cycle" in reason

    def test_no_cycle_different_args(self):
        state = AgentState()
        state.add_step("planner", action="tool_call", tool_name="rag_retrieve", tool_args={"query": "first"})
        state.add_step("executor", tool="rag_retrieve")
        state.current_plan = PlannerDecision(
            action=PlannerAction.TOOL_CALL,
            tool_name="rag_retrieve",
            tool_args={"query": "different"},
        )
        forced, _ = should_force_synthesis(state, max_steps=10, token_budget=50_000)
        assert not forced


class TestDetectCycle:
    def test_no_plan(self):
        state = AgentState()
        assert not _detect_cycle(state)

    def test_no_steps(self):
        state = AgentState()
        state.current_plan = PlannerDecision(
            action=PlannerAction.TOOL_CALL,
            tool_name="rag_retrieve",
        )
        assert not _detect_cycle(state)

    def test_single_step_no_cycle(self):
        state = AgentState()
        state.add_step("planner", action="tool_call", tool_name="rag_retrieve", tool_args={"query": "test"})
        state.current_plan = PlannerDecision(
            action=PlannerAction.TOOL_CALL,
            tool_name="rag_retrieve",
            tool_args={"query": "test"},
        )
        # Only 1 step, need >= 2 to detect
        assert not _detect_cycle(state)


class TestStableHash:
    def test_same_dict(self):
        assert _stable_hash({"a": 1, "b": 2}) == _stable_hash({"b": 2, "a": 1})

    def test_different_dict(self):
        assert _stable_hash({"a": 1}) != _stable_hash({"a": 2})

    def test_empty_dict(self):
        assert _stable_hash({}) == _stable_hash({})

    def test_non_dict(self):
        # Should not crash
        result = _stable_hash("not a dict")
        assert isinstance(result, str)
