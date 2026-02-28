import pytest

from rag.models import Chunk
from rag.vectorstore import VectorStore


def _make_chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        text=text,
        source_path="/test/doc.txt",
        doc_type="manual",
        metadata={"filename": "doc.txt"},
    )


@pytest.mark.integration
class TestVectorStore:
    def test_health_check(self):
        store = VectorStore()
        assert store.health_check() is True

    def test_upsert_and_count(self):
        from rag.config import Settings
        cfg = Settings(chroma_collection_name="test_upsert")
        store = VectorStore(cfg)

        chunks = [_make_chunk("c1", "hello world"), _make_chunk("c2", "foo bar")]
        embeddings = [[0.1] * 3072, [0.2] * 3072]

        store.upsert_chunks(chunks, embeddings)
        assert store.count() >= 2

        # Cleanup
        store.client.delete_collection("test_upsert")

    def test_idempotent_upsert(self):
        from rag.config import Settings
        cfg = Settings(chroma_collection_name="test_idempotent")
        store = VectorStore(cfg)

        chunks = [_make_chunk("c1", "hello world")]
        embeddings = [[0.1] * 3072]

        store.upsert_chunks(chunks, embeddings)
        count1 = store.count()
        store.upsert_chunks(chunks, embeddings)
        count2 = store.count()
        assert count1 == count2

        store.client.delete_collection("test_idempotent")

    def test_delete_by_source(self):
        from rag.config import Settings
        cfg = Settings(chroma_collection_name="test_delete")
        store = VectorStore(cfg)

        chunks = [_make_chunk("c1", "hello world")]
        embeddings = [[0.1] * 3072]
        store.upsert_chunks(chunks, embeddings)

        store.delete_by_source("/test/doc.txt")
        assert store.count() == 0

        store.client.delete_collection("test_delete")
