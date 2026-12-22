from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from deck_generator.const import (
    GOOGLE_API_KEY, GROQ_API_KEY, GROQ_BASE_URL, LLM_MAX_RETRIES, LLM_MODEL, LLM_PROVIDER, LLM_REQUESTS_PER_SECOND,
    LLM_TIMEOUT_SECONDS, OPENAI_API_KEY,
)
from deck_generator.core import DeckError, ensure

_API_KEY_NAMES = {"gemini": "GOOGLE_API_KEY", "groq": "GROQ_API_KEY", "openai": "OPENAI_API_KEY"}


def _api_keys() -> dict[str, str]:
    return {"gemini": GOOGLE_API_KEY, "groq": GROQ_API_KEY, "openai": OPENAI_API_KEY}


def _rate_limiter() -> InMemoryRateLimiter | None:
    if LLM_REQUESTS_PER_SECOND <= 0:
        return None
    return InMemoryRateLimiter(requests_per_second=LLM_REQUESTS_PER_SECOND, check_every_n_seconds=0.1,
                               max_bucket_size=1)


def create_chat_model(provider: str = LLM_PROVIDER, model: str = LLM_MODEL) -> BaseChatModel:
    ensure(provider in _API_KEY_NAMES, f"Unknown LLM_PROVIDER {provider!r}; use one of {sorted(_API_KEY_NAMES)}",
           DeckError)
    ensure(model, "Set LLM_MODEL in .env", DeckError)
    api_key = _api_keys()[provider]
    ensure(api_key, f"Set {_API_KEY_NAMES[provider]} in .env", DeckError)
    if provider == "gemini":
        # Gemini 3 tool calls carry thought signatures that only the native client sends back
        return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, timeout=LLM_TIMEOUT_SECONDS,
                                      max_retries=LLM_MAX_RETRIES, rate_limiter=_rate_limiter())
    base_url = GROQ_BASE_URL if provider == "groq" else None
    return ChatOpenAI(model=model, api_key=api_key, base_url=base_url, timeout=LLM_TIMEOUT_SECONDS,
                      max_retries=LLM_MAX_RETRIES, rate_limiter=_rate_limiter())


def describe_model(provider: str = LLM_PROVIDER, model: str = LLM_MODEL) -> str:
    return f"{provider} / {model}"
