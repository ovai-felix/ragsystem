"""Tests for the agent engine — state machine dispatching and run loop."""

import pytest
from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock

from rag.agents.engine import AgentEngine
from rag.agents.models import AgentState, AgentStatus, PlannerAction, PlannerDecision


@dataclass
class FakeLLMResponse:
    text: str
    tokens_in: int = 50
    tokens_out: int = 20


class FakeLLM:
    """Fake LLM that returns controlled responses."""

    def __init__(self, responses: list[str] | None = None):
        self._responses = responses or []
        self._call_count = 0

    async def generate_raw(self, prompt: str) -> FakeLLMResponse:
        if self._call_count < len(self._responses):
            text = self._responses[self._call_count]
        else:
            # Default: synthesize
            text = '{"action": "synthesize", "reasoning": "No more responses"}'
        self._call_count += 1
        return FakeLLMResponse(text=text)

    async def stream_raw(self, prompt: str):
        resp = await self.generate_raw(prompt)
        text = resp.text
        for i in range(0, len(text), 10):
            yield text[i : i + 10]


def make_registry_with_echo_tool():
    """Create a ToolRegistry with a simple echo tool."""
    from rag.agents.tools.registry import ToolRegistry

    registry = ToolRegistry()

    async def echo_handler(**kwargs):
        return {"echo": kwargs}

    registry.register(
        name="echo",
        description="Echoes args back",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        handler=echo_handler,
        read_only=True,
    )
    return registry


@pytest.mark.asyncio
async def test_engine_simple_synthesize():
    """Engine should synthesize immediately when planner says so."""
    llm = FakeLLM([
        # Planner: synthesize
        '{"action": "synthesize", "reasoning": "Simple question"}',
        # Synthesizer (will use this for the answer)
        "The answer is 42.",
    ])
    registry = make_registry_with_echo_tool()
    engine = AgentEngine(llm=llm, tool_registry=registry, max_steps=5)

    state = AgentState(query="What is 42?", use_case="test")
    result = await engine.run(state)

    assert result.status == AgentStatus.DONE
    assert result.final_answer  # Should have an answer


@pytest.mark.asyncio
async def test_engine_tool_call_then_synthesize():
    """Engine should execute a tool call, reflect, then synthesize."""
    llm = FakeLLM([
        # Planner: tool_call
        '{"action": "tool_call", "tool_name": "echo", "tool_args": {"text": "hello"}, "reasoning": "Need data"}',
        # Reflector: sufficient
        '{"verdict": "sufficient", "summary": "Got the data we need", "key_facts": ["hello works"]}',
        # Planner again (after reflect loops back): synthesize
        '{"action": "synthesize", "reasoning": "Got enough"}',
        # Synthesizer
        "Echo returned hello.",
    ])
    registry = make_registry_with_echo_tool()
    engine = AgentEngine(llm=llm, tool_registry=registry, max_steps=5)

    state = AgentState(query="Echo hello", use_case="test")
    result = await engine.run(state)

    assert result.status == AgentStatus.DONE
    assert result.step_count >= 1


@pytest.mark.asyncio
async def test_engine_force_synthesis_on_max_steps():
    """Engine should force synthesis when max steps reached."""
    # All responses are tool calls — should hit step limit
    llm = FakeLLM([
        '{"action": "tool_call", "tool_name": "echo", "tool_args": {"text": "1"}, "reasoning": "step 1"}',
        '{"verdict": "need_more", "summary": "Need more"}',
        '{"action": "tool_call", "tool_name": "echo", "tool_args": {"text": "2"}, "reasoning": "step 2"}',
        '{"verdict": "need_more", "summary": "Need more"}',
        # Force synthesis answer
        "Synthesized from available data.",
    ])
    registry = make_registry_with_echo_tool()
    engine = AgentEngine(llm=llm, tool_registry=registry, max_steps=3)

    state = AgentState(query="Keep going", use_case="test")
    result = await engine.run(state)

    assert result.status == AgentStatus.DONE


@pytest.mark.asyncio
async def test_engine_clarify_pauses():
    """Engine should pause on clarify and be resumable."""
    llm = FakeLLM([
        '{"action": "clarify", "clarify_question": "Which department?", "reasoning": "Ambiguous query"}',
    ])
    registry = make_registry_with_echo_tool()
    engine = AgentEngine(llm=llm, tool_registry=registry, max_steps=5)

    state = AgentState(query="Tell me about policies", use_case="test")
    result = await engine.run(state)

    assert result.status == AgentStatus.CLARIFYING

    # Resume
    result = engine.resume(result, "billing department")
    assert result.status == AgentStatus.IDLE
    assert "billing department" in "\n".join(result.working_memory)


@pytest.mark.asyncio
async def test_engine_stream_yields_events():
    """run_stream should yield step and done events."""
    llm = FakeLLM([
        '{"action": "synthesize", "reasoning": "Direct answer"}',
        "Here is your answer.",
    ])
    registry = make_registry_with_echo_tool()
    engine = AgentEngine(llm=llm, tool_registry=registry, max_steps=5)

    state = AgentState(query="Quick question", use_case="test")
    events = []
    async for event in engine.run_stream(state):
        events.append(event)

    assert len(events) >= 1
    types = [e["type"] for e in events]
    assert "done" in types


@pytest.mark.asyncio
async def test_engine_error_handling():
    """Engine should set ERROR status on unexpected exception."""

    class BrokenLLM:
        async def generate_raw(self, prompt):
            raise RuntimeError("LLM is broken")

    registry = make_registry_with_echo_tool()
    engine = AgentEngine(llm=BrokenLLM(), tool_registry=registry, max_steps=5)

    state = AgentState(query="This will fail", use_case="test")
    result = await engine.run(state)

    assert result.status == AgentStatus.ERROR
    assert result.error is not None
