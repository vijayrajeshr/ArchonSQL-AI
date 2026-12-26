"""Application configuration via Pydantic BaseSettings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: str = Field(default="local")
    app_name: str = Field(default="Archon SQL")
    log_level: str = Field(default="INFO")

    # Analytics Database
    db_dialect: Literal["duckdb", "sqlite", "postgresql"] = Field(default="duckdb")
    database_path: str = Field(default="data/archon.duckdb")

    # Isolated Audit Log Database
    audit_db_path: str = Field(default="data/audit.db")

    # Guardrails & Safety
    query_timeout_seconds: int = Field(default=15, ge=1, le=120)
    max_result_rows: int = Field(default=500, ge=1, le=10000)
    schema_cache_ttl_seconds: int = Field(default=300, ge=0)
    masked_columns: str = Field(default="customers.email")
    blocked_schemas: str = Field(
        default="information_schema,pg_catalog,sys,duckdb_settings"
    )

    # Self-Healing & Cost Controls
    max_heal_attempts: int = Field(default=3, ge=0, le=10)
    retry_on_empty_result: bool = Field(default=True)
    max_llm_calls_per_query: int = Field(default=6, ge=1, le=20)

    # LLM Provider
    llm_provider: Literal["gemini", "openai", "openai_compatible", "openrouter"] = Field(
        default="openrouter"
    )
    gemini_api_key: str = Field(default="")
    openai_api_key: str = Field(default="")
    openrouter_api_key: str = Field(default="")
    openai_base_url: str = Field(default="")
    model_name: str = Field(default="nvidia/nemotron-3.5-super-vl:free")

    @property
    def masked_columns_set(self) -> set[str]:
        return {
            col.strip().lower()
            for col in self.masked_columns.split(",")
            if col.strip()
        }

    @property
    def blocked_schemas_set(self) -> set[str]:
        return {
            s.strip().lower()
            for s in self.blocked_schemas.split(",")
            if s.strip()
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
