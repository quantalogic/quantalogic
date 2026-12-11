"""Tests for the AI/ML API entry in the OpenAI-compatible provider registry."""

from unittest.mock import AsyncMock, patch

import pytest

from quantalogic_react.quantalogic import quantlitellm
from quantalogic_react.quantalogic.quantlitellm import PROVIDERS, acompletion


@pytest.fixture
def aimlapi_key(monkeypatch):
    monkeypatch.setenv("AIMLAPI_API_KEY", "test-aimlapi-key")
    return "test-aimlapi-key"


def test_aimlapi_provider_registered():
    config = PROVIDERS["aimlapi"]
    assert config.prefix == "aimlapi/"
    assert config.provider == "openai"
    assert config.base_url == "https://api.aimlapi.com/v1"
    assert config.env_var == "AIMLAPI_API_KEY"


async def test_aimlapi_model_routes_key_to_aimlapi_only(aimlapi_key):
    with patch("litellm.acompletion", new=AsyncMock(return_value="ok")) as mock:
        await acompletion(model="aimlapi/openai/gpt-4o-mini", messages=[])
    kwargs = mock.call_args.kwargs
    assert kwargs["model"] == "openai/gpt-4o-mini"
    assert kwargs["custom_llm_provider"] == "openai"
    assert kwargs["base_url"] == "https://api.aimlapi.com/v1"
    assert kwargs["api_key"] == aimlapi_key


async def test_aimlapi_key_not_used_for_other_models(aimlapi_key):
    """With AIMLAPI_API_KEY set, only aimlapi/ models are rerouted."""
    calls = {}
    for model in (
        "aimlapi/deepseek/deepseek-chat",
        "deepseek/deepseek-chat",
        "openai/gpt-4o-mini",
        "openrouter/deepseek/deepseek-r1",
    ):
        with patch("litellm.acompletion", new=AsyncMock(return_value="ok")) as mock:
            await acompletion(model=model, messages=[])
        calls[model] = mock.call_args.kwargs

    assert calls["aimlapi/deepseek/deepseek-chat"]["base_url"] == "https://api.aimlapi.com/v1"
    assert calls["aimlapi/deepseek/deepseek-chat"]["model"] == "deepseek/deepseek-chat"
    for model in ("deepseek/deepseek-chat", "openai/gpt-4o-mini", "openrouter/deepseek/deepseek-r1"):
        assert calls[model]["model"] == model
        assert "api_key" not in calls[model]
        assert "base_url" not in calls[model]


async def test_aimlapi_model_requires_key(monkeypatch):
    monkeypatch.delenv("AIMLAPI_API_KEY", raising=False)
    with patch("litellm.acompletion", new=AsyncMock(return_value="ok")):
        with pytest.raises(ValueError, match="AIMLAPI_API_KEY"):
            await acompletion(model="aimlapi/openai/gpt-4o-mini", messages=[])


def test_aimlapi_model_info():
    assert quantlitellm.get_model_max_input_tokens("aimlapi/deepseek/deepseek-chat") == 1048576
    assert quantlitellm.get_model_max_input_tokens("aimlapi/google/gemini-2.5-flash") == 1000000
