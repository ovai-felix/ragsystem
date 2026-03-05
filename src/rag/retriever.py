import logging
import time

from sentence_transformers import CrossEncoder

from rag.bm25_index import BM25Index
from rag.config import Settings, settings
from rag.embedder import Embedder
from rag.models import RetrievedChunk
from rag.vectorstore import VectorStore

logger = logging.getLogger(__name__)


def reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[str, float]]],
    k: int = 60,
) -> list[tuple[str, float]]:
    """Fuse multiple ranked lists using RRF. Returns [(chunk_id, rrf_score)] descending."""
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, (chunk_id, _) in enumerate(ranked):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


class Retriever:
    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or settings
        self.embedder = Embedder(self.cfg)
        self.vectorstore = VectorStore(self.cfg)
        self._bm25: BM25Index | None = None
        self._cross_encoder: CrossEncoder | None = None

    @property
    def bm25(self) -> BM25Index | None:
        if self._bm25 is None:
            idx = BM25Index()
            path = self.cfg.bm25_index_path
            if path.exists() and path.stat().st_size > 500_000_000:  # >500MB
                logger.warning("BM25 index too large (%dMB), skipping — vector-only mode",
                               path.stat().st_size // 1_000_000)
                return None
            idx.load(path)
            self._bm25 = idx
            logger.info("BM25 index loaded")
        return self._bm25

    @property
    def cross_encoder(self) -> CrossEncoder:
        if self._cross_encoder is None:
            self._cross_encoder = CrossEncoder(
                self.cfg.reranker_model,
                device=self.cfg.reranker_device,
            )
            logger.info("Cross-encoder loaded")
        return self._cross_encoder

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        filters: dict | None = None,
        rerank: bool = True,
    ) -> list[RetrievedChunk]:
        """
        Full retrieval pipeline:
        1. Vector search + BM25 search
        2. RRF fusion
        3. Cross-encoder re-ranking (skipped if rerank=False)
        """
        final_k = top_k or self.cfg.retrieval_final_top_k
        per_source_k = self.cfg.retrieval_top_k_per_source
        t0 = time.time()

        # Step 1a: Embed query
        t_embed = time.time()
        query_embedding = self.embedder.embed_text(query)
        embed_ms = (time.time() - t_embed) * 1000

        # Step 1b: Hybrid search
        t_search = time.time()
        vector_results = [
            (cid, 1.0 - dist)
            for cid, dist, _, _ in self.vectorstore.query(
                query_embedding, top_k=per_source_k, where=filters
            )
        ]
        ranked_lists = [vector_results]
        if self.bm25 is not None:
            bm25_results = self.bm25.search(query, top_k=per_source_k)
            ranked_lists.append(bm25_results)
        search_ms = (time.time() - t_search) * 1000

        # Step 2: RRF fusion
        fused = reciprocal_rank_fusion(
            ranked_lists,
            k=self.cfg.retrieval_rrf_k,
        )

        # Take top candidates for re-ranking
        rerank_count = max(final_k * 3, 15)
        candidate_ids = [cid for cid, _ in fused[:rerank_count]]

        # Fetch chunk text from ChromaDB
        chunk_data = self._fetch_chunks_by_ids(candidate_ids)

        # Step 3: Cross-encoder re-ranking (skip if rerank=False)
        valid_ids = [cid for cid in candidate_ids if cid in chunk_data]

        t_rerank = time.time()
        if rerank and valid_ids:
            pairs = [(query, chunk_data[cid]["text"]) for cid in valid_ids]
            ce_scores = self.cross_encoder.predict(pairs)
            scored = sorted(zip(valid_ids, ce_scores), key=lambda x: x[1], reverse=True)
        else:
            scored = [(cid, s) for cid, s in fused[:rerank_count] if cid in chunk_data]
        rerank_ms = (time.time() - t_rerank) * 1000

        # Build results
        results = []
        for cid, score in scored[:final_k]:
            if cid not in chunk_data:
                continue
            cd = chunk_data[cid]
            results.append(RetrievedChunk(
                chunk_id=cid,
                text=cd["text"],
                source_path=cd["source_path"],
                doc_type=cd.get("doc_type", "unknown"),
                score=float(score),
                metadata=cd.get("metadata", {}),
            ))

        elapsed = time.time() - t0
        logger.info(
            "Retrieved %d chunks in %.1fms (embed=%.0fms search=%.0fms rerank=%.0fms)",
            len(results), elapsed * 1000, embed_ms, search_ms, rerank_ms,
        )
        return results

    def _fetch_chunks_by_ids(self, chunk_ids: list[str]) -> dict[str, dict]:
        """Fetch chunk text and metadata from ChromaDB by IDs."""
        if not chunk_ids:
            return {}
        result = self.vectorstore.collection.get(
            ids=chunk_ids,
            include=["documents", "metadatas"],
        )
        out = {}
        for i, cid in enumerate(result["ids"]):
            meta = result["metadatas"][i] if result["metadatas"] else {}
            out[cid] = {
                "text": result["documents"][i],
                "source_path": meta.get("source_path", ""),
                "doc_type": meta.get("doc_type", "unknown"),
                "metadata": meta,
            }
        return out
