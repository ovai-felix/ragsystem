import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from rag.auth import get_current_user
from rag.config import settings
from rag.db import init_db
from rag.generator import Generator, build_citations
from rag.logging_config import LoggingMiddleware, RequestIDMiddleware
from rag.models import ChatRequest, ChatResponse, QueryRequest, QueryResponse
from rag.retriever import Retriever
from rag.routers.auth import router as auth_router
from rag.routers.ingest import router as ingest_router
from rag.routers.sources import router as sources_router
from rag.routers.phone import router as phone_router
from rag.routers.voice import router as voice_router
from rag.routers.agent import router as agent_router
from rag.routers.campaign import router as campaign_router
from rag.routers.intake import router as intake_router
from rag.routers.after_hours import router as after_hours_router, morning_router
from rag.session import SessionManager
from rag.vectorstore import VectorStore

logger = logging.getLogger(__name__)

retriever: Retriever | None = None
generator: Generator | None = None
session_manager: SessionManager | None = None
voice_manager = None  # VoiceManager | None
phone_service = None  # PhoneService | None
agent_memory = None  # AgentMemoryStore | None
tool_registry = None  # ToolRegistry | None
scheduler_adapter = None  # SchedulerAdapter | None
call_store_adapter = None  # CallStoreAdapter | None


async def _wait_for_chromadb(max_wait: int = 30, interval: int = 2) -> None:
    """Wait for ChromaDB to become available before proceeding."""
    store = VectorStore()
    for attempt in range(max_wait // interval):
        if store.health_check():
            logger.info("ChromaDB is ready")
            return
        logger.info(
            "Waiting for ChromaDB (%d/%ds)...", (attempt + 1) * interval, max_wait
        )
        await asyncio.sleep(interval)
    raise RuntimeError(
        f"ChromaDB not available after {max_wait}s at "
        f"{settings.chroma_host}:{settings.chroma_port}"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global retriever, generator, session_manager, voice_manager, phone_service
    init_db()
    await _wait_for_chromadb()
    logger.info("Initializing Retriever...")
    retriever = Retriever()
    logger.info("Retriever ready")
    logger.info("Initializing Generator...")
    generator = Generator()
    logger.info("Generator ready")
    session_manager = SessionManager()
    logger.info("SessionManager ready")

    # Initialize voice manager (optional — gracefully skips if no API keys)
    try:
        from rag.voice.manager import VoiceManager

        voice_manager = VoiceManager()
        if voice_manager.available:
            logger.info("Voice manager ready")
        else:
            logger.info("Voice manager initialized but no providers available")
    except Exception as e:
        logger.warning("Voice manager init failed (voice endpoints disabled): %s", e)
        voice_manager = None

    # Initialize phone service (optional — needs ElevenLabs API key)
    try:
        if settings.elevenlabs_api_key:
            from rag.voice.phone import PhoneService

            phone_service = PhoneService(
                api_key=settings.elevenlabs_api_key,
                base_url=settings.elevenlabs_convai_base_url,
            )
            logger.info("Phone service ready (agent_id=%s)", settings.elevenlabs_phone_agent_id or "not configured")
        else:
            logger.info("Phone service skipped (no ElevenLabs API key)")
    except Exception as e:
        logger.warning("Phone service init failed: %s", e)
        phone_service = None

    # Initialize agent framework (optional — gracefully skips if Redis unavailable)
    global agent_memory, tool_registry
    try:
        from rag.agents.memory import AgentMemoryStore
        from rag.agents.tools import create_default_registry

        agent_memory = AgentMemoryStore(redis_url=settings.agent_redis_url or None)
        tool_registry = create_default_registry()
        logger.info("Agent framework ready (redis=%s, tools=%d)", agent_memory.is_redis, tool_registry.tool_count)
    except Exception as e:
        logger.warning("Agent framework init failed (agent endpoints may be limited): %s", e)

    # Initialize UC4 (Document Intake) and UC5 (After-Hours)
    global scheduler_adapter, call_store_adapter
    try:
        from rag.agents.adapters.sqlite_scheduler import SQLiteSchedulerAdapter
        from rag.agents.adapters.sqlite_call_store import SQLiteCallStoreAdapter
        from rag.agents.usecases.document_intake import DocumentIntakeUseCase
        from rag.agents.usecases.after_hours import AfterHoursUseCase
        from rag.routers.intake import set_intake_uc
        from rag.routers.after_hours import set_after_hours_uc

        scheduler_adapter = SQLiteSchedulerAdapter(db_path=str(settings.scheduler_db_path))
        call_store_adapter = SQLiteCallStoreAdapter(db_path=str(settings.after_hours_call_store_path))

        intake_uc = DocumentIntakeUseCase(scheduler=scheduler_adapter)
        set_intake_uc(intake_uc)

        after_hours_uc = AfterHoursUseCase(
            call_store=call_store_adapter,
            timezone=settings.after_hours_timezone,
            escalation_phone=settings.after_hours_escalation_phone,
        )
        set_after_hours_uc(after_hours_uc)

        logger.info("UC4 (Document Intake) and UC5 (After-Hours) ready")
    except Exception as e:
        logger.warning("UC4/UC5 init failed: %s", e)

    logger.info("RAG server ready (llm_provider=%s)", settings.llm_provider)
    yield
    if scheduler_adapter:
        await scheduler_adapter.close()
    if call_store_adapter:
        await call_store_adapter.close()
    if phone_service:
        await phone_service.close()
    if voice_manager:
        await voice_manager.close()
    if agent_memory:
        await agent_memory.close()
    logger.info("Shutting down RAG server...")


app = FastAPI(title="RAG System", version="0.6.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Transcript", "X-Session-Id", "X-Citations", "X-Response-Text"],
)
app.add_middleware(LoggingMiddleware)
app.add_middleware(RequestIDMiddleware)
app.include_router(auth_router)
app.include_router(ingest_router)
app.include_router(sources_router)
app.include_router(voice_router)
app.include_router(phone_router)
app.include_router(agent_router)
app.include_router(campaign_router)
app.include_router(intake_router)
app.include_router(after_hours_router)
app.include_router(morning_router)


# --- Health ---


@app.get("/health")
def health():
    return {
        "status": "ok",
        "chroma": retriever.vectorstore.health_check() if retriever else False,
        "llm_provider": settings.llm_provider,
    }


@app.get("/health/ready")
def health_ready():
    chroma_ok = bool(retriever and retriever.vectorstore.health_check())
    models_ok = retriever is not None and generator is not None
    ready = chroma_ok and models_ok
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"ready": ready, "chroma": chroma_ok, "models": models_ok},
    )


# --- Single-turn query ---


@app.post("/query", response_model=QueryResponse)
def query_endpoint(
    req: QueryRequest,
    current_user: str = Depends(get_current_user),
):
    t0 = time.time()

    t_ret = time.time()
    chunks = retriever.retrieve(
        req.query, top_k=req.top_k, filters=req.filters, rerank=req.rerank
    )
    retrieval_ms = (time.time() - t_ret) * 1000

    t_gen = time.time()
    answer, citations = generator.generate(req.query, chunks)
    generation_ms = (time.time() - t_gen) * 1000

    return QueryResponse(
        answer=answer,
        citations=citations,
        retrieved_chunks=chunks,
        timings={
            "retrieval_ms": round(retrieval_ms, 1),
            "generation_ms": round(generation_ms, 1),
            "total_ms": round((time.time() - t0) * 1000, 1),
        },
    )


@app.post("/query/stream")
async def query_stream_endpoint(
    req: QueryRequest,
    current_user: str = Depends(get_current_user),
):
    chunks = retriever.retrieve(
        req.query, top_k=req.top_k, filters=req.filters, rerank=req.rerank
    )
    citations = build_citations(chunks)

    async def event_stream():
        yield f"data: {json.dumps({'type': 'sources', 'citations': [c.model_dump() for c in citations]})}\n\n"
        async for token in generator.stream(req.query, chunks):
            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# --- Multi-turn chat ---


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(
    req: ChatRequest,
    current_user: str = Depends(get_current_user),
):
    t0 = time.time()

    session = session_manager.get_or_create(req.session_id)
    session.add_user_message(req.query)
    history = session.get_history()

    rewritten_query = None
    search_query = req.query
    if history and settings.query_rewrite_enabled:
        t_rewrite = time.time()
        search_query = generator.rewrite_query(history, req.query)
        rewritten_query = search_query
        rewrite_ms = (time.time() - t_rewrite) * 1000
    else:
        rewrite_ms = 0.0

    t_ret = time.time()
    chunks = retriever.retrieve(
        search_query, top_k=req.top_k, filters=req.filters
    )
    retrieval_ms = (time.time() - t_ret) * 1000

    low_confidence = generator.check_confidence(
        chunks, settings.low_confidence_threshold
    )

    t_gen = time.time()
    answer, citations = generator.generate_chat(
        req.query, chunks, history=history, low_confidence=low_confidence
    )
    generation_ms = (time.time() - t_gen) * 1000

    session.add_assistant_message(answer)

    return ChatResponse(
        session_id=session.session_id,
        answer=answer,
        rewritten_query=rewritten_query,
        citations=citations,
        retrieved_chunks=chunks,
        timings={
            "rewrite_ms": round(rewrite_ms, 1),
            "retrieval_ms": round(retrieval_ms, 1),
            "generation_ms": round(generation_ms, 1),
            "total_ms": round((time.time() - t0) * 1000, 1),
        },
        low_confidence=low_confidence,
    )


@app.post("/chat/stream")
async def chat_stream_endpoint(
    req: ChatRequest,
    current_user: str = Depends(get_current_user),
):
    session = session_manager.get_or_create(req.session_id)
    session.add_user_message(req.query)
    history = session.get_history()

    search_query = req.query
    rewritten_query = None
    if history and settings.query_rewrite_enabled:
        search_query = generator.rewrite_query(history, req.query)
        rewritten_query = search_query

    chunks = retriever.retrieve(search_query, top_k=req.top_k, filters=req.filters)
    citations = build_citations(chunks)
    low_confidence = generator.check_confidence(
        chunks, settings.low_confidence_threshold
    )

    async def event_stream():
        yield f"data: {json.dumps({'type': 'sources', 'citations': [c.model_dump() for c in citations], 'session_id': session.session_id, 'rewritten_query': rewritten_query, 'low_confidence': low_confidence})}\n\n"

        full_answer = []
        async for token in generator.stream_chat(
            req.query, chunks, history=history, low_confidence=low_confidence
        ):
            full_answer.append(token)
            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

        session.add_assistant_message("".join(full_answer))
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
