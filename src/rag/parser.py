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
    ".xlsx": FileFormat.XLSX,
    ".csv": FileFormat.CSV,
    ".pptx": FileFormat.PPTX,
    ".rtf": FileFormat.RTF,
    ".epub": FileFormat.EPUB,
    ".odt": FileFormat.ODT,
    ".eml": FileFormat.EML,
    ".msg": FileFormat.MSG,
    ".json": FileFormat.JSON,
    ".xml": FileFormat.XML,
    ".png": FileFormat.IMAGE,
    ".jpg": FileFormat.IMAGE,
    ".jpeg": FileFormat.IMAGE,
    ".tiff": FileFormat.IMAGE,
    ".bmp": FileFormat.IMAGE,
    ".webp": FileFormat.IMAGE,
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

    text = "\n\n".join(el.text for el in elements if el.text)

    # If initial strategy yielded no text, retry with the alternate strategy + OCR
    if not text.strip() and strategy == "fast":
        logger.warning("Fast strategy extracted no text from %s, retrying with hi_res + OCR", filepath)
        try:
            elements = partition_pdf(str(filepath), strategy="hi_res", ocr_languages="eng")
            text = "\n\n".join(el.text for el in elements if el.text)
        except Exception:
            logger.warning("hi_res retry also failed for %s", filepath)
    elif not text.strip() and strategy == "hi_res":
        logger.warning("hi_res strategy extracted no text from %s, retrying with fast", filepath)
        try:
            elements = partition_pdf(str(filepath), strategy="fast")
            text = "\n\n".join(el.text for el in elements if el.text)
        except Exception:
            logger.warning("fast retry also failed for %s", filepath)

    # Last resort: try PyPDF2 for basic text extraction
    if not text.strip():
        logger.warning("Unstructured extracted no text from %s, trying PyPDF2 fallback", filepath)
        try:
            import pypdf
            reader = pypdf.PdfReader(str(filepath))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n\n".join(p for p in pages if p.strip())
        except Exception as e:
            logger.warning("PyPDF2 fallback also failed for %s: %s", filepath, e)

    if not text.strip():
        logger.error("All PDF extraction methods failed for %s — no text could be extracted", filepath)

    return text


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


def _parse_xlsx(filepath: Path) -> str:
    from unstructured.partition.xlsx import partition_xlsx

    elements = partition_xlsx(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_image(filepath: Path) -> str:
    from unstructured.partition.image import partition_image

    elements = partition_image(str(filepath), strategy="hi_res", ocr_languages="eng")
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_csv(filepath: Path) -> str:
    import csv

    SKIP_COLUMNS = {"url", "region_url", "image_url", "id"}
    ROWS_PER_BLOCK = 6

    blocks: list[str] = []
    current_rows: list[str] = []

    with open(filepath, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            parts = []
            for key, value in row.items():
                if key and key.lower() not in SKIP_COLUMNS and value and value.strip():
                    parts.append(f"{key}: {value.strip()}")
            if parts:
                current_rows.append(" | ".join(parts))

            if len(current_rows) >= ROWS_PER_BLOCK:
                blocks.append("\n".join(current_rows))
                current_rows = []

    if current_rows:
        blocks.append("\n".join(current_rows))

    logger.info("Parsed CSV %s: %d row blocks", filepath.name, len(blocks))
    return "\n\n".join(blocks)


def _parse_pptx(filepath: Path) -> str:
    from unstructured.partition.pptx import partition_pptx

    elements = partition_pptx(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_rtf(filepath: Path) -> str:
    from unstructured.partition.rtf import partition_rtf

    elements = partition_rtf(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_epub(filepath: Path) -> str:
    from unstructured.partition.epub import partition_epub

    elements = partition_epub(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_odt(filepath: Path) -> str:
    from unstructured.partition.odt import partition_odt

    elements = partition_odt(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_eml(filepath: Path) -> str:
    from unstructured.partition.email import partition_email

    elements = partition_email(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_msg(filepath: Path) -> str:
    from unstructured.partition.msg import partition_msg

    elements = partition_msg(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_json(filepath: Path) -> str:
    from unstructured.partition.json import partition_json

    elements = partition_json(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


def _parse_xml(filepath: Path) -> str:
    from unstructured.partition.xml import partition_xml

    elements = partition_xml(str(filepath))
    return "\n\n".join(el.text for el in elements if el.text)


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
    FileFormat.XLSX: lambda fp, _dt: _parse_xlsx(fp),
    FileFormat.IMAGE: lambda fp, _dt: _parse_image(fp),
    FileFormat.CSV: lambda fp, _dt: _parse_csv(fp),
    FileFormat.PPTX: lambda fp, _dt: _parse_pptx(fp),
    FileFormat.RTF: lambda fp, _dt: _parse_rtf(fp),
    FileFormat.EPUB: lambda fp, _dt: _parse_epub(fp),
    FileFormat.ODT: lambda fp, _dt: _parse_odt(fp),
    FileFormat.EML: lambda fp, _dt: _parse_eml(fp),
    FileFormat.MSG: lambda fp, _dt: _parse_msg(fp),
    FileFormat.JSON: lambda fp, _dt: _parse_json(fp),
    FileFormat.XML: lambda fp, _dt: _parse_xml(fp),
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
