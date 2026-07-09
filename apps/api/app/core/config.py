from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://nexus:nexus@postgres:5432/nexus"
    redis_url: str = "redis://redis:6379/0"
    max_video_duration_seconds: int = 7200
    youtube_ingestion_mode: str = "local_research"
    llm_provider: str = "mock"
    log_level: str = "INFO"
    job_step_stale_after_seconds: int = 300

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
