from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "Streampsy"
    debug: bool = False
    secret_key: str = "change-me-in-production"

    # Database
    database_url: str = "sqlite:///./streampsy.db"

    # Claude API
    anthropic_api_key: str = ""

    # Groq (Whisper transcription)
    groq_api_key: str = ""

    # Cloudflare R2 (stockage vidéo)
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = "streampsy-videos"
    r2_public_url: str = ""    # ex: https://pub-xxx.r2.dev

    # Monitoring
    monitor_interval_seconds: int = 60    # vérification live toutes les 60s
    max_concurrent_recordings: int = 5

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
