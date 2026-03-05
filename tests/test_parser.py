from pathlib import Path

from rag.models import DocType, FileFormat
from rag.parser import detect_doc_type, detect_format, parse_document


def test_detect_format_txt():
    assert detect_format(Path("file.txt")) == FileFormat.TXT


def test_detect_format_md():
    assert detect_format(Path("file.md")) == FileFormat.MD


def test_detect_format_html():
    assert detect_format(Path("file.html")) == FileFormat.HTML


def test_detect_doc_type_from_directory():
    assert detect_doc_type(Path("/docs/manuals/guide.txt")) == DocType.MANUAL
    assert detect_doc_type(Path("/docs/tickets/bug.txt")) == DocType.TICKET
    assert detect_doc_type(Path("/docs/papers/paper.md")) == DocType.PAPER


def test_detect_doc_type_override():
    assert detect_doc_type(Path("/docs/manuals/guide.txt"), DocType.TICKET) == DocType.TICKET


def test_detect_doc_type_csv():
    assert detect_doc_type(Path("/data/vehicles.csv")) == DocType.CSV
    assert detect_doc_type(Path("/any/path/file.CSV")) == DocType.CSV


def test_detect_doc_type_unknown():
    assert detect_doc_type(Path("/other/file.txt")) == DocType.UNKNOWN


def test_parse_txt(fixtures_dir):
    doc = parse_document(fixtures_dir / "tickets" / "bug_report.txt")
    assert doc.doc_type == DocType.TICKET
    assert doc.file_format == FileFormat.TXT
    assert "500" in doc.text
    assert doc.metadata["filename"] == "bug_report.txt"


def test_parse_md(fixtures_dir):
    doc = parse_document(fixtures_dir / "manuals" / "sample_manual.md")
    assert doc.doc_type == DocType.MANUAL
    assert doc.file_format == FileFormat.MD
    assert "Installation Guide" in doc.text
    assert "section_headers" in doc.metadata


def test_parse_nonexistent_file():
    import pytest
    with pytest.raises(FileNotFoundError):
        parse_document(Path("/nonexistent/file.txt"))


def test_parse_unsupported_format(tmp_path):
    import pytest
    f = tmp_path / "file.xyz"
    f.write_text("content")
    with pytest.raises(ValueError, match="Unsupported"):
        parse_document(f)
