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

    # Rules judge (stack_sage.judge): reasoning model, its effort, and the cheap planner
    JUDGE_MODEL: str = "gpt-5.4-mini"
    JUDGE_REASONING_EFFORT: str = "low"
    JUDGE_PLANNER_MODEL: str = "gpt-4.1-mini"
    # Reasoning effort when the planner is a gpt-5.x / o-series model
    JUDGE_PLANNER_EFFORT: str = "low"
    # Effort for questions the planner marks high-risk ("" = same as JUDGE_REASONING_EFFORT)
    JUDGE_RISK_EFFORT: str = ""
    # Have a second judge review high-risk rulings before answering
    JUDGE_SELF_CHECK: bool = False
    # OpenAI service tier for the reasoning model: "" (default) or "flex" (half price, slower; for benchmarks)
    JUDGE_SERVICE_TIER: str = ""

    # ── Scryfall ──────────────────────────────────────────────────────────────
    SCRYFALL_BULK_DATA_URL: str = "https://api.scryfall.com/bulk-data/oracle-cards"
    SCRYFALL_CACHE_TTL_HOURS: int = 24

    # ── Comprehensive Rules ───────────────────────────────────────────────────
    CR_TXT_PATH: str = "./data/comprehensive_rules.txt"

    # ── Tavily (meta search) ──────────────────────────────────────────────────
    TAVILY_API_KEY: str = ""

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Rate limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
