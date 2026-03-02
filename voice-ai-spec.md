# Voice AI Integration Spec — RAG System

> **Status:** Draft v2
> **Date:** 2026-03-01
> **Extends:** `project1-rag-system.md`

---

## 1. Executive Summary

Add voice-based input (STT) and output (TTS) to the existing RAG system, enabling users to query documents by speaking and receive spoken answers with text citation summaries. The integration uses **ElevenLabs (primary)** and **MiniMax (fallback)** for both STT and TTS.

**Key architectural change:** The Streamlit frontend is **retired** and replaced by a **Next.js/React web application** (`web-client/`). This becomes the sole web UI, handling both the existing text-based RAG chat and the new voice features. The FastAPI backend remains unchanged as the API layer.

**Clients:**
1. **Next.js/React Web App** — primary web UI (replaces Streamlit), text + voice + phone controls
2. **CLI Voice Client** — terminal-based push-to-talk / VAD voice interaction
3. **ElevenLabs Phone Agent** — inbound + outbound phone calls

---

## 2. Design Decisions

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| 1 | **STT/TTS primary provider** | ElevenLabs | Higher quality voices, Conversational AI SDK, phone agent support |
| 2 | **STT/TTS fallback provider** | MiniMax | Redundancy; both API keys already configured as env vars |
| 3 | **Provider pattern** | Primary + automatic fallback | If ElevenLabs returns error/timeout, seamlessly retry with MiniMax |
| 4 | **Audio recording format** | Opus/WebM (input) | Small file size, native browser `MediaRecorder` support |
| 5 | **Audio playback format** | MP3 (output) | Universally supported, good compression for streaming |
| 6 | **Streaming TTS** | Yes — chunked sentence streaming | Start speaking as LLM tokens arrive; buffer until sentence boundary, then send to TTS |
| 7 | **WebSocket support** | Yes | Full-duplex audio streaming for low-latency voice interaction |
| 8 | **Phone calls** | ElevenLabs Conversational AI / Phone Agent | Inbound + outbound calls without separate Twilio dependency |
| 9 | **Voice selection** | User-selectable from ElevenLabs voice library | Persisted per user in session/profile |
| 10 | **VAD (Voice Activity Detection)** | Yes — dual mode | Push-to-talk + hands-free VAD auto-detect |
| 11 | **Barge-in (interruption)** | Yes | User can speak mid-response to cancel current TTS and start new query |
| 12 | **Language** | English only (v1) | Simplifies voice config; multilingual deferred to future |
| 13 | **Auth** | Same JWT flow as existing endpoints | No separate auth; voice endpoints require `Authorization: Bearer <token>` |
| 14 | **Rate limiting** | Yes — per-user on voice endpoints | Voice API calls are 10-100x more expensive than text |
| 15 | **Usage/cost tracking** | Yes — per-request logging + usage endpoint | Track STT/TTS costs per user per session |
| 16 | **Citation handling** | Text summary with sources after audio | TTS speaks the answer; a structured text block with citations is returned alongside |
| 17 | **Audio processing** | Server-side proxy (no client API key exposure) | Client records → sends to FastAPI → server calls STT/TTS provider → returns result |
| 18 | **Web frontend** | Next.js/React replaces Streamlit | Streamlit limitations: poor WebSocket support, no native audio streaming, limited component model. Next.js provides full control over audio APIs, WebSocket, and rich UI. |

---

## 3. Streamlit → Next.js Migration Plan

### 3.1 Why Migrate

| Streamlit Limitation | Next.js Advantage |
|---------------------|-------------------|
| No native WebSocket client support | Full WebSocket API for bidirectional voice streaming |
| `st.audio_input` is blocking, no streaming | Web Audio API + MediaRecorder for real-time capture |
| No fine-grained audio playback control | Audio queue with barge-in, streaming chunk playback |
| Limited component model (Python-only) | Rich React component ecosystem, TypeScript |
| Reruns entire script on interaction | SPA with granular state updates, no full-page reruns |
| Poor mobile experience | Responsive design with Tailwind, mobile-first |
| Cannot customize WebSocket protocol | Full control over binary/JSON WebSocket frames |

### 3.2 Feature Parity Matrix

Every Streamlit feature is migrated to Next.js:

| Streamlit Feature | Next.js Equivalent | Component/Route |
|-------------------|-------------------|-----------------|
| Login / Register tabs | Auth pages with forms | `src/app/(auth)/login/page.tsx`, `register/page.tsx` |
| JWT session state | React context + localStorage | `src/context/AuthContext.tsx` |
| Chat message display | Message bubbles with markdown | `src/components/ChatMessage.tsx` |
| Streaming SSE response | `EventSource` / `fetch` with ReadableStream | `src/hooks/useStreamingChat.ts` |
| Chat input box | Input with send button + mic button | `src/components/ChatInput.tsx` |
| New Chat button | Sidebar button, resets session | `src/components/Sidebar.tsx` |
| Debug mode toggle | Settings toggle, expandable panels | `src/components/DebugPanel.tsx` |
| File upload + ingest | Drag-and-drop zone + progress bar | `src/components/FileUpload.tsx` |
| Sources list | Sidebar panel with source cards | `src/components/SourceList.tsx` |
| Citation expander | Collapsible citation panel per message | `src/components/CitationPanel.tsx` |
| Debug info expander | Collapsible debug JSON viewer | `src/components/DebugPanel.tsx` |
| Logout button | Sidebar logout, clears JWT | `src/components/Sidebar.tsx` |

### 3.3 New Features (Beyond Streamlit Parity)

| Feature | Component |
|---------|-----------|
| Voice recorder (mic button + waveform) | `src/components/VoiceRecorder.tsx` |
| Streaming audio playback | `src/components/AudioPlayer.tsx` |
| Voice selector dropdown | `src/components/VoiceSelector.tsx` |
| Mode toggle (Text / Voice / Both) | `src/components/ModeToggle.tsx` |
| VAD indicator (listening state) | `src/components/VADIndicator.tsx` |
| Barge-in (interrupt button + auto) | Built into `VoiceRecorder` + `AudioPlayer` |
| Phone call controls ("Call me") | `src/components/PhoneCallPanel.tsx` |
| Usage/cost dashboard | `src/app/usage/page.tsx` |
| Responsive mobile layout | Tailwind responsive classes throughout |
| Dark mode | Tailwind dark mode + user preference |

### 3.4 Files to Remove After Migration

```
streamlit_app.py                    # Replaced by web-client/
```

**Dockerfile changes:** Remove `COPY streamlit_app.py .` line. The Dockerfile now only serves the FastAPI backend. The Next.js app gets its own Dockerfile in `web-client/Dockerfile`.

**docker-compose.yml changes:** Remove the `streamlit` service entirely. Replace with `web-client` service.

**pyproject.toml changes:** Remove `streamlit` from dependencies.

---

## 4. Architecture

### 4.1 High-Level Flow

```
                        ┌─────────────────────────────────┐
                        │          CLIENT LAYER            │
                        │                                  │
                        │  Next.js/React Web App (:3000)   │
                        │  CLI Voice Client (terminal)     │
                        │  Phone (ElevenLabs Agent)        │
                        └────────────┬────────────────────┘
                                     │
                          HTTP / WebSocket / Phone
                                     │
                        ┌────────────▼────────────────────┐
                        │       FastAPI Server (:8000)     │
                        │                                  │
                        │  Existing Text Endpoints:        │
                        │    POST /auth/token              │
                        │    POST /auth/register           │
                        │    POST /query, /query/stream    │
                        │    POST /chat, /chat/stream      │
                        │    POST /ingest, /ingest/bulk    │
                        │    GET  /sources                 │
                        │    GET  /health                  │
                        │                                  │
                        │  New Voice Endpoints:            │
                        │    POST /voice/stt               │
                        │    POST /voice/tts               │
                        │    POST /voice/query             │
                        │    POST /voice/chat              │
                        │    WS   /voice/ws                │
                        │    GET  /voice/voices            │
                        │    GET  /voice/usage             │
                        │                                  │
                        │  New Phone Endpoints:            │
                        │    POST /phone/call              │
                        │    GET  /phone/status/{call_id}  │
                        │    POST /phone/webhook           │
                        └────────────┬────────────────────┘
                                     │
                ┌────────────────────┼────────────────────┐
                │                    │                     │
       ┌────────▼─────────┐  ┌──────▼──────┐  ┌──────────▼──────────┐
       │  Voice Providers  │  │ RAG Pipeline │  │   Data Stores       │
       │                   │  │              │  │                     │
       │  ElevenLabs (1°)  │  │ Embedder     │  │ ChromaDB (:8001)    │
       │  MiniMax (2°)     │  │ Retriever    │  │ SQLite (users.db)   │
       │                   │  │ Generator    │  │ BM25 Index          │
       └───────────────────┘  │ Sessions     │  │ Embedding Cache     │
                              └──────────────┘  └─────────────────────┘
```

### 4.2 Voice Query Flow (End-to-End)

```
User speaks into mic (or phone)
       ↓
Client captures audio (Opus/WebM)
       ↓
Audio sent to FastAPI  ──  POST /voice/chat  or  WS /voice/ws
       ↓
Server sends audio to ElevenLabs STT
  (on failure → retry with MiniMax STT)
       ↓
Transcribed text returned
       ↓
Text fed into existing RAG pipeline:
  Session → Query Rewrite → Retrieval → Generation
       ↓
LLM streams tokens (SSE)
       ↓
Sentence buffer aggregates tokens until sentence boundary
       ↓
Each sentence sent to ElevenLabs TTS (streaming)
  (on failure → retry with MiniMax TTS)
       ↓
Audio chunks streamed back to client in real-time
       ↓
Client plays audio chunks as they arrive
       ↓
After final audio chunk: text summary + citations returned
       ↓
Client displays citations/sources alongside audio
```

### 4.3 WebSocket Protocol

```
Client → Server (JSON):
  { "type": "audio_start", "session_id": "...", "voice_id": "...", "mode": "vad"|"ptt" }
  { "type": "audio_chunk", "data": "<base64 audio>" }
  { "type": "audio_end" }
  { "type": "interrupt" }           // barge-in: cancel current response
  { "type": "ping" }

Server → Client (JSON):
  { "type": "transcript", "text": "...", "is_final": true }
  { "type": "audio_chunk", "data": "<base64 mp3>" }
  { "type": "audio_done" }
  { "type": "text_response", "answer": "...", "citations": [...] }
  { "type": "error", "message": "..." }
  { "type": "pong" }
```

### 4.4 Barge-In / Interruption Flow

```
Server streaming TTS audio to client
       ↓
User starts speaking (VAD detects or push-to-talk)
       ↓
Client sends { "type": "interrupt" } via WebSocket
       ↓
Server:
  1. Cancels in-flight TTS generation
  2. Stops streaming audio chunks
  3. Sends { "type": "audio_done" } to flush client buffer
  4. Awaits new audio_start/audio_chunk from user
       ↓
Client:
  1. Stops audio playback immediately
  2. Begins recording new user input
```

---

## 5. New Backend Components

### 5.1 Voice Subpackage (`src/rag/voice/`)

| File | Purpose |
|------|---------|
| `__init__.py` | Voice subpackage init |
| `provider.py` | Abstract `VoiceProvider` base class with `stt()` and `tts()` methods |
| `elevenlabs.py` | ElevenLabs implementation: STT, TTS (streaming), voice listing, phone agent |
| `minimax.py` | MiniMax implementation: STT, TTS (streaming) |
| `manager.py` | Provider manager with automatic fallback logic, retry, circuit breaker |
| `streaming.py` | Sentence buffer + streaming TTS orchestrator (tokens → sentences → audio chunks) |
| `usage.py` | Per-user usage tracking: request count, audio duration, estimated cost |
| `phone.py` | ElevenLabs Phone Agent integration: outbound calls, inbound webhook, call status |

### 5.2 New Routers

| File | Purpose |
|------|---------|
| `routers/voice.py` | FastAPI router: `/voice/*` HTTP endpoints + WebSocket |
| `routers/phone.py` | FastAPI router: `/phone/*` endpoints |

### 5.3 Configuration Additions (`config.py`)

```python
# Voice AI — ElevenLabs (primary)
elevenlabs_api_key: str = ""
elevenlabs_default_voice_id: str = "21m00Tcm4TlvDq8ikWAM"  # "Rachel"
elevenlabs_model_id: str = "eleven_turbo_v2_5"
elevenlabs_stt_model: str = "scribe_v1"
elevenlabs_output_format: str = "mp3_44100_128"
elevenlabs_phone_agent_id: str = ""
elevenlabs_phone_number: str = ""

# Voice AI — MiniMax (fallback)
minimax_api_key: str = ""
minimax_group_id: str = ""
minimax_default_voice_id: str = "male-qn-qingse"
minimax_stt_model: str = "speech-01"
minimax_tts_model: str = "speech-02-turbo"

# Voice AI — General
voice_primary_provider: str = "elevenlabs"   # "elevenlabs" or "minimax"
voice_fallback_enabled: bool = True
voice_rate_limit_per_minute: int = 20
voice_rate_limit_per_hour: int = 200
voice_max_audio_duration_seconds: int = 120
voice_sentence_buffer_timeout_ms: int = 500
voice_vad_silence_threshold_ms: int = 1500
voice_usage_tracking_enabled: bool = True
```

### 5.4 Pydantic Models (`models.py` additions)

```python
# --- Voice AI models ---

class VoiceQueryRequest(BaseModel):
    audio: bytes          # Raw audio data (Opus/WebM)
    session_id: str = ""
    voice_id: str = ""    # ElevenLabs voice ID; empty = default
    top_k: int = 5
    filters: dict | None = None
    mode: str = "ptt"     # "ptt" (push-to-talk) or "vad"

class VoiceQueryResponse(BaseModel):
    session_id: str
    transcript: str                        # STT result (what user said)
    answer: str                            # LLM text answer
    audio_url: str | None = None           # URL to full audio response (if non-streaming)
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    timings: dict = Field(default_factory=dict)
    low_confidence: bool = False

class STTRequest(BaseModel):
    audio: bytes
    language: str = "en"

class STTResponse(BaseModel):
    transcript: str
    confidence: float
    provider: str         # which provider handled it
    duration_ms: float

class TTSRequest(BaseModel):
    text: str
    voice_id: str = ""
    stream: bool = True

class VoiceInfo(BaseModel):
    voice_id: str
    name: str
    preview_url: str | None = None
    provider: str

class VoiceUsageRecord(BaseModel):
    user: str
    timestamp: str
    endpoint: str
    provider: str
    stt_duration_seconds: float = 0.0
    tts_characters: int = 0
    estimated_cost_usd: float = 0.0

class VoiceUsageSummary(BaseModel):
    user: str
    period: str
    total_requests: int
    total_stt_seconds: float
    total_tts_characters: int
    total_estimated_cost_usd: float

class PhoneCallRequest(BaseModel):
    phone_number: str          # E.164 format
    direction: str = "outbound"  # "outbound" or "inbound"
    voice_id: str = ""
    greeting: str = "Hello, I'm your RAG assistant. How can I help you?"

class PhoneCallStatus(BaseModel):
    call_id: str
    status: str                # "queued", "ringing", "in_progress", "completed", "failed"
    duration_seconds: float = 0.0
    transcript: list[dict] = Field(default_factory=list)
```

### 5.5 API Endpoints

#### Voice Endpoints (`/voice/*`)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/voice/stt` | Standalone STT: audio → text | JWT |
| `POST` | `/voice/tts` | Standalone TTS: text → audio (streaming MP3) | JWT |
| `POST` | `/voice/query` | Single-turn voice query: audio in → audio + text out | JWT |
| `POST` | `/voice/chat` | Multi-turn voice chat: audio in → audio + text out (with session) | JWT |
| `WS` | `/voice/ws` | WebSocket for real-time bidirectional voice streaming | JWT (query param) |
| `GET` | `/voice/voices` | List available voices (from ElevenLabs + MiniMax) | JWT |
| `GET` | `/voice/usage` | Get usage/cost summary for current user | JWT |
| `GET` | `/voice/usage/{user}` | Get usage/cost summary for specific user (admin) | JWT |

#### Phone Endpoints (`/phone/*`)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/phone/call` | Initiate outbound call to user's phone | JWT |
| `GET` | `/phone/status/{call_id}` | Check call status | JWT |
| `POST` | `/phone/webhook` | ElevenLabs callback for inbound calls (no JWT — signed webhook) | Webhook signature |
| `GET` | `/phone/config` | Get phone agent configuration | JWT |

### 5.6 Streaming TTS Architecture

```
LLM token stream:  "The" "answer" "is" "42." "However," "the" "context" "..."
                          │
                    ┌─────▼──────────┐
                    │ Sentence Buffer │
                    │                 │
                    │ Accumulates     │
                    │ tokens until:   │
                    │  - Period (.)   │
                    │  - Question (?) │
                    │  - Exclam (!)   │
                    │  - Timeout      │
                    │    (500ms idle) │
                    └─────┬──────────┘
                          │
               Sentence: "The answer is 42."
                          │
                    ┌─────▼──────────┐
                    │  TTS Provider   │
                    │  (streaming)    │
                    │                 │
                    │  Returns MP3    │
                    │  audio chunks   │
                    └─────┬──────────┘
                          │
                 Audio chunks → Client
```

- First audio chunk arrives ~200-400ms after first complete sentence
- Sentences are TTS'd concurrently: while sentence N plays, sentence N+1 is being synthesized
- On barge-in: buffer is flushed, in-flight TTS requests are cancelled

### 5.7 Provider Fallback Logic

```python
class VoiceManager:
    """
    Attempts primary provider first.
    On failure (timeout, 5xx, rate limit), retries with fallback.
    Circuit breaker: after 3 consecutive failures, routes directly
    to fallback for 60 seconds before retrying primary.
    """

    async def stt(self, audio: bytes) -> STTResponse:
        try:
            return await self.primary.stt(audio)
        except VoiceProviderError:
            if self.fallback_enabled:
                return await self.fallback.stt(audio)
            raise

    async def tts_stream(self, text: str, voice_id: str) -> AsyncIterator[bytes]:
        try:
            async for chunk in self.primary.tts_stream(text, voice_id):
                yield chunk
        except VoiceProviderError:
            if self.fallback_enabled:
                async for chunk in self.fallback.tts_stream(text, voice_id):
                    yield chunk
            else:
                raise
```

### 5.8 Rate Limiting

```
Per-user limits (configurable):
  - 20 requests/minute  (voice endpoints)
  - 200 requests/hour   (voice endpoints)
  - 120 seconds max audio per STT request

Implementation:
  - In-memory sliding window counter (per user)
  - Returns HTTP 429 with Retry-After header when exceeded
  - Phone calls count as 5x toward rate limit
```

### 5.9 Usage Tracking

```
Storage: SQLite table `voice_usage`
  - user (str)
  - timestamp (datetime)
  - endpoint (str)
  - provider (str: "elevenlabs" | "minimax")
  - stt_duration_seconds (float)
  - tts_characters (int)
  - estimated_cost_usd (float)

Cost estimation (approximate):
  ElevenLabs:
    STT: ~$0.40 / hour of audio
    TTS: ~$0.30 / 1K characters (Turbo v2.5)
  MiniMax:
    STT: ~$0.20 / hour of audio
    TTS: ~$0.10 / 1K characters
```

---

## 6. Next.js/React Web Client

### 6.1 Directory Structure

```
web-client/
├── package.json
├── next.config.ts
├── tsconfig.json
├── tailwind.config.ts
├── postcss.config.js
├── .env.local.example
├── Dockerfile
├── public/
│   └── icons/
├── src/
│   ├── app/
│   │   ├── layout.tsx                    # Root layout (providers, fonts, metadata)
│   │   ├── page.tsx                      # Landing redirect → /login or /chat
│   │   ├── (auth)/
│   │   │   ├── layout.tsx                # Centered card layout for auth pages
│   │   │   ├── login/page.tsx            # Login form
│   │   │   └── register/page.tsx         # Registration form
│   │   ├── (app)/
│   │   │   ├── layout.tsx                # App shell: sidebar + main content
│   │   │   ├── chat/page.tsx             # Main chat interface (text + voice)
│   │   │   └── usage/page.tsx            # Voice usage/cost dashboard
│   │   └── api/                          # Optional: Next.js API routes for proxying
│   │
│   ├── components/
│   │   ├── ui/                           # Generic reusable UI primitives
│   │   │   ├── Button.tsx
│   │   │   ├── Input.tsx
│   │   │   ├── Card.tsx
│   │   │   ├── Modal.tsx
│   │   │   ├── Dropdown.tsx
│   │   │   ├── Toggle.tsx
│   │   │   ├── Badge.tsx
│   │   │   ├── Spinner.tsx
│   │   │   └── Toast.tsx
│   │   │
│   │   ├── chat/                         # Chat-specific components
│   │   │   ├── ChatMessage.tsx           # Message bubble (markdown + audio)
│   │   │   ├── ChatInput.tsx             # Text input + send + mic button
│   │   │   ├── ChatHistory.tsx           # Scrollable message list
│   │   │   ├── CitationPanel.tsx         # Collapsible source references
│   │   │   └── DebugPanel.tsx            # Timings, rewritten query, chunks
│   │   │
│   │   ├── voice/                        # Voice-specific components
│   │   │   ├── VoiceRecorder.tsx         # Mic capture + waveform + VAD
│   │   │   ├── AudioPlayer.tsx           # Streaming audio playback + queue
│   │   │   ├── VoiceSelector.tsx         # Voice picker dropdown
│   │   │   ├── ModeToggle.tsx            # Text / Voice / Both toggle
│   │   │   ├── VADIndicator.tsx          # Visual listening/speaking state
│   │   │   └── PhoneCallPanel.tsx        # "Call me" button + call status
│   │   │
│   │   ├── layout/                       # Layout components
│   │   │   ├── Sidebar.tsx               # Navigation, settings, sources, logout
│   │   │   ├── Header.tsx                # Top bar with mode toggle
│   │   │   └── MobileNav.tsx             # Bottom nav for mobile
│   │   │
│   │   └── sources/                      # Document management
│   │       ├── FileUpload.tsx            # Drag-and-drop + progress bar
│   │       └── SourceList.tsx            # Ingested sources list
│   │
│   ├── hooks/
│   │   ├── useAuth.ts                    # JWT auth state + login/register/logout
│   │   ├── useStreamingChat.ts           # SSE streaming for text chat (/chat/stream)
│   │   ├── useWebSocket.ts              # WebSocket connection + protocol handling
│   │   ├── useAudioRecorder.ts          # MediaRecorder + VAD wrapper
│   │   ├── useAudioPlayer.ts            # Audio chunk queue + streaming playback
│   │   ├── useVoices.ts                 # Fetch + cache voice list
│   │   └── useUsage.ts                  # Fetch usage/cost data
│   │
│   ├── context/
│   │   ├── AuthContext.tsx               # JWT + user state provider
│   │   ├── ChatContext.tsx               # Session, messages, mode state
│   │   └── VoiceContext.tsx              # Selected voice, VAD mode, provider
│   │
│   ├── lib/
│   │   ├── api.ts                        # REST API client (typed, with interceptors)
│   │   ├── ws.ts                         # WebSocket protocol handlers
│   │   ├── audio.ts                      # Audio format utilities (Opus→WebM, MP3 decode)
│   │   └── constants.ts                  # API URLs, defaults, config
│   │
│   └── types/
│       └── index.ts                      # TypeScript type definitions (mirrors Pydantic models)
│
└── __tests__/
    ├── components/                       # React Testing Library
    └── e2e/                              # Playwright E2E tests
```

### 6.2 Tech Stack

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Framework | Next.js 14+ (App Router) | Server components, file-based routing, API routes |
| Language | TypeScript (strict) | Type safety mirroring Pydantic models |
| Styling | Tailwind CSS | Utility-first, dark mode support, responsive |
| State | React Context + hooks | Lightweight; no Redux needed at this scale |
| Audio capture | Web Audio API + MediaRecorder | Browser-native, no extra dependencies |
| Audio playback | HTMLAudioElement + AudioContext | Streaming chunk playback with queue |
| WebSocket | Native WebSocket API | No library overhead |
| SSE (text chat) | Native EventSource / fetch ReadableStream | For existing /chat/stream compatibility |
| HTTP client | fetch (native) | Typed wrapper in `lib/api.ts` |
| Testing | React Testing Library + Playwright | Component + E2E |
| Markdown | react-markdown + remark-gfm | For rendering LLM responses |

### 6.3 Key Component Behaviors

#### ChatInput (text + voice unified)

```
┌──────────────────────────────────────────────────┐
│  ┌──────────────────────────────────┐  🎤  ➤    │
│  │ Ask a question...                │  mic send  │
│  └──────────────────────────────────┘            │
└──────────────────────────────────────────────────┘

Text mode:  Type → click send or press Enter
Voice mode: Click 🎤 (PTT) or auto-listen (VAD) → audio sent on release/silence
Both mode:  Either input method, response is text + audio
```

#### VoiceRecorder States

```
IDLE        →  Mic icon (gray)      — click to start recording
LISTENING   →  Pulsing waveform     — VAD waiting for speech
RECORDING   →  Active waveform      — capturing audio
PROCESSING  →  Spinner              — STT in progress
ERROR       →  Red icon + toast     — mic permission denied / API error
```

#### AudioPlayer States

```
IDLE        →  No audio playing
BUFFERING   →  First chunk loading
PLAYING     →  Audio playing, waveform animating
INTERRUPTED →  User barged in, playback stopped
```

### 6.4 Page Layouts

#### `/chat` — Main Interface

```
┌─────────────────────────────────────────────────────────┐
│ ┌──────────┐  ┌────────────────────────────────────────┐│
│ │ Sidebar   │  │ Header: [Text] [Voice] [Both]  ⚙️ 👤  ││
│ │           │  ├────────────────────────────────────────┤│
│ │ New Chat  │  │                                        ││
│ │           │  │  User: How does the auth system work?  ││
│ │ Settings  │  │                                        ││
│ │  Debug ◻  │  │  Assistant: The authentication uses... ││
│ │  Voice 🔊 │  │  ▶ Play audio   📎 3 sources           ││
│ │           │  │  ┌─ Citations ─────────────────────┐   ││
│ │ ──────── │  │  │ [1] auth.py — JWT token flow     │   ││
│ │ Sources   │  │  │ [2] server.py — middleware setup  │   ││
│ │  doc1.pdf │  │  └─────────────────────────────────┘   ││
│ │  doc2.md  │  │                                        ││
│ │           │  ├────────────────────────────────────────┤│
│ │ ──────── │  │  [Ask a question...          ] 🎤  ➤   ││
│ │ Upload 📁 │  └────────────────────────────────────────┘│
│ │           │                                            │
│ │ Usage: $0 │                                            │
│ │ Logout    │                                            │
│ └──────────┘                                             │
└─────────────────────────────────────────────────────────┘
```

#### `/usage` — Voice Usage Dashboard

```
┌──────────────────────────────────────┐
│ Voice Usage                          │
│                                      │
│ Today        This Week    This Month │
│ ────────     ─────────    ────────── │
│ 12 queries   87 queries   342 queries│
│ 4.2 min STT  29 min STT   118 min   │
│ 8.4K chars   61K chars    244K chars │
│ $0.14        $1.02        $4.08      │
│                                      │
│ Provider Breakdown:                  │
│  ElevenLabs: 95% ($3.88)            │
│  MiniMax:     5% ($0.20) (fallback) │
└──────────────────────────────────────┘
```

---

## 7. CLI Voice Client

New file: `voice_cli.py`

```
Features:
  - Push-to-talk: hold spacebar to record, release to send
  - VAD mode: auto-detect speech start/stop
  - Audio playback via system speaker (sounddevice/pyaudio)
  - Rich terminal UI: waveform visualization, transcript display
  - Session persistence: multi-turn conversation
  - Voice selection: --voice flag or interactive picker

Dependencies:
  - sounddevice (cross-platform audio I/O)
  - webrtcvad (voice activity detection)
  - rich (terminal UI)
  - click (CLI framework — already in deps)
  - websockets (WebSocket client)

Usage:
  python voice_cli.py --mode ptt          # push-to-talk
  python voice_cli.py --mode vad          # hands-free
  python voice_cli.py --voice "Rachel"    # specific voice
  python voice_cli.py --provider minimax  # force provider
```

---

## 8. Phone Call Integration

Using ElevenLabs Conversational AI / Phone Agent:

```
Setup:
  1. Create ElevenLabs Conversational AI Agent via API
     - System prompt: RAG system prompt + instructions to use tool calls
     - Tool: HTTP call to our /chat endpoint for RAG retrieval
  2. Assign phone number (ElevenLabs provisioned or BYO via SIP)
  3. Configure webhook for inbound calls → POST /phone/webhook

Outbound call flow:
  User → POST /phone/call { phone_number: "+1..." }
       → Server calls ElevenLabs "Create Outbound Call" API
       → ElevenLabs dials user's phone
       → Conversational AI agent handles voice interaction
       → Agent calls our /chat endpoint via tool use for RAG queries
       → Call transcript saved to voice_usage table

Inbound call flow:
  User dials ElevenLabs phone number
       → ElevenLabs sends webhook to POST /phone/webhook
       → Server validates webhook signature
       → Returns agent config (voice, system prompt, tools)
       → Conversational AI agent handles the call
       → Agent calls our /chat endpoint via tool use for RAG queries
```

---

## 9. Docker Compose (Updated)

### Before (current)

```yaml
services:
  chromadb: ...
  api: ...
  streamlit: ...     # ← REMOVED
```

### After

```yaml
services:
  chromadb:
    image: chromadb/chroma:latest
    ports:
      - "8001:8000"
    volumes:
      - ./data/chroma:/data
    environment:
      - ANONYMIZED_TELEMETRY=FALSE
    restart: unless-stopped

  api:
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "8002:8000"
    env_file: .env
    environment:
      - CHROMA_HOST=chromadb
      - CHROMA_PORT=8000
    depends_on:
      - chromadb
    volumes:
      - ./data:/app/data
      - ./documents:/app/documents
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 3
    restart: unless-stopped

  web-client:
    build:
      context: ./web-client
      dockerfile: Dockerfile
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8002
      - NEXT_PUBLIC_WS_URL=ws://localhost:8002
    depends_on:
      - api
    restart: unless-stopped
```

### web-client/Dockerfile

```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
EXPOSE 3000
CMD ["node", "server.js"]
```

---

## 10. Environment Variables (New)

```env
# ElevenLabs (primary voice provider)
ELEVENLABS_API_KEY=                          # Already exists
ELEVENLABS_DEFAULT_VOICE_ID=21m00Tcm4TlvDq8ikWAM
ELEVENLABS_MODEL_ID=eleven_turbo_v2_5
ELEVENLABS_STT_MODEL=scribe_v1
ELEVENLABS_OUTPUT_FORMAT=mp3_44100_128
ELEVENLABS_PHONE_AGENT_ID=
ELEVENLABS_PHONE_NUMBER=

# MiniMax (fallback voice provider)
MINIMAX_API_KEY=                             # Already exists
MINIMAX_GROUP_ID=
MINIMAX_DEFAULT_VOICE_ID=male-qn-qingse
MINIMAX_STT_MODEL=speech-01
MINIMAX_TTS_MODEL=speech-02-turbo

# Voice AI general
VOICE_PRIMARY_PROVIDER=elevenlabs
VOICE_FALLBACK_ENABLED=true
VOICE_RATE_LIMIT_PER_MINUTE=20
VOICE_RATE_LIMIT_PER_HOUR=200
VOICE_MAX_AUDIO_DURATION_SECONDS=120
VOICE_SENTENCE_BUFFER_TIMEOUT_MS=500
VOICE_VAD_SILENCE_THRESHOLD_MS=1500
VOICE_USAGE_TRACKING_ENABLED=true
```

---

## 11. Phased Rollout Plan

### Phase 1: Core Voice Provider Layer + REST Endpoints
**Goal:** STT and TTS working end-to-end via HTTP endpoints.

| Task | Description |
|------|-------------|
| 1.1 | Create `src/rag/voice/` subpackage with `VoiceProvider` abstract base class |
| 1.2 | Implement `ElevenLabsProvider` (STT via Scribe, TTS via Turbo v2.5, voice listing) |
| 1.3 | Implement `MiniMaxProvider` (STT, TTS) |
| 1.4 | Build `VoiceManager` with fallback logic and circuit breaker |
| 1.5 | Build sentence buffer / streaming TTS orchestrator |
| 1.6 | Add voice config settings to `config.py` |
| 1.7 | Add voice Pydantic models to `models.py` |
| 1.8 | Create `routers/voice.py` with REST endpoints: `/voice/stt`, `/voice/tts`, `/voice/query`, `/voice/chat`, `/voice/voices` |
| 1.9 | Integrate voice endpoints into existing RAG pipeline (reuse `Retriever`, `Generator`, `SessionManager`) |
| 1.10 | Add rate limiting middleware for voice endpoints |
| 1.11 | Add usage tracking (SQLite table + `/voice/usage` endpoint) |
| 1.12 | Write unit tests for provider layer, sentence buffer, fallback logic |
| 1.13 | Update `.env.example` and `config.py` with new settings |

**Deliverable:** `POST /voice/chat` accepts audio file, returns audio response + text citations.

---

### Phase 2: WebSocket + Next.js Web App (Replaces Streamlit)
**Goal:** Full-featured web UI with text chat (feature parity with Streamlit) + real-time voice.

| Task | Description |
|------|-------------|
| **WebSocket Backend** | |
| 2.1 | Implement WebSocket endpoint `WS /voice/ws` with the defined protocol |
| 2.2 | Add barge-in / interruption handling to WebSocket handler |
| 2.3 | Add server-side VAD support (silence detection for auto-end) |
| **Next.js Scaffold** | |
| 2.4 | Initialize Next.js 14 app in `web-client/` with App Router, TypeScript, Tailwind |
| 2.5 | Create `lib/api.ts` — typed REST client with JWT interceptor |
| 2.6 | Create `lib/ws.ts` — WebSocket protocol handlers |
| 2.7 | Create `types/index.ts` — TypeScript types mirroring Pydantic models |
| **Auth (migrate from Streamlit)** | |
| 2.8 | Build `AuthContext` — JWT storage, auto-redirect, token refresh |
| 2.9 | Build login page (`/login`) and register page (`/register`) |
| **Text Chat (feature parity)** | |
| 2.10 | Build `useStreamingChat` hook — SSE connection to `/chat/stream` |
| 2.11 | Build `ChatMessage` component — markdown rendering, role styling |
| 2.12 | Build `ChatHistory` component — scrollable message list, auto-scroll |
| 2.13 | Build `ChatInput` component — text input + send button |
| 2.14 | Build `CitationPanel` component — collapsible sources per message |
| 2.15 | Build `DebugPanel` component — timings, rewritten query, low confidence |
| **Sidebar (migrate from Streamlit)** | |
| 2.16 | Build `Sidebar` — new chat, debug toggle, logout |
| 2.17 | Build `FileUpload` — drag-and-drop to `/ingest`, progress bar |
| 2.18 | Build `SourceList` — fetch from `/sources`, display with chunk counts |
| **Voice Features** | |
| 2.19 | Build `useAudioRecorder` hook — MediaRecorder + WebM/Opus capture |
| 2.20 | Build `useAudioPlayer` hook — MP3 chunk queue + streaming playback |
| 2.21 | Build `useWebSocket` hook — connection management, reconnection, protocol |
| 2.22 | Build `VoiceRecorder` component — mic button, waveform, VAD indicator |
| 2.23 | Build `AudioPlayer` component — inline audio with playback controls |
| 2.24 | Build `VoiceSelector` component — dropdown from `/voice/voices` |
| 2.25 | Build `ModeToggle` component — Text / Voice / Both |
| 2.26 | Integrate voice into `ChatInput` — mic button triggers recording |
| 2.27 | Integrate barge-in — interrupt on new recording, stop playback |
| **Infrastructure** | |
| 2.28 | Create `web-client/Dockerfile` (multi-stage Node build) |
| 2.29 | Update `docker-compose.yml` — remove `streamlit` service, add `web-client` |
| 2.30 | Add CORS configuration to FastAPI for Next.js origin |
| **Cleanup** | |
| 2.31 | Remove `streamlit_app.py` |
| 2.32 | Remove `streamlit` from `pyproject.toml` dependencies |
| 2.33 | Remove `COPY streamlit_app.py .` from `Dockerfile` |
| **Testing** | |
| 2.34 | Component tests (React Testing Library) for all components |
| 2.35 | E2E tests (Playwright): auth flow, text chat, voice recording, file upload |
| 2.36 | Integration tests: WebSocket ↔ RAG pipeline |

**Deliverable:** Next.js app at `:3000` with full text chat (Streamlit parity) + voice interaction. Streamlit fully removed.

---

### Phase 3: CLI Voice Client + Polish
**Goal:** Terminal-based voice client + production hardening.

| Task | Description |
|------|-------------|
| 3.1 | Build `voice_cli.py` with push-to-talk and VAD modes |
| 3.2 | Add audio I/O via `sounddevice`, waveform display via `rich` |
| 3.3 | CLI WebSocket client for real-time streaming |
| 3.4 | Add voice usage dashboard page (`/usage`) to Next.js app |
| 3.5 | Add `UsageBadge` component to sidebar |
| 3.6 | Add dark mode toggle |
| 3.7 | Mobile responsive layout + `MobileNav` component |
| 3.8 | End-to-end tests for CLI client |

**Deliverable:** Full voice interaction via terminal CLI. Polished web app with usage tracking and mobile support.

---

### Phase 4: Phone Call Integration
**Goal:** Users can call in or receive calls to interact with the RAG agent by phone.

| Task | Description |
|------|-------------|
| 4.1 | Create ElevenLabs Conversational AI Agent via API (system prompt + tool config) |
| 4.2 | Configure agent tool: HTTP POST to our `/chat` endpoint for RAG retrieval |
| 4.3 | Implement `voice/phone.py` — outbound call initiation, status polling |
| 4.4 | Implement `routers/phone.py` — `/phone/call`, `/phone/status/{call_id}`, `/phone/webhook` |
| 4.5 | Webhook signature validation for inbound calls |
| 4.6 | Call transcript logging to usage tracking system |
| 4.7 | Add `PhoneCallPanel` component to Next.js app ("Call me" button + status) |
| 4.8 | Test inbound + outbound call flows end-to-end |

**Deliverable:** Users can receive a phone call from the RAG agent or dial in to query it.

---

## 12. Dependencies

### Python (add to `pyproject.toml`)

```toml
# Voice AI
elevenlabs = ">=1.0"
httpx = ">=0.27"           # async HTTP for MiniMax API calls
websockets = ">=12.0"      # WebSocket support
sounddevice = ">=0.4"      # CLI audio I/O
webrtcvad = ">=2.0.10"     # Voice activity detection
numpy = ">=1.24"           # Audio array processing
```

### Python (remove from `pyproject.toml`)

```toml
streamlit                  # Replaced by Next.js
```

### Node.js (`web-client/package.json`)

```json
{
  "dependencies": {
    "next": "^14.0",
    "react": "^18.0",
    "react-dom": "^18.0",
    "react-markdown": "^9.0",
    "remark-gfm": "^4.0"
  },
  "devDependencies": {
    "typescript": "^5.0",
    "@types/react": "^18.0",
    "@types/node": "^20.0",
    "tailwindcss": "^3.4",
    "postcss": "^8.0",
    "autoprefixer": "^10.0",
    "@testing-library/react": "^14.0",
    "@playwright/test": "^1.40"
  }
}
```

---

## 13. Testing Strategy

| Layer | Approach |
|-------|----------|
| **Voice providers** | Unit tests with mocked API responses (ElevenLabs + MiniMax) |
| **Fallback logic** | Unit tests: primary failure → fallback success, circuit breaker triggers |
| **Sentence buffer** | Unit tests: token accumulation, boundary detection, timeout flush |
| **Rate limiter** | Unit tests: sliding window, 429 response, per-user isolation |
| **Usage tracking** | Unit tests: record creation, aggregation, cost calculation |
| **REST endpoints** | Integration tests with `httpx.AsyncClient` + mocked providers |
| **WebSocket** | Integration tests: full protocol flow, barge-in, reconnection |
| **Next.js components** | React Testing Library: render, interaction, state changes |
| **Next.js E2E** | Playwright: auth flow, text chat, voice interaction, file upload |
| **CLI client** | Integration tests with mocked audio I/O |
| **Phone** | Integration tests with mocked ElevenLabs Phone API |

---

## 14. Latency Targets

| Stage | Target | Notes |
|-------|--------|-------|
| STT (audio → text) | < 1.5s | ElevenLabs Scribe is ~1s for short utterances |
| Retrieval (existing) | < 500ms | Already met by current system |
| LLM first token | < 500ms | Streaming; first token fast |
| TTS first audio chunk | < 400ms | ElevenLabs Turbo v2.5 streaming |
| **Total voice-to-voice** | **< 3s** | First audio response heard ~3s after user stops speaking |
| Phone call latency | < 2s | ElevenLabs handles STT/TTS on their infra; tool call to our API adds ~1s |

---

## 15. Security Considerations

| Concern | Mitigation |
|---------|------------|
| API key exposure | All voice API calls routed through FastAPI server; no client-side keys |
| Audio data privacy | Audio is processed in-memory only; not persisted to disk; no logging of audio content |
| Phone number privacy | Phone numbers stored only in call logs; not exposed via API |
| Rate limit abuse | Per-user rate limiting on all voice endpoints |
| WebSocket hijacking | JWT validation on WebSocket upgrade; token passed as query parameter |
| Webhook spoofing | ElevenLabs webhook signature validation on `/phone/webhook` |
| Cost runaway | Per-user hourly cost caps; alerts when threshold exceeded |
| CORS | FastAPI CORS middleware configured to allow only Next.js origin |

---

## 16. File Change Summary

### New Files

```
src/rag/voice/__init__.py
src/rag/voice/provider.py
src/rag/voice/elevenlabs.py
src/rag/voice/minimax.py
src/rag/voice/manager.py
src/rag/voice/streaming.py
src/rag/voice/usage.py
src/rag/voice/phone.py
src/rag/routers/voice.py
src/rag/routers/phone.py
voice_cli.py
web-client/                    (entire directory — see Section 6.1)
tests/test_voice_provider.py
tests/test_voice_manager.py
tests/test_sentence_buffer.py
tests/test_voice_endpoints.py
tests/test_phone.py
```

### Modified Files

```
src/rag/config.py              Add voice settings
src/rag/models.py              Add voice request/response models
src/rag/server.py              Register voice + phone routers, init VoiceManager in lifespan, add CORS
docker-compose.yml             Remove streamlit service, add web-client service, new env vars
Dockerfile                     Remove COPY streamlit_app.py line
pyproject.toml                 Add voice deps, remove streamlit dep
.env.example                   Add voice env vars
```

### Removed Files

```
streamlit_app.py               Replaced by web-client/
```

---

## 17. Open Questions / Future Work

| Item | Notes |
|------|-------|
| Multi-language support | Deferred; add language parameter to STT/TTS when needed |
| Voice cloning | ElevenLabs supports custom voice cloning — potential future feature |
| Persistent conversation transcripts | Currently in-memory sessions; could persist voice transcripts to DB |
| Audio file ingestion | Accept audio/video documents as RAG sources (transcribe → chunk → embed) |
| Speaker diarization | Identify multiple speakers in phone calls |
| Emotion detection | ElevenLabs supports emotion-aware TTS; could adjust based on query sentiment |
| User profile persistence | Save voice preference, theme, settings to DB instead of session-only |
| Admin dashboard | User management, system-wide usage stats, provider health |
