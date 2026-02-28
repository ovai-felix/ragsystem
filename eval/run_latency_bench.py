"""Latency breakdown benchmark for the RAG pipeline.

Usage:
    python -m eval.run_latency_bench [--queries 20] [--dataset eval/dataset/eval_dataset.json]
"""

import argparse
import json
import logging
import random
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from rag.generator import Generator, build_context_block, build_system_prompt
from rag.retriever import Retriever, reciprocal_rank_fusion

logger = logging.getLogger(__name__)


def measure_stage(func) -> tuple[float, any]:
    """Run a function and return (elapsed_ms, result)."""
    start = time.perf_counter()
    result = func()
    elapsed_ms = (time.perf_counter() - start) * 1000
    return elapsed_ms, result


def run_latency_bench(
    dataset_path: str = "eval/dataset/eval_dataset.json",
    num_queries: int = 20,
    output_path: str = "eval/results/latency_results.json",
) -> dict:
    dataset = json.loads(Path(dataset_path).read_text())
    queries = [item["question"] for item in dataset]
    if len(queries) > num_queries:
        queries = random.sample(queries, num_queries)
    elif len(queries) < num_queries:
        logger.warning("Only %d queries available (requested %d)", len(queries), num_queries)

    logger.info("Benchmarking %d queries", len(queries))

    retriever = Retriever()
    generator = Generator()

    stage_names = [
        "embedding", "vector_search", "bm25_search",
        "rrf_fusion", "reranking", "generation", "total",
    ]
    timings = {s: [] for s in stage_names}

    for i, query in enumerate(queries):
        logger.info("Query %d/%d: %s", i + 1, len(queries), query[:50])
        t_total_start = time.perf_counter()

        # Embedding
        ms, query_embedding = measure_stage(
            lambda: retriever.embedder.embed_text(query)
        )
        timings["embedding"].append(ms)

        # Vector search
        per_source_k = retriever.cfg.retrieval_top_k_per_source
        ms, vector_results = measure_stage(
            lambda: [
                (cid, 1.0 - dist)
                for cid, dist, _, _ in retriever.vectorstore.query(
                    query_embedding, top_k=per_source_k
                )
            ]
        )
        timings["vector_search"].append(ms)

        # BM25 search
        ms, bm25_results = measure_stage(
            lambda: retriever.bm25.search(query, top_k=per_source_k)
        )
        timings["bm25_search"].append(ms)

        # RRF fusion
        ms, fused = measure_stage(
            lambda: reciprocal_rank_fusion(
                [vector_results, bm25_results], k=retriever.cfg.retrieval_rrf_k
            )
        )
        timings["rrf_fusion"].append(ms)

        # Reranking
        rerank_count = max(5 * 3, 15)
        candidate_ids = [cid for cid, _ in fused[:rerank_count]]
        chunk_data = retriever._fetch_chunks_by_ids(candidate_ids)
        pairs = [
            (query, chunk_data[cid]["text"])
            for cid in candidate_ids
            if cid in chunk_data
        ]
        if pairs:
            ms, _ = measure_stage(lambda: retriever.cross_encoder.predict(pairs))
        else:
            ms = 0.0
        timings["reranking"].append(ms)

        # Generation (use full pipeline result)
        chunks = retriever.retrieve(query, top_k=5)
        ms, _ = measure_stage(lambda: generator.generate(query, chunks))
        timings["generation"].append(ms)

        total_ms = (time.perf_counter() - t_total_start) * 1000
        timings["total"].append(total_ms)

    # Compute statistics
    stats = {}
    for stage in stage_names:
        values = timings[stage]
        if values:
            arr = np.array(values)
            stats[stage] = {
                "mean_ms": round(float(np.mean(arr)), 2),
                "p50_ms": round(float(np.percentile(arr, 50)), 2),
                "p95_ms": round(float(np.percentile(arr, 95)), 2),
                "p99_ms": round(float(np.percentile(arr, 99)), 2),
                "min_ms": round(float(np.min(arr)), 2),
                "max_ms": round(float(np.max(arr)), 2),
                "num_samples": len(values),
            }
        else:
            stats[stage] = {}

    results = {
        "timestamp": datetime.now().isoformat(),
        "num_queries": len(queries),
        "stages": stats,
        "raw_timings": {s: [round(v, 2) for v in vs] for s, vs in timings.items()},
    }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    logger.info("Results saved to %s", out)

    # Print summary
    logger.info("\n--- Latency Breakdown (p50 / p95) ---")
    for stage in stage_names:
        s = stats.get(stage, {})
        logger.info(
            "  %-15s  %7.1f ms / %7.1f ms",
            stage,
            s.get("p50_ms", 0),
            s.get("p95_ms", 0),
        )

    return results


def main():
    parser = argparse.ArgumentParser(description="Run latency benchmark")
    parser.add_argument("--dataset", default="eval/dataset/eval_dataset.json")
    parser.add_argument("--queries", type=int, default=20)
    parser.add_argument("--output", default="eval/results/latency_results.json")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    run_latency_bench(args.dataset, args.queries, args.output)


if __name__ == "__main__":
    main()
