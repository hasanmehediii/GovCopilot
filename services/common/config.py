import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(os.environ.get("GOVCOPILOT_ROOT", Path(__file__).resolve().parents[2])).resolve()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    environment: str = "development"
    evaluation_isolated: bool = False
    database_url: str = "sqlite:///data/local/govcopilot.db"
    database_connect_timeout_seconds: int = Field(default=10, ge=3, le=60)
    mcp_url: str = "http://127.0.0.1:3001/mcp"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 3001
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_model_revision: str = ""
    ollama_timeout_seconds: float = Field(default=160.0, ge=5.0, le=300.0)
    ollama_num_ctx: int = Field(default=8192, ge=2048, le=32768)
    answer_provider: Literal["ollama", "groq"] = "ollama"
    enable_answer_generation: bool = True
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "qwen/qwen3.8-27b"
    groq_timeout_seconds: float = Field(default=45.0, ge=5.0, le=180.0)
    answer_repair_enabled: bool = False
    answer_time_budget_seconds: float | None = Field(default=None, ge=1, le=300)
    embedding_model: str = "bge-m3"
    embedding_backend: Literal["ollama", "sentence_transformers"] = "ollama"
    embedding_dimensions: int = Field(default=1024, ge=1, le=8192)
    embedding_model_revision: str = "legacy"
    embedding_max_tokens: int = Field(default=1024, ge=128, le=8192)
    local_model_cache: Path = ROOT / "data/local/models"
    embedding_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    enable_embeddings: bool = False
    legacy_embedding_ingest: bool = False
    enable_reranker: bool = False
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    reranker_revision: str = ""
    reranker_max_tokens: int = Field(default=512, ge=128, le=8192)
    reranker_timeout_seconds: float = Field(default=10, ge=1, le=60)
    # "selective" skips the reranker when lexical and dense search both rank the same
    # passage first (eval/search_compare.py measures what that saves and costs).
    reranker_policy: Literal["always", "selective"] = "always"
    retrieval_candidate_k: int = Field(default=30, ge=10, le=100)
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    redis_url: str = "redis://127.0.0.1:6379/0"
    enable_acquisition_jobs: bool = False
    acquisition_max_pending: int = Field(default=100, ge=1, le=1000)
    acquisition_max_daily: int = Field(default=500, ge=1, le=10000)
    acquisition_auto_download_limit: int = Field(default=0, ge=0, le=20)
    # Host headers the API answers (port ignored). Blocks DNS rebinding from other websites.
    api_allowed_hosts: list[str] = ["127.0.0.1", "localhost", "[::1]", "api"]
    # Host headers the MCP server answers ("name:*" = any port); browsers are never allowed.
    mcp_allowed_hosts: list[str] = ["127.0.0.1:*", "localhost:*", "[::1]:*", "mcp:*"]
    api_max_body_bytes: int = Field(default=256 * 1024, ge=1024, le=16 * 1024 * 1024)
    ask_max_concurrent: int = Field(default=2, ge=1, le=32)
    audit_anchor_file: Path = Path("data/local/audit-anchor.json")
    # Reviewed links between an original clause and the clause that amends it.
    edition_map_file: Path = Path("data/amendment_map.csv")
    # Immutable, content-addressed PDF bytes and page text (document versions).
    object_store_dir: Path = Path("data/objects")
    # Identity (docs/guideline/access-contract.md). "off" keeps the pre-login behaviour
    # until the login UI lands; staging and shared deployments set "required".
    auth_mode: Literal["off", "required"] = "off"
    # Shared by API and MCP only: signs the per-request document scope.
    mcp_scope_key: SecretStr = SecretStr("")
    session_idle_seconds: int = Field(default=1800, ge=60, le=86400)
    session_absolute_seconds: int = Field(default=28800, ge=300, le=7 * 86400)
    # Set true whenever the web app is served over HTTPS.
    session_cookie_secure: bool = False
    login_max_failures: int = Field(default=5, ge=1, le=100)
    login_window_seconds: int = Field(default=900, ge=60, le=86400)
    # Optional list of pilot-relevant document IDs (data/pilot_scope.json); empty = no limit.
    pilot_scope_file: Path | None = None
    # Recorded as the actor of what the acquisition worker does ("worker:<id>").
    worker_id: str = Field(default="worker", pattern=r"^[A-Za-z0-9_.-]{1,48}$")

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        # Neon supplies standard Postgres URLs. Select the installed Psycopg 3
        # driver explicitly; SQLAlchemy otherwise defaults to psycopg2.
        for scheme in ("postgresql://", "postgres://"):
            if value.startswith(scheme):
                return "postgresql+psycopg://" + value.removeprefix(scheme)
        if value.startswith("sqlite:///") and value != "sqlite:///:memory:":
            path = Path(value.removeprefix("sqlite:///"))
            if not path.is_absolute():
                path = ROOT / path
            return "sqlite:///" + path.as_posix()
        return value

    @field_validator("pilot_scope_file", mode="before")
    @classmethod
    def optional_pilot_scope(cls, value):
        if value in (None, ""):
            return None
        path = Path(value)
        return path if path.is_absolute() else ROOT / path

    @field_validator("answer_time_budget_seconds", mode="before")
    @classmethod
    def optional_answer_budget(cls, value):
        # Compose forwards an unset optional value as an empty string.
        return None if value == "" else value

    @field_validator("audit_anchor_file", "edition_map_file", "object_store_dir")
    @classmethod
    def absolute_anchor_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else ROOT / value


@lru_cache
def get_settings() -> Settings:
    return Settings()
