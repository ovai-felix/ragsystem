from pathlib import Path
from unittest.mock import MagicMock, patch

from rag.config import Settings
from rag.embedder import Embedder
from rag.models import Chunk


def _make_chunk(text: str, chunk_id: str) -> Chunk:
    return Chunk(chunk_id=chunk_id, text=text, source_path="/test.txt", doc_type="unknown")


def _mock_embedding(dim: int = 3072) -> list[float]:
    return [0.1] * dim


def test_embed_chunks_calls_api(tmp_path):
    cfg = Settings(
        openai_api_key="test-key",
        embedding_cache_path=tmp_path / "cache.json",
        embedding_dimensions=8,
    )

    mock_response = MagicMock()
    mock_response.data = [
        MagicMock(embedding=[0.1] * 8),
        MagicMock(embedding=[0.2] * 8),
    ]

    with patch("rag.embedder.OpenAI") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_client_cls.return_value = mock_client

        embedder = Embedder(cfg)
        chunks = [_make_chunk("hello", "id1"), _make_chunk("world", "id2")]
        embeddings = embedder.embed_chunks(chunks)

    assert len(embeddings) == 2
    assert len(embeddings[0]) == 8
    mock_client.embeddings.create.assert_called_once()


def test_embed_chunks_uses_cache(tmp_path):
    cfg = Settings(
        openai_api_key="test-key",
        embedding_cache_path=tmp_path / "cache.json",
        embedding_dimensions=8,
    )

    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=[0.1] * 8)]

    with patch("rag.embedder.OpenAI") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_client_cls.return_value = mock_client

        embedder = Embedder(cfg)
        chunks = [_make_chunk("hello", "id1")]

        # First call: hits API
        embedder.embed_chunks(chunks)
        assert mock_client.embeddings.create.call_count == 1

        # Second call: should use cache
        embedder.embed_chunks(chunks)
        assert mock_client.embeddings.create.call_count == 1


def test_embed_chunks_retries_on_failure(tmp_path):
    cfg = Settings(
        openai_api_key="test-key",
        embedding_cache_path=tmp_path / "cache.json",
        embedding_dimensions=8,
    )

    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=[0.1] * 8)]

    with patch("rag.embedder.OpenAI") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = [
            Exception("rate limit"),
            mock_response,
        ]
        mock_client_cls.return_value = mock_client

        with patch("rag.embedder.time.sleep"):
            embedder = Embedder(cfg)
            chunks = [_make_chunk("hello", "id1")]
            embeddings = embedder.embed_chunks(chunks)

    assert len(embeddings) == 1
    assert mock_client.embeddings.create.call_count == 2
