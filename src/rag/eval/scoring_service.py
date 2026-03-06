"""Scoring service — wraps existing eval metrics for use in benchmarks."""

import json
import logging
from dataclasses import dataclass, field

from rag.eval.metrics.retrieval_metrics import compute_all_metrics as compute_retrieval_metrics
from rag.eval.metrics.generation_metrics import (
    evaluate_citation_accuracy,
    evaluate_correctness,
    evaluate_faithfulness,
    evaluate_relevance,
)
from rag.eval.metrics.agent_metrics import compute_agent_metrics

logger = logging.getLogger(__name__)

DEFAULT_WEIGHTS = {
    "precision_at_k": 0.10,
    "recall_at_k": 0.10,
    "mrr": 0.05,
    "ndcg_at_k": 0.05,
    "faithfulness": 0.20,
    "relevance": 0.20,
    "correctness": 0.15,
    "citation_accuracy": 0.15,
}

# Weights when agent metrics are present (retrieval still matters for RAG agents)
AGENT_WEIGHTS = {
    "faithfulness": 0.15,
    "relevance": 0.15,
    "correctness": 0.10,
    "tool_accuracy": 0.20,
    "trajectory_order": 0.15,
    "trajectory_efficiency": 0.05,
    "trajectory_data_flow": 0.10,
    "citation_accuracy": 0.10,
}


@dataclass
class ScoringResult:
    retrieval_metrics: dict[str, float]
    generation_metrics: dict[str, float]
    agent_metrics: dict[str, float] = field(default_factory=dict)
    composite_score: float = 0.0
    passed: bool = False


class ScoringService:
    def __init__(self, weights: dict[str, float] | None = None, threshold: float = 0.7):
        self.weights = weights or DEFAULT_WEIGHTS
        self.threshold = threshold

    def score_retrieval(
        self,
        retrieved_ids: list[str],
        relevant_ids: set[str],
        k: int = 5,
    ) -> dict[str, float]:
        if not relevant_ids:
            return {"precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0, "ndcg_at_k": 0.0}
        return compute_retrieval_metrics(retrieved_ids, relevant_ids, k)

    def score_generation(
        self,
        answer: str,
        expected_output: str,
        context: str,
        query: str,
        citation_sources: list[str],
        expected_sources: list[str],
        judge_llm,
        embedder,
    ) -> dict[str, float]:
        metrics: dict[str, float] = {}

        # Faithfulness (LLM-as-judge)
        faith = evaluate_faithfulness(answer, context, judge_llm)
        metrics["faithfulness"] = faith if faith is not None else 0.0

        # Relevance (LLM-as-judge)
        rel = evaluate_relevance(answer, query, judge_llm)
        metrics["relevance"] = rel if rel is not None else 0.0

        # Correctness (embedding similarity)
        try:
            metrics["correctness"] = evaluate_correctness(answer, expected_output, embedder)
        except Exception as e:
            logger.warning("Correctness scoring failed: %s", e)
            metrics["correctness"] = 0.0

        # Citation accuracy
        metrics["citation_accuracy"] = evaluate_citation_accuracy(
            citation_sources, expected_sources
        )

        return metrics

    def score_agent(
        self,
        expected_tools: list[dict] | None,
        actual_tools: list[dict],
        strict_args: bool = False,
    ) -> dict[str, float]:
        """Score agent-specific metrics: tool accuracy, trajectory, data flow."""
        return compute_agent_metrics(expected_tools, actual_tools, strict_args)

    def compute_composite(
        self,
        retrieval_metrics: dict[str, float],
        generation_metrics: dict[str, float],
        agent_metrics: dict[str, float] | None = None,
    ) -> float:
        # Pick weight set based on whether agent metrics are present
        if agent_metrics:
            weights = AGENT_WEIGHTS
            all_metrics = {**generation_metrics, **agent_metrics}
        else:
            weights = self.weights
            all_metrics = {**retrieval_metrics, **generation_metrics}

        total_weight = 0.0
        weighted_sum = 0.0
        for metric, weight in weights.items():
            if metric in all_metrics:
                weighted_sum += weight * all_metrics[metric]
                total_weight += weight
        if total_weight == 0:
            return 0.0
        return weighted_sum / total_weight

    def score_full(
        self,
        retrieved_ids: list[str],
        relevant_ids: set[str],
        answer: str,
        expected_output: str,
        context: str,
        query: str,
        citation_sources: list[str],
        expected_sources: list[str],
        judge_llm,
        embedder,
        k: int = 5,
        expected_tools: list[dict] | None = None,
        actual_tools: list[dict] | None = None,
    ) -> ScoringResult:
        retrieval = self.score_retrieval(retrieved_ids, relevant_ids, k)
        generation = self.score_generation(
            answer, expected_output, context, query,
            citation_sources, expected_sources, judge_llm, embedder,
        )

        agent = {}
        if actual_tools is not None:
            agent = self.score_agent(expected_tools, actual_tools, strict_args=True)

        composite = self.compute_composite(retrieval, generation, agent or None)
        return ScoringResult(
            retrieval_metrics=retrieval,
            generation_metrics=generation,
            agent_metrics=agent,
            composite_score=composite,
            passed=composite >= self.threshold,
        )
