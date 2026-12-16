"""Unit tests for LLM factory, OpenAI/Gemini providers, retries, and error handling."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import AppError, ConfigurationError
from app.llm.factory import get_llm_provider
from app.llm.providers import GeminiProvider, OpenAIProvider


def test_factory_selects_openai():
    """Factory returns OpenAIProvider when configured."""
    settings = Settings(
        _env_file=None,
        llm_provider="openai",
        openai_api_key=SecretStr("sk-test-key"),
    )
    provider = get_llm_provider(settings=settings)
    assert isinstance(provider, OpenAIProvider)
    assert provider.provider_name == "openai"


def test_factory_selects_gemini():
    """Factory returns GeminiProvider when configured."""
    settings = Settings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key=SecretStr("gem-test-key"),
    )
    provider = get_llm_provider(settings=settings)
    assert isinstance(provider, GeminiProvider)
    assert provider.provider_name == "gemini"


def test_factory_missing_openai_key_raises():
    """Factory raises ConfigurationError when OpenAI key is missing."""
    settings = Settings(_env_file=None, llm_provider="openai", openai_api_key=SecretStr(""))
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        get_llm_provider(settings=settings)


def test_factory_missing_gemini_key_raises():
    """Factory raises ConfigurationError when Gemini key is missing."""
    settings = Settings(_env_file=None, llm_provider="gemini", gemini_api_key=SecretStr(""))
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
        get_llm_provider(settings=settings)


async def test_openai_provider_agenerate_normalizes_response():
    """OpenAIProvider.agenerate normalizes AIMessage into LLMResponse."""
    provider = OpenAIProvider(api_key="sk-test", model_name="gpt-4o-mini", max_retries=0)
    mock_msg = MagicMock()
    mock_msg.content = "Hello from OpenAI"
    mock_msg.tool_calls = []
    mock_msg.usage_metadata = {"input_tokens": 10, "output_tokens": 5}

    with patch.object(provider, "_client") as mock_client:
        mock_client.ainvoke = AsyncMock(return_value=mock_msg)
        resp = await provider.agenerate([{"role": "user", "content": "Hi"}])

    assert resp.content == "Hello from OpenAI"
    assert resp.provider == "openai"
    assert resp.model == "gpt-4o-mini"
    assert resp.usage["input_tokens"] == 10


async def test_gemini_provider_retry_on_transient_error():
    """GeminiProvider retries on transient ConnectionError and succeeds."""
    provider = GeminiProvider(
        api_key="gem-test",
        model_name="gemini-2.0-flash",
        max_retries=2,
        backoff_seconds=0.01,
    )
    mock_msg = MagicMock()
    mock_msg.content = "Recovered response"
    mock_msg.tool_calls = []
    mock_msg.usage_metadata = {}

    with patch.object(provider, "_client") as mock_client:
        mock_client.ainvoke = AsyncMock(side_effect=[ConnectionError("net"), mock_msg])
        resp = await provider.agenerate([{"role": "user", "content": "Hi"}])

    assert resp.content == "Recovered response"
    assert mock_client.ainvoke.await_count == 2


async def test_provider_timeout_raises_app_error():
    """Provider raises AppError(504) when request times out."""
    provider = OpenAIProvider(api_key="sk-test", max_retries=0, timeout_seconds=5)

    with patch.object(provider, "_client") as mock_client:
        mock_client.ainvoke = AsyncMock(side_effect=TimeoutError("timed out"))
        with pytest.raises(AppError) as exc_info:
            await provider.agenerate([{"role": "user", "content": "Hi"}])

    assert exc_info.value.status_code == 504
