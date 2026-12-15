"""Application configuration and directory settings."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Centralized configuration for the AI College Knowledge Assistant."""

    app_name: str = "AI College Knowledge Assistant"
    app_version: str = "0.1.0"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"

    gemini_api_key: str = ""
    embedding_model: str = "all-MiniLM-L6-v2"
    vector_store_dir: Path = BASE_DIR / "data" / "vectordb"
    raw_data_dir: Path = BASE_DIR / "data" / "raw"
    database_path: Path = BASE_DIR / "data" / "assistant.db"
    templates_dir: Path = BASE_DIR / "templates"
    static_dir: Path = BASE_DIR / "static"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
