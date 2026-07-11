from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://nexus:nexus@postgres:5432/nexus"
    redis_url: str = "redis://redis:6379/0"
    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection: str = "video_nodes"
    max_video_duration_seconds: int = 7200
    youtube_ingestion_mode: str = "local_research"
    youtube_api_key: str | None = None
    storage_root: str = "/data"
    frame_sample_interval_seconds: int = 2
    frame_dedupe_threshold: float = 0.92
    ocr_enabled: bool = True
    ingestion_provider: str = "mock"
    embedding_provider: str = "mock"
    mock_embedding_dimension: int = 64
    llm_provider: str = "mock"
    llm_api_key: str | None = None
    llm_model: str = ""
    local_llm_url: str = "http://host.docker.internal:11434/v1"
    openai_compatible_url: str | None = None
    llm_app_url: str = "http://localhost:13000"
    llm_app_title: str = "UnderCurrent AI"
    log_level: str = "INFO"
    job_step_stale_after_seconds: int = 300

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
