"""Run generation evaluation on the full RAG pipeline.

Usage:
    python -m eval.run_generation_eval [--dataset eval/dataset/eval_dataset.json] [--sample 0]
"""

import argparse
import json
import logging
import random
from datetime import datetime
from pathlib import Path

from eval.metrics.generation_metrics import (
    evaluate_citation_accuracy,
    evaluate_correctness,
    evaluate_faithfulness,
    evaluate_relevance,
)
from rag.embedder import Embedder
from rag.generator import Generator, build_context_block
from rag.retriever import Retriever

logger = logging.getLogger(__name__)


def run_generation_eval(
    dataset_path: str = "eval/dataset/eval_dataset.json",
    sample: int = 0,
    output_path: str = "eval/results/generation_results.json",
) -> dict:
    dataset = json.loads(Path(dataset_path).read_text())
    logger.info("Loaded %d evaluation questions", len(dataset))

    if sample > 0 and sample < len(dataset):
        dataset = random.sample(dataset, sample)
        logger.info("Sampled %d questions", sample)

    retriever = Retriever()
    generator = Generator()
    embedder = Embedder()

    per_query = []
    score_sums = {
        "faithfulness": 0.0,
        "relevance": 0.0,
        "correctness": 0.0,
        "citation_accuracy": 0.0,
    }
    score_counts = {k: 0 for k in score_sums}

    for i, item in enumerate(dataset):
        logger.info("Evaluating %d/%d: %s", i + 1, len(dataset), item["question"][:60])

        chunks = retriever.retrieve(item["question"], top_k=5)
        answer, citations = generator.generate(item["question"], chunks)
        context = build_context_block(chunks)

        # Faithfulness
        faith = evaluate_faithfulness(answer, context, generator.llm)

        # Relevance
        relev = evaluate_relevance(answer, item["question"], generator.llm)

        # Correctness (embedding similarity)
        correct = None
        if item.get("ground_truth_answer"):
            correct = evaluate_correctness(answer, item["ground_truth_answer"], embedder)

        # Citation accuracy
        citation_paths = [c.source_path for c in citations]
        expected_paths = item.get("relevant_source_paths", [])
        cite_acc = evaluate_citation_accuracy(citation_paths, expected_paths)

        result = {
            "id": item["id"],
            "question": item["question"],
            "answer": answer,
            "ground_truth": item.get("ground_truth_answer", ""),
            "doc_type": item.get("doc_type"),
            "scores": {
                "faithfulness": faith,
                "relevance": relev,
                "correctness": correct,
                "citation_accuracy": cite_acc,
            },
            "citations": [c.model_dump() for c in citations],
            "num_chunks_retrieved": len(chunks),
        }
        per_query.append(result)

        for key in score_sums:
            val = result["scores"][key]
            if val is not None:
                score_sums[key] += val
                score_counts[key] += 1

    # Compute averages
    overall = {}
    for key in score_sums:
        if score_counts[key] > 0:
            overall[key] = round(score_sums[key] / score_counts[key], 4)
        else:
            overall[key] = None

    results = {
        "timestamp": datetime.now().isoformat(),
        "num_queries": len(per_query),
        "overall": overall,
        "per_query": per_query,
    }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    logger.info("Results saved to %s", out)
    logger.info("Overall: %s", overall)
    return results


def main():
    parser = argparse.ArgumentParser(description="Run generation evaluation")
    parser.add_argument("--dataset", default="eval/dataset/eval_dataset.json")
    parser.add_argument("--sample", type=int, default=0, help="Evaluate random subset (0=all)")
    parser.add_argument("--output", default="eval/results/generation_results.json")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    run_generation_eval(args.dataset, args.sample, args.output)


if __name__ == "__main__":
    main()
