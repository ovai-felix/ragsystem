from unittest.mock import MagicMock, patch

import pytest

from rag.models import RetrievedChunk
from rag.retriever import reciprocal_rank_fusion


def test_rrf_basic():
    list1 = [("a", 0.9), ("b", 0.8), ("c", 0.7)]
    list2 = [("b", 0.95), ("a", 0.85), ("d", 0.75)]
    result = reciprocal_rank_fusion([list1, list2], k=60)
    ids = [cid for cid, _ in result]
    # "b" appears rank 0 in list2 and rank 1 in list1 → highest combined
    # "a" appears rank 0 in list1 and rank 1 in list2 → same as b
    assert "a" in ids[:2]
    assert "b" in ids[:2]
    assert len(result) == 4


def test_rrf_disjoint():
    list1 = [("a", 0.9), ("b", 0.8)]
    list2 = [("c", 0.9), ("d", 0.8)]
    result = reciprocal_rank_fusion([list1, list2], k=60)
    assert len(result) == 4
    scores = {cid: s for cid, s in result}
    # All rank-0 items have same RRF score, all rank-1 items have same RRF score
    assert abs(scores["a"] - scores["c"]) < 1e-9
    assert abs(scores["b"] - scores["d"]) < 1e-9


def test_rrf_single_list():
    result = reciprocal_rank_fusion([[ ("a", 1.0), ("b", 0.5)]], k=60)
    assert result[0][0] == "a"
    assert result[1][0] == "b"


def test_rrf_empty():
    result = reciprocal_rank_fusion([], k=60)
    assert result == []


def test_retriever_retrieve_mocked():
    with patch("rag.retriever.Embedder") as MockEmbedder, \
         patch("rag.retriever.VectorStore") as MockVectorStore, \
         patch("rag.retriever.BM25Index") as MockBM25, \
         patch("rag.retriever.CrossEncoder") as MockCE:

        # Setup embedder
        mock_emb = MagicMock()
        mock_emb.embed_text.return_value = [0.1] * 3072
        MockEmbedder.return_value = mock_emb

        # Setup vectorstore
        mock_store = MagicMock()
        mock_store.query.return_value = [
            ("c1", 0.1, "chunk one text", {"source_path": "/a.txt", "doc_type": "manual"}),
            ("c2", 0.2, "chunk two text", {"source_path": "/b.txt", "doc_type": "ticket"}),
        ]
        mock_store.collection.get.return_value = {
            "ids": ["c1", "c2"],
            "documents": ["chunk one text", "chunk two text"],
            "metadatas": [
                {"source_path": "/a.txt", "doc_type": "manual"},
                {"source_path": "/b.txt", "doc_type": "ticket"},
            ],
        }
        MockVectorStore.return_value = mock_store

        # Setup BM25
        mock_bm25 = MagicMock()
        mock_bm25.search.return_value = [("c1", 5.0), ("c2", 3.0)]
        MockBM25.return_value = mock_bm25

        # Setup cross-encoder
        mock_ce = MagicMock()
        mock_ce.predict.return_value = [0.95, 0.80]
        MockCE.return_value = mock_ce

        from rag.retriever import Retriever
        retriever = Retriever()
        results = retriever.retrieve("test query", top_k=2)

    assert len(results) == 2
    assert all(isinstance(r, RetrievedChunk) for r in results)
    assert results[0].score >= results[1].score
    mock_emb.embed_text.assert_called_once_with("test query")
    mock_ce.predict.assert_called_once()
