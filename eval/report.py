"""Generate markdown evaluation report from results JSON files.

Usage:
    python -m eval.report [--output eval/results/report.md]
"""

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def load_json(path: str) -> dict | None:
    p = Path(path)
    if p.exists():
        return json.loads(p.read_text())
    logger.warning("File not found: %s", path)
    return None


def format_retrieval_table(data: dict) -> str:
    """Format ablation comparison table."""
    lines = [
        "| Configuration | Precision@5 | Recall@5 | MRR | nDCG@5 | Queries |",
        "|---|---|---|---|---|---|",
    ]
    for mode, info in data.get("configs", {}).items():
        o = info.get("overall", {})
        lines.append(
            f"| {mode} | {o.get('precision_at_k', 0):.3f} | {o.get('recall_at_k', 0):.3f} "
            f"| {o.get('mrr', 0):.3f} | {o.get('ndcg_at_k', 0):.3f} | {info.get('num_queries', 0)} |"
        )
    return "\n".join(lines)


def format_doctype_table(data: dict) -> str:
    """Format per-doc-type breakdown for the best config (hybrid_rerank)."""
    best = data.get("configs", {}).get("hybrid_rerank", {})
    by_type = best.get("by_doc_type", {})
    if not by_type:
        return "_No per-document-type data available._"

    lines = [
        "| Doc Type | Precision@5 | Recall@5 | MRR | nDCG@5 |",
        "|---|---|---|---|---|",
    ]
    for dt, metrics in by_type.items():
        lines.append(
            f"| {dt} | {metrics.get('precision_at_k', 0):.3f} | {metrics.get('recall_at_k', 0):.3f} "
            f"| {metrics.get('mrr', 0):.3f} | {metrics.get('ndcg_at_k', 0):.3f} |"
        )
    return "\n".join(lines)


def format_generation_table(data: dict) -> str:
    """Format generation quality table."""
    o = data.get("overall", {})
    lines = [
        "| Metric | Score |",
        "|---|---|",
    ]
    for key in ["faithfulness", "relevance", "correctness", "citation_accuracy"]:
        val = o.get(key)
        score = f"{val:.3f}" if val is not None else "N/A"
        lines.append(f"| {key.replace('_', ' ').title()} | {score} |")
    lines.append(f"| Queries Evaluated | {data.get('num_queries', 0)} |")
    return "\n".join(lines)


def format_latency_table(data: dict) -> str:
    """Format latency breakdown table."""
    stages = data.get("stages", {})
    lines = [
        "| Stage | P50 (ms) | P95 (ms) | Mean (ms) | Min (ms) | Max (ms) |",
        "|---|---|---|---|---|---|",
    ]
    for stage in ["embedding", "vector_search", "bm25_search", "rrf_fusion",
                   "reranking", "generation", "total"]:
        s = stages.get(stage, {})
        if s:
            lines.append(
                f"| {stage} | {s.get('p50_ms', 0):.1f} | {s.get('p95_ms', 0):.1f} "
                f"| {s.get('mean_ms', 0):.1f} | {s.get('min_ms', 0):.1f} | {s.get('max_ms', 0):.1f} |"
            )
    return "\n".join(lines)


def build_failure_analysis(gen_data: dict) -> str:
    """Analyze low-scoring queries and categorize failure modes."""
    if not gen_data:
        return "_No generation data available._"

    failures = []
    for q in gen_data.get("per_query", []):
        scores = q.get("scores", {})
        issues = []

        faith = scores.get("faithfulness")
        if faith is not None and faith < 0.5:
            issues.append("hallucination")

        relev = scores.get("relevance")
        if relev is not None and relev < 0.5:
            issues.append("irrelevant_answer")

        correct = scores.get("correctness")
        if correct is not None and correct < 0.5:
            issues.append("incorrect_answer")

        cite = scores.get("citation_accuracy")
        if cite is not None and cite < 0.5:
            issues.append("wrong_citation")

        if issues:
            failures.append({
                "question": q["question"][:80],
                "issues": issues,
                "scores": {k: v for k, v in scores.items() if v is not None},
            })

    if not failures:
        return "_No significant failures detected._"

    lines = [
        f"Found **{len(failures)}** queries with scores below 0.5:\n",
        "| Question | Issues | Scores |",
        "|---|---|---|",
    ]
    for f in failures[:15]:
        score_str = ", ".join(f"{k}={v:.2f}" for k, v in f["scores"].items())
        lines.append(f"| {f['question']} | {', '.join(f['issues'])} | {score_str} |")

    return "\n".join(lines)


def build_recommendations(ret_data: dict, gen_data: dict, lat_data: dict) -> str:
    """Generate top 5 recommendations based on results."""
    recs = []

    if ret_data:
        configs = ret_data.get("configs", {})
        hybrid_rrf = configs.get("hybrid_rrf", {}).get("overall", {})
        hybrid_rerank = configs.get("hybrid_rerank", {}).get("overall", {})

        rerank_gain = (
            hybrid_rerank.get("ndcg_at_k", 0) - hybrid_rrf.get("ndcg_at_k", 0)
        )
        if rerank_gain > 0.05:
            recs.append(
                f"Cross-encoder re-ranking provides +{rerank_gain:.3f} nDCG@5 improvement. "
                "Keep re-ranking enabled in production."
            )
        elif rerank_gain < 0.01:
            recs.append(
                "Cross-encoder re-ranking shows minimal improvement. Consider disabling "
                "it to reduce latency."
            )

    if gen_data:
        overall = gen_data.get("overall", {})
        if overall.get("faithfulness", 1.0) < 0.8:
            recs.append(
                "Faithfulness score is below 0.8. Consider strengthening the system prompt "
                "to emphasize using only retrieved context."
            )
        if overall.get("citation_accuracy", 1.0) < 0.7:
            recs.append(
                "Citation accuracy is below 0.7. Consider adding explicit citation "
                "instructions to the generation prompt."
            )

    if lat_data:
        stages = lat_data.get("stages", {})
        total_p95 = stages.get("total", {}).get("p95_ms", 0)
        if total_p95 > 2000:
            bottleneck = max(
                [(s, stages[s].get("p95_ms", 0)) for s in stages if s != "total"],
                key=lambda x: x[1],
            )
            recs.append(
                f"P95 total latency ({total_p95:.0f}ms) exceeds 2s target. "
                f"Bottleneck: {bottleneck[0]} ({bottleneck[1]:.0f}ms). "
                "Consider optimizing this stage."
            )
        else:
            recs.append(
                f"P95 total latency ({total_p95:.0f}ms) meets the <2s target."
            )

    # Pad to 5 recommendations
    defaults = [
        "Consider expanding the evaluation dataset with more domain-specific questions.",
        "Run evaluation periodically to track quality trends over time.",
        "Test with different chunk sizes and overlap parameters for retrieval optimization.",
        "Evaluate with different LLM providers to compare generation quality.",
        "Add monitoring for production latency and quality metrics.",
    ]
    while len(recs) < 5:
        recs.append(defaults[len(recs) % len(defaults)])

    return "\n".join(f"{i+1}. {r}" for i, r in enumerate(recs[:5]))


def generate_report(
    retrieval_path: str = "eval/results/retrieval_results.json",
    generation_path: str = "eval/results/generation_results.json",
    latency_path: str = "eval/results/latency_results.json",
    output_path: str = "eval/results/report.md",
) -> str:
    ret_data = load_json(retrieval_path)
    gen_data = load_json(generation_path)
    lat_data = load_json(latency_path)

    report = f"""# RAG System Evaluation Report

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

## 1. Retrieval Evaluation (Ablation Study)

### Overall Results

{format_retrieval_table(ret_data) if ret_data else "_No retrieval results available._"}

### Per-Document-Type Breakdown (Hybrid + Rerank)

{format_doctype_table(ret_data) if ret_data else "_No retrieval results available._"}

---

## 2. Generation Quality

{format_generation_table(gen_data) if gen_data else "_No generation results available._"}

---

## 3. Latency Breakdown

{format_latency_table(lat_data) if lat_data else "_No latency results available._"}

---

## 4. Failure Analysis

{build_failure_analysis(gen_data)}

---

## 5. Recommendations

{build_recommendations(ret_data, gen_data, lat_data)}

---

_Report generated by the RAG evaluation framework._
"""

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report)
    logger.info("Report saved to %s", out)
    return report


def main():
    parser = argparse.ArgumentParser(description="Generate evaluation report")
    parser.add_argument("--output", default="eval/results/report.md")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    generate_report(output_path=args.output)


if __name__ == "__main__":
    main()
