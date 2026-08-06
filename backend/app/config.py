"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
_ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    # Prefer process env (Render). Optional local .env when the file exists.
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE) if _ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Azure OpenAI — chat + embeddings (subscriptionone / East US)
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-12-01-preview"
    azure_openai_chat_deployment: str = "gpt-5-mini"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_embedding_dimensions: int = 1536

    # Azure OpenAI Whisper (separate resource / East US 2)
    azure_openai_whisper_endpoint: str = ""
    azure_openai_whisper_api_key: str = ""
    azure_openai_whisper_deployment: str = "whisper"
    azure_openai_whisper_api_version: str = "2024-06-01"

    # Prompt / LLMOps tracking
    prompt_version: str = "v1.0-azure-2026-08"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    chroma_persist_dir: str = str(ROOT_DIR / "chroma_db")
    data_dir: str = str(ROOT_DIR / "data")
    logs_dir: str = str(ROOT_DIR / "logs")
    top_k: int = 4
    chunk_size: int = 900
    chunk_overlap: int = 150


@lru_cache
def get_settings() -> Settings:
    return Settings()
