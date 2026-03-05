"""CLI tool to ingest a single file into the RAG system, bypassing the HTTP layer."""

import argparse
import logging
import sys
import time
from pathlib import Path

from rag.chunker import chunk_document
from rag.config import settings
from rag.embedder import Embedder
from rag.models import IngestionResult
from rag.parser import parse_document
from rag.vectorstore import VectorStore
from rag.bm25_index import BM25Index

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def ingest_file(filepath: Path) -> IngestionResult:
    result = IngestionResult()
    start = time.time()

    logger.info("Parsing %s ...", filepath)
    doc = parse_document(filepath)
    logger.info("Parsed document: %d chars", len(doc.text))

    logger.info("Chunking ...")
    chunks = chunk_document(doc, settings)
    result.chunks_created = len(chunks)
    result.files_processed = 1
    logger.info("Created %d chunks", len(chunks))

    if not chunks:
        result.elapsed_seconds = time.time() - start
        return result

    # Deduplicate chunks (identical rows in CSV produce the same chunk_id)
    seen: set[str] = set()
    unique_chunks = []
    for c in chunks:
        if c.chunk_id not in seen:
            seen.add(c.chunk_id)
            unique_chunks.append(c)
    if len(unique_chunks) < len(chunks):
        logger.info("Deduplicated %d → %d unique chunks", len(chunks), len(unique_chunks))
    chunks = unique_chunks

    # Check which chunks already exist in ChromaDB
    store = VectorStore(settings)
    all_ids = [c.chunk_id for c in chunks]
    existing_ids = store.get_existing_ids(all_ids)
    new_chunks = [c for c in chunks if c.chunk_id not in existing_ids]
    skipped = len(chunks) - len(new_chunks)

    if not new_chunks:
        logger.info("All %d chunks already ingested — skipping", len(chunks))
        # Still ensure BM25 index exists
        bm25 = BM25Index()
        bm25.load(settings.bm25_index_path)
        if len(bm25._chunk_ids) == 0:
            bm25.build(chunks)
            bm25.save(settings.bm25_index_path)
        result.elapsed_seconds = time.time() - start
        logger.info("Done: %d chunks skipped in %.1fs", skipped, result.elapsed_seconds)
        return result

    logger.info("Skipping %d existing chunks, embedding %d new chunks ...", skipped, len(new_chunks))
    embedder = Embedder(settings, load_cache=True)
    embeddings = embedder.embed_chunks(new_chunks)

    logger.info("Upserting %d new chunks to vector store ...", len(new_chunks))
    store.upsert_chunks(new_chunks, embeddings)

    logger.info("Updating BM25 index ...")
    bm25 = BM25Index()
    bm25.load(settings.bm25_index_path)
    bm25.merge(new_chunks)
    bm25.save(settings.bm25_index_path)

    result.elapsed_seconds = time.time() - start
    logger.info(
        "Done: %d new chunks ingested, %d skipped in %.1fs",
        len(new_chunks), skipped, result.elapsed_seconds,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description="Ingest a file into the RAG system")
    parser.add_argument("file", type=Path, help="Path to the file to ingest")
    args = parser.parse_args()

    if not args.file.is_file():
        print(f"Error: {args.file} not found", file=sys.stderr)
        sys.exit(1)

    ingest_file(args.file)


if __name__ == "__main__":
    main()
