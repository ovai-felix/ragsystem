"""Abstract base class for voice providers (STT + TTS)."""

from abc import ABC, abstractmethod
from typing import AsyncIterator


class VoiceProviderError(Exception):
    """Raised when a voice provider call fails."""

    def __init__(self, message: str, provider: str = "", retryable: bool = True):
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


class VoiceProvider(ABC):
    """Interface that every voice provider must implement."""

    name: str = ""

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes, mime_type: str = "audio/webm") -> dict:
        """Transcribe audio to text.

        Returns dict with keys: text, language (optional), duration_seconds (optional).
        """

    @abstractmethod
    async def synthesize(self, text: str, voice_id: str | None = None) -> AsyncIterator[bytes]:
        """Stream TTS audio chunks (MP3) for the given text."""

    @abstractmethod
    async def list_voices(self) -> list[dict]:
        """Return available voices as list of dicts with: voice_id, name, language, preview_url."""

    async def close(self) -> None:
        """Clean up resources. Override if needed."""
