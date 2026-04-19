from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "Streampsy"
    debug: bool = False
    secret_key: str = "change-me-in-production"

    # Database
    database_url: str = "sqlite:///./streampsy.db"

    # Groq (transcription Whisper + analyse LLM)
    groq_api_key: str = ""

    # Monitoring
    monitor_interval_seconds: int = 60    # vérification live toutes les 60s
    max_concurrent_recordings: int = 5

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
