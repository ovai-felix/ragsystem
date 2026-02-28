from rag.bm25_index import BM25Index, _tokenize
from rag.models import Chunk


def _make_chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(chunk_id=chunk_id, text=text, source_path="/test.txt", doc_type="unknown")


def test_tokenize():
    tokens = _tokenize("Hello, World! This is a test.")
    assert "hello" in tokens
    assert "world" in tokens
    assert "," not in tokens


def test_build_and_search():
    index = BM25Index()
    chunks = [
        _make_chunk("c1", "Python programming language tutorial"),
        _make_chunk("c2", "JavaScript web development framework"),
        _make_chunk("c3", "Python data science machine learning"),
    ]
    index.build(chunks)

    results = index.search("Python programming", top_k=2)
    assert len(results) == 2
    # The Python chunks should score highest
    ids = [r[0] for r in results]
    assert "c1" in ids


def test_save_and_load(tmp_path):
    index = BM25Index()
    chunks = [
        _make_chunk("c1", "hello world"),
        _make_chunk("c2", "foo bar"),
    ]
    index.build(chunks)

    path = tmp_path / "bm25.pkl"
    index.save(path)

    loaded = BM25Index()
    loaded.load(path)

    results = loaded.search("hello", top_k=1)
    assert results[0][0] == "c1"


def test_search_empty_index():
    index = BM25Index()
    results = index.search("anything")
    assert results == []
