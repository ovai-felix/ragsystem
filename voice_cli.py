#!/usr/bin/env python3
"""CLI Voice Client — push-to-talk / VAD voice interaction with the RAG system.

Usage:
  python voice_cli.py --mode ptt          # push-to-talk (Enter to record)
  python voice_cli.py --mode vad          # hands-free (auto-detect speech)
  python voice_cli.py --voice "Rachel"    # specific voice
  python voice_cli.py --server ws://localhost:8002
"""

import asyncio
import base64
import io
import json
import logging
import struct
import sys
import threading
import time
import wave
from typing import Callable

import click
import numpy as np
import sounddevice as sd
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.text import Text

try:
    import webrtcvad
except ImportError:
    webrtcvad = None

try:
    import websockets
    import websockets.asyncio.client
except ImportError:
    websockets = None

logger = logging.getLogger(__name__)
console = Console()

# Audio constants
SAMPLE_RATE = 16000
CHANNELS = 1
DTYPE = "int16"
FRAME_DURATION_MS = 30  # VAD frame size
FRAME_SIZE = int(SAMPLE_RATE * FRAME_DURATION_MS / 1000)
VAD_SILENCE_FRAMES = 50  # ~1.5s of silence to stop


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------


def pcm_to_wav(pcm_data: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Wrap raw PCM int16 data in a WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)  # int16 = 2 bytes
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_data)
    return buf.getvalue()


def compute_rms(data: np.ndarray) -> float:
    """Compute RMS level of audio data for visualization."""
    if len(data) == 0:
        return 0.0
    return float(np.sqrt(np.mean(data.astype(np.float64) ** 2)))


# ---------------------------------------------------------------------------
# Audio Recorder (sounddevice)
# ---------------------------------------------------------------------------


class AudioRecorder:
    """Records audio from the default input device using sounddevice."""

    def __init__(self, on_audio_chunk: Callable[[bytes], None] | None = None):
        self._recording = False
        self._frames: list[bytes] = []
        self._stream: sd.InputStream | None = None
        self._on_chunk = on_audio_chunk
        self._rms = 0.0

    @property
    def rms(self) -> float:
        return self._rms

    def start(self) -> None:
        self._frames = []
        self._recording = True
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=DTYPE,
            blocksize=FRAME_SIZE,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> bytes:
        """Stop recording and return WAV bytes."""
        self._recording = False
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        pcm = b"".join(self._frames)
        self._frames = []
        return pcm_to_wav(pcm)

    def _callback(self, indata: np.ndarray, frames: int, time_info, status):
        if not self._recording:
            return
        raw = indata.tobytes()
        self._frames.append(raw)
        self._rms = compute_rms(indata.flatten())
        if self._on_chunk:
            self._on_chunk(raw)


# ---------------------------------------------------------------------------
# VAD (Voice Activity Detection)
# ---------------------------------------------------------------------------


class VADDetector:
    """Wraps webrtcvad for speech start/stop detection."""

    def __init__(self, aggressiveness: int = 2):
        if webrtcvad is None:
            raise RuntimeError("webrtcvad not installed — pip install webrtcvad")
        self._vad = webrtcvad.Vad(aggressiveness)
        self._silence_count = 0
        self._speech_detected = False

    def is_speech(self, frame: bytes) -> bool:
        """Check if a 30ms PCM frame contains speech."""
        # webrtcvad expects 16-bit mono at 16kHz
        try:
            result = self._vad.is_speech(frame, SAMPLE_RATE)
        except Exception:
            return False
        if result:
            self._speech_detected = True
            self._silence_count = 0
        else:
            self._silence_count += 1
        return result

    def should_stop(self) -> bool:
        """True if speech was detected and enough silence followed."""
        return self._speech_detected and self._silence_count >= VAD_SILENCE_FRAMES

    def reset(self) -> None:
        self._silence_count = 0
        self._speech_detected = False


# ---------------------------------------------------------------------------
# Audio Player (sounddevice)
# ---------------------------------------------------------------------------


class AudioPlayer:
    """Plays MP3/WAV audio bytes through the default output device."""

    def __init__(self):
        self._playing = False
        self._stop_event = threading.Event()

    @property
    def is_playing(self) -> bool:
        return self._playing

    def play_mp3_bytes(self, data: bytes) -> None:
        """Play raw MP3 bytes. Decodes to PCM first."""
        # Try using soundfile for decoding if available, else raw play
        try:
            import soundfile as sf

            buf = io.BytesIO(data)
            audio_data, sr = sf.read(buf, dtype="float32")
            self._play_array(audio_data, sr)
        except ImportError:
            # Fallback: try to play as raw PCM (assumes WAV-like data)
            self._play_raw(data)

    def play_wav_bytes(self, data: bytes) -> None:
        """Play WAV bytes."""
        buf = io.BytesIO(data)
        try:
            import soundfile as sf

            audio_data, sr = sf.read(buf, dtype="float32")
            self._play_array(audio_data, sr)
        except ImportError:
            buf.seek(0)
            with wave.open(buf, "rb") as wf:
                sr = wf.getframerate()
                frames = wf.readframes(wf.getnframes())
                arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                self._play_array(arr, sr)

    def _play_array(self, data: np.ndarray, sample_rate: int) -> None:
        self._playing = True
        self._stop_event.clear()
        try:
            sd.play(data, samplerate=sample_rate)
            # Wait for playback to finish or stop
            while sd.get_stream().active and not self._stop_event.is_set():
                sd.sleep(100)
        except Exception as e:
            logger.debug("Playback error: %s", e)
        finally:
            self._playing = False

    def _play_raw(self, data: bytes) -> None:
        """Last-resort: try playing raw bytes as int16 PCM at 24kHz."""
        arr = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
        self._play_array(arr, 24000)

    def stop(self) -> None:
        self._stop_event.set()
        sd.stop()
        self._playing = False


# ---------------------------------------------------------------------------
# WebSocket Client
# ---------------------------------------------------------------------------


class VoiceWSClient:
    """WebSocket client for the /voice/ws endpoint."""

    def __init__(self, server_url: str, token: str):
        self._url = f"{server_url}/voice/ws?token={token}"
        self._ws = None
        self._connected = False
        self._handlers: dict[str, Callable] = {}

    def on(self, event: str, handler: Callable) -> None:
        self._handlers[event] = handler

    async def connect(self) -> None:
        if websockets is None:
            raise RuntimeError("websockets not installed — pip install websockets")
        self._ws = await websockets.asyncio.client.connect(self._url)
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False
        if self._ws:
            await self._ws.close()
            self._ws = None

    async def send(self, msg: dict) -> None:
        if self._ws:
            await self._ws.send(json.dumps(msg))

    async def send_audio_start(self, session_id: str, voice_id: str) -> None:
        await self.send({
            "type": "audio_start",
            "session_id": session_id,
            "voice_id": voice_id,
        })

    async def send_audio_chunk(self, data: bytes) -> None:
        b64 = base64.b64encode(data).decode("ascii")
        await self.send({"type": "audio_chunk", "data": b64})

    async def send_audio_end(self) -> None:
        await self.send({"type": "audio_end"})

    async def send_interrupt(self) -> None:
        await self.send({"type": "interrupt"})

    async def listen(self) -> None:
        """Listen for messages and dispatch to handlers."""
        if not self._ws:
            return
        try:
            async for raw in self._ws:
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                msg_type = msg.get("type", "")
                handler = self._handlers.get(msg_type)
                if handler:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(msg)
                    else:
                        handler(msg)
        except Exception:
            pass
        finally:
            self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected


# ---------------------------------------------------------------------------
# REST fallback client (for when WebSocket is not needed)
# ---------------------------------------------------------------------------


class VoiceRESTClient:
    """Simple REST client for voice endpoints."""

    def __init__(self, server_url: str, token: str):
        self._base = server_url.replace("ws://", "http://").replace("wss://", "https://")
        self._token = token

    async def login(self, username: str, password: str) -> str:
        """Login and return JWT token."""
        import httpx

        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{self._base}/auth/token",
                json={"username": username, "password": password},
            )
            res.raise_for_status()
            return res.json()["access_token"]

    async def list_voices(self) -> list[dict]:
        import httpx

        async with httpx.AsyncClient() as client:
            res = await client.get(
                f"{self._base}/voice/voices",
                headers={"Authorization": f"Bearer {self._token}"},
            )
            res.raise_for_status()
            return res.json()

    async def stt(self, wav_bytes: bytes) -> dict:
        import httpx

        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{self._base}/voice/stt",
                headers={"Authorization": f"Bearer {self._token}"},
                files={"file": ("recording.wav", wav_bytes, "audio/wav")},
                timeout=30.0,
            )
            res.raise_for_status()
            return res.json()

    async def chat(self, wav_bytes: bytes, session_id: str, voice_id: str | None) -> tuple[bytes, dict]:
        """POST /voice/chat → returns (audio_bytes, headers_dict)."""
        import httpx

        data = {"session_id": session_id}
        if voice_id:
            data["voice_id"] = voice_id

        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{self._base}/voice/chat",
                headers={"Authorization": f"Bearer {self._token}"},
                files={"file": ("recording.wav", wav_bytes, "audio/wav")},
                data=data,
                timeout=60.0,
            )
            res.raise_for_status()
            headers = {
                "transcript": res.headers.get("x-transcript", ""),
                "session_id": res.headers.get("x-session-id", ""),
                "citations": res.headers.get("x-citations", "[]"),
            }
            return res.content, headers

    async def get_usage(self) -> dict:
        import httpx

        async with httpx.AsyncClient() as client:
            res = await client.get(
                f"{self._base}/voice/usage",
                headers={"Authorization": f"Bearer {self._token}"},
            )
            res.raise_for_status()
            return res.json()


# ---------------------------------------------------------------------------
# Terminal UI
# ---------------------------------------------------------------------------


def render_waveform(rms: float, width: int = 40) -> str:
    """Render a simple waveform bar from RMS level."""
    level = min(int(rms / 500 * width), width)  # Scale for int16 range
    bar = "█" * level + "░" * (width - level)
    return f"[green]{bar}[/green]"


def print_transcript(role: str, text: str) -> None:
    if role == "user":
        console.print(f"\n[bold cyan]You:[/bold cyan] {text}")
    else:
        console.print(f"\n[bold green]Assistant:[/bold green] {text}")


def print_citations(citations_json: str) -> None:
    try:
        citations = json.loads(citations_json)
        if citations:
            console.print("[dim]Sources:[/dim]")
            for i, c in enumerate(citations, 1):
                source = c.get("source_path", "unknown")
                snippet = c.get("snippet", "")[:80]
                console.print(f"  [dim]{i}. {source}: {snippet}...[/dim]")
    except json.JSONDecodeError:
        pass


# ---------------------------------------------------------------------------
# Main interaction loops
# ---------------------------------------------------------------------------


async def ptt_loop_rest(
    rest_client: VoiceRESTClient,
    session_id: str,
    voice_id: str | None,
    player: AudioPlayer,
) -> None:
    """Push-to-talk loop using REST endpoints."""
    console.print(
        Panel(
            "[bold]Push-to-Talk Mode (REST)[/bold]\n"
            "Press [cyan]Enter[/cyan] to start recording, [cyan]Enter[/cyan] again to stop.\n"
            "Type [cyan]quit[/cyan] to exit.",
            title="Voice CLI",
            border_style="blue",
        )
    )

    recorder = AudioRecorder()

    while True:
        try:
            user_input = await asyncio.get_event_loop().run_in_executor(
                None, lambda: input("\n[Press Enter to record, 'quit' to exit] ")
            )
        except (EOFError, KeyboardInterrupt):
            break

        if user_input.strip().lower() in ("quit", "exit", "q"):
            break

        # Start recording
        console.print("[yellow]Recording... Press Enter to stop[/yellow]")
        recorder.start()

        # Show waveform while recording
        stop_display = threading.Event()

        def display_waveform():
            while not stop_display.is_set():
                bar = render_waveform(recorder.rms)
                console.print(f"\r  {bar}", end="")
                time.sleep(0.1)

        display_thread = threading.Thread(target=display_waveform, daemon=True)
        display_thread.start()

        await asyncio.get_event_loop().run_in_executor(None, input)
        stop_display.set()

        wav_bytes = recorder.stop()
        console.print("\n[yellow]Processing...[/yellow]")

        try:
            audio_response, headers = await rest_client.chat(
                wav_bytes, session_id, voice_id
            )
            session_id = headers.get("session_id", session_id) or session_id
            transcript = headers.get("transcript", "(voice input)")
            citations = headers.get("citations", "[]")

            print_transcript("user", transcript)
            print_transcript("assistant", "(audio response)")
            print_citations(citations)

            # Play the audio response
            if audio_response:
                console.print("[dim]Playing response...[/dim]")
                await asyncio.get_event_loop().run_in_executor(
                    None, player.play_mp3_bytes, audio_response
                )

        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


async def vad_loop_rest(
    rest_client: VoiceRESTClient,
    session_id: str,
    voice_id: str | None,
    player: AudioPlayer,
) -> None:
    """VAD (hands-free) loop using REST endpoints."""
    if webrtcvad is None:
        console.print("[red]webrtcvad not installed. Install with: pip install webrtcvad[/red]")
        return

    console.print(
        Panel(
            "[bold]Hands-Free Mode (VAD + REST)[/bold]\n"
            "Start speaking — recording begins automatically.\n"
            "Silence for ~1.5s stops recording and sends to server.\n"
            "Press [cyan]Ctrl+C[/cyan] to exit.",
            title="Voice CLI",
            border_style="green",
        )
    )

    vad = VADDetector(aggressiveness=2)
    recorder = AudioRecorder()

    while True:
        try:
            console.print("\n[dim]Listening...[/dim]")
            vad.reset()
            recorder.start()

            # Wait for speech to start, then wait for silence
            speech_started = False
            while True:
                await asyncio.sleep(FRAME_DURATION_MS / 1000)

                if not recorder._frames:
                    continue

                # Check latest frame
                latest = recorder._frames[-1] if recorder._frames else b""
                if len(latest) >= FRAME_SIZE * 2:  # int16 = 2 bytes per sample
                    frame = latest[: FRAME_SIZE * 2]
                    is_speech = vad.is_speech(frame)

                    if is_speech and not speech_started:
                        speech_started = True
                        console.print("[green]Speech detected — recording...[/green]")

                    if speech_started:
                        bar = render_waveform(recorder.rms)
                        console.print(f"\r  {bar}", end="")

                    if vad.should_stop() and speech_started:
                        break

            wav_bytes = recorder.stop()
            console.print("\n[yellow]Processing...[/yellow]")

            audio_response, headers = await rest_client.chat(
                wav_bytes, session_id, voice_id
            )
            session_id = headers.get("session_id", session_id) or session_id
            transcript = headers.get("transcript", "(voice input)")
            citations = headers.get("citations", "[]")

            print_transcript("user", transcript)
            print_transcript("assistant", "(audio response)")
            print_citations(citations)

            if audio_response:
                console.print("[dim]Playing response...[/dim]")
                await asyncio.get_event_loop().run_in_executor(
                    None, player.play_mp3_bytes, audio_response
                )

        except KeyboardInterrupt:
            recorder.stop()
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            try:
                recorder.stop()
            except Exception:
                pass


async def ptt_loop_ws(
    ws_client: VoiceWSClient,
    session_id: str,
    voice_id: str,
    player: AudioPlayer,
) -> None:
    """Push-to-talk loop using WebSocket for lower latency."""
    console.print(
        Panel(
            "[bold]Push-to-Talk Mode (WebSocket)[/bold]\n"
            "Press [cyan]Enter[/cyan] to start recording, [cyan]Enter[/cyan] again to stop.\n"
            "Type [cyan]quit[/cyan] to exit.",
            title="Voice CLI",
            border_style="blue",
        )
    )

    recorder = AudioRecorder()
    audio_chunks: list[bytes] = []
    transcript_text = ""
    response_text = ""
    response_done = asyncio.Event()

    def on_transcript(msg):
        nonlocal transcript_text
        transcript_text = msg.get("text", "")
        if msg.get("is_final"):
            print_transcript("user", transcript_text)

    def on_audio_chunk(msg):
        data = msg.get("data", "")
        try:
            audio_chunks.append(base64.b64decode(data))
        except Exception:
            pass

    def on_text_response(msg):
        nonlocal response_text
        answer = msg.get("answer", "")
        if answer:
            response_text = answer

    def on_audio_done(msg):
        if response_text:
            print_transcript("assistant", response_text)
        response_done.set()

    def on_error(msg):
        console.print(f"[red]Server error: {msg.get('message', '')}[/red]")
        response_done.set()

    ws_client.on("transcript", on_transcript)
    ws_client.on("audio_chunk", on_audio_chunk)
    ws_client.on("text_response", on_text_response)
    ws_client.on("audio_done", on_audio_done)
    ws_client.on("error", on_error)

    # Connect and start listening
    await ws_client.connect()
    listen_task = asyncio.create_task(ws_client.listen())

    try:
        while ws_client.connected:
            user_input = await asyncio.get_event_loop().run_in_executor(
                None, lambda: input("\n[Press Enter to record, 'quit' to exit] ")
            )

            if user_input.strip().lower() in ("quit", "exit", "q"):
                break

            # Interrupt if something is playing
            if player.is_playing:
                await ws_client.send_interrupt()
                player.stop()

            # Start recording
            console.print("[yellow]Recording... Press Enter to stop[/yellow]")
            audio_chunks.clear()
            transcript_text = ""
            response_text = ""
            response_done.clear()

            await ws_client.send_audio_start(session_id, voice_id)
            recorder.start()

            # Stream chunks while recording
            chunk_buf: list[bytes] = []

            def on_audio_data(raw_chunk: bytes):
                chunk_buf.append(raw_chunk)

            recorder._on_chunk = on_audio_data

            # Wait for Enter to stop
            await asyncio.get_event_loop().run_in_executor(None, input)
            wav_bytes = recorder.stop()

            # Send accumulated audio as a single chunk
            b64_audio = base64.b64encode(wav_bytes).decode("ascii")
            await ws_client.send({"type": "audio_chunk", "data": b64_audio})
            await ws_client.send_audio_end()

            console.print("[yellow]Processing...[/yellow]")

            # Wait for response
            try:
                await asyncio.wait_for(response_done.wait(), timeout=60)
            except asyncio.TimeoutError:
                console.print("[red]Response timed out[/red]")
                continue

            # Play collected audio
            if audio_chunks:
                combined = b"".join(audio_chunks)
                console.print("[dim]Playing response...[/dim]")
                await asyncio.get_event_loop().run_in_executor(
                    None, player.play_mp3_bytes, combined
                )

    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        await ws_client.disconnect()
        listen_task.cancel()


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


async def authenticate(server_url: str, token: str | None) -> str:
    """Get JWT token — use provided token or prompt for login."""
    if token:
        return token

    http_url = server_url.replace("ws://", "http://").replace("wss://", "https://")
    console.print("[bold]Authentication required[/bold]")
    username = click.prompt("Username")
    password = click.prompt("Password", hide_input=True)

    rest = VoiceRESTClient(server_url, "")
    try:
        jwt_token = await rest.login(username, password)
        console.print("[green]Authenticated successfully[/green]")
        return jwt_token
    except Exception as e:
        console.print(f"[red]Authentication failed: {e}[/red]")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Voice selection
# ---------------------------------------------------------------------------


async def select_voice(
    rest_client: VoiceRESTClient, voice_name: str | None
) -> str | None:
    """Select a voice by name or interactively."""
    try:
        voices = await rest_client.list_voices()
    except Exception:
        console.print("[yellow]Could not fetch voices — using default[/yellow]")
        return None

    if not voices:
        console.print("[yellow]No voices available — using default[/yellow]")
        return None

    # If name provided, find matching voice
    if voice_name:
        for v in voices:
            if v["name"].lower() == voice_name.lower():
                console.print(f"[green]Using voice: {v['name']} ({v['provider']})[/green]")
                return v["voice_id"]
        console.print(f"[yellow]Voice '{voice_name}' not found — showing picker[/yellow]")

    # Interactive picker
    console.print("\n[bold]Available voices:[/bold]")
    for i, v in enumerate(voices, 1):
        provider = v.get("provider", "")
        lang = v.get("language", "")
        console.print(f"  {i}. {v['name']} [dim]({provider}{', ' + lang if lang else ''})[/dim]")

    while True:
        choice = click.prompt("Select voice number (or Enter for default)", default="1")
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(voices):
                selected = voices[idx]
                console.print(f"[green]Using voice: {selected['name']}[/green]")
                return selected["voice_id"]
        except ValueError:
            pass
        console.print("[red]Invalid selection[/red]")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


@click.command()
@click.option("--mode", type=click.Choice(["ptt", "vad"]), default="ptt", help="Interaction mode")
@click.option("--voice", default=None, help="Voice name (e.g. 'Rachel')")
@click.option("--server", default="ws://localhost:8002", help="Server WebSocket URL")
@click.option("--token", default=None, envvar="RAG_TOKEN", help="JWT token (or set RAG_TOKEN env)")
@click.option("--use-ws", is_flag=True, default=False, help="Use WebSocket instead of REST")
@click.option("--session", default="", help="Session ID for multi-turn conversation")
def main(mode: str, voice: str | None, server: str, token: str | None, use_ws: bool, session: str):
    """CLI Voice Client for the RAG system."""
    console.print(
        Panel(
            "[bold blue]RAG Voice CLI[/bold blue]\n"
            f"Server: {server}\n"
            f"Mode: {mode.upper()}\n"
            f"Transport: {'WebSocket' if use_ws else 'REST'}",
            border_style="blue",
        )
    )

    async def run():
        # Authenticate
        jwt_token = await authenticate(server, token)

        # Create clients
        rest_client = VoiceRESTClient(server, jwt_token)
        player = AudioPlayer()

        # Select voice
        voice_id = await select_voice(rest_client, voice)

        session_id = session

        if use_ws:
            ws_client = VoiceWSClient(server, jwt_token)
            await ptt_loop_ws(ws_client, session_id, voice_id or "", player)
        elif mode == "ptt":
            await ptt_loop_rest(rest_client, session_id, voice_id, player)
        elif mode == "vad":
            await vad_loop_rest(rest_client, session_id, voice_id, player)

        console.print("\n[bold]Goodbye![/bold]")

    asyncio.run(run())


if __name__ == "__main__":
    main()
