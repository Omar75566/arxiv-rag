from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    app_name: str = "ArXiv RAG Assistant"
    debug: bool = True
    log_level: str = "DEBUG"
    host: str = "0.0.0.0"
    port: int = 8000

    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_api_key: str | None = None

    ollama_host: str = "http://localhost:11434"
    ollama_embed_model: str = "nomic-embed-text"
    ollama_chat_model: str = "qwen2.5:3b"

    collection_name: str = "arxiv_papers"
    embedding_dim: int = 768
    cross_encoder_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    max_context_chars: int = 6000

    agent_model: str = "qwen2.5:3b"
    agent_max_iterations: int = 2


settings = Settings()
