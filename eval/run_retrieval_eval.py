"""Run retrieval evaluation across all 4 ablation configurations.

Usage:
    python -m eval.run_retrieval_eval [--dataset eval/dataset/eval_dataset.json] [--top-k 5]
"""

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

from eval.ablation import AblationRetriever, RetrievalMode
from eval.metrics.retrieval_metrics import aggregate_metrics, compute_all_metrics
from rag.retriever import Retriever

logger = logging.getLogger(__name__)


def run_retrieval_eval(
    dataset_path: str = "eval/dataset/eval_dataset.json",
    top_k: int = 5,
    output_path: str = "eval/results/retrieval_results.json",
) -> dict:
    dataset = json.loads(Path(dataset_path).read_text())
    logger.info("Loaded %d evaluation questions", len(dataset))

    retriever = Retriever()
    ablation = AblationRetriever(retriever)

    modes = [
        RetrievalMode.VECTOR_ONLY,
        RetrievalMode.BM25_ONLY,
        RetrievalMode.HYBRID_RRF,
        RetrievalMode.HYBRID_RERANK,
    ]

    results = {"timestamp": datetime.now().isoformat(), "top_k": top_k, "configs": {}}

    for mode in modes:
        logger.info("Evaluating mode: %s", mode.value)
        per_query = []

        for item in dataset:
            relevant_ids = set(item.get("relevant_chunk_ids", []))
            # Skip items with no ground truth chunk IDs (manual edge cases)
            if not relevant_ids:
                continue

            chunks = ablation.retrieve(item["question"], mode, top_k=top_k)
            retrieved_ids = [c.chunk_id for c in chunks]
            metrics = compute_all_metrics(retrieved_ids, relevant_ids, k=top_k)

            per_query.append({
                "id": item["id"],
                "question": item["question"],
                "doc_type": item.get("doc_type"),
                "retrieved_ids": retrieved_ids,
                "metrics": metrics,
            })

        aggregated = aggregate_metrics(per_query)
        results["configs"][mode.value] = {
            "overall": aggregated["overall"],
            "by_doc_type": aggregated["by_doc_type"],
            "per_query": per_query,
            "num_queries": len(per_query),
        }
        logger.info(
            "  %s — P@%d=%.3f R@%d=%.3f MRR=%.3f nDCG@%d=%.3f (%d queries)",
            mode.value,
            top_k, aggregated["overall"].get("precision_at_k", 0),
            top_k, aggregated["overall"].get("recall_at_k", 0),
            aggregated["overall"].get("mrr", 0),
            top_k, aggregated["overall"].get("ndcg_at_k", 0),
            len(per_query),
        )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    logger.info("Results saved to %s", out)
    return results


def main():
    parser = argparse.ArgumentParser(description="Run retrieval evaluation")
    parser.add_argument("--dataset", default="eval/dataset/eval_dataset.json")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", default="eval/results/retrieval_results.json")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    run_retrieval_eval(args.dataset, args.top_k, args.output)


if __name__ == "__main__":
    main()
