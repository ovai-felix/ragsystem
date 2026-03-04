import logging
import time
from pathlib import Path

from rag.bm25_index import BM25Index
from rag.chunker import chunk_document
from rag.config import Settings, settings
from rag.embedder import Embedder
from rag.models import Chunk, DocType, IngestionResult
from rag.parser import parse_document
from rag.vectorstore import VectorStore

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    ".pdf", ".html", ".htm", ".docx", ".md", ".txt",
    ".xlsx", ".csv", ".pptx", ".rtf", ".epub", ".odt",
    ".eml", ".msg", ".json", ".xml",
    ".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp",
}


def discover_files(input_dir: Path) -> list[Path]:
    files = []
    for ext in SUPPORTED_EXTENSIONS:
        files.extend(input_dir.rglob(f"*{ext}"))
    return sorted(set(files))


def run_ingestion(
    input_dir: Path,
    cfg: Settings | None = None,
    doc_type_override: DocType | None = None,
    vertical: str | None = None,
) -> IngestionResult:
    cfg = cfg or settings
    result = IngestionResult()
    start = time.time()

    files = discover_files(input_dir)
    logger.info("Discovered %d files in %s", len(files), input_dir)

    all_chunks: list[Chunk] = []

    for filepath in files:
        try:
            doc = parse_document(filepath, doc_type_override)
            chunks = chunk_document(doc, cfg, vertical=vertical)
            all_chunks.extend(chunks)
            result.files_processed += 1
        except Exception as e:
            msg = f"Failed to process {filepath}: {e}"
            logger.error(msg)
            result.errors.append(msg)
            result.files_failed += 1

    result.chunks_created = len(all_chunks)

    if all_chunks:
        # Local dedup (identical rows in CSV produce the same chunk_id)
        seen: set[str] = set()
        unique_chunks = []
        for c in all_chunks:
            if c.chunk_id not in seen:
                seen.add(c.chunk_id)
                unique_chunks.append(c)
        if len(unique_chunks) < len(all_chunks):
            logger.info("Deduplicated %d → %d unique chunks", len(all_chunks), len(unique_chunks))
        all_chunks = unique_chunks

        # ChromaDB dedup — skip already-ingested chunks
        store = VectorStore(cfg)
        all_ids = [c.chunk_id for c in all_chunks]
        existing_ids = store.get_existing_ids(all_ids)
        new_chunks = [c for c in all_chunks if c.chunk_id not in existing_ids]
        skipped = len(all_chunks) - len(new_chunks)

        if skipped:
            logger.info("Skipping %d existing chunks, %d new to embed", skipped, len(new_chunks))

        if new_chunks:
            embedder = Embedder(cfg)
            embeddings = embedder.embed_chunks(new_chunks)
            store.upsert_chunks(new_chunks, embeddings)

        bm25 = BM25Index()
        bm25.build(all_chunks)
        bm25.save(cfg.bm25_index_path)

    result.elapsed_seconds = time.time() - start
    logger.info(
        "Ingestion complete: %d files processed, %d failed, %d chunks in %.1fs",
        result.files_processed,
        result.files_failed,
        result.chunks_created,
        result.elapsed_seconds,
    )
    return result
