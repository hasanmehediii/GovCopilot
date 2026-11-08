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
    ollama_timeout_seconds: float = Field(default=160.0, ge=5.0, le=300.0)
    ollama_num_ctx: int = Field(default=8192, ge=2048, le=32768)
    embedding_model: str = "bge-m3"
    embedding_dimensions: int = 1024
    embedding_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    enable_embeddings: bool = False
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    redis_url: str = "redis://127.0.0.1:6379/0"
    enable_acquisition_jobs: bool = False
    acquisition_max_pending: int = Field(default=100, ge=1, le=1000)
    acquisition_max_daily: int = Field(default=500, ge=1, le=10000)
    # Host headers the API answers (port ignored). Blocks DNS rebinding from other websites.
    api_allowed_hosts: list[str] = ["127.0.0.1", "localhost", "[::1]", "api"]
    # Host headers the MCP server answers ("name:*" = any port); browsers are never allowed.
    mcp_allowed_hosts: list[str] = ["127.0.0.1:*", "localhost:*", "[::1]:*", "mcp:*"]
    api_max_body_bytes: int = Field(default=256 * 1024, ge=1024, le=16 * 1024 * 1024)
    ask_max_concurrent: int = Field(default=2, ge=1, le=32)
    audit_anchor_file: Path = Path("data/local/audit-anchor.json")

    @field_validator("database_url")
    @classmethod
    def absolute_sqlite_path(cls, value: str) -> str:
        if value.startswith("sqlite:///") and value != "sqlite:///:memory:":
            path = Path(value.removeprefix("sqlite:///"))
            if not path.is_absolute():
                path = ROOT / path
            return "sqlite:///" + path.as_posix()
        return value

    @field_validator("audit_anchor_file")
    @classmethod
    def absolute_anchor_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else ROOT / value


@lru_cache
def get_settings() -> Settings:
    return Settings()
