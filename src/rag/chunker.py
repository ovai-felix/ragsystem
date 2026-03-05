import hashlib
import logging
import re

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import Settings, settings
from rag.models import Chunk, DocType, ParsedDocument

logger = logging.getLogger(__name__)

_encoder = tiktoken.encoding_for_model("text-embedding-3-large")


def _token_length(text: str) -> int:
    return len(_encoder.encode(text))


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _make_chunk(text: str, doc: ParsedDocument, extra_meta: dict | None = None) -> Chunk:
    meta = {
        "doc_type": doc.doc_type.value,
        "format": doc.file_format.value,
        **doc.metadata,
    }
    if extra_meta:
        meta.update(extra_meta)
    return Chunk(
        chunk_id=_content_hash(text),
        text=text,
        source_path=str(doc.source_path),
        doc_type=doc.doc_type.value,
        metadata=meta,
    )


def _get_splitter(cfg: Settings) -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=cfg.chunk_size_tokens,
        chunk_overlap=cfg.chunk_overlap_tokens,
        length_function=_token_length,
        separators=["\n\n", "\n", ". ", " ", ""],
    )


def _chunk_manual(doc: ParsedDocument, cfg: Settings) -> list[Chunk]:
    sections = re.split(r"(?m)^(#{1,4}\s+.+)$", doc.text)
    chunks: list[Chunk] = []
    splitter = _get_splitter(cfg)

    current_header = ""
    for i, part in enumerate(sections):
        if re.match(r"^#{1,4}\s+", part):
            current_header = part.strip()
            continue
        text = part.strip()
        if not text:
            continue
        if current_header:
            text = f"{current_header}\n\n{text}"
        if _token_length(text) <= cfg.chunk_size_tokens:
            chunks.append(_make_chunk(text, doc, {"section": current_header}))
        else:
            for split_text in splitter.split_text(text):
                chunks.append(_make_chunk(split_text, doc, {"section": current_header}))
    if not chunks and doc.text.strip():
        for split_text in splitter.split_text(doc.text):
            chunks.append(_make_chunk(split_text, doc))
    return chunks


def _chunk_ticket(doc: ParsedDocument, cfg: Settings) -> list[Chunk]:
    text = doc.text.strip()
    if not text:
        return []
    if _token_length(text) <= cfg.chunk_size_tokens:
        return [_make_chunk(text, doc)]
    splitter = _get_splitter(cfg)
    return [_make_chunk(t, doc) for t in splitter.split_text(text)]


def _chunk_paper(doc: ParsedDocument, cfg: Settings) -> list[Chunk]:
    sections = re.split(r"(?m)^(#{1,4}\s+.+)$", doc.text)
    chunks: list[Chunk] = []
    splitter = _get_splitter(cfg)

    current_header = ""
    for part in sections:
        if re.match(r"^#{1,4}\s+", part):
            current_header = part.strip()
            continue
        paragraphs = [p.strip() for p in part.split("\n\n") if p.strip()]
        for para in paragraphs:
            if _token_length(para) <= cfg.chunk_size_tokens:
                chunks.append(_make_chunk(para, doc, {"section": current_header}))
            else:
                for split_text in splitter.split_text(para):
                    chunks.append(_make_chunk(split_text, doc, {"section": current_header}))
    if not chunks and doc.text.strip():
        for split_text in splitter.split_text(doc.text):
            chunks.append(_make_chunk(split_text, doc))
    return chunks


def _chunk_csv(doc: ParsedDocument, cfg: Settings) -> list[Chunk]:
    rows = doc.text.split("\n")
    rows = [r for r in rows if r.strip()]
    if not rows:
        return []
    max_tokens = cfg.chunk_size_tokens
    chunks: list[Chunk] = []
    block: list[str] = []
    block_start = 0
    block_tokens = 0
    for i, row in enumerate(rows):
        row_tokens = _token_length(row)
        if block and block_tokens + row_tokens > max_tokens:
            text = "\n".join(block)
            meta = {"row_start": block_start + 1, "row_end": block_start + len(block)}
            chunks.append(_make_chunk(text, doc, meta))
            block = []
            block_start = i
            block_tokens = 0
        block.append(row)
        block_tokens += row_tokens
    if block:
        text = "\n".join(block)
        meta = {"row_start": block_start + 1, "row_end": block_start + len(block)}
        chunks.append(_make_chunk(text, doc, meta))
    return chunks


def _chunk_default(doc: ParsedDocument, cfg: Settings) -> list[Chunk]:
    splitter = _get_splitter(cfg)
    texts = splitter.split_text(doc.text)
    return [_make_chunk(t, doc) for t in texts]


CHUNKERS = {
    DocType.MANUAL: _chunk_manual,
    DocType.TICKET: _chunk_ticket,
    DocType.PAPER: _chunk_paper,
    DocType.CSV: _chunk_csv,
}


def chunk_document(
    doc: ParsedDocument,
    cfg: Settings | None = None,
    vertical: str | None = None,
) -> list[Chunk]:
    cfg = cfg or settings
    if not doc.text.strip():
        return []
    chunker_fn = CHUNKERS.get(doc.doc_type, _chunk_default)
    chunks = chunker_fn(doc, cfg)
    if vertical:
        for chunk in chunks:
            chunk.metadata["vertical"] = vertical
    logger.info("Chunked %s into %d chunks (type=%s)", doc.source_path.name, len(chunks), doc.doc_type.value)
    return chunks
