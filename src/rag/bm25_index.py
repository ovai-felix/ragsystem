import logging
import pickle
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

from rag.config import Settings, settings
from rag.models import Chunk

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> list[str]:
    text = text.lower()
    tokens = re.split(r"[\s\W]+", text)
    return [t for t in tokens if t]


class BM25Index:
    def __init__(self):
        self._index: BM25Okapi | None = None
        self._chunk_ids: list[str] = []
        self._corpus: list[list[str]] = []

    def build(self, chunks: list[Chunk]) -> None:
        self._chunk_ids = [c.chunk_id for c in chunks]
        self._corpus = [_tokenize(c.text) for c in chunks]
        if self._corpus:
            self._index = BM25Okapi(self._corpus)
        logger.info("Built BM25 index with %d documents", len(self._chunk_ids))

    def save(self, path: Path | None = None) -> None:
        path = path or settings.bm25_index_path
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "chunk_ids": self._chunk_ids,
            "corpus": self._corpus,
        }
        with open(path, "wb") as f:
            pickle.dump(data, f)
        logger.info("Saved BM25 index to %s", path)

    def load(self, path: Path | None = None) -> None:
        path = path or settings.bm25_index_path
        if not path.exists():
            logger.info("BM25 index not found at %s — starting empty", path)
            return
        with open(path, "rb") as f:
            data = pickle.load(f)  # noqa: S301
        self._chunk_ids = data["chunk_ids"]
        self._corpus = data["corpus"]
        if self._corpus:
            self._index = BM25Okapi(self._corpus)
        logger.info("Loaded BM25 index with %d documents", len(self._chunk_ids))

    def merge(self, chunks: list[Chunk]) -> None:
        """Merge new chunks into the existing index, skipping duplicates."""
        existing = set(self._chunk_ids)
        new_chunks = [c for c in chunks if c.chunk_id not in existing]
        if not new_chunks:
            logger.info("BM25 merge: no new chunks to add")
            return
        for c in new_chunks:
            self._chunk_ids.append(c.chunk_id)
            self._corpus.append(_tokenize(c.text))
        self._index = BM25Okapi(self._corpus)
        logger.info("BM25 merge: added %d new chunks (total %d)", len(new_chunks), len(self._chunk_ids))

    def search(self, query: str, top_k: int = 10) -> list[tuple[str, float]]:
        if self._index is None:
            return []
        tokens = _tokenize(query)
        scores = self._index.get_scores(tokens)
        ranked = sorted(
            zip(self._chunk_ids, scores), key=lambda x: x[1], reverse=True
        )
        return ranked[:top_k]
