"""Environment-based configuration. Nothing secret has a default in production."""
import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]  # backend/
log = logging.getLogger("beacon.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BEACON_", env_file=".env", extra="ignore")

    app_name: str = "Beacon Support"
    env: str = "development"  # development | production | test
    database_url: str = f"sqlite:///{ROOT / 'data' / 'beacon.db'}"
    data_dir: Path = ROOT / "data"
    datasets_dir: Path = ROOT.parent / "datasets"
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60 * 8
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173", "http://localhost:8080"])

    # retrieval
    embedding_provider: str = "local"  # local | sentence-transformers
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 128
    top_k: int = 4
    candidate_k: int = 20
    # answer is refused when the best passage scores below this (tuned on the benchmark dev split, see docs)
    min_confidence: float = 0.42
    chunk_target_words: int = 110

    # generation
    llm_provider: str = "extractive"  # extractive | anthropic | openai
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_timeout_s: float = 30.0
    faithfulness_floor: float = 0.6

    # uploads
    max_upload_bytes: int = 5 * 1024 * 1024
    allowed_extensions: list[str] = Field(default_factory=lambda: [".pdf", ".docx", ".txt", ".md"])

    # rate limits: requests per window
    rate_window_s: int = 60
    rate_chat: int = 30
    rate_login: int = 10
    rate_default: int = 120

    # bootstrap admin (used by `python -m scripts.seed`)
    admin_email: str = "admin@beacon.demo"
    admin_password: str = ""

    def prepare(self) -> "Settings":
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.jwt_secret:
            if self.env == "production":
                raise RuntimeError("BEACON_JWT_SECRET must be set in production")
            self.jwt_secret = secrets.token_urlsafe(48)
            log.warning("BEACON_JWT_SECRET not set: using an ephemeral secret, tokens stop working on restart")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings().prepare()
