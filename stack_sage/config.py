from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: Literal["development", "production", "test"] = "development"

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/stack_sage"

    # ── Auth ──────────────────────────────────────────────────────────────────
    SECRET_KEY: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── OpenAI ────────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    # Heavy: rules_judge, response_assembler, clarification_gate
    OPENAI_HEAVY_MODEL: str = "gpt-4o"
    # Fast: supervisor, card_search extraction, meta_analysis (high-volume, low-reasoning)
    OPENAI_FAST_MODEL: str = "gpt-4o-mini"

    # ── Scryfall ──────────────────────────────────────────────────────────────
    SCRYFALL_BULK_DATA_URL: str = "https://api.scryfall.com/bulk-data/oracle-cards"
    SCRYFALL_CACHE_TTL_HOURS: int = 24

    # ── Comprehensive Rules ───────────────────────────────────────────────────
    CR_TXT_PATH: str = "./data/comprehensive_rules.txt"

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Meta sync ─────────────────────────────────────────────────────────────
    META_SYNC_STANDARD_INTERVAL_HOURS: int = 24
    META_SYNC_PIONEER_INTERVAL_HOURS: int = 24
    META_SYNC_MODERN_INTERVAL_HOURS: int = 48
    META_SYNC_LEGACY_INTERVAL_HOURS: int = 168
    META_SYNC_COMMANDER_INTERVAL_HOURS: int = 168
    META_CACHE_TTL_HOURS: int = 48

    # ── Rate limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
