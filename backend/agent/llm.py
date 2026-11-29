"""LLM client (from Dalila): ChatOpenAI pointed at OpenRouter, optional fallback model."""
from functools import lru_cache

from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

from app.config import get_settings


def _client(model: str) -> ChatOpenAI:
    s = get_settings()
    return ChatOpenAI(model=model, api_key=s.openrouter_api_key, base_url=s.openrouter_base_url,
                      max_tokens=s.max_output_tokens, temperature=0.1, timeout=45, max_retries=0)


@lru_cache
def get_llm() -> Runnable:
    s = get_settings()
    primary = _client(s.llm_model)
    if s.llm_fallback_model and s.llm_fallback_model != s.llm_model:
        return primary.with_fallbacks([_client(s.llm_fallback_model)])
    return primary


def llm_ready() -> bool:
    return bool(get_settings().openrouter_api_key)
