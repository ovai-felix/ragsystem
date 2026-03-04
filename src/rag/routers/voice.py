"""Voice REST + WebSocket endpoints — STT, TTS, query, chat, voices, usage, WS."""

import asyncio
import base64
import json
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from jose import JWTError, jwt

from rag.config import settings
from rag.generator import build_citations
from rag.models import (
    STTResponse,
    TTSRequest,
    VoiceInfo,
    VoiceQueryResponse,
    VoiceUsageSummary,
)
from rag.voice.provider import VoiceProviderError
from rag.voice.rate_limit import voice_rate_limit, _limiter
from rag.voice.streaming import StreamingTTSOrchestrator
from rag.voice.usage import get_usage_summary, record_usage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["voice"])


# --- POST /voice/query-webhook (no JWT — called by ElevenLabs agent) ---


@router.post("/query-webhook")
@router.post("/query-webhook/{vertical}")
async def query_webhook(body: dict, vertical: str | None = None):
    """Webhook endpoint for ElevenLabs Conversational AI agent.

    Receives a query from the phone agent, runs RAG pipeline, returns answer.
    No JWT auth — this is called by ElevenLabs servers, not end users.
    Optional vertical path param filters to vertical-specific sources.
    """
    query = body.get("query", "")
    if not query:
        return {"answer": "No query provided.", "sources": []}

    ret = _get_retriever()
    gen = _get_generator()

    filters = {"vertical": vertical} if vertical else None
    chunks = ret.retrieve(query, filters=filters)
    answer, citations = gen.generate(query, chunks)

    sources = [
        {"source": c.source_path, "snippet": c.snippet[:200]}
        for c in citations[:5]
    ]

    logger.info("Phone webhook query (%s): %r -> %d sources", vertical or "all", query[:80], len(sources))

    return {"answer": answer, "sources": sources}


def _get_voice_manager():
    from rag.server import voice_manager

    if voice_manager is None or not voice_manager.available:
        raise HTTPException(503, "Voice services unavailable")
    return voice_manager


def _get_retriever():
    from rag.server import retriever

    if retriever is None:
        raise HTTPException(503, "Retriever not initialized")
    return retriever


def _get_generator():
    from rag.server import generator

    if generator is None:
        raise HTTPException(503, "Generator not initialized")
    return generator


def _get_session_manager():
    from rag.server import session_manager

    if session_manager is None:
        raise HTTPException(503, "Session manager not initialized")
    return session_manager


# --- POST /voice/stt ---


@router.post("/stt", response_model=STTResponse)
async def speech_to_text(
    file: UploadFile = File(...),
    current_user: str = Depends(voice_rate_limit),
):
    vm = _get_voice_manager()
    audio_bytes = await file.read()
    content_type = file.content_type or "audio/webm"

    try:
        result = await vm.transcribe(audio_bytes, content_type)
    except VoiceProviderError as e:
        raise HTTPException(502, f"STT failed: {e}") from e

    record_usage(
        username=current_user,
        endpoint="stt",
        provider=result.get("provider", ""),
        audio_seconds=result.get("duration_seconds", 0.0) or 0.0,
    )

    return STTResponse(
        text=result["text"],
        language=result.get("language"),
        duration_seconds=result.get("duration_seconds"),
        provider=result.get("provider", ""),
    )


# --- POST /voice/tts ---


@router.post("/tts")
async def text_to_speech(
    req: TTSRequest,
    current_user: str = Depends(voice_rate_limit),
):
    vm = _get_voice_manager()

    async def audio_stream():
        try:
            async for chunk in vm.synthesize(req.text, req.voice_id):
                yield chunk
        except VoiceProviderError as e:
            logger.error("TTS streaming error: %s", e)

    record_usage(
        username=current_user,
        endpoint="tts",
        provider=req.provider or "",
        characters=len(req.text),
    )

    return StreamingResponse(audio_stream(), media_type="audio/mpeg")


# --- POST /voice/query ---


@router.post("/query", response_model=VoiceQueryResponse)
async def voice_query(
    file: UploadFile = File(...),
    current_user: str = Depends(voice_rate_limit),
):
    vm = _get_voice_manager()
    ret = _get_retriever()
    gen = _get_generator()

    audio_bytes = await file.read()
    content_type = file.content_type or "audio/webm"

    try:
        stt_result = await vm.transcribe(audio_bytes, content_type)
    except VoiceProviderError as e:
        raise HTTPException(502, f"STT failed: {e}") from e

    text = stt_result["text"]
    chunks = ret.retrieve(text)
    answer, citations = gen.generate(text, chunks)

    record_usage(
        username=current_user,
        endpoint="query",
        provider=stt_result.get("provider", ""),
        characters=len(answer),
        audio_seconds=stt_result.get("duration_seconds", 0.0) or 0.0,
    )

    return VoiceQueryResponse(
        text=text,
        answer=answer,
        citations=citations,
        provider=stt_result.get("provider", ""),
    )


# --- POST /voice/chat ---


@router.post("/chat")
async def voice_chat(
    file: UploadFile = File(...),
    session_id: str = Form(""),
    voice_id: str = Form(None),
    current_user: str = Depends(voice_rate_limit),
):
    vm = _get_voice_manager()
    ret = _get_retriever()
    gen = _get_generator()
    sm = _get_session_manager()

    audio_bytes = await file.read()
    content_type = file.content_type or "audio/webm"

    try:
        stt_result = await vm.transcribe(audio_bytes, content_type)
    except VoiceProviderError as e:
        raise HTTPException(502, f"STT failed: {e}") from e

    user_text = stt_result["text"]

    session = sm.get_or_create(session_id)
    session.add_user_message(user_text)
    history = session.get_history()

    search_query = user_text
    if history and len(history) > 1:
        search_query = gen.rewrite_query(history, user_text)

    chunks = ret.retrieve(search_query)
    citations = build_citations(chunks)

    # Generate full text answer first so we can include it in response headers
    answer, _ = gen.generate_chat(user_text, chunks, history=history)
    session.add_assistant_message(answer)

    # Stream TTS of the generated answer
    async def audio_stream():
        try:
            async for chunk in vm.synthesize(answer, voice_id):
                yield chunk
        except VoiceProviderError as e:
            logger.error("Voice chat TTS error: %s", e)

    record_usage(
        username=current_user,
        endpoint="chat",
        provider=stt_result.get("provider", ""),
        audio_seconds=stt_result.get("duration_seconds", 0.0) or 0.0,
        characters=len(answer),
    )

    headers = {
        "X-Transcript": user_text[:500],
        "X-Session-Id": session.session_id,
        "X-Response-Text": answer[:2000],
        "X-Citations": json.dumps([c.model_dump() for c in citations][:5]),
    }

    return StreamingResponse(
        audio_stream(),
        media_type="audio/mpeg",
        headers=headers,
    )


# --- GET /voice/voices ---


@router.get("/voices", response_model=list[VoiceInfo])
async def list_voices(
    current_user: str = Depends(voice_rate_limit),
):
    vm = _get_voice_manager()
    try:
        voices = await vm.list_voices()
    except VoiceProviderError as e:
        raise HTTPException(502, f"Failed to list voices: {e}") from e

    return [
        VoiceInfo(
            voice_id=v["voice_id"],
            name=v["name"],
            provider=v.get("provider", ""),
            language=v.get("language"),
            preview_url=v.get("preview_url"),
        )
        for v in voices
    ]


# --- GET /voice/usage ---


@router.get("/usage", response_model=VoiceUsageSummary)
async def usage_summary(
    current_user: str = Depends(voice_rate_limit),
):
    summary = get_usage_summary(current_user)
    return VoiceUsageSummary(**summary)


# --- WS /voice/ws ---


def _ws_authenticate(token: str | None) -> str:
    """Validate JWT from WebSocket query param, return username."""
    if not token:
        raise ValueError("Missing token")
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        username = payload.get("sub")
        if username is None:
            raise ValueError("Invalid token")
        return username
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}") from e


@router.websocket("/ws")
async def voice_websocket(ws: WebSocket, token: str | None = None):
    # Authenticate
    try:
        username = _ws_authenticate(token)
    except ValueError as e:
        await ws.close(code=4001, reason=str(e))
        return

    await ws.accept()

    # Per-connection state
    session_id: str = ""
    voice_id: str | None = None
    audio_chunks: list[bytes] = []
    cancel_event = asyncio.Event()
    tts_task: asyncio.Task | None = None

    async def _send_json(msg: dict) -> None:
        try:
            await ws.send_json(msg)
        except Exception:
            pass

    async def _send_error(message: str) -> None:
        await _send_json({"type": "error", "message": message})

    async def _handle_audio_end() -> None:
        nonlocal tts_task
        # Rate limit check
        if not _limiter.check(username, 60, settings.voice_rate_limit_per_minute):
            await _send_error("Rate limit exceeded")
            return
        if not _limiter.check(username, 3600, settings.voice_rate_limit_per_hour):
            await _send_error("Rate limit exceeded")
            return
        _limiter.record(username)

        if not audio_chunks:
            await _send_error("No audio data received")
            return

        audio_bytes = b"".join(audio_chunks)
        audio_chunks.clear()
        cancel_event.clear()

        try:
            from rag.server import voice_manager, retriever, generator, session_manager

            if not voice_manager or not voice_manager.available:
                await _send_error("Voice services unavailable")
                return
            if not retriever or not generator or not session_manager:
                await _send_error("Services not initialized")
                return

            # STT
            stt_result = await voice_manager.transcribe(audio_bytes, "audio/webm")
            user_text = stt_result["text"]

            await _send_json({"type": "transcript", "text": user_text, "is_final": True})

            record_usage(
                username=username,
                endpoint="ws_stt",
                provider=stt_result.get("provider", ""),
                audio_seconds=stt_result.get("duration_seconds", 0.0) or 0.0,
            )

            # RAG pipeline
            session = session_manager.get_or_create(session_id)
            session.add_user_message(user_text)
            history = session.get_history()

            search_query = user_text
            if history and len(history) > 1:
                search_query = generator.rewrite_query(history, user_text)

            chunks = retriever.retrieve(search_query)
            citations = build_citations(chunks)

            await _send_json({
                "type": "text_response",
                "answer": "",
                "citations": [c.model_dump() for c in citations][:5],
            })

            # Stream TTS
            orchestrator = StreamingTTSOrchestrator(voice_manager, voice_id)
            token_stream = generator.stream_chat(user_text, chunks, history=history)

            async for audio_chunk in orchestrator.process_tokens(token_stream):
                if cancel_event.is_set():
                    break
                chunk_b64 = base64.b64encode(audio_chunk).decode("ascii")
                await _send_json({"type": "audio_chunk", "data": chunk_b64})

            if not cancel_event.is_set():
                # Send final text response
                await _send_json({
                    "type": "text_response",
                    "answer": orchestrator.full_text,
                    "citations": [c.model_dump() for c in citations][:5],
                })
                await _send_json({"type": "audio_done"})
                session.add_assistant_message(orchestrator.full_text)

            record_usage(
                username=username,
                endpoint="ws_tts",
                provider="",
                characters=len(orchestrator.full_text),
            )

        except VoiceProviderError as e:
            await _send_error(f"Voice provider error: {e}")
        except Exception as e:
            logger.exception("WebSocket audio processing error")
            await _send_error(f"Processing error: {e}")

    # Ping/pong keepalive
    async def _keepalive():
        try:
            while True:
                await asyncio.sleep(30)
                await _send_json({"type": "pong"})
        except asyncio.CancelledError:
            pass

    keepalive_task = asyncio.create_task(_keepalive())

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await _send_error("Invalid JSON")
                continue

            msg_type = msg.get("type")

            if msg_type == "audio_start":
                session_id = msg.get("session_id", session_id)
                voice_id = msg.get("voice_id", voice_id)
                audio_chunks.clear()

            elif msg_type == "audio_chunk":
                data = msg.get("data", "")
                try:
                    audio_chunks.append(base64.b64decode(data))
                except Exception:
                    await _send_error("Invalid base64 audio data")

            elif msg_type == "audio_end":
                tts_task = asyncio.create_task(_handle_audio_end())

            elif msg_type == "interrupt":
                cancel_event.set()
                if tts_task and not tts_task.done():
                    tts_task.cancel()

            elif msg_type == "ping":
                await _send_json({"type": "pong"})

            else:
                await _send_error(f"Unknown message type: {msg_type}")

    except WebSocketDisconnect:
        logger.debug("WebSocket disconnected: %s", username)
    except Exception as e:
        logger.exception("WebSocket error for %s", username)
    finally:
        keepalive_task.cancel()
        if tts_task and not tts_task.done():
            tts_task.cancel()
