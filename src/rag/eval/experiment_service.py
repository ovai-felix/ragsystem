"""A/B experiment orchestration — compares two pipeline configurations."""

import json
import logging
import sqlite3
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from rag.config import settings
from rag.eval.eval_service import _create_generator
from rag.eval.judge_service import create_judge
from rag.eval.log_service import append_log
from rag.eval.scoring_service import ScoringService
from rag.eval.stats_service import bootstrap_ci, cohens_d, compute_consistency, welch_ttest
from rag.generator import build_context_block
from rag.retriever import Retriever

logger = logging.getLogger(__name__)


def _db():
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_experiment(experiment_id: str) -> None:
    """Execute an A/B experiment. Called from BackgroundTask."""
    conn = _db()
    try:
        exp = dict(conn.execute(
            "SELECT * FROM eval_experiments WHERE id = ?", (experiment_id,)
        ).fetchone())
    finally:
        conn.close()

    config_a = json.loads(exp["config_a"])
    config_b = json.loads(exp["config_b"])
    eval_set_id = exp["eval_set_id"]
    sample_size = exp["sample_size"]
    runs_per_query = exp["runs_per_query"]

    # Update status
    conn = _db()
    try:
        conn.execute(
            "UPDATE eval_experiments SET status = 'running', started_at = ? WHERE id = ?",
            (_now(), experiment_id),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(experiment_id, "experiment", f"Starting A/B experiment")
    append_log(experiment_id, "experiment", f"Config A: {json.dumps(config_a)}")
    append_log(experiment_id, "experiment", f"Config B: {json.dumps(config_b)}")

    # Load golden answers
    conn = _db()
    try:
        golden_answers = [
            dict(r) for r in conn.execute(
                "SELECT * FROM eval_golden_answers WHERE eval_set_id = ? ORDER BY created_at LIMIT ?",
                (eval_set_id, sample_size),
            ).fetchall()
        ]
    finally:
        conn.close()

    if not golden_answers:
        _fail_experiment(experiment_id, "No golden answers found")
        return

    append_log(experiment_id, "experiment", f"Loaded {len(golden_answers)} queries (sample_size={sample_size})")

    # Initialize pipelines
    try:
        retriever = Retriever()
        gen_a = _create_generator(config_a)
        gen_b = _create_generator(config_b)
        judge_a = create_judge(
            provider=config_a.get("judge_provider", "openai"),
            model=config_a.get("judge_model", "gpt-4o"),
        )
        judge_b = create_judge(
            provider=config_b.get("judge_provider", "openai"),
            model=config_b.get("judge_model", "gpt-4o"),
        )
        embedder = retriever.embedder
        scorer = ScoringService()
    except Exception as e:
        _fail_experiment(experiment_id, f"Failed to initialize: {e}")
        return

    scores_a_all: list[float] = []
    scores_b_all: list[float] = []
    winners_per_query: dict[str, list[str]] = defaultdict(list)
    latency_deltas: list[float] = []

    for i, ga in enumerate(golden_answers):
        query = ga["query"]
        expected_output = ga["expected_output"]
        expected_sources = json.loads(ga.get("expected_sources", "[]"))
        expected_chunks = json.loads(ga.get("expected_chunks", "[]"))
        relevant_ids = set(expected_chunks)

        append_log(experiment_id, "experiment", f"[{i+1}/{len(golden_answers)}] Query: {query[:80]}...")

        # Check if cancelled
        conn = _db()
        try:
            status = conn.execute(
                "SELECT status FROM eval_experiments WHERE id = ?", (experiment_id,)
            ).fetchone()["status"]
        finally:
            conn.close()
        if status == "cancelled":
            append_log(experiment_id, "experiment", "Experiment cancelled by user")
            return

        for run_num in range(1, runs_per_query + 1):
            try:
                # Run Config A
                t_a = time.time()
                top_k_a = config_a.get("top_k", 5)
                chunks_a = retriever.retrieve(query, top_k=top_k_a, rerank=config_a.get("use_reranker", True))
                context_a = build_context_block(chunks_a)
                answer_a = gen_a.llm.generate(query, context_a)
                latency_a = (time.time() - t_a) * 1000

                result_a = scorer.score_full(
                    [c.chunk_id for c in chunks_a], relevant_ids,
                    answer_a, expected_output, context_a, query,
                    [c.source_path for c in chunks_a], expected_sources,
                    judge_a, embedder, top_k_a,
                )

                # Run Config B
                t_b = time.time()
                top_k_b = config_b.get("top_k", 5)
                chunks_b = retriever.retrieve(query, top_k=top_k_b, rerank=config_b.get("use_reranker", True))
                context_b = build_context_block(chunks_b)
                answer_b = gen_b.llm.generate(query, context_b)
                latency_b = (time.time() - t_b) * 1000

                result_b = scorer.score_full(
                    [c.chunk_id for c in chunks_b], relevant_ids,
                    answer_b, expected_output, context_b, query,
                    [c.source_path for c in chunks_b], expected_sources,
                    judge_b, embedder, top_k_b,
                )

                # Determine winner
                if result_a.composite_score > result_b.composite_score + 0.01:
                    winner = "config_a"
                elif result_b.composite_score > result_a.composite_score + 0.01:
                    winner = "config_b"
                else:
                    winner = "tie"

                scores_a_all.append(result_a.composite_score)
                scores_b_all.append(result_b.composite_score)
                winners_per_query[query].append(winner)
                latency_deltas.append(latency_b - latency_a)

                # Persist
                comp_id = str(uuid.uuid4())
                conn = _db()
                try:
                    conn.execute(
                        """INSERT INTO eval_comparison_results
                           (id, experiment_id, query, run_number,
                            config_a_output, config_b_output,
                            config_a_retrieval_metrics, config_b_retrieval_metrics,
                            config_a_generation_metrics, config_b_generation_metrics,
                            config_a_latency_ms, config_b_latency_ms, winner)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            comp_id, experiment_id, query, run_num,
                            answer_a, answer_b,
                            json.dumps(result_a.retrieval_metrics),
                            json.dumps(result_b.retrieval_metrics),
                            json.dumps(result_a.generation_metrics),
                            json.dumps(result_b.generation_metrics),
                            latency_a, latency_b, winner,
                        ),
                    )
                    conn.commit()
                finally:
                    conn.close()

                append_log(
                    experiment_id, "experiment",
                    f"  Run {run_num}: A={result_a.composite_score:.3f} ({latency_a:.0f}ms) "
                    f"B={result_b.composite_score:.3f} ({latency_b:.0f}ms) -> {winner}"
                )

            except Exception as e:
                logger.exception("Error in experiment query %s run %d", query[:60], run_num)
                append_log(experiment_id, "experiment", f"  Run {run_num} ERROR: {e}", level="ERROR")

    # Compute summary stats
    if scores_a_all and scores_b_all:
        a_wins = sum(1 for w_list in winners_per_query.values() for w in w_list if w == "config_a")
        b_wins = sum(1 for w_list in winners_per_query.values() for w in w_list if w == "config_b")
        ties = sum(1 for w_list in winners_per_query.values() for w in w_list if w == "tie")
        total = a_wins + b_wins + ties

        a_win_rate = a_wins / total if total else 0
        b_win_rate = b_wins / total if total else 0
        tie_rate = ties / total if total else 0

        p_value = welch_ttest(scores_a_all, scores_b_all)
        effect = cohens_d(scores_a_all, scores_b_all)
        consistency = compute_consistency(winners_per_query)
        avg_lat_delta = sum(latency_deltas) / len(latency_deltas) if latency_deltas else 0
        significant = p_value < 0.05

        # Recommendation
        if significant and b_win_rate > 0.6:
            recommendation = "adopt_b"
        elif significant and a_win_rate > 0.6:
            recommendation = "keep_a"
        else:
            recommendation = "inconclusive"

        summary_id = str(uuid.uuid4())
        details = {
            "mean_score_a": sum(scores_a_all) / len(scores_a_all),
            "mean_score_b": sum(scores_b_all) / len(scores_b_all),
            "total_comparisons": total,
        }

        conn = _db()
        try:
            conn.execute(
                """INSERT INTO eval_experiment_summaries
                   (id, experiment_id, config_a_win_rate, config_b_win_rate, tie_rate,
                    avg_latency_delta_ms, consistency_score, recommendation, details)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    summary_id, experiment_id, a_win_rate, b_win_rate, tie_rate,
                    avg_lat_delta, consistency, recommendation, json.dumps(details),
                ),
            )
            conn.execute(
                """UPDATE eval_experiments SET
                    status = 'completed', p_value = ?, effect_size = ?,
                    significant = ?, completed_at = ?
                   WHERE id = ?""",
                (p_value, effect, int(significant), _now(), experiment_id),
            )
            conn.commit()
        finally:
            conn.close()

        append_log(
            experiment_id, "experiment",
            f"Experiment complete: A wins {a_win_rate:.1%}, B wins {b_win_rate:.1%}, "
            f"ties {tie_rate:.1%} | p={p_value:.4f} d={effect:.3f} | rec={recommendation}"
        )
    else:
        _fail_experiment(experiment_id, "No results produced")


def _fail_experiment(experiment_id: str, error_msg: str) -> None:
    logger.error("Experiment %s failed: %s", experiment_id, error_msg)
    append_log(experiment_id, "experiment", f"FAILED: {error_msg}", level="ERROR")
    conn = _db()
    try:
        conn.execute(
            "UPDATE eval_experiments SET status = 'failed', completed_at = ? WHERE id = ?",
            (_now(), experiment_id),
        )
        conn.commit()
    finally:
        conn.close()
