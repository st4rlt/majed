"""Settings loaded from the repo-root .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    # LLM (OpenRouter, OpenAI-compatible)
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "google/gemma-4-31b-it"
    llm_fallback_model: str = ""
    max_output_tokens: int = 400
    history_limit: int = 8

    # SQLite
    db_path: str = "data/majed.db"  # relative to the repo root, or absolute

    # API
    cors_origins: str = "http://localhost:3010"  # MAJED web (Dalila keeps 3000 / 3001)
    auth_secret: str = ""  # signs login tokens; empty = random per run
    majed_today: str = ""  # YYYY-MM-DD to replay a date (tests / demo); empty = real date
    max_upload_mb: int = 10

    # Legal search (step K): BM25 * keyword_weight + e5 * semantic_weight (Dalila values)
    index_dir: str = str(REPO_ROOT / "search_index")  # built by scripts/build_kb.py (gitignored)
    embedding_model: str = "intfloat/multilingual-e5-small"
    min_semantic_score: float = 0.80
    keyword_weight: float = 0.4
    semantic_weight: float = 0.6

    # Demo accounts "email:password:Name" (created at startup if missing)
    seed_super_admin: str = ""
    seed_admin_dg: str = ""
    seed_agent_afi: str = ""

    @property
    def db_url(self) -> str:
        if self.db_path == ":memory:":
            return "sqlite://"
        path = Path(self.db_path)
        if not path.is_absolute():
            path = REPO_ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
