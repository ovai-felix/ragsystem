"""Tests for agent state machine models."""

import pytest

from rag.agents.models import (
    AgentState,
    AgentStatus,
    Campaign,
    CampaignStatus,
    CallResult,
    Contact,
    Interaction,
    PlannerAction,
    PlannerDecision,
    ToolDefinition,
    ToolResult,
)


class TestAgentStatus:
    def test_all_statuses_exist(self):
        expected = {"idle", "planning", "executing", "reflecting", "clarifying", "synthesizing", "done", "error"}
        assert {s.value for s in AgentStatus} == expected

    def test_status_is_str(self):
        assert isinstance(AgentStatus.IDLE, str)
        assert AgentStatus.IDLE == "idle"


class TestAgentState:
    def test_default_state(self):
        state = AgentState()
        assert state.status == AgentStatus.IDLE
        assert state.step_count == 0
        assert state.query == ""
        assert state.final_answer == ""
        assert state.tokens_total == 0
        assert state.working_memory == []
        assert state.steps == []
        assert state.history == []
        assert state.agent_id  # auto-generated

    def test_agent_id_unique(self):
        s1 = AgentState()
        s2 = AgentState()
        assert s1.agent_id != s2.agent_id

    def test_add_step(self):
        state = AgentState()
        assert state.step_count == 0

        state.add_step("planner", action="tool_call", tool="rag_retrieve")
        assert state.step_count == 1
        assert state.steps[0]["node"] == "planner"
        assert state.steps[0]["step"] == 1
        assert state.steps[0]["action"] == "tool_call"

        state.add_step("executor", tool="rag_retrieve")
        assert state.step_count == 2
        assert state.steps[1]["step"] == 2

    def test_add_working_memory(self):
        state = AgentState()
        state.add_working_memory("Found relevant info about billing")
        state.add_working_memory("User asked about refund policy")
        assert len(state.working_memory) == 2
        assert "billing" in state.working_memory[0]

    def test_set_status(self):
        state = AgentState()
        state.set_status(AgentStatus.PLANNING)
        assert state.status == AgentStatus.PLANNING

    def test_structured_data_mutable(self):
        state = AgentState()
        state.structured_data["key"] = "value"
        assert state.structured_data["key"] == "value"


class TestPlannerDecision:
    def test_tool_call_decision(self):
        d = PlannerDecision(
            action=PlannerAction.TOOL_CALL,
            tool_name="rag_retrieve",
            tool_args={"query": "test"},
            reasoning="Need more context",
        )
        assert d.action == PlannerAction.TOOL_CALL
        assert d.tool_name == "rag_retrieve"
        assert d.tool_args["query"] == "test"

    def test_clarify_decision(self):
        d = PlannerDecision(
            action=PlannerAction.CLARIFY,
            clarify_question="What time period?",
        )
        assert d.action == PlannerAction.CLARIFY
        assert d.clarify_question == "What time period?"

    def test_synthesize_decision(self):
        d = PlannerDecision(action=PlannerAction.SYNTHESIZE)
        assert d.action == PlannerAction.SYNTHESIZE
        assert d.tool_name is None


class TestToolDefinition:
    def test_frozen(self):
        tool = ToolDefinition(
            name="test_tool",
            description="A test",
            parameters={"type": "object"},
        )
        with pytest.raises(AttributeError):
            tool.name = "changed"

    def test_default_read_only(self):
        tool = ToolDefinition(name="t", description="d", parameters={})
        assert tool.read_only is True


class TestToolResult:
    def test_success_result(self):
        r = ToolResult(tool_name="rag_retrieve", success=True, data={"chunks": []})
        assert r.success
        assert r.error is None

    def test_error_result(self):
        r = ToolResult(tool_name="rag_retrieve", success=False, error="Timeout")
        assert not r.success
        assert r.error == "Timeout"


class TestCampaignModels:
    def test_campaign_defaults(self):
        c = Campaign()
        assert c.status == CampaignStatus.DRAFT
        assert c.total_count == 0
        assert c.completed_count == 0

    def test_campaign_counts(self):
        c = Campaign(contact_ids=["a", "b", "c"])
        assert c.total_count == 3
        c.results.append(CallResult(contact_id="a", status="completed"))
        assert c.completed_count == 1

    def test_call_result_defaults(self):
        r = CallResult()
        assert r.status == ""
        assert r.duration_seconds == 0.0
        assert r.crm_updated is False


class TestCRMModels:
    def test_contact_defaults(self):
        c = Contact(name="Alice", email="alice@test.com")
        assert c.name == "Alice"
        assert c.contact_id  # auto-generated

    def test_interaction_defaults(self):
        i = Interaction(contact_id="abc", interaction_type="call", summary="Called about billing")
        assert i.interaction_type == "call"
        assert i.interaction_id  # auto-generated
