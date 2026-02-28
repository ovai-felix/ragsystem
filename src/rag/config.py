from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""

    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_collection_name: str = "rag_documents"

    embedding_model: str = "text-embedding-3-large"
    embedding_dimensions: int = 3072
    embedding_batch_size: int = 20
    embedding_cache_path: Path = Path("data/embedding_cache.json")

    chunk_size_tokens: int = 768
    chunk_overlap_tokens: int = 100

    bm25_index_path: Path = Path("data/bm25_index.pkl")

    # Retrieval
    retrieval_top_k_per_source: int = 20
    retrieval_rrf_k: int = 60
    retrieval_final_top_k: int = 5

    # Cross-encoder re-ranking
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_device: str = "cpu"

    # LLM generation
    llm_provider: str = "openai"  # "openai" or "anthropic"
    openai_chat_model: str = "gpt-4o"
    anthropic_api_key: str = ""
    anthropic_chat_model: str = "claude-sonnet-4-20250514"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 2048

    # Conversation / multi-turn
    session_max_turns: int = 10
    session_ttl_minutes: int = 30
    query_rewrite_enabled: bool = True
    low_confidence_threshold: float = 0.3

    # Auth / JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_hours: int = 24
    sqlite_db_path: Path = Path("data/users.db")

    # Server
    server_host: str = "0.0.0.0"
    server_port: int = 8000


settings = Settings()
