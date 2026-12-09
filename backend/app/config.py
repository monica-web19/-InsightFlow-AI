from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "InsightFlow AI"
    app_env: str = "development"
    debug: bool = True
    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://localhost:8000"
    cors_origins: str = ""
    cors_origin_regex: str = ""

    database_url: str = "sqlite:///./insightflow.db"
    storage_directory: str = "./storage"
    max_upload_size_mb: int = 50

    jwt_secret_key: str = "dev-insecure-change-me-in-production-insightflow-ai-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    remember_me_expire_days: int = 30

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    hf_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    huggingfacehub_api_token: str = ""
    chroma_persist_directory: str = "./data/chroma_db"

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_groq_configured(self) -> bool:
        return bool(
            self.groq_api_key
            and not self.groq_api_key.startswith("your_")
            and len(self.groq_api_key.strip()) > 10
        )

    @property
    def storage_root(self) -> Path:
        root = Path(self.storage_directory)
        if not root.is_absolute():
            backend_dir = Path(__file__).resolve().parents[1]
            root = (backend_dir / root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return root


@lru_cache
def get_settings() -> Settings:
    return Settings()
