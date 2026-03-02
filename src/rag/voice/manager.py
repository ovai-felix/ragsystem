"""VoiceManager — provider fallback + circuit breaker."""

import logging
import time
from typing import AsyncIterator

from rag.config import settings
from rag.voice.provider import VoiceProvider, VoiceProviderError

logger = logging.getLogger(__name__)


class _CircuitBreaker:
    """Simple circuit breaker: opens after N failures, resets after cooldown."""

    def __init__(self, threshold: int, cooldown: int):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.open_since: float | None = None

    @property
    def is_open(self) -> bool:
        if self.open_since is None:
            return False
        if time.time() - self.open_since >= self.cooldown:
            self.reset()
            return False
        return True

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.threshold:
            self.open_since = time.time()
            logger.warning("Circuit breaker opened (failures=%d)", self.failures)

    def record_success(self) -> None:
        self.failures = 0
        self.open_since = None

    def reset(self) -> None:
        self.failures = 0
        self.open_since = None


class VoiceManager:
    """Manages voice providers with automatic fallback and circuit breaking."""

    def __init__(self):
        self._providers: list[VoiceProvider] = []
        self._breakers: dict[str, _CircuitBreaker] = {}
        self._init_providers()

    def _init_providers(self) -> None:
        primary = settings.voice_primary_provider
        provider_classes = self._get_provider_classes()

        # Order: primary first, then others
        ordered = []
        for name, cls in provider_classes.items():
            if name == primary:
                ordered.insert(0, (name, cls))
            else:
                ordered.append((name, cls))

        for name, cls in ordered:
            try:
                provider = cls()
                self._providers.append(provider)
                self._breakers[name] = _CircuitBreaker(
                    threshold=settings.voice_circuit_breaker_threshold,
                    cooldown=settings.voice_circuit_breaker_cooldown,
                )
                logger.info("Voice provider initialized: %s", name)
            except VoiceProviderError as e:
                if not e.retryable:
                    logger.info("Voice provider %s skipped: %s", name, e)
                else:
                    logger.warning("Voice provider %s failed to init: %s", name, e)

        if not self._providers:
            logger.warning("No voice providers available — voice endpoints will return 503")

    @staticmethod
    def _get_provider_classes() -> dict[str, type]:
        from rag.voice.elevenlabs import ElevenLabsProvider
        from rag.voice.minimax import MiniMaxProvider

        return {
            "elevenlabs": ElevenLabsProvider,
            "minimax": MiniMaxProvider,
        }

    @property
    def available(self) -> bool:
        return len(self._providers) > 0

    def _get_usable_providers(self) -> list[VoiceProvider]:
        return [p for p in self._providers if not self._breakers[p.name].is_open]

    async def transcribe(self, audio_bytes: bytes, mime_type: str = "audio/webm") -> dict:
        providers = self._get_usable_providers()
        if not providers:
            raise VoiceProviderError("No voice providers available", retryable=False)

        last_error: Exception | None = None
        for provider in providers:
            try:
                result = await provider.transcribe(audio_bytes, mime_type)
                result["provider"] = provider.name
                self._breakers[provider.name].record_success()
                return result
            except VoiceProviderError as e:
                last_error = e
                self._breakers[provider.name].record_failure()
                logger.warning("Provider %s STT failed, trying next: %s", provider.name, e)

        raise VoiceProviderError(f"All providers failed: {last_error}") from last_error

    async def synthesize(self, text: str, voice_id: str | None = None) -> AsyncIterator[bytes]:
        providers = self._get_usable_providers()
        if not providers:
            raise VoiceProviderError("No voice providers available", retryable=False)

        last_error: Exception | None = None
        for provider in providers:
            try:
                async for chunk in provider.synthesize(text, voice_id):
                    self._breakers[provider.name].record_success()
                    yield chunk
                return
            except VoiceProviderError as e:
                last_error = e
                self._breakers[provider.name].record_failure()
                logger.warning("Provider %s TTS failed, trying next: %s", provider.name, e)

        raise VoiceProviderError(f"All providers failed: {last_error}") from last_error

    async def list_voices(self) -> list[dict]:
        all_voices: list[dict] = []
        for provider in self._get_usable_providers():
            try:
                voices = await provider.list_voices()
                for v in voices:
                    v["provider"] = provider.name
                all_voices.extend(voices)
                self._breakers[provider.name].record_success()
            except VoiceProviderError as e:
                self._breakers[provider.name].record_failure()
                logger.warning("Provider %s list_voices failed: %s", provider.name, e)
        return all_voices

    async def close(self) -> None:
        for provider in self._providers:
            await provider.close()
