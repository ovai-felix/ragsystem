# Voice AI Integration — Implementation Plan

## Context

The RAG system needs voice-based input (STT) and output (TTS) per `voice-ai-spec.md`. The Streamlit-to-Next.js migration is already complete (frontend exists in `frontend/`, Streamlit removed, CORS/Docker configured). We now implement the spec's 4 phases, starting with Phase 1.

## Phase Overview

| Phase | Scope | Status |
|-------|-------|--------|
| 1 | Core voice provider layer + REST endpoints | **Complete** |
| 2 | WebSocket + voice features in frontend | **Complete** |
| 3 | CLI voice client + polish | **Complete** |
| 4 | Phone call integration | **Complete** |

---

## Phase 1: Core Voice Provider Layer + REST Endpoints

**Goal:** `POST /voice/chat` accepts audio, returns streaming audio + text citations. All 6 REST voice endpoints functional.

### New Files

| File | Purpose |
|------|---------|
| `src/rag/voice/__init__.py` | Package exports |
| `src/rag/voice/provider.py` | Abstract `VoiceProvider` base + `VoiceProviderError` |
| `src/rag/voice/elevenlabs.py` | ElevenLabs SDK wrapper (STT via Scribe, TTS via Turbo v2.5, voice listing) |
| `src/rag/voice/minimax.py` | MiniMax via `httpx.AsyncClient` (STT, TTS) |
| `src/rag/voice/manager.py` | `VoiceManager` — provider fallback + circuit breaker (3 failures → 60s cooldown) |
| `src/rag/voice/streaming.py` | `SentenceBuffer` (tokens → sentences on `.?!` boundaries) + `StreamingTTSOrchestrator` |
| `src/rag/voice/usage.py` | SQLite `voice_usage` table — record + query per-user usage/cost |
| `src/rag/voice/rate_limit.py` | Per-user sliding window rate limiter as FastAPI dependency (20/min, 200/hr) |
| `src/rag/routers/voice.py` | 6 REST endpoints under `/voice/*` |
| `tests/test_voice.py` | Unit tests for providers, manager, sentence buffer, rate limiter |

### Modified Files

| File | Change |
|------|--------|
| `pyproject.toml` | Add `elevenlabs>=1.0`, `httpx>=0.27` to core deps |
| `src/rag/config.py` | Add ~17 voice settings (ElevenLabs, MiniMax, rate limits, usage) |
| `src/rag/models.py` | Add 6 voice models: `STTResponse`, `TTSRequest`, `VoiceInfo`, `VoiceUsageRecord`, `VoiceUsageSummary`, `VoiceQueryResponse` |
| `src/rag/server.py` | Add `voice_manager` global, init in lifespan, register voice router |
| `.env.example` | Add voice env vars |

### Implementation Order

```
Step 1: pyproject.toml — add deps
Step 2: config.py + .env.example — add voice settings
Step 3: models.py — add voice Pydantic models
Step 4: voice/provider.py — abstract base class
Step 5: voice/elevenlabs.py — ElevenLabs provider (uses elevenlabs SDK)
Step 6: voice/minimax.py — MiniMax provider (uses httpx)
Step 7: voice/manager.py — fallback + circuit breaker
Step 8: voice/streaming.py — sentence buffer + TTS orchestrator
Step 9: voice/usage.py — SQLite usage tracking
Step 10: voice/rate_limit.py — per-user rate limiter
Step 11: routers/voice.py — all 6 endpoints
Step 12: server.py — wire voice_manager + router
Step 13: tests/test_voice.py — unit tests
```

### REST Endpoints

| Method | Path | Description | Response |
|--------|------|-------------|----------|
| `POST` | `/voice/stt` | Audio file → text | JSON `STTResponse` |
| `POST` | `/voice/tts` | Text → streaming MP3 | `audio/mpeg` stream |
| `POST` | `/voice/query` | Single-turn: audio → JSON with answer + citations | JSON `VoiceQueryResponse` |
| `POST` | `/voice/chat` | Multi-turn: audio → streaming audio (text in headers) | `audio/mpeg` stream |
| `GET` | `/voice/voices` | List available voices | JSON `VoiceInfo[]` |
| `GET` | `/voice/usage` | User's usage summary | JSON `VoiceUsageSummary` |

All endpoints require JWT auth + rate limiting via `Depends(voice_rate_limit)`.

### Key Patterns (matching existing codebase)

- **Router:** `APIRouter(prefix="/voice", tags=["voice"])` — same as `auth.py`, `ingest.py`
- **Auth:** `Depends(voice_rate_limit)` chains `get_current_user` + rate check
- **File upload:** `file: UploadFile = File(...)` — same as `ingest.py`
- **Streaming:** `StreamingResponse(async_gen(), media_type="audio/mpeg")` — same as SSE pattern
- **Globals:** `voice_manager` singleton initialized in lifespan — same as `retriever`, `generator`
- **Pipeline reuse:** Voice endpoints import `retriever`, `generator`, `session_manager` from `rag.server`

### Design Decisions

1. **ElevenLabs SDK** for primary provider (high-level async client). If SDK is problematic, swap to raw `httpx` — abstract interface makes this localized.
2. **httpx** for MiniMax (no official SDK).
3. **Sentence buffer** splits on `.?!` + whitespace. End-of-stream flushes remaining text. Timeout-based flush deferred to Phase 2 WebSocket.
4. **`/voice/chat` response:** Streams `audio/mpeg` with transcript/session_id in response headers. Citations available via subsequent `/sources` call or Phase 2 WebSocket.
5. **Separate SQLite file** (`voice_usage.db`) for usage tracking — keeps voice data independent of `users.db`.

### Verification

1. `pip install -e .` — deps install without errors
2. Start server: `python serve.py` — voice_manager initializes (or skips gracefully if no API keys)
3. `POST /voice/stt` with a `.webm` audio file → returns transcript JSON
4. `POST /voice/tts` with text → returns streaming MP3 audio
5. `POST /voice/chat` with audio + session_id → returns streaming audio response
6. `GET /voice/voices` → returns voice list from configured providers
7. `GET /voice/usage` → returns usage summary
8. Rate limiting: 21st request within 1 minute returns 429
9. `pytest tests/test_voice.py` — all tests pass
10. Docker: `docker compose build api && docker compose up -d` — works with voice deps
