"""ElevenLabs voice provider — STT (Scribe) + TTS (Turbo v2.5)."""

import logging
from typing import AsyncIterator

from rag.config import settings
from rag.voice.provider import VoiceProvider, VoiceProviderError

logger = logging.getLogger(__name__)


class ElevenLabsProvider(VoiceProvider):
    name = "elevenlabs"

    def __init__(self):
        if not settings.elevenlabs_api_key:
            raise VoiceProviderError(
                "ELEVENLABS_API_KEY not set", provider=self.name, retryable=False
            )
        from elevenlabs.client import AsyncElevenLabs

        self._client = AsyncElevenLabs(
            api_key=settings.elevenlabs_api_key,
            timeout=settings.elevenlabs_timeout,
        )
        self._default_voice = settings.elevenlabs_default_voice_id

    async def transcribe(self, audio_bytes: bytes, mime_type: str = "audio/webm") -> dict:
        try:
            result = await self._client.speech_to_text.convert(
                file=audio_bytes,
                model_id=settings.elevenlabs_model_stt,
            )
            return {
                "text": result.text,
                "language": getattr(result, "language_code", None),
                "duration_seconds": getattr(result, "duration", None),
            }
        except Exception as e:
            raise VoiceProviderError(
                f"ElevenLabs STT failed: {e}", provider=self.name
            ) from e

    async def synthesize(self, text: str, voice_id: str | None = None) -> AsyncIterator[bytes]:
        voice = voice_id or self._default_voice
        try:
            response = await self._client.text_to_speech.convert(
                text=text,
                voice_id=voice,
                model_id=settings.elevenlabs_model_tts,
                output_format="mp3_44100_128",
            )
            async for chunk in response:
                yield chunk
        except Exception as e:
            raise VoiceProviderError(
                f"ElevenLabs TTS failed: {e}", provider=self.name
            ) from e

    async def list_voices(self) -> list[dict]:
        try:
            response = await self._client.voices.get_all()
            return [
                {
                    "voice_id": v.voice_id,
                    "name": v.name,
                    "language": getattr(v, "language", None),
                    "preview_url": getattr(v, "preview_url", None),
                }
                for v in response.voices
            ]
        except Exception as e:
            raise VoiceProviderError(
                f"ElevenLabs list_voices failed: {e}", provider=self.name
            ) from e

    async def close(self) -> None:
        pass
