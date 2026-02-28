from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from rag.pipeline import discover_files, run_ingestion


def test_discover_files(fixtures_dir):
    files = discover_files(fixtures_dir)
    assert len(files) >= 3
    extensions = {f.suffix for f in files}
    assert ".md" in extensions
    assert ".txt" in extensions


def test_run_ingestion_with_mocked_embed(fixtures_dir, test_settings):
    mock_embedder = MagicMock()
    mock_embedder.embed_chunks.return_value = []

    with patch("rag.pipeline.Embedder") as MockEmbedder, \
         patch("rag.pipeline.VectorStore") as MockVectorStore:

        mock_emb_instance = MagicMock()
        mock_emb_instance.embed_chunks.side_effect = lambda chunks: [[0.1] * 8 for _ in chunks]
        MockEmbedder.return_value = mock_emb_instance

        mock_store_instance = MagicMock()
        mock_store_instance.upsert_chunks.return_value = 0
        MockVectorStore.return_value = mock_store_instance

        result = run_ingestion(fixtures_dir, test_settings)

    assert result.files_processed >= 3
    assert result.files_failed == 0
    assert result.chunks_created > 0
    assert result.elapsed_seconds > 0


def test_run_ingestion_handles_bad_files(tmp_path, test_settings):
    bad_file = tmp_path / "bad.txt"
    bad_file.write_text("")  # Empty file

    good_file = tmp_path / "good.txt"
    good_file.write_text("This is valid content for a document.")

    with patch("rag.pipeline.Embedder") as MockEmbedder, \
         patch("rag.pipeline.VectorStore") as MockVectorStore:

        mock_emb = MagicMock()
        mock_emb.embed_chunks.side_effect = lambda chunks: [[0.1] * 8 for _ in chunks]
        MockEmbedder.return_value = mock_emb

        mock_store = MagicMock()
        mock_store.upsert_chunks.return_value = 0
        MockVectorStore.return_value = mock_store

        result = run_ingestion(tmp_path, test_settings)

    # Empty files produce 0 chunks but don't fail
    assert result.files_failed == 0


@pytest.mark.integration
def test_run_ingestion_end_to_end(fixtures_dir, test_settings):
    """Full pipeline with real ChromaDB. Requires Docker. Mocks embedder (no API key needed)."""
    test_settings.chroma_collection_name = "test_e2e_pipeline"

    with patch("rag.pipeline.Embedder") as MockEmbedder:
        mock_emb = MagicMock()
        mock_emb.embed_chunks.side_effect = lambda chunks: [[0.1] * 3072 for _ in chunks]
        MockEmbedder.return_value = mock_emb

        result = run_ingestion(fixtures_dir, test_settings)

    assert result.files_processed >= 3
    assert result.chunks_created > 0

    # Verify ChromaDB was actually populated
    import chromadb
    client = chromadb.HttpClient(host="localhost", port=8001)
    collection = client.get_collection("test_e2e_pipeline")
    assert collection.count() == result.chunks_created

    # Verify BM25 index was saved
    assert test_settings.bm25_index_path.exists()

    # Cleanup
    client.delete_collection("test_e2e_pipeline")
