"""Sentence buffer + streaming TTS orchestrator."""

import re
from typing import AsyncIterator


class SentenceBuffer:
    """Accumulates LLM tokens and yields complete sentences on `.?!` boundaries."""

    _SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

    def __init__(self):
        self._buffer = ""

    def add(self, token: str) -> list[str]:
        """Add a token, return list of complete sentences (may be empty)."""
        self._buffer += token
        parts = self._SPLIT_RE.split(self._buffer)
        if len(parts) <= 1:
            return []
        # All parts except last are complete sentences
        sentences = parts[:-1]
        self._buffer = parts[-1]
        return sentences

    def flush(self) -> str | None:
        """Return any remaining text in the buffer."""
        if self._buffer.strip():
            text = self._buffer.strip()
            self._buffer = ""
            return text
        self._buffer = ""
        return None


class StreamingTTSOrchestrator:
    """Converts a stream of LLM tokens into a stream of TTS audio chunks.

    Buffers tokens into sentences, sends each sentence to TTS, and yields
    audio chunks as they arrive.
    """

    def __init__(self, voice_manager, voice_id: str | None = None):
        self._voice_manager = voice_manager
        self._voice_id = voice_id
        self._buffer = SentenceBuffer()
        self._full_text: list[str] = []

    async def process_tokens(self, token_stream: AsyncIterator[str]) -> AsyncIterator[bytes]:
        """Consume LLM tokens, yield TTS audio chunks."""
        async for token in token_stream:
            self._full_text.append(token)
            sentences = self._buffer.add(token)
            for sentence in sentences:
                async for chunk in self._voice_manager.synthesize(sentence, self._voice_id):
                    yield chunk

        # Flush remaining text
        remainder = self._buffer.flush()
        if remainder:
            async for chunk in self._voice_manager.synthesize(remainder, self._voice_id):
                yield chunk

    @property
    def full_text(self) -> str:
        return "".join(self._full_text)
