# RAG System

A production-quality Retrieval Augmented Generation system that ingests documents, retrieves relevant context via hybrid search, and generates grounded answers with citations.

## Architecture

```
Client (Streamlit UI / REST API)
        │
        ▼
  ┌─── FastAPI ───┐
  │  JWT Auth     │
  │  /query       │──► Retriever ──► ChromaDB (vector)
  │  /chat        │          │──► BM25 (keyword)
  │  /ingest      │          └──► Cross-encoder re-rank
  │  /sources     │
  └───────────────┘
        │
        ▼
    Generator (OpenAI / Anthropic)
```

**Pipeline**: Parse → Chunk → Embed → Store → Retrieve (hybrid RRF) → Re-rank → Generate

## Quick Start

### Docker Compose (recommended)

```bash
cp .env.example .env
# Edit .env with your API keys (OPENAI_API_KEY and/or ANTHROPIC_API_KEY)

docker compose up
```

Services:
- **API**: http://localhost:8000 (FastAPI + Swagger at `/docs`)
- **Streamlit UI**: http://localhost:8501
- **ChromaDB**: http://localhost:8001

### Local Development

```bash
# Install dependencies
pip install -e ".[dev]"

# Start ChromaDB only
docker compose up chromadb -d

# Copy and configure environment
cp .env.example .env

# Ingest documents
python ingest.py documents/

# Run the API server
python serve.py

# Run Streamlit UI (separate terminal)
streamlit run streamlit_app.py
```

## API Endpoints

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | `/auth/register` | Register a new user | No |
| POST | `/auth/token` | Get JWT token | No |
| POST | `/query` | Single-turn RAG query | Yes |
| POST | `/query/stream` | Streaming single-turn query (SSE) | Yes |
| POST | `/chat` | Multi-turn chat with session | Yes |
| POST | `/chat/stream` | Streaming multi-turn chat (SSE) | Yes |
| POST | `/ingest` | Upload a single document | Yes |
| POST | `/ingest/bulk` | Upload a zip of documents | Yes |
| GET | `/sources` | List ingested sources | Yes |
| DELETE | `/sources/{path}` | Delete a source and its chunks | Yes |
| GET | `/health` | Health check | No |
| GET | `/health/ready` | Readiness check (ChromaDB + models) | No |

## Configuration

All settings are configured via environment variables (or `.env` file). See `.env.example` for defaults.

Key variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | | OpenAI API key (for embeddings and/or generation) |
| `ANTHROPIC_API_KEY` | | Anthropic API key (if using Claude for generation) |
| `LLM_PROVIDER` | `openai` | LLM provider: `openai` or `anthropic` |
| `CHROMA_HOST` | `localhost` | ChromaDB host |
| `CHROMA_PORT` | `8001` | ChromaDB port |
| `JWT_SECRET_KEY` | `change-me-in-production` | JWT signing secret |
| `EMBEDDING_MODEL` | `text-embedding-3-large` | OpenAI embedding model |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-encoder for re-ranking |

## Evaluation

The eval framework includes retrieval metrics, generation quality metrics, and ablation studies.

```bash
# Run all evaluations (requires running ChromaDB + ingested docs)
python -m eval.run_all

# Generate synthetic Q&A dataset from ingested documents
python -m eval.dataset.generate_synthetic

# Individual runners
python -m eval.run_retrieval_eval
python -m eval.run_generation_eval
python -m eval.run_latency_bench
```

Results are saved to `eval/results/`.

## Testing

```bash
# Run all unit tests
pytest tests/ -m "not integration"

# Run with verbose output
pytest tests/ -v
```

## Project Structure

```
src/rag/
  config.py          # Pydantic settings from env vars
  parser.py          # Document parsing (PDF, DOCX, MD, HTML, TXT)
  chunker.py         # Token-based text chunking
  embedder.py        # OpenAI embedding with caching
  vectorstore.py     # ChromaDB vector store
  bm25_index.py      # BM25 keyword index
  retriever.py       # Hybrid retrieval + RRF + cross-encoder re-ranking
  generator.py       # LLM generation (OpenAI / Anthropic)
  session.py         # Multi-turn conversation memory
  models.py          # Pydantic request/response models
  auth.py            # JWT auth + bcrypt password hashing
  db.py              # SQLite user database
  logging_config.py  # Structured JSON logging + request ID middleware
  server.py          # FastAPI application
  routers/
    auth.py          # /auth endpoints
    ingest.py        # /ingest endpoints
    sources.py       # /sources endpoints
  pipeline.py        # Ingestion pipeline orchestrator

eval/
  metrics/           # Retrieval + generation quality metrics
  dataset/           # Manual + synthetic evaluation datasets
  ablation.py        # Retrieval mode ablation study
  run_all.py         # Run complete evaluation suite

serve.py             # Uvicorn entrypoint
ingest.py            # CLI for document ingestion
streamlit_app.py     # Streamlit chat UI
```
