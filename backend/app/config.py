"""
Application configuration.

All settings are read from environment variables (or a .env file in the
backend/ directory).  No defaults contain real secrets.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── LLM ──────────────────────────────────────────────────────────────────
    llm_provider: Literal["openai", "anthropic", "openai_compat"] = "openai"
    llm_model: str = "gpt-4o"
    llm_api_key: str = ""
    llm_base_url: str = ""  # only used for openai_compat

    # ── Database ─────────────────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./data/scholarship_agent.db"

    # ── Storage ──────────────────────────────────────────────────────────────
    uploads_dir: str = "./uploads"

    # ── Security ─────────────────────────────────────────────────────────────
    secret_key: str = ""

    # ── webcmd ───────────────────────────────────────────────────────────────
    webcmd_profile: str = "default"
    webcmd_cli_path: str = "webcmd"

    # ── CORS ─────────────────────────────────────────────────────────────────
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors(cls, v: str) -> str:
        # Accept a comma-separated string; keep it as-is for the property below.
        return v

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
