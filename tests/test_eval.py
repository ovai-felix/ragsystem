"""Tests for the evaluation framework: retrieval metrics, generation metrics, ablation."""

import json
import math
from unittest.mock import MagicMock, patch

import pytest

from eval.ablation import AblationRetriever, RetrievalMode
from eval.metrics.generation_metrics import (
    evaluate_citation_accuracy,
    evaluate_correctness,
    evaluate_faithfulness,
    evaluate_relevance,
)
from eval.metrics.retrieval_metrics import (
    aggregate_metrics,
    compute_all_metrics,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


# --- Retrieval Metrics ---


class TestPrecisionAtK:
    def test_perfect_precision(self):
        assert precision_at_k(["a", "b", "c"], {"a", "b", "c"}, k=3) == 1.0

    def test_zero_precision(self):
        assert precision_at_k(["x", "y", "z"], {"a", "b"}, k=3) == 0.0

    def test_partial_precision(self):
        assert precision_at_k(["a", "x", "b"], {"a", "b"}, k=3) == pytest.approx(2 / 3)

    def test_k_larger_than_retrieved(self):
        assert precision_at_k(["a", "b"], {"a", "b"}, k=5) == 1.0

    def test_empty_retrieved(self):
        assert precision_at_k([], {"a"}, k=5) == 0.0


class TestRecallAtK:
    def test_perfect_recall(self):
        assert recall_at_k(["a", "b"], {"a", "b"}, k=5) == 1.0

    def test_zero_recall(self):
        assert recall_at_k(["x", "y"], {"a", "b"}, k=5) == 0.0

    def test_partial_recall(self):
        assert recall_at_k(["a", "x"], {"a", "b"}, k=5) == 0.5

    def test_no_relevant(self):
        assert recall_at_k(["a"], set(), k=5) == 0.0

    def test_empty_retrieved(self):
        assert recall_at_k([], {"a"}, k=5) == 0.0


class TestMRR:
    def test_first_relevant(self):
        assert mrr(["a", "b", "c"], {"a"}) == 1.0

    def test_second_relevant(self):
        assert mrr(["x", "a", "c"], {"a"}) == 0.5

    def test_third_relevant(self):
        assert mrr(["x", "y", "a"], {"a"}) == pytest.approx(1 / 3)

    def test_no_relevant(self):
        assert mrr(["x", "y", "z"], {"a"}) == 0.0

    def test_multiple_relevant(self):
        # MRR uses first relevant
        assert mrr(["x", "a", "b"], {"a", "b"}) == 0.5


class TestNDCG:
    def test_perfect_ndcg(self):
        assert ndcg_at_k(["a", "b"], {"a", "b"}, k=5) == 1.0

    def test_zero_ndcg(self):
        assert ndcg_at_k(["x", "y"], {"a", "b"}, k=5) == 0.0

    def test_single_relevant_at_top(self):
        # DCG = 1/log2(2) = 1.0, IDCG = 1/log2(2) = 1.0
        assert ndcg_at_k(["a", "x"], {"a"}, k=2) == 1.0

    def test_single_relevant_at_bottom(self):
        # DCG = 0 + 1/log2(3), IDCG = 1/log2(2)
        expected = (1 / math.log2(3)) / (1 / math.log2(2))
        assert ndcg_at_k(["x", "a"], {"a"}, k=2) == pytest.approx(expected)

    def test_no_relevant_ids(self):
        assert ndcg_at_k(["a", "b"], set(), k=5) == 0.0


class TestComputeAllMetrics:
    def test_returns_all_four(self):
        result = compute_all_metrics(["a", "b"], {"a"}, k=5)
        assert set(result.keys()) == {"precision_at_k", "recall_at_k", "mrr", "ndcg_at_k"}


class TestAggregateMetrics:
    def test_aggregation(self):
        per_query = [
            {"doc_type": "manual", "metrics": {"precision_at_k": 1.0, "recall_at_k": 1.0, "mrr": 1.0, "ndcg_at_k": 1.0}},
            {"doc_type": "manual", "metrics": {"precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0, "ndcg_at_k": 0.0}},
            {"doc_type": "ticket", "metrics": {"precision_at_k": 0.5, "recall_at_k": 0.5, "mrr": 0.5, "ndcg_at_k": 0.5}},
        ]
        result = aggregate_metrics(per_query)
        assert result["overall"]["precision_at_k"] == 0.5
        assert result["by_doc_type"]["manual"]["precision_at_k"] == 0.5
        assert result["by_doc_type"]["ticket"]["precision_at_k"] == 0.5

    def test_empty(self):
        result = aggregate_metrics([])
        assert result["overall"] == {}


# --- Generation Metrics ---


class TestCitationAccuracy:
    def test_perfect(self):
        assert evaluate_citation_accuracy(["/a.txt", "/b.txt"], ["/a.txt", "/b.txt"]) == 1.0

    def test_none_correct(self):
        assert evaluate_citation_accuracy(["/x.txt"], ["/a.txt"]) == 0.0

    def test_partial(self):
        assert evaluate_citation_accuracy(["/a.txt", "/x.txt"], ["/a.txt"]) == 0.5

    def test_empty_citations(self):
        assert evaluate_citation_accuracy([], ["/a.txt"]) == 0.0

    def test_no_expected(self):
        assert evaluate_citation_accuracy([], []) == 1.0


class TestFaithfulness:
    def test_parses_score(self):
        mock_llm = MagicMock()
        mock_llm.generate_raw.return_value = '{"score": 0.85, "reasoning": "Good"}'
        result = evaluate_faithfulness("answer", "context", mock_llm)
        assert result == pytest.approx(0.85)
        mock_llm.generate_raw.assert_called_once()

    def test_handles_parse_failure(self):
        mock_llm = MagicMock()
        mock_llm.generate_raw.return_value = "not json at all"
        result = evaluate_faithfulness("answer", "context", mock_llm)
        assert result is None

    def test_clamps_score(self):
        mock_llm = MagicMock()
        mock_llm.generate_raw.return_value = '{"score": 1.5, "reasoning": "Over"}'
        result = evaluate_faithfulness("answer", "context", mock_llm)
        assert result == 1.0


class TestRelevance:
    def test_parses_score(self):
        mock_llm = MagicMock()
        mock_llm.generate_raw.return_value = '{"score": 0.9, "reasoning": "Relevant"}'
        result = evaluate_relevance("answer", "question", mock_llm)
        assert result == pytest.approx(0.9)


class TestCorrectness:
    def test_identical_embeddings(self):
        mock_embedder = MagicMock()
        mock_embedder.embed_text.return_value = [1.0, 0.0, 0.0]
        result = evaluate_correctness("a", "b", mock_embedder)
        assert result == pytest.approx(1.0)

    def test_orthogonal_embeddings(self):
        mock_embedder = MagicMock()
        mock_embedder.embed_text.side_effect = [[1.0, 0.0], [0.0, 1.0]]
        result = evaluate_correctness("a", "b", mock_embedder)
        assert result == pytest.approx(0.0, abs=1e-6)


# --- Ablation Retriever ---


class TestAblationRetriever:
    def _make_retriever_mock(self):
        r = MagicMock()
        r.cfg.retrieval_top_k_per_source = 20
        r.cfg.retrieval_rrf_k = 60
        r.embedder.embed_text.return_value = [0.1, 0.2, 0.3]
        r.vectorstore.query.return_value = [
            ("c1", 0.1, "text1", {"source_path": "/a.txt", "doc_type": "manual"}),
        ]
        r.bm25.search.return_value = [("c2", 5.0)]
        r._fetch_chunks_by_ids.return_value = {
            "c1": {"text": "text1", "source_path": "/a.txt", "doc_type": "manual", "metadata": {}},
            "c2": {"text": "text2", "source_path": "/b.txt", "doc_type": "ticket", "metadata": {}},
        }
        return r

    def test_vector_only_calls_vectorstore(self):
        r = self._make_retriever_mock()
        ablation = AblationRetriever(r)
        results = ablation.retrieve("test query", RetrievalMode.VECTOR_ONLY, top_k=5)

        r.vectorstore.query.assert_called_once()
        r.bm25.search.assert_not_called()
        assert len(results) == 1
        assert results[0].chunk_id == "c1"

    def test_bm25_only_calls_bm25(self):
        r = self._make_retriever_mock()
        ablation = AblationRetriever(r)
        results = ablation.retrieve("test query", RetrievalMode.BM25_ONLY, top_k=5)

        r.bm25.search.assert_called_once()
        r.vectorstore.query.assert_not_called()
        assert len(results) == 1
        assert results[0].chunk_id == "c2"

    def test_hybrid_rrf_delegates(self):
        r = self._make_retriever_mock()
        r.retrieve.return_value = []
        ablation = AblationRetriever(r)
        ablation.retrieve("test query", RetrievalMode.HYBRID_RRF, top_k=5)

        r.retrieve.assert_called_once_with("test query", top_k=5, rerank=False)

    def test_hybrid_rerank_delegates(self):
        r = self._make_retriever_mock()
        r.retrieve.return_value = []
        ablation = AblationRetriever(r)
        ablation.retrieve("test query", RetrievalMode.HYBRID_RERANK, top_k=5)

        r.retrieve.assert_called_once_with("test query", top_k=5, rerank=True)


# --- Dataset Schema ---


class TestDatasetSchema:
    def test_manual_cases_valid(self):
        path = "eval/dataset/manual_cases.json"
        data = json.loads(open(path).read())
        assert isinstance(data, list)
        assert len(data) == 20

        required_fields = {"id", "question", "ground_truth_answer", "relevant_chunk_ids",
                           "relevant_source_paths", "category", "doc_type", "tags"}
        for item in data:
            assert required_fields.issubset(set(item.keys())), f"Missing fields in {item['id']}"
            assert isinstance(item["tags"], list)
            assert isinstance(item["relevant_chunk_ids"], list)

    def test_manual_cases_categories(self):
        path = "eval/dataset/manual_cases.json"
        data = json.loads(open(path).read())
        categories = {item["category"] for item in data}
        expected = {"manual_multi_hop", "manual_out_of_scope", "manual_ambiguous", "manual_exact_match"}
        assert categories == expected

    def test_manual_cases_five_per_category(self):
        path = "eval/dataset/manual_cases.json"
        data = json.loads(open(path).read())
        from collections import Counter
        counts = Counter(item["category"] for item in data)
        for cat, count in counts.items():
            assert count == 5, f"{cat} has {count} items, expected 5"
