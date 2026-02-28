# Project 1: End-to-End Retrieval Augmented Generation (RAG) System

Build a production-quality RAG pipeline that ingests real documents, retrieves relevant context, and generates grounded answers — exposed through an API with evaluation baked in.

---

## Design Decisions (Resolved)

All clarifying questions have been answered. These are the locked-in decisions driving the implementation:

### Data & Domain

| # | Question | Decision | Implications |
|---|---|---|---|
| 1 | **Document corpus** | All three: product manuals, support tickets, and research papers | Need a flexible parser layer with per-format chunking strategies. Product manuals = structured sections; support tickets = short, noisy text; research papers = long-form with citations and tables. |
| 2 | **Corpus size** | Small (< 500 docs) | ChromaDB is sufficient — no need for distributed vector DB. Keeps infrastructure simple. |
| 3 | **Document formats** | All formats: PDF, HTML, DOCX, Markdown, plain text | Use `unstructured` as the primary parsing library — handles all formats with a unified API. Add `tesseract` for OCR fallback on scanned PDFs. |
| 4 | **Update frequency** | One-time bulk load | No streaming ingestion needed. Simple batch pipeline: load all docs → process → embed → store. |
| 5 | **Evaluation dataset** | Both manual + synthetic (LLM-generated) | Use Claude/GPT-4o to generate Q&A pairs from docs, then manually curate and supplement. Target 50-100 verified pairs. |

### Retrieval & Generation

| # | Question | Decision | Implications |
|---|---|---|---|
| 6 | **Embedding model** | OpenAI `text-embedding-3-large` (3072 dimensions) | Highest quality embeddings. ~$0.13/1M tokens. For < 500 docs this is well under $1 total ingestion cost. ChromaDB handles 3072-dim vectors fine at this scale. |
| 7 | **Search type** | Hybrid: semantic (vector) + keyword (BM25) with Reciprocal Rank Fusion | Better handling of exact-match terms (error codes, product names, ticket IDs) alongside semantic understanding. Use `rank_bm25` for the keyword index. |
| 8 | **LLM for generation** | Claude Sonnet 4 (via Anthropic API) | Strong reasoning, 200K context window as safety net, competitive pricing. Use the Anthropic Python SDK. |
| 9 | **Latency target** | < 2 seconds (real-time chat) | Streaming responses (SSE) are mandatory. Re-ranking must be fast — use a local cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) instead of Cohere API to avoid network round-trip. If still too slow, make re-ranking toggleable. |
| 10 | **Multi-turn support** | Yes, full multi-turn chat | Need session-based conversation memory (in-memory dict, keyed by session_id). Implement query rewriting: use Claude to rewrite follow-up questions into standalone queries before retrieval. |

### Infrastructure & Deployment

| # | Question | Decision | Implications |
|---|---|---|---|
| 11 | **Deployment target** | Local dev with Docker Compose | All services run locally. Docker Compose orchestrates: API, ChromaDB, Streamlit. No cloud provisioning needed. |
| 12 | **Authentication** | OAuth / JWT | Add JWT middleware to FastAPI. Use `python-jose` for token handling. Auth endpoints: `/auth/token` (issue JWT), protected routes require `Authorization: Bearer <token>` header. For project scope, use a simple username/password flow (no external OAuth provider needed). |
| 13 | **Concurrency** | Single user (demo) | No async queuing or rate limiting needed. Single Uvicorn worker is sufficient. Focus on correctness over throughput. |

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                         CLIENT LAYER                              │
│               Streamlit Chat UI  /  REST API Consumer              │
│                    (JWT auth on all requests)                      │
└──────────────────┬────────────────────────┬──────────────────────┘
                   │                        │
          ┌────────▼────────┐     ┌─────────▼──────────┐
          │  Ingestion API  │     │     Query API       │
          │  POST /ingest   │     │  POST /query        │
          │  POST /bulk     │     │  POST /chat (SSE)   │
          └────────┬────────┘     └─────────┬───────────┘
                   │                        │
          ┌────────▼────────┐     ┌─────────▼───────────┐
          │  Document        │     │  Retrieval Engine    │
          │  Processor       │     │  ┌─ Vector search   │
          │  ┌─ unstructured │     │  │  (ChromaDB)      │
          │  │  (all formats)│     │  ├─ BM25 keyword    │
          │  ├─ Chunker      │     │  │  (rank_bm25)     │
          │  │  (adaptive)   │     │  ├─ RRF Fusion      │
          │  └─ Embedder     │     │  └─ Cross-encoder   │
          │    (OAI large)   │     │     re-ranker       │
          └────────┬─────────┘     └─────────┬───────────┘
                   │                         │
          ┌────────▼─────────────────────────▼───────────┐
          │              ChromaDB                         │
          │   3072-dim vectors + metadata + full text     │
          └──────────────────────┬───────────────────────┘
                                 │
                      ┌──────────▼──────────────┐
                      │   Claude Sonnet 4        │
                      │   (Anthropic API)        │
                      │  ┌─ System prompt        │
                      │  ├─ Retrieved context    │
                      │  ├─ Conversation history │
                      │  ├─ Query rewriting      │
                      │  └─ Streaming SSE output │
                      └─────────────────────────┘
```

---

## Implementation Plan

### Phase 1: Document Processing Pipeline (Week 1)

**Goal:** Reliably ingest, parse, and chunk all document types into ChromaDB.

1. **Build the document parser layer**
   - Use `unstructured` as the unified parser for all formats (PDF, HTML, DOCX, MD, TXT)
   - Configure per-format strategies:
     - PDF: `hi_res` strategy for research papers (extracts tables, figures), `fast` for simple docs
     - HTML: strip nav/footer/ads, extract main content
     - DOCX: preserve section structure
     - Markdown/TXT: direct parsing
   - Extract metadata per document: filename, format, page count, section headers, timestamps
   - Add `tesseract` OCR fallback for scanned PDFs

2. **Implement adaptive chunking strategies**
   - Product manuals: chunk by section headers (semantic boundaries), fallback to recursive splitting
   - Support tickets: keep each ticket as a single chunk (they're short), include metadata (ticket ID, status, category)
   - Research papers: chunk by paragraph within sections, preserve section context in metadata
   - Default: recursive character splitting at 768 tokens with 100-token overlap
   - Preserve per-chunk metadata: source doc, doc type, page/section, chunk index

3. **Build the embedding pipeline**
   - Use OpenAI `text-embedding-3-large` (3072 dimensions)
   - Batch embedding calls (max 2048 tokens per batch, ~20 chunks per API call)
   - Add retry logic with exponential backoff (handle rate limits, transient failures)
   - Cache embeddings keyed by chunk content hash (avoid re-embedding unchanged docs)

4. **Set up ChromaDB**
   - Single collection: `documents`
   - Schema: vector (3072-dim), chunk text, metadata (source, doc_type, page, section, chunk_index, timestamp)
   - Upsert logic keyed by content hash (idempotent re-ingestion)
   - Run as a Docker service (persistent volume for data)

5. **Build the BM25 index alongside ChromaDB**
   - Index all chunk text in a `rank_bm25` index
   - Serialize the index to disk (pickle) for persistence
   - Rebuild index on bulk ingestion

**Deliverable:** CLI script: `python ingest.py --dir ./documents` → parses all formats → chunks adaptively → embeds → stores in ChromaDB + BM25 index. Unit tests for each parser and chunking strategy.

---

### Phase 2: Retrieval Engine (Week 2)

**Goal:** Given a user query, return the most relevant chunks via hybrid search + re-ranking.

1. **Implement vector similarity search**
   - Embed the query with `text-embedding-3-large`
   - ChromaDB top-k retrieval (k=20 candidates)
   - Support metadata filtering (e.g., `doc_type=research_paper`, `source=manual_v2.pdf`)

2. **Implement BM25 keyword search**
   - Tokenize the query and score against the BM25 index
   - Return top-k results (k=20)

3. **Build the Reciprocal Rank Fusion layer**
   - Merge vector and BM25 results using RRF: `score = Σ 1/(k + rank)` with k=60
   - Deduplicate chunks that appear in both result sets
   - Return top-20 fused candidates

4. **Add cross-encoder re-ranking**
   - Use `cross-encoder/ms-marco-MiniLM-L-6-v2` (local, fast — ~50ms for 20 candidates)
   - Re-rank the 20 fused candidates → return top 5
   - Local model avoids API latency — critical for the < 2s target
   - Make re-ranking toggleable via query parameter (`rerank=true|false`)

5. **Query rewriting for multi-turn**
   - When conversation history exists, use Claude to rewrite the latest message into a standalone query
   - Example: History ["What is product X?", "How do I install it?"] → Rewritten: "How do I install product X?"
   - Cache rewritten queries per session to avoid redundant LLM calls

**Deliverable:** `retrieve(query, session_id, filters, rerank)` → returns ranked chunks with scores and metadata. Latency target: < 500ms for retrieval + re-ranking.

---

### Phase 3: Generation & Prompt Engineering (Week 2-3)

**Goal:** Generate accurate, grounded, streaming answers with proper citations using Claude Sonnet 4.

1. **Design the prompt template**
   ```
   System: You are a helpful assistant that answers questions based ONLY on the
   provided context. Always cite your sources using [Source N] format. If the
   context doesn't contain enough information, say "I don't have enough
   information to answer this question."

   Context:
   [Source 1 - manual_v2.pdf, page 12, Section: Installation]
   {chunk_text}

   [Source 2 - ticket_4521, Category: Bug Report]
   {chunk_text}

   ...

   Conversation History:
   User: {previous_question}
   Assistant: {previous_answer}

   User: {current_question}
   ```

2. **Implement streaming generation**
   - Use the Anthropic Python SDK with `stream=True`
   - Stream tokens via Server-Sent Events (SSE) to the client
   - Extract and format citations from the streamed output post-completion
   - Handle context window: Claude Sonnet 4 has 200K tokens — with 5 retrieved chunks (~4K tokens) + conversation history, we're well within limits

3. **Implement conversation memory**
   - In-memory dict: `sessions: dict[str, list[Message]]`
   - Store last 10 turns per session (user + assistant messages)
   - Session cleanup: expire sessions after 30 minutes of inactivity
   - Pass conversation history to both the query rewriter (Phase 2) and the generation prompt

4. **Implement guardrails**
   - Low-confidence detection: if the top retrieval score is below a threshold, prepend a warning to the system prompt
   - "I don't know" behavior: instruct Claude to refuse rather than hallucinate when context is insufficient
   - Response length limit: max 2000 tokens per response (configurable)

**Deliverable:** End-to-end pipeline: query → rewrite (if multi-turn) → retrieve → re-rank → generate (streaming) → cited answer. Latency target: < 2s to first token.

---

### Phase 4: API & Interface Layer (Week 3)

**Goal:** Production-quality FastAPI application with JWT auth and a Streamlit demo.

1. **JWT Authentication**
   - `POST /auth/register` — create user (username + hashed password, stored in SQLite)
   - `POST /auth/token` — issue JWT (HS256, 24-hour expiry)
   - All other endpoints require `Authorization: Bearer <token>` header
   - Use `python-jose` for JWT, `passlib` for password hashing
   - Dependency injection: `get_current_user()` FastAPI dependency

2. **API Endpoints**
   - `POST /ingest` — upload and process a single document (multipart form)
   - `POST /ingest/bulk` — upload a zip of documents
   - `POST /query` — single-turn Q&A (returns JSON: answer + sources + scores)
   - `POST /chat` — multi-turn conversation (SSE streaming, accepts `session_id`)
   - `GET /sources` — list all ingested documents with metadata
   - `DELETE /sources/{id}` — remove a document and all its chunks
   - `GET /health` — liveness check (no auth required)
   - `GET /health/ready` — readiness check (ChromaDB connected, models loaded)

3. **Request/Response schemas (Pydantic)**
   ```python
   class QueryRequest(BaseModel):
       question: str
       filters: Optional[dict] = None    # e.g., {"doc_type": "research_paper"}
       rerank: bool = True
       top_k: int = 5

   class QueryResponse(BaseModel):
       answer: str
       sources: list[SourceRef]          # doc name, page, section, relevance score
       latency_ms: float
       model: str

   class ChatRequest(BaseModel):
       message: str
       session_id: Optional[str] = None  # auto-generated if not provided
       filters: Optional[dict] = None

   class SourceRef(BaseModel):
       document: str
       page: Optional[int]
       section: Optional[str]
       score: float
       excerpt: str                       # the chunk text used
   ```

4. **Build the Streamlit demo**
   - Login page (username/password → JWT)
   - Chat interface with streaming responses
   - Source attribution panel (expandable cards showing which chunks were used)
   - Document upload sidebar (drag-and-drop)
   - Retrieval debug toggle: show the full retrieval pipeline (BM25 scores, vector scores, RRF scores, re-rank scores)
   - Session management: new chat / continue existing

**Deliverable:** Running API at `http://localhost:8000` with Swagger docs, Streamlit app at `http://localhost:8501`.

---

### Phase 5: Evaluation & Benchmarking (Week 4)

**Goal:** Quantify system performance and identify weaknesses.

1. **Build the evaluation dataset (manual + synthetic)**
   - Step 1: Use Claude to generate 100 Q&A pairs from the ingested documents
     - Prompt: "Given this document chunk, generate 3 questions a user might ask and the correct answers based only on this text"
   - Step 2: Manually review all 100 pairs, correct errors, remove duplicates
   - Step 3: Add 20 manual edge cases:
     - Multi-hop questions (answer requires info from 2+ documents)
     - Out-of-scope questions (answer is NOT in the corpus)
     - Ambiguous questions (multiple valid interpretations)
     - Exact-match queries (search for a specific error code or product name)
   - Final dataset: ~100 verified Q&A pairs with ground-truth source references

2. **Retrieval evaluation**
   - Metrics: Precision@5, Recall@5, MRR, nDCG@5
   - Ablation study (compare all 4 configurations):
     - Vector-only (ChromaDB)
     - BM25-only
     - Hybrid (vector + BM25 with RRF)
     - Hybrid + cross-encoder re-ranking
   - Per-document-type analysis: does retrieval quality differ for manuals vs. tickets vs. papers?

3. **Generation evaluation**
   - Faithfulness (LLM-as-judge using RAGAS or custom): does the answer use only retrieved context?
   - Relevance (LLM-as-judge): does the answer address the question?
   - Correctness: semantic similarity between generated answer and ground-truth
   - Citation accuracy: did the model cite the correct source documents?

4. **Latency breakdown**
   - Measure each pipeline stage independently:
     - Query embedding time
     - Vector search time
     - BM25 search time
     - RRF fusion time
     - Re-ranking time
     - Query rewriting time (multi-turn only)
     - Time-to-first-token (generation)
     - Total end-to-end latency
   - Identify bottlenecks and verify the < 2s target

5. **Evaluation report**
   - Results tables for retrieval and generation metrics
   - Latency breakdown chart
   - Ablation study comparison chart
   - Failure analysis: categorize incorrect answers by root cause
   - Top 5 recommendations for improvement

**Deliverable:** `eval/` directory with evaluation scripts, dataset, results JSON, and a written report.

---

### Phase 6: Containerization & Deployment (Week 4)

**Goal:** `docker-compose up` runs the entire system.

1. **Docker Compose services**
   ```yaml
   services:
     api:               # FastAPI application (port 8000)
     chromadb:           # ChromaDB server (port 8001, persistent volume)
     streamlit:          # Streamlit UI (port 8501)
   ```

2. **Dockerfile (API service)**
   - Multi-stage build: builder stage (install deps) → runtime stage (slim Python image)
   - Copy only necessary files (no tests, no docs)
   - Health check: `CMD curl -f http://localhost:8000/health`

3. **Environment configuration**
   - `.env` file (gitignored):
     - `ANTHROPIC_API_KEY` — for Claude Sonnet 4
     - `OPENAI_API_KEY` — for embeddings
     - `JWT_SECRET` — for token signing
     - `CHUNK_SIZE=768`
     - `CHUNK_OVERLAP=100`
     - `RERANK_ENABLED=true`
     - `MAX_CONVERSATION_TURNS=10`
     - `SESSION_TTL_MINUTES=30`

4. **Operational basics**
   - Structured JSON logging (request ID, endpoint, latency, user)
   - Graceful shutdown: finish in-flight requests before stopping
   - Startup sequence: wait for ChromaDB → load re-ranker model → serve

**Deliverable:** `docker-compose up` brings up all 3 services. README with setup instructions.

---

## Success Criteria

| Metric | Target |
|---|---|
| Retrieval Precision@5 | > 0.75 |
| Retrieval MRR | > 0.70 |
| Generation Faithfulness | > 0.85 |
| Citation Accuracy | > 0.80 |
| Time-to-first-token (p95) | < 2 seconds |
| Retrieval + re-ranking latency | < 500ms |
| Document ingestion (< 500 docs) | < 5 minutes total |
| All document formats parseable | PDF, HTML, DOCX, MD, TXT |
| Hybrid search beats vector-only | Measurable improvement in retrieval metrics |

---

## Key Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Adaptive chunking is unreliable across doc types | Poor retrieval for some document types | Test chunking on representative samples from each type; fall back to recursive splitting if semantic chunking fails |
| Cross-encoder re-ranker pushes latency > 2s | UX target missed | Use the small/fast model (`L-6-v2`); make re-ranking toggleable; benchmark early |
| Query rewriting adds latency for multi-turn | Slow follow-up responses | Cache rewritten queries; use a fast model or simpler rewriting heuristic |
| `unstructured` fails on complex PDFs (tables, figures) | Missing content in chunks | Fallback to `PyMuPDF` for raw text extraction; log parsing failures for manual review |
| Embedding API cost at 3072 dimensions | Higher than expected cost | At < 500 docs, total cost is under $1; not a real risk at this scale |
| JWT implementation has security gaps | Auth bypass | Use well-tested libraries (`python-jose`, `passlib`); follow OWASP guidelines; this is demo-scope auth |
| ChromaDB performance at 3072 dimensions | Slower search than 1536-dim | At < 500 docs with HNSW indexing, this is not a concern; benchmark to confirm |

---

## Tech Stack (Locked In)

| Component | Choice | Rationale |
|---|---|---|
| Document Parsing | `unstructured` + `tesseract` (OCR) | Unified parser for all formats (PDF, HTML, DOCX, MD, TXT) |
| Chunking | LangChain `RecursiveCharacterTextSplitter` + adaptive per-type | Flexible, metadata-preserving, configurable |
| Embedding | OpenAI `text-embedding-3-large` (3072 dim) | Highest quality available; cost negligible at this scale |
| Vector DB | ChromaDB (Docker) | Simple, in-process capable, sufficient for < 500 docs |
| Keyword Search | `rank_bm25` | Lightweight BM25, no external dependency |
| Fusion | Reciprocal Rank Fusion (custom) | Standard approach for hybrid search merging |
| Re-ranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` (local) | Fast (~50ms for 20 candidates), no API call needed |
| LLM | Claude Sonnet 4 (Anthropic API) | Strong reasoning, 200K context, streaming support |
| API Framework | FastAPI + Uvicorn | Async, SSE streaming, auto-generated OpenAPI docs |
| Authentication | JWT (HS256) via `python-jose` + `passlib` | Production-realistic auth for a portfolio project |
| UI | Streamlit | Fastest path to interactive chat demo with debug views |
| Deployment | Docker Compose (3 services) | Single-command local deployment |
| Evaluation | RAGAS + custom scripts | Standard RAG evaluation framework |
