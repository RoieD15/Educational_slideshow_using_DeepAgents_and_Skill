from unittest.mock import patch

import pytest
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from deck_generator.core import DeckError
from deck_generator.llm import create_chat_model

_KEYS = {"gemini": "g-key", "groq": "q-key", "openai": "o-key"}


@pytest.fixture(autouse=True)
def _fake_keys():
    with patch("deck_generator.llm.factory._api_keys", return_value=dict(_KEYS)):
        yield


def test_unknown_provider_rejected():
    with pytest.raises(DeckError, match="Unknown LLM_PROVIDER"):
        create_chat_model("ollama", "x")


def test_missing_key_rejected():
    with patch("deck_generator.llm.factory._api_keys", return_value={**_KEYS, "gemini": ""}):
        with pytest.raises(DeckError, match="GOOGLE_API_KEY"):
            create_chat_model("gemini", "gemini-x")


def test_gemini_uses_native_client():
    assert isinstance(create_chat_model("gemini", "gemini-3.5-flash-lite"), ChatGoogleGenerativeAI)


def test_groq_uses_openai_compatible_url():
    assert create_chat_model("groq", "openai/gpt-oss-120b").openai_api_base == "https://api.groq.com/openai/v1"


@pytest.mark.parametrize("provider", ["groq", "openai"])
def test_openai_compatible_providers_use_chat_openai(provider):
    assert isinstance(create_chat_model(provider, "m"), ChatOpenAI)


def test_missing_model_name_rejected():
    with pytest.raises(DeckError, match="Set LLM_MODEL"):
        create_chat_model("gemini", "")
