from pathlib import Path

import pytest

from rag.config import Settings

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir():
    return FIXTURES_DIR


@pytest.fixture
def test_settings(tmp_path):
    return Settings(
        openai_api_key="test-key",
        chroma_host="localhost",
        chroma_port=8001,
        embedding_cache_path=tmp_path / "cache.json",
        bm25_index_path=tmp_path / "bm25.pkl",
        chunk_size_tokens=768,
        chunk_overlap_tokens=100,
    )
