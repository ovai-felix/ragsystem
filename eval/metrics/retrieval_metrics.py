"""Retrieval evaluation metrics: Precision@k, Recall@k, MRR, nDCG@k."""

import math
from collections import defaultdict


def precision_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int = 5) -> float:
    """Fraction of top-k results that are relevant."""
    top_k = retrieved_ids[:k]
    if not top_k:
        return 0.0
    return len(set(top_k) & relevant_ids) / len(top_k)


def recall_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int = 5) -> float:
    """Fraction of relevant documents found in top-k."""
    if not relevant_ids:
        return 0.0
    top_k = retrieved_ids[:k]
    return len(set(top_k) & relevant_ids) / len(relevant_ids)


def mrr(retrieved_ids: list[str], relevant_ids: set[str]) -> float:
    """Reciprocal rank of the first relevant result."""
    for i, cid in enumerate(retrieved_ids):
        if cid in relevant_ids:
            return 1.0 / (i + 1)
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int = 5) -> float:
    """Normalized Discounted Cumulative Gain at k (binary relevance)."""
    top_k = retrieved_ids[:k]
    dcg = sum(
        (1.0 if cid in relevant_ids else 0.0) / math.log2(i + 2)
        for i, cid in enumerate(top_k)
    )
    ideal_count = min(len(relevant_ids), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_count))
    if idcg == 0:
        return 0.0
    return dcg / idcg


def compute_all_metrics(
    retrieved_ids: list[str], relevant_ids: set[str], k: int = 5
) -> dict[str, float]:
    """Compute all retrieval metrics for a single query."""
    return {
        "precision_at_k": precision_at_k(retrieved_ids, relevant_ids, k),
        "recall_at_k": recall_at_k(retrieved_ids, relevant_ids, k),
        "mrr": mrr(retrieved_ids, relevant_ids),
        "ndcg_at_k": ndcg_at_k(retrieved_ids, relevant_ids, k),
    }


def aggregate_metrics(
    per_query_results: list[dict],
) -> dict:
    """Aggregate per-query metrics into overall and per-doc-type means."""
    if not per_query_results:
        return {"overall": {}, "by_doc_type": {}}

    metric_names = ["precision_at_k", "recall_at_k", "mrr", "ndcg_at_k"]

    # Overall means
    overall = {}
    for m in metric_names:
        values = [r["metrics"][m] for r in per_query_results if m in r.get("metrics", {})]
        overall[m] = sum(values) / len(values) if values else 0.0

    # Per doc_type
    by_type: dict[str, list[dict]] = defaultdict(list)
    for r in per_query_results:
        dt = r.get("doc_type", "unknown") or "unknown"
        by_type[dt].append(r)

    by_doc_type = {}
    for dt, results in by_type.items():
        by_doc_type[dt] = {}
        for m in metric_names:
            values = [r["metrics"][m] for r in results if m in r.get("metrics", {})]
            by_doc_type[dt][m] = sum(values) / len(values) if values else 0.0

    return {"overall": overall, "by_doc_type": by_doc_type}
