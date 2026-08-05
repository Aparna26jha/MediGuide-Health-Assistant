"""Application settings and environment configuration."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    data_dir: Path = Field(default_factory=lambda: Path.cwd() / "data")
    chroma_persist_dir: Path = Field(default_factory=lambda: Path.cwd() / "chroma_persist")

    azure_openai_endpoint: str = Field(..., env="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: str = Field(..., env="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field("2024-12-01", env="AZURE_OPENAI_API_VERSION")
    azure_openai_embedding_deployment: str = Field(..., env="AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
    azure_openai_embedding_dimensions: int = Field(1536, env="AZURE_OPENAI_EMBEDDING_DIMENSIONS")

    chunk_size: int = Field(512, env="CHUNK_SIZE")
    chunk_overlap: int = Field(96, env="CHUNK_OVERLAP")
    query_token_limit: int = Field(96, env="QUERY_TOKEN_LIMIT")
    top_k: int = Field(5, env="TOP_K")
    candidate_multiplier: int = Field(4, env="CANDIDATE_MULTIPLIER")
    enable_re_ranking: bool = Field(True, env="ENABLE_RE_RANKING")
    embedding_batch_size: int = Field(8, env="EMBEDDING_BATCH_SIZE")
    min_similarity_threshold: float = Field(0.15, env="MIN_SIMILARITY_THRESHOLD")
    tokenizer_model: str = Field("gpt-4o-mini", env="TOKENIZER_MODEL")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @validator("data_dir", "chroma_persist_dir", pre=True)
    def normalize_paths(cls, value: Path | str) -> Path:
        return Path(value).expanduser().resolve()

    @validator(
        "chunk_size",
        "chunk_overlap",
        "query_token_limit",
        "top_k",
        "candidate_multiplier",
        "embedding_batch_size",
    )
    def validate_positive_ints(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("must be a positive integer")
        return value

    @validator("chunk_overlap")
    def validate_overlap(cls, value: int, values: dict[str, Any]) -> int:
        if value <= 0:
            raise ValueError("chunk_overlap must be positive")
        if values.get("chunk_size") is not None and value >= values["chunk_size"]:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return value

    @validator("min_similarity_threshold")
    def validate_similarity_threshold(cls, value: float) -> float:
        if value < 0.0 or value > 1.0:
            raise ValueError("min_similarity_threshold must be between 0.0 and 1.0")
        return value


class DebugSettings(BaseModel):
    max_indexed_files: int | None = None
