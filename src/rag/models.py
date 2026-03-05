from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field


class DocType(Enum):
    MANUAL = "manual"
    TICKET = "ticket"
    PAPER = "paper"
    CSV = "csv"
    UNKNOWN = "unknown"


class FileFormat(Enum):
    PDF = "pdf"
    HTML = "html"
    DOCX = "docx"
    MD = "md"
    TXT = "txt"
    XLSX = "xlsx"
    IMAGE = "image"
    CSV = "csv"
    PPTX = "pptx"
    RTF = "rtf"
    EPUB = "epub"
    ODT = "odt"
    EML = "eml"
    MSG = "msg"
    JSON = "json"
    XML = "xml"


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
    warning: str | None = None


class SourceListItem(BaseModel):
    source_path: str
    doc_type: str
    chunk_count: int


# --- Phase 5: Voice AI models ---


class STTResponse(BaseModel):
    text: str
    language: str | None = None
    duration_seconds: float | None = None
    provider: str = ""


class TTSRequest(BaseModel):
    text: str
    voice_id: str | None = None
    provider: str | None = None


class VoiceInfo(BaseModel):
    voice_id: str
    name: str
    provider: str
    language: str | None = None
    preview_url: str | None = None


class VoiceUsageRecord(BaseModel):
    username: str
    endpoint: str
    provider: str
    characters: int = 0
    audio_seconds: float = 0.0
    estimated_cost: float = 0.0
    timestamp: str = ""


class VoiceUsageSummary(BaseModel):
    username: str
    total_requests: int = 0
    total_characters: int = 0
    total_audio_seconds: float = 0.0
    total_estimated_cost: float = 0.0
    records: list[VoiceUsageRecord] = Field(default_factory=list)


class VoiceQueryResponse(BaseModel):
    text: str
    answer: str
    citations: list[Citation]
    session_id: str = ""
    provider: str = ""


# --- Phase 6: Phone call models ---


class PhoneCallRequest(BaseModel):
    phone_number: str  # E.164 format
    voice_id: str = ""
    greeting: str = "Hello, I'm your RAG assistant. How can I help you?"
    vertical: str = ""


class PhoneCallStatus(BaseModel):
    call_id: str
    conversation_id: str = ""
    status: str = ""  # "queued", "ringing", "in-progress", "done", "failed"
    duration_seconds: float = 0.0
    transcript: list[dict] = Field(default_factory=list)
