from pathlib import Path

from rag.chunker import chunk_document
from rag.models import Chunk, DocType, FileFormat, ParsedDocument


def _make_doc(text: str, doc_type: DocType = DocType.UNKNOWN) -> ParsedDocument:
    return ParsedDocument(
        source_path=Path("/test/doc.txt"),
        text=text,
        doc_type=doc_type,
        file_format=FileFormat.TXT,
        metadata={"filename": "doc.txt", "format": "txt"},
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
