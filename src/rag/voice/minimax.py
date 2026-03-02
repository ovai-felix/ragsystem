"""MiniMax voice provider — STT + TTS via httpx."""

import logging
from typing import AsyncIterator

import httpx

from rag.config import settings
from rag.voice.provider import VoiceProvider, VoiceProviderError

logger = logging.getLogger(__name__)


class MiniMaxProvider(VoiceProvider):
    name = "minimax"

    def __init__(self):
        if not settings.minimax_api_key:
            raise VoiceProviderError(
                "MINIMAX_API_KEY not set", provider=self.name, retryable=False
            )
        self._client = httpx.AsyncClient(
            base_url=settings.minimax_base_url,
            timeout=settings.minimax_timeout,
            headers={"Authorization": f"Bearer {settings.minimax_api_key}"},
        )
        self._group_id = settings.minimax_group_id

    async def transcribe(self, audio_bytes: bytes, mime_type: str = "audio/webm") -> dict:
        try:
            resp = await self._client.post(
                f"/audio/speech-to-text?GroupId={self._group_id}",
                files={"file": ("audio.webm", audio_bytes, mime_type)},
                data={"model": settings.minimax_model_stt},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "text": data.get("text", ""),
                "language": data.get("language"),
                "duration_seconds": data.get("duration"),
            }
        except httpx.HTTPStatusError as e:
            raise VoiceProviderError(
                f"MiniMax STT HTTP {e.response.status_code}: {e.response.text}",
                provider=self.name,
            ) from e
        except Exception as e:
            raise VoiceProviderError(
                f"MiniMax STT failed: {e}", provider=self.name
            ) from e

    async def synthesize(self, text: str, voice_id: str | None = None) -> AsyncIterator[bytes]:
        voice = voice_id or "male-qn-qingse"
        payload = {
            "model": settings.minimax_model_tts,
            "text": text,
            "voice_setting": {"voice_id": voice},
            "audio_setting": {"format": "mp3", "sample_rate": 44100},
        }
        try:
            async with self._client.stream(
                "POST",
                f"/text_to_speech?GroupId={self._group_id}",
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for chunk in resp.aiter_bytes(chunk_size=4096):
                    yield chunk
        except httpx.HTTPStatusError as e:
            raise VoiceProviderError(
                f"MiniMax TTS HTTP {e.response.status_code}",
                provider=self.name,
            ) from e
        except Exception as e:
            raise VoiceProviderError(
                f"MiniMax TTS failed: {e}", provider=self.name
            ) from e

    async def list_voices(self) -> list[dict]:
        # MiniMax doesn't have a voices listing API — return built-in options
        return [
            {"voice_id": "male-qn-qingse", "name": "Qingse (Male)", "language": "zh", "preview_url": None},
            {"voice_id": "female-shaonv", "name": "Shaonv (Female)", "language": "zh", "preview_url": None},
            {"voice_id": "male-qn-jingying", "name": "Jingying (Male)", "language": "zh", "preview_url": None},
            {"voice_id": "female-yujie", "name": "Yujie (Female)", "language": "zh", "preview_url": None},
        ]

    async def close(self) -> None:
        await self._client.aclose()
