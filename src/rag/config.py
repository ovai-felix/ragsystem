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
    embedding_batch_size: int = 2000
    embedding_cache_path: Path = Path("data/embedding_cache.npz")

    chunk_size_tokens: int = 768
    chunk_overlap_tokens: int = 100
    csv_rows_per_chunk: int = 50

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
    llm_max_tokens: int = 1024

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

    # Voice — ElevenLabs
    elevenlabs_api_key: str = ""
    elevenlabs_model_tts: str = "eleven_flash_v2_5"
    elevenlabs_model_stt: str = "scribe_v1"
    elevenlabs_default_voice_id: str = "JBFqnCBsd6RMkjVDRZzb"  # George
    elevenlabs_timeout: int = 30

    # Voice — MiniMax
    minimax_api_key: str = ""
    minimax_group_id: str = ""
    minimax_model_tts: str = "speech-02-hd"
    minimax_model_stt: str = "speech-01"
    minimax_base_url: str = "https://api.minimaxi.chat/v1"
    minimax_timeout: int = 30

    # Voice — General
    voice_primary_provider: str = "elevenlabs"  # "elevenlabs" or "minimax"
    voice_circuit_breaker_threshold: int = 3
    voice_circuit_breaker_cooldown: int = 60

    # Voice — Rate limits
    voice_rate_limit_per_minute: int = 20
    voice_rate_limit_per_hour: int = 200

    # Voice — Usage tracking
    voice_usage_db_path: Path = Path("data/voice_usage.db")

    # Agent framework
    agent_redis_url: str = ""  # e.g. "redis://localhost:6379/0"
    agent_max_steps: int = 10
    agent_token_budget: int = 50_000
    agent_confirmation_timeout_seconds: int = 300  # 5 minutes

    # Voice — ElevenLabs Phone
    elevenlabs_phone_agent_id: str = ""
    elevenlabs_phone_number_id: str = ""
    elevenlabs_phone_number: str = "+15102393162"
    elevenlabs_webhook_secret: str = ""
    elevenlabs_convai_base_url: str = "https://api.elevenlabs.io/v1/convai"
    elevenlabs_phone_agent_ids: str = ""  # JSON map: {"autotrader":"agent_id",...}

    # UC4 — Document Intake
    intake_session_ttl_minutes: int = 60
    intake_max_steps: int = 20
    scheduler_adapter: str = "sqlite"
    scheduler_db_path: Path = Path("data/scheduler.db")

    # UC5 — After-Hours Agent
    after_hours_enabled: bool = True
    after_hours_timezone: str = "America/Los_Angeles"
    after_hours_escalation_phone: str = ""
    after_hours_report_email: str = ""
    after_hours_call_store_path: Path = Path("data/call_store.db")


settings = Settings()
