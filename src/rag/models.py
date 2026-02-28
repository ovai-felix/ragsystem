from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field


class DocType(Enum):
    MANUAL = "manual"
    TICKET = "ticket"
    PAPER = "paper"
    UNKNOWN = "unknown"


class FileFormat(Enum):
    PDF = "pdf"
    HTML = "html"
    DOCX = "docx"
    MD = "md"
    TXT = "txt"


@dataclass
class ParsedDocument:
    source_path: Path
    text: str
    doc_type: DocType
    file_format: FileFormat
    metadata: dict = field(default_factory=dict)


@dataclass
class Chunk:
    chunk_id: str  # SHA-256 of text content
    text: str
    source_path: str
    doc_type: str
    metadata: dict = field(default_factory=dict)


@dataclass
class IngestionResult:
    files_processed: int = 0
    files_failed: int = 0
    chunks_created: int = 0
    errors: list[str] = field(default_factory=list)
    elapsed_seconds: float = 0.0


# --- Phase 2: Query/Response models (Pydantic for FastAPI) ---


class RetrievedChunk(BaseModel):
    chunk_id: str
    text: str
    source_path: str
    doc_type: str
    score: float
    metadata: dict = Field(default_factory=dict)


class Citation(BaseModel):
    source_path: str
    chunk_id: str
    snippet: str


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    stream: bool = False
    filters: dict | None = None
    rerank: bool = True


class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    timings: dict = Field(default_factory=dict)


# --- Phase 3: Multi-turn conversation models ---


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


class Message(BaseModel):
    role: MessageRole
    content: str


class ChatRequest(BaseModel):
    session_id: str = ""
    query: str
    top_k: int = 5
    stream: bool = False
    filters: dict | None = None


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    rewritten_query: str | None = None
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    timings: dict = Field(default_factory=dict)
    low_confidence: bool = False


# --- Phase 4: Auth + API models ---


class UserCreate(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SourceRef(BaseModel):
    document: str
    page: int | None = None
    section: str | None = None
    score: float
    excerpt: str


class IngestResponse(BaseModel):
    filename: str
    chunks_created: int
    elapsed_seconds: float


class SourceListItem(BaseModel):
    source_path: str
    doc_type: str
    chunk_count: int
