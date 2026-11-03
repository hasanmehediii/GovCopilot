import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(os.environ.get("GOVCOPILOT_ROOT", Path(__file__).resolve().parents[2])).resolve()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///data/local/govcopilot.db"
    mcp_url: str = "http://127.0.0.1:3001/mcp"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 3001
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    embedding_model: str = "bge-m3"
    embedding_dimensions: int = 1024
    enable_embeddings: bool = False
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    redis_url: str = "redis://127.0.0.1:6379/0"
    enable_acquisition_jobs: bool = False
    acquisition_max_pending: int = Field(default=100, ge=1, le=1000)

    @field_validator("database_url")
    @classmethod
    def absolute_sqlite_path(cls, value: str) -> str:
        if value.startswith("sqlite:///") and value != "sqlite:///:memory:":
            path = Path(value.removeprefix("sqlite:///"))
            if not path.is_absolute():
                path = ROOT / path
            return "sqlite:///" + path.as_posix()
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
