"""Agent LLM wrapper — adapts the existing Generator/BaseLLM for agent node usage."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, AsyncIterator

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Response from an LLM call with token tracking."""
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    model: str = ""
    latency_ms: float = 0.0


class AgentLLM:
    """Wraps the existing Generator's LLM for agent node usage.

    Agent nodes expect `await llm.generate_raw(prompt)` to return an LLMResponse object.
    """

    def __init__(self, generator: Any = None) -> None:
        self._generator = generator

    @property
    def generator(self) -> Any:
        if self._generator is None:
            from rag.server import generator
            self._generator = generator
        return self._generator

    async def generate_raw(self, prompt: str) -> LLMResponse:
        """Generate a raw LLM response from a prompt."""
        gen = self.generator
        if gen is None:
            return LLMResponse(text="(LLM not available)", tokens_in=0, tokens_out=0)

        # Use the underlying BaseLLM.generate_raw (synchronous)
        text = gen.llm.generate_raw(prompt)

        # Estimate tokens (rough: 1 token ≈ 4 chars)
        tokens_in = len(prompt) // 4
        tokens_out = len(text) // 4

        return LLMResponse(
            text=text,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            model=getattr(gen.llm, "model", ""),
        )

    async def stream_raw(self, prompt: str) -> AsyncIterator[str]:
        """Stream tokens from a raw prompt using the LLM's async stream_raw method."""
        gen = self.generator
        if gen is None:
            yield "(LLM not available)"
            return

        async for token in gen.llm.stream_raw(prompt):
            yield token
