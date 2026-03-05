from pathlib import Path

from rag.chunker import chunk_document
from rag.models import Chunk, DocType, FileFormat, ParsedDocument


def _make_doc(text: str, doc_type: DocType = DocType.UNKNOWN, file_format: FileFormat = FileFormat.TXT) -> ParsedDocument:
    return ParsedDocument(
        source_path=Path("/test/doc.txt"),
        text=text,
        doc_type=doc_type,
        file_format=file_format,
        metadata={"filename": "doc.txt", "format": file_format.value},
    )


def test_chunk_empty_document(test_settings):
    doc = _make_doc("")
    chunks = chunk_document(doc, test_settings)
    assert chunks == []


def test_chunk_ticket_single_chunk(test_settings):
    doc = _make_doc("Short ticket content about a bug.", DocType.TICKET)
    chunks = chunk_document(doc, test_settings)
    assert len(chunks) == 1
    assert chunks[0].doc_type == "ticket"


def test_chunk_manual_by_sections(test_settings):
    text = "# Section 1\n\nContent for section one.\n\n# Section 2\n\nContent for section two."
    doc = _make_doc(text, DocType.MANUAL)
    chunks = chunk_document(doc, test_settings)
    assert len(chunks) >= 2
    assert any("Section 1" in c.text for c in chunks)
    assert any("Section 2" in c.text for c in chunks)


def test_chunk_paper_paragraphs(test_settings):
    text = "# Abstract\n\nFirst paragraph.\n\nSecond paragraph.\n\n# Methods\n\nThird paragraph."
    doc = _make_doc(text, DocType.PAPER)
    chunks = chunk_document(doc, test_settings)
    assert len(chunks) >= 2


def test_chunk_ids_are_deterministic(test_settings):
    doc = _make_doc("Hello world", DocType.TICKET)
    chunks1 = chunk_document(doc, test_settings)
    chunks2 = chunk_document(doc, test_settings)
    assert chunks1[0].chunk_id == chunks2[0].chunk_id


def test_chunk_default_strategy(test_settings):
    long_text = "This is a test sentence. " * 200
    doc = _make_doc(long_text, DocType.UNKNOWN)
    chunks = chunk_document(doc, test_settings)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk.chunk_id
        assert chunk.text


def test_chunk_metadata_preserved(test_settings):
    doc = _make_doc("Some content", DocType.TICKET)
    chunks = chunk_document(doc, test_settings)
    assert chunks[0].metadata["doc_type"] == "ticket"
    assert chunks[0].source_path == "/test/doc.txt"


# --- CSV chunker tests ---


def test_chunk_csv_grouping(test_settings):
    """CSV rows are grouped into chunks of csv_rows_per_chunk size."""
    test_settings.csv_rows_per_chunk = 3
    rows = [f"col1: val{i} | col2: val{i}" for i in range(10)]
    text = "\n".join(rows)
    doc = _make_doc(text, DocType.CSV, FileFormat.CSV)
    chunks = chunk_document(doc, test_settings)
    assert len(chunks) == 4  # 3+3+3+1
    assert chunks[0].metadata["row_start"] == 1
    assert chunks[0].metadata["row_end"] == 3
    assert chunks[-1].metadata["row_start"] == 10
    assert chunks[-1].metadata["row_end"] == 10


def test_chunk_csv_no_overlap(test_settings):
    """CSV chunks should not share any rows (no overlap)."""
    test_settings.csv_rows_per_chunk = 2
    rows = [f"row{i}" for i in range(6)]
    text = "\n".join(rows)
    doc = _make_doc(text, DocType.CSV, FileFormat.CSV)
    chunks = chunk_document(doc, test_settings)
    all_rows = []
    for c in chunks:
        all_rows.extend(c.text.split("\n"))
    assert len(all_rows) == 6  # no duplicates from overlap


def test_chunk_csv_empty(test_settings):
    """Empty CSV text produces no chunks."""
    doc = _make_doc("", DocType.CSV, FileFormat.CSV)
    chunks = chunk_document(doc, test_settings)
    assert chunks == []
