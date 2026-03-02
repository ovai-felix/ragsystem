"""Unit tests for voice_cli.py — audio helpers, VAD detector, WS client, REST client."""

import base64
import io
import json
import struct
import wave
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------


class TestPcmToWav:
    def test_produces_valid_wav(self):
        from voice_cli import pcm_to_wav

        # Generate 0.1s of silence at 16kHz int16
        num_samples = 1600
        pcm = b"\x00\x00" * num_samples  # int16 silence
        wav_bytes = pcm_to_wav(pcm, sample_rate=16000)

        # Parse the WAV header
        buf = io.BytesIO(wav_bytes)
        with wave.open(buf, "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == 16000
            assert wf.getnframes() == num_samples

    def test_roundtrip_data(self):
        from voice_cli import pcm_to_wav

        # Create known PCM data
        pcm = struct.pack("<" + "h" * 5, 0, 1000, -1000, 32767, -32768)
        wav_bytes = pcm_to_wav(pcm)

        buf = io.BytesIO(wav_bytes)
        with wave.open(buf, "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            assert frames == pcm


class TestComputeRms:
    def test_silence_is_zero(self):
        from voice_cli import compute_rms

        data = np.zeros(100, dtype=np.int16)
        assert compute_rms(data) == 0.0

    def test_positive_for_signal(self):
        from voice_cli import compute_rms

        data = np.array([1000, -1000, 1000, -1000], dtype=np.int16)
        assert compute_rms(data) == pytest.approx(1000.0)

    def test_empty_array(self):
        from voice_cli import compute_rms

        data = np.array([], dtype=np.int16)
        assert compute_rms(data) == 0.0


# ---------------------------------------------------------------------------
# VAD Detector
# ---------------------------------------------------------------------------


try:
    import webrtcvad as _webrtcvad_check

    _has_webrtcvad = True
except ImportError:
    _has_webrtcvad = False


@pytest.mark.skipif(not _has_webrtcvad, reason="webrtcvad not installed")
class TestVADDetector:
    def test_init_requires_webrtcvad(self):
        from voice_cli import VADDetector

        vad = VADDetector(aggressiveness=2)
        assert vad is not None

    def test_reset_clears_state(self):
        from voice_cli import VADDetector

        vad = VADDetector()
        vad._speech_detected = True
        vad._silence_count = 100
        vad.reset()
        assert not vad._speech_detected
        assert vad._silence_count == 0

    def test_should_stop_requires_speech_first(self):
        from voice_cli import VADDetector, VAD_SILENCE_FRAMES

        vad = VADDetector()
        vad._silence_count = VAD_SILENCE_FRAMES + 10
        assert not vad.should_stop()

    def test_should_stop_after_speech_and_silence(self):
        from voice_cli import VADDetector, VAD_SILENCE_FRAMES

        vad = VADDetector()
        vad._speech_detected = True
        vad._silence_count = VAD_SILENCE_FRAMES
        assert vad.should_stop()

    def test_is_speech_with_silence_frame(self):
        from voice_cli import FRAME_SIZE, VADDetector

        vad = VADDetector(aggressiveness=3)
        silent_frame = b"\x00\x00" * FRAME_SIZE
        result = vad.is_speech(silent_frame)
        assert result is False


# ---------------------------------------------------------------------------
# Audio Recorder
# ---------------------------------------------------------------------------


class TestAudioRecorder:
    def test_initial_state(self):
        from voice_cli import AudioRecorder

        rec = AudioRecorder()
        assert rec.rms == 0.0
        assert rec._recording is False
        assert rec._frames == []


# ---------------------------------------------------------------------------
# Audio Player
# ---------------------------------------------------------------------------


class TestAudioPlayer:
    def test_initial_state(self):
        from voice_cli import AudioPlayer

        player = AudioPlayer()
        assert not player.is_playing

    def test_stop_when_not_playing(self):
        from voice_cli import AudioPlayer

        player = AudioPlayer()
        # Should not raise
        player.stop()
        assert not player.is_playing


# ---------------------------------------------------------------------------
# WebSocket Client
# ---------------------------------------------------------------------------


class TestVoiceWSClient:
    def test_message_construction(self):
        """Test that message dicts are well-formed."""
        # audio_start
        msg = {"type": "audio_start", "session_id": "s1", "voice_id": "v1"}
        assert json.loads(json.dumps(msg)) == msg

        # audio_chunk
        data = base64.b64encode(b"audio data").decode("ascii")
        msg = {"type": "audio_chunk", "data": data}
        assert base64.b64decode(msg["data"]) == b"audio data"

        # audio_end
        msg = {"type": "audio_end"}
        assert msg["type"] == "audio_end"

        # interrupt
        msg = {"type": "interrupt"}
        assert msg["type"] == "interrupt"

    def test_handler_registration(self):
        from voice_cli import VoiceWSClient

        client = VoiceWSClient("ws://localhost:8002", "fake-token")

        called = []

        def handler(msg):
            called.append(msg)

        client.on("transcript", handler)
        assert "transcript" in client._handlers

    def test_initial_state(self):
        from voice_cli import VoiceWSClient

        client = VoiceWSClient("ws://localhost:8002", "token")
        assert not client.connected
        assert client._ws is None


# ---------------------------------------------------------------------------
# REST Client
# ---------------------------------------------------------------------------


class TestVoiceRESTClient:
    def test_url_conversion(self):
        from voice_cli import VoiceRESTClient

        client = VoiceRESTClient("ws://localhost:8002", "token")
        assert client._base == "http://localhost:8002"

    def test_wss_url_conversion(self):
        from voice_cli import VoiceRESTClient

        client = VoiceRESTClient("wss://example.com", "token")
        assert client._base == "https://example.com"


# ---------------------------------------------------------------------------
# Waveform rendering
# ---------------------------------------------------------------------------


class TestRenderWaveform:
    def test_zero_rms(self):
        from voice_cli import render_waveform

        result = render_waveform(0.0, width=10)
        assert "░" * 10 in result

    def test_high_rms(self):
        from voice_cli import render_waveform

        result = render_waveform(10000.0, width=10)
        assert "█" * 10 in result

    def test_medium_rms(self):
        from voice_cli import render_waveform

        result = render_waveform(250.0, width=40)
        # Should have some filled and some empty
        assert "█" in result
        assert "░" in result
