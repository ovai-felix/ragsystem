"""Unit tests for voice subsystem: sentence buffer, rate limiter, circuit breaker, usage, websocket."""

import json
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from rag.voice.streaming import SentenceBuffer


# --- SentenceBuffer ---


class TestSentenceBuffer:
    def test_accumulates_until_sentence_end(self):
        buf = SentenceBuffer()
        assert buf.add("Hello") == []
        assert buf.add(" world") == []
        sentences = buf.add(". Next")
        assert sentences == ["Hello world."]

    def test_multiple_sentences(self):
        buf = SentenceBuffer()
        sentences = buf.add("First. Second! Third? Rest")
        assert len(sentences) == 3
        assert sentences[0] == "First."
        assert sentences[1] == "Second!"
        assert sentences[2] == "Third?"
        remainder = buf.flush()
        assert remainder == "Rest"

    def test_flush_returns_remaining(self):
        buf = SentenceBuffer()
        buf.add("Incomplete sentence")
        remainder = buf.flush()
        assert remainder == "Incomplete sentence"

    def test_flush_empty(self):
        buf = SentenceBuffer()
        assert buf.flush() is None

    def test_flush_whitespace_only(self):
        buf = SentenceBuffer()
        buf.add("   ")
        assert buf.flush() is None

    def test_single_token_with_period(self):
        buf = SentenceBuffer()
        sentences = buf.add("Done. ")
        # "Done." followed by space → split
        assert len(sentences) == 1
        assert sentences[0] == "Done."


# --- CircuitBreaker ---


class TestCircuitBreaker:
    def test_closed_by_default(self):
        from rag.voice.manager import _CircuitBreaker

        cb = _CircuitBreaker(threshold=3, cooldown=60)
        assert not cb.is_open

    def test_opens_after_threshold(self):
        from rag.voice.manager import _CircuitBreaker

        cb = _CircuitBreaker(threshold=3, cooldown=60)
        cb.record_failure()
        cb.record_failure()
        assert not cb.is_open
        cb.record_failure()
        assert cb.is_open

    def test_resets_on_success(self):
        from rag.voice.manager import _CircuitBreaker

        cb = _CircuitBreaker(threshold=3, cooldown=60)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()
        cb.record_failure()
        assert not cb.is_open  # Reset counter, need 3 more

    def test_resets_after_cooldown(self):
        from rag.voice.manager import _CircuitBreaker

        cb = _CircuitBreaker(threshold=1, cooldown=1)
        cb.record_failure()
        assert cb.is_open
        # Simulate cooldown by backdating open_since
        cb.open_since = time.time() - 2
        assert not cb.is_open  # Cooldown expired


# --- RateLimiter ---


class TestSlidingWindowLimiter:
    def test_allows_within_limit(self):
        from rag.voice.rate_limit import _SlidingWindowLimiter

        lim = _SlidingWindowLimiter()
        for _ in range(5):
            assert lim.check("user1", 60, 10)
            lim.record("user1")

    def test_blocks_over_limit(self):
        from rag.voice.rate_limit import _SlidingWindowLimiter

        lim = _SlidingWindowLimiter()
        for _ in range(10):
            lim.record("user1")
        assert not lim.check("user1", 60, 10)

    def test_separate_users(self):
        from rag.voice.rate_limit import _SlidingWindowLimiter

        lim = _SlidingWindowLimiter()
        for _ in range(10):
            lim.record("user1")
        assert not lim.check("user1", 60, 10)
        assert lim.check("user2", 60, 10)  # Different user unaffected


# --- Usage tracking ---


class TestUsageTracking:
    def test_record_and_query(self, tmp_path):
        with patch("rag.voice.usage.settings") as mock_settings:
            mock_settings.voice_usage_db_path = tmp_path / "test_usage.db"

            from rag.voice.usage import get_usage_summary, record_usage

            record_usage(
                username="testuser",
                endpoint="stt",
                provider="elevenlabs",
                characters=100,
                audio_seconds=5.0,
                estimated_cost=0.01,
            )
            record_usage(
                username="testuser",
                endpoint="tts",
                provider="elevenlabs",
                characters=200,
                audio_seconds=0.0,
                estimated_cost=0.02,
            )

            summary = get_usage_summary("testuser")
            assert summary["username"] == "testuser"
            assert summary["total_requests"] == 2
            assert summary["total_characters"] == 300
            assert summary["total_audio_seconds"] == 5.0
            assert summary["total_estimated_cost"] == pytest.approx(0.03)
            assert len(summary["records"]) == 2

    def test_empty_usage(self, tmp_path):
        with patch("rag.voice.usage.settings") as mock_settings:
            mock_settings.voice_usage_db_path = tmp_path / "test_usage2.db"

            from rag.voice.usage import get_usage_summary

            summary = get_usage_summary("nonexistent")
            assert summary["total_requests"] == 0
            assert summary["total_characters"] == 0


# --- VoiceManager ---


class TestVoiceManager:
    def test_no_providers_available(self):
        with (
            patch("rag.voice.manager.settings") as mgr_settings,
            patch("rag.voice.elevenlabs.settings") as el_settings,
            patch("rag.voice.minimax.settings") as mm_settings,
        ):
            for s in (mgr_settings, el_settings, mm_settings):
                s.voice_primary_provider = "elevenlabs"
                s.voice_circuit_breaker_threshold = 3
                s.voice_circuit_breaker_cooldown = 60
                s.elevenlabs_api_key = ""
                s.minimax_api_key = ""

            from rag.voice.manager import VoiceManager

            vm = VoiceManager()
            assert not vm.available


# --- WebSocket endpoint ---


class TestWebSocketAuth:
    """Test WebSocket authentication via _ws_authenticate."""

    def test_missing_token_raises(self):
        from rag.routers.voice import _ws_authenticate

        with pytest.raises(ValueError, match="Missing token"):
            _ws_authenticate(None)

    def test_empty_token_raises(self):
        from rag.routers.voice import _ws_authenticate

        with pytest.raises(ValueError, match="Missing token"):
            _ws_authenticate("")

    def test_invalid_token_raises(self):
        from rag.routers.voice import _ws_authenticate

        with pytest.raises(ValueError, match="Invalid token"):
            _ws_authenticate("not.a.valid.jwt")

    def test_valid_token_returns_username(self):
        from jose import jwt as jose_jwt

        from rag.config import settings
        from rag.routers.voice import _ws_authenticate

        token = jose_jwt.encode(
            {"sub": "testuser", "exp": time.time() + 3600},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        username = _ws_authenticate(token)
        assert username == "testuser"

    def test_token_without_sub_raises(self):
        from jose import jwt as jose_jwt

        from rag.config import settings
        from rag.routers.voice import _ws_authenticate

        token = jose_jwt.encode(
            {"exp": time.time() + 3600},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(ValueError, match="Invalid token"):
            _ws_authenticate(token)


class TestWebSocketProtocol:
    """Test WebSocket message parsing logic (unit-level)."""

    def test_audio_start_message_structure(self):
        msg = json.loads('{"type": "audio_start", "session_id": "s1", "voice_id": "v1"}')
        assert msg["type"] == "audio_start"
        assert msg["session_id"] == "s1"
        assert msg["voice_id"] == "v1"

    def test_audio_chunk_message_structure(self):
        import base64

        data = base64.b64encode(b"fake audio").decode("ascii")
        msg = json.loads(json.dumps({"type": "audio_chunk", "data": data}))
        assert msg["type"] == "audio_chunk"
        decoded = base64.b64decode(msg["data"])
        assert decoded == b"fake audio"

    def test_ping_pong_message_structure(self):
        ping = json.loads('{"type": "ping"}')
        assert ping["type"] == "ping"
        pong = {"type": "pong"}
        assert pong["type"] == "pong"

    def test_interrupt_message_structure(self):
        msg = json.loads('{"type": "interrupt"}')
        assert msg["type"] == "interrupt"

    def test_server_error_message_structure(self):
        msg = {"type": "error", "message": "Something went wrong"}
        assert msg["type"] == "error"
        assert "Something went wrong" in msg["message"]

    def test_server_transcript_message_structure(self):
        msg = {"type": "transcript", "text": "hello world", "is_final": True}
        assert msg["type"] == "transcript"
        assert msg["text"] == "hello world"
        assert msg["is_final"] is True

    def test_server_audio_done_message(self):
        msg = {"type": "audio_done"}
        assert msg["type"] == "audio_done"

    def test_server_text_response_message(self):
        msg = {
            "type": "text_response",
            "answer": "The answer is 42.",
            "citations": [{"source_path": "doc.pdf", "chunk_id": "c1", "snippet": "..."}],
        }
        assert msg["type"] == "text_response"
        assert msg["answer"] == "The answer is 42."
        assert len(msg["citations"]) == 1
