import logging
from pathlib import Path

from rag.models import DocType, FileFormat, ParsedDocument

logger = logging.getLogger(__name__)

FORMAT_MAP = {
    ".pdf": FileFormat.PDF,
    ".html": FileFormat.HTML,
    ".htm": FileFormat.HTML,
    ".docx": FileFormat.DOCX,
    ".md": FileFormat.MD,
    ".txt": FileFormat.TXT,
}

DIR_TYPE_MAP = {
    "manuals": DocType.MANUAL,
    "tickets": DocType.TICKET,
    "papers": DocType.PAPER,
}


def detect_doc_type(filepath: Path, override: DocType | None = None) -> DocType:
    if override:
        return override
    for part in filepath.parts:
        if part.lower() in DIR_TYPE_MAP:
            return DIR_TYPE_MAP[part.lower()]
    return DocType.UNKNOWN


def detect_format(filepath: Path) -> FileFormat:
    ext = filepath.suffix.lower()
    fmt = FORMAT_MAP.get(ext)
    if fmt is None:
        raise ValueError(f"Unsupported file format: {ext}")
    return fmt


def _parse_pdf(filepath: Path, doc_type: DocType) -> str:
    from unstructured.partition.pdf import partition_pdf

    strategy = "hi_res" if doc_type == DocType.PAPER else "fast"
    try:
        elements = partition_pdf(str(filepath), strategy=strategy, ocr_languages="eng")
    except Exception:
        logger.warning("PDF strategy '%s' failed for %s, falling back to 'fast'", strategy, filepath)
        elements = partition_pdf(str(filepath), strategy="fast")
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_html(filepath: Path) -> str:
    from unstructured.partition.html import partition_html

    elements = partition_html(str(filepath))
    skip_categories = {"Header", "Footer", "Nav"}
    return "\n\n".join(
        el.text for el in elements
        if el.text and getattr(el, "category", None) not in skip_categories
    )


def _parse_docx(filepath: Path) -> str:
    from unstructured.partition.docx import partition_docx

    elements = partition_docx(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_md(filepath: Path) -> str:
    return filepath.read_text(encoding="utf-8")


def _parse_txt(filepath: Path) -> str:
    return filepath.read_text(encoding="utf-8")


def _extract_metadata(filepath: Path, text: str, file_format: FileFormat) -> dict:
    metadata: dict = {
        "filename": filepath.name,
        "format": file_format.value,
    }
    lines = text.split("\n")
    headers = [l.strip() for l in lines if l.strip().startswith("#")]
    if headers:
        metadata["section_headers"] = headers[:20]
    return metadata


PARSERS = {
    FileFormat.PDF: _parse_pdf,
    FileFormat.HTML: lambda fp, _dt: _parse_html(fp),
    FileFormat.DOCX: lambda fp, _dt: _parse_docx(fp),
    FileFormat.MD: lambda fp, _dt: _parse_md(fp),
    FileFormat.TXT: lambda fp, _dt: _parse_txt(fp),
}


def parse_document(
    filepath: Path,
    doc_type_override: DocType | None = None,
) -> ParsedDocument:
    filepath = Path(filepath).resolve()
    if not filepath.is_file():
        raise FileNotFoundError(f"File not found: {filepath}")

    file_format = detect_format(filepath)
    doc_type = detect_doc_type(filepath, doc_type_override)

    parser_fn = PARSERS[file_format]
    if file_format == FileFormat.PDF:
        text = parser_fn(filepath, doc_type)
    else:
        text = parser_fn(filepath, doc_type)

    metadata = _extract_metadata(filepath, text, file_format)

    return ParsedDocument(
        source_path=filepath,
        text=text,
        doc_type=doc_type,
        file_format=file_format,
        metadata=metadata,
    )
