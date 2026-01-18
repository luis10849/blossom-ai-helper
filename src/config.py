"""Configuration management using pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenAI Configuration
    openai_api_key: str = ""

    # Model Configuration
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"

    # Determinism Knobs (for reproducibility)
    llm_temperature: float = 0.0
    llm_top_p: float = 1.0

    # ChromaDB Configuration
    chroma_persist_dir: str = "./chroma_db"
    chroma_collection_name: str = "blossom_banking"

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_debug: bool = False

    # Retrieval Configuration
    retrieval_top_k: int = 3  # Reduced from 5 for faster latency
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # Holidays API
    holidays_api_url: str = "https://date.nager.at/api/v3"
    holidays_country_code: str = "US"

    # Logging
    log_level: str = "INFO"

    # Cache Configuration
    cache_enabled: bool = True
    cache_max_size: int = 100  # Max cached responses
    cache_ttl_seconds: int = 3600  # 1 hour TTL

    # Paths
    @property
    def project_root(self) -> Path:
        """Get the project root directory."""
        return Path(__file__).parent.parent

    @property
    def data_dir(self) -> Path:
        """Get the data directory."""
        return self.project_root / "data"

    @property
    def pdfs_dir(self) -> Path:
        """Get the PDFs directory."""
        return self.data_dir / "pdfs"

    @property
    def static_dir(self) -> Path:
        """Get the static files directory."""
        return self.project_root / "static"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
