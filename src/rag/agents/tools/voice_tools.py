"""Voice tool wrappers — expose voice STT/TTS as agent-callable tools."""

from __future__ import annotations

import logging
from typing import Any

from rag.agents.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


async def voice_stt(audio_data: bytes | str, language: str = "en") -> dict[str, Any]:
    """Transcribe audio to text."""
    from rag.server import voice_manager

    if not voice_manager or not voice_manager.available:
        return {"error": "Voice manager not available", "text": ""}

    result = await voice_manager.transcribe(audio_data)
    return {
        "text": result.text,
        "language": result.language,
        "duration_seconds": result.duration_seconds,
        "provider": result.provider,
    }


async def voice_tts(text: str, voice_id: str | None = None) -> dict[str, Any]:
    """Synthesize text to audio."""
    from rag.server import voice_manager

    if not voice_manager or not voice_manager.available:
        return {"error": "Voice manager not available"}

    audio = await voice_manager.synthesize(text, voice_id=voice_id)
    return {
        "audio_bytes": len(audio) if audio else 0,
        "success": audio is not None and len(audio) > 0,
    }


def register_voice_tools(registry: ToolRegistry) -> None:
    """Register voice tools with the registry."""
    registry.register(
        name="voice_stt",
        description="Transcribe audio to text (speech-to-text)",
        parameters={
            "type": "object",
            "properties": {
                "audio_data": {"type": "string", "description": "Base64-encoded audio data"},
                "language": {"type": "string", "description": "Language code (default: en)"},
            },
            "required": ["audio_data"],
        },
        handler=voice_stt,
        read_only=True,
        use_cases=["query_resolution"],
    )

    registry.register(
        name="voice_tts",
        description="Convert text to speech audio",
        parameters={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to synthesize"},
                "voice_id": {"type": "string", "description": "Voice ID to use"},
            },
            "required": ["text"],
        },
        handler=voice_tts,
        read_only=True,
        use_cases=["query_resolution"],
    )
