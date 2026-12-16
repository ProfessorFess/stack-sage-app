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
    # Phase 3 of the accuracy plan (all off by default; turn on only after a measured run):
    # number of tier-1 samples to vote over (3 = vote; 1 = single answer)
    JUDGE_SAMPLES: int = 1
    # stronger tier-2 model for contested or hard questions ("" = no escalation)
    JUDGE_ESCALATE_MODEL: str = ""
    JUDGE_ESCALATE_EFFORT: str = "medium"
    # escalate when this many cards are involved (0 = never) or the context is this long (0 = never)
    JUDGE_ESCALATE_MIN_CARDS: int = 4
    JUDGE_ESCALATE_CONTEXT_CHARS: int = 18000
    # ask for a timeline / effect-kind / alternatives scratchpad before the ruling
    JUDGE_SCRATCHPAD: bool = False
    # Phase 4 (off by default): topic playbooks in the context, section headings between rule
    # groups, a rule-lookup tool for the tier-2 model, and the retrieved-rules character budget
    JUDGE_PLAYBOOKS: bool = False
    JUDGE_SECTION_HEADINGS: bool = False
    JUDGE_LOOKUP_TOOL: bool = False
    JUDGE_CONTEXT_CHARS: int = 24000
    # Phase 5 (off by default): JSONL of worked examples to show the judge ("" = none).
    # Build it from tunable data only: python -m evals.bench.exemplars
    JUDGE_EXEMPLARS_PATH: str = ""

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
