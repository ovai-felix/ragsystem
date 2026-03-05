import hashlib
import logging
import time
from collections import OrderedDict
from pathlib import Path

import zlib
import zipfile

import numpy as np
import tiktoken
from openai import OpenAI

from rag.config import Settings, settings
from rag.models import Chunk

logger = logging.getLogger(__name__)

_MAX_TOKENS_PER_TEXT = 8191
_tokenizer = tiktoken.encoding_for_model("text-embedding-3-large")

_QUERY_CACHE_SIZE = 256


class Embedder:
    def __init__(self, cfg: Settings | None = None, load_cache: bool = False):
        self.cfg = cfg or settings
        self.client = OpenAI(api_key=self.cfg.openai_api_key)
        self._cache: dict[str, list[float]] = {}
        self._query_cache: OrderedDict[str, list[float]] = OrderedDict()
        if load_cache:
            self._load_cache()

    def _cache_path(self) -> Path:
        return self.cfg.embedding_cache_path

    def _load_cache(self) -> None:
        path = self._cache_path()
        if path.exists() and path.stat().st_size > 0:
            try:
                data = np.load(path, allow_pickle=False)
                ids = data["ids"].tolist()
                embeddings = data["embeddings"]
                self._cache = {
                    cid: embeddings[i].tolist()
                    for i, cid in enumerate(ids)
                }
                logger.info("Loaded %d cached embeddings", len(self._cache))
            except (ValueError, OSError, KeyError, zipfile.BadZipFile, zlib.error) as e:
                logger.warning("Failed to load embedding cache: %s", e)
                self._cache = {}

    def _save_cache(self) -> None:
        path = self._cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not self._cache:
            return
        ids = np.array(list(self._cache.keys()), dtype=str)
        embeddings = np.array(list(self._cache.values()), dtype=np.float32)
        np.savez_compressed(path, ids=ids, embeddings=embeddings)

    @staticmethod
    def _truncate(text: str) -> str:
        tokens = _tokenizer.encode(text)
        if len(tokens) > _MAX_TOKENS_PER_TEXT:
            logger.warning("Truncating text from %d to %d tokens", len(tokens), _MAX_TOKENS_PER_TEXT)
            return _tokenizer.decode(tokens[:_MAX_TOKENS_PER_TEXT])
        return text

    def _call_api_single(self, texts: list[str]) -> list[list[float]]:
        texts = [self._truncate(t) for t in texts]
        max_retries = 3
        delay = 1.0
        for attempt in range(max_retries):
            try:
                response = self.client.embeddings.create(
                    input=texts,
                    model=self.cfg.embedding_model,
                    dimensions=self.cfg.embedding_dimensions,
                )
                return [item.embedding for item in response.data]
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                logger.warning("Embedding API call failed (attempt %d/%d): %s", attempt + 1, max_retries, e)
                time.sleep(delay)
                delay *= 2
        raise RuntimeError("Unreachable")

    def _call_api(self, texts: list[str]) -> list[list[float]]:
        """Call embedding API, splitting into sub-batches to stay under token limits."""
        max_tokens = 250_000  # OpenAI limit is 300K; leave headroom
        sub_batches: list[list[str]] = []
        current_batch: list[str] = []
        current_tokens = 0
        for text in texts:
            est_tokens = len(text) // 3  # rough char-to-token estimate
            if current_batch and current_tokens + est_tokens > max_tokens:
                sub_batches.append(current_batch)
                current_batch = []
                current_tokens = 0
            current_batch.append(text)
            current_tokens += est_tokens
        if current_batch:
            sub_batches.append(current_batch)
        results: list[list[float]] = []
        for batch in sub_batches:
            results.extend(self._call_api_single(batch))
        return results

    def embed_text(self, text: str) -> list[float]:
        """Embed a single text string (e.g., a query). Uses LRU cache."""
        key = hashlib.sha256(text.encode()).hexdigest()
        if key in self._query_cache:
            self._query_cache.move_to_end(key)
            logger.debug("Query embedding cache hit")
            return self._query_cache[key]
        embedding = self._call_api([text])[0]
        self._query_cache[key] = embedding
        if len(self._query_cache) > _QUERY_CACHE_SIZE:
            self._query_cache.popitem(last=False)
        return embedding

    def embed_chunks(self, chunks: list[Chunk]) -> list[list[float]]:
        embeddings: list[list[float]] = [[] for _ in chunks]
        to_embed: list[tuple[int, str]] = []

        for i, chunk in enumerate(chunks):
            cached = self._cache.get(chunk.chunk_id)
            if cached:
                embeddings[i] = cached
            else:
                to_embed.append((i, chunk.text))

        if to_embed:
            logger.info("Embedding %d chunks (%d cached)", len(to_embed), len(chunks) - len(to_embed))
            batch_size = self.cfg.embedding_batch_size
            total_batches = (len(to_embed) + batch_size - 1) // batch_size
            for batch_num, batch_start in enumerate(range(0, len(to_embed), batch_size), 1):
                batch = to_embed[batch_start : batch_start + batch_size]
                texts = [text for _, text in batch]
                done = min(batch_start + batch_size, len(to_embed))
                logger.info("Batch %d/%d  [%d/%d chunks  %.0f%%]", batch_num, total_batches, done, len(to_embed), 100 * done / len(to_embed))
                results = self._call_api(texts)
                for (idx, _text), embedding in zip(batch, results):
                    embeddings[idx] = embedding
                    self._cache[chunks[idx].chunk_id] = embedding
                if batch_num % 5 == 0 or batch_num == total_batches:
                    self._save_cache()
                    logger.info("Cache saved (%d embeddings)", len(self._cache))

        return embeddings
