"""Ablation retriever wrapper for isolated evaluation of retrieval modes."""

from enum import Enum

from rag.models import RetrievedChunk
from rag.retriever import Retriever, reciprocal_rank_fusion


class RetrievalMode(str, Enum):
    VECTOR_ONLY = "vector_only"
    BM25_ONLY = "bm25_only"
    HYBRID_RRF = "hybrid_rrf"
    HYBRID_RERANK = "hybrid_rerank"


class AblationRetriever:
    """Wraps an existing Retriever to support isolated retrieval modes
    without modifying production code."""

    def __init__(self, retriever: Retriever):
        self.r = retriever

    def retrieve(
        self, query: str, mode: RetrievalMode, top_k: int = 5
    ) -> list[RetrievedChunk]:
        if mode == RetrievalMode.VECTOR_ONLY:
            return self._vector_only(query, top_k)
        elif mode == RetrievalMode.BM25_ONLY:
            return self._bm25_only(query, top_k)
        elif mode == RetrievalMode.HYBRID_RRF:
            return self.r.retrieve(query, top_k=top_k, rerank=False)
        elif mode == RetrievalMode.HYBRID_RERANK:
            return self.r.retrieve(query, top_k=top_k, rerank=True)
        else:
            raise ValueError(f"Unknown mode: {mode}")

    def _vector_only(self, query: str, top_k: int) -> list[RetrievedChunk]:
        query_embedding = self.r.embedder.embed_text(query)
        raw = self.r.vectorstore.query(query_embedding, top_k=top_k)
        candidate_ids = [cid for cid, _, _, _ in raw]
        scores = {cid: 1.0 - dist for cid, dist, _, _ in raw}
        chunk_data = self.r._fetch_chunks_by_ids(candidate_ids)
        return self._build_results(candidate_ids[:top_k], chunk_data, scores)

    def _bm25_only(self, query: str, top_k: int) -> list[RetrievedChunk]:
        per_source_k = self.r.cfg.retrieval_top_k_per_source
        bm25_results = self.r.bm25.search(query, top_k=per_source_k)
        candidate_ids = [cid for cid, _ in bm25_results]
        scores = dict(bm25_results)
        chunk_data = self.r._fetch_chunks_by_ids(candidate_ids[:top_k])
        return self._build_results(candidate_ids[:top_k], chunk_data, scores)

    def _build_results(
        self,
        ids: list[str],
        chunk_data: dict[str, dict],
        scores: dict[str, float],
    ) -> list[RetrievedChunk]:
        results = []
        for cid in ids:
            if cid not in chunk_data:
                continue
            cd = chunk_data[cid]
            results.append(
                RetrievedChunk(
                    chunk_id=cid,
                    text=cd["text"],
                    source_path=cd["source_path"],
                    doc_type=cd.get("doc_type", "unknown"),
                    score=float(scores.get(cid, 0.0)),
                    metadata=cd.get("metadata", {}),
                )
            )
        return results
