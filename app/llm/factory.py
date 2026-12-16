"""Factory for instantiating configured LLM providers."""

from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigurationError
from app.llm.base import BaseLLMProvider
from app.llm.providers import GeminiProvider, OpenAIProvider


def get_llm_provider(
    provider_name: str | None = None,
    settings: Settings | None = None,
) -> BaseLLMProvider:
    """Instantiate and return the configured LLM provider.

    Args:
        provider_name: Optional override ('openai' or 'gemini').
        settings: Optional Settings instance (defaults to cached global settings).

    Raises:
        ConfigurationError: If the provider is unsupported or its API key is missing.
    """
    cfg = settings or get_settings()
    selected = (provider_name or cfg.llm_provider).lower()

    if selected == "openai":
        api_key = cfg.openai_api_key.get_secret_value().strip()
        if not api_key:
            raise ConfigurationError("OPENAI_API_KEY is not configured.")
        return OpenAIProvider(
            api_key=api_key,
            model_name=cfg.openai_model,
            temperature=cfg.llm_temperature,
            timeout_seconds=cfg.llm_timeout_seconds,
            max_retries=cfg.llm_max_retries,
            backoff_seconds=cfg.retry_backoff_seconds,
        )

    if selected == "gemini":
        api_key = cfg.gemini_api_key.get_secret_value().strip()
        if not api_key:
            raise ConfigurationError("GEMINI_API_KEY is not configured.")
        return GeminiProvider(
            api_key=api_key,
            model_name=cfg.gemini_model,
            temperature=cfg.llm_temperature,
            timeout_seconds=cfg.llm_timeout_seconds,
            max_retries=cfg.llm_max_retries,
            backoff_seconds=cfg.retry_backoff_seconds,
        )

    raise ConfigurationError(f"Unsupported LLM provider: {selected}")
