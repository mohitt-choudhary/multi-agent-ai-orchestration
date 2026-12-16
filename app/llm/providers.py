"""OpenAI and Google Gemini LLM provider implementations with retry and timeout policies."""

import asyncio
import logging
from typing import Any, TypeVar

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, ValidationError
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.exceptions import AppError
from app.llm.base import BaseLLMProvider, LLMResponse

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _to_langchain_messages(messages: list[dict[str, str]]) -> list[Any]:
    """Convert role/content dicts to LangChain message objects."""
    lc_messages: list[Any] = []
    for msg in messages:
        role = msg.get("role", "user").lower()
        content = msg.get("content", "")
        if role == "system":
            lc_messages.append(SystemMessage(content=content))
        elif role == "assistant":
            lc_messages.append(AIMessage(content=content))
        else:
            lc_messages.append(HumanMessage(content=content))
    return lc_messages


class _LangChainProviderMixin:
    """Shared async invocation, retry, timeout, and normalization logic."""

    provider_name: str
    model_name: str
    timeout_seconds: int
    max_retries: int
    backoff_seconds: float
    _client: Any

    async def _invoke_with_retry(self, runnable: Any, lc_messages: list[Any]) -> Any:
        @retry(
            reraise=True,
            stop=stop_after_attempt(max(1, self.max_retries + 1)),
            wait=wait_exponential_jitter(initial=self.backoff_seconds, max=30.0),
            retry=retry_if_exception_type((TimeoutError, ConnectionError, OSError)),
            before_sleep=before_sleep_log(logger, logging.WARNING),
        )
        async def _call() -> Any:
            return await asyncio.wait_for(
                runnable.ainvoke(lc_messages),
                timeout=self.timeout_seconds,
            )

        try:
            return await _call()
        except TimeoutError as exc:
            logger.error(
                "LLM request timed out after %ss (provider=%s, model=%s)",
                self.timeout_seconds,
                self.provider_name,
                self.model_name,
            )
            raise AppError(
                f"LLM request timed out ({self.provider_name}/{self.model_name})",
                status_code=504,
            ) from exc
        except Exception as exc:
            logger.error(
                "LLM provider error (provider=%s, model=%s): %s",
                self.provider_name,
                self.model_name,
                type(exc).__name__,
            )
            raise AppError(
                f"LLM provider error ({self.provider_name}): {type(exc).__name__}",
                status_code=502,
            ) from exc

    async def agenerate(
        self,
        messages: list[dict[str, str]],
        tools: list[Any] | None = None,
    ) -> LLMResponse:
        lc_messages = _to_langchain_messages(messages)
        runnable = self._client.bind_tools(tools) if tools else self._client
        result = await self._invoke_with_retry(runnable, lc_messages)

        content = result.content if isinstance(result.content, str) else str(result.content)
        tool_calls = getattr(result, "tool_calls", None) or []
        usage = getattr(result, "usage_metadata", None) or {}

        return LLMResponse(
            content=content,
            model=self.model_name,
            provider=self.provider_name,
            tool_calls=list(tool_calls),
            usage=dict(usage),
        )

    async def agenerate_structured(
        self,
        messages: list[dict[str, str]],
        schema: type[T],
    ) -> T:
        lc_messages = _to_langchain_messages(messages)
        structured_client = self._client.with_structured_output(schema)
        try:
            result = await self._invoke_with_retry(structured_client, lc_messages)
            if isinstance(result, schema):
                return result
            return schema.model_validate(result)
        except ValidationError as exc:
            logger.warning(
                "Structured output validation failed (provider=%s, schema=%s)",
                self.provider_name,
                schema.__name__,
            )
            raise AppError(f"Structured output validation failed: {exc}", status_code=422) from exc


class OpenAIProvider(_LangChainProviderMixin, BaseLLMProvider):
    """OpenAI LLM provider backed by ChatOpenAI."""

    provider_name = "openai"

    def __init__(
        self,
        api_key: str,
        model_name: str = "gpt-4o-mini",
        temperature: float = 0.2,
        timeout_seconds: int = 60,
        max_retries: int = 3,
        backoff_seconds: float = 2.0,
    ) -> None:
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self._client = ChatOpenAI(
            api_key=api_key,
            model=model_name,
            temperature=temperature,
            timeout=timeout_seconds,
            max_retries=0,
        )


class GeminiProvider(_LangChainProviderMixin, BaseLLMProvider):
    """Google Gemini LLM provider backed by ChatGoogleGenerativeAI."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.0-flash",
        temperature: float = 0.2,
        timeout_seconds: int = 60,
        max_retries: int = 3,
        backoff_seconds: float = 2.0,
    ) -> None:
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self._client = ChatGoogleGenerativeAI(
            google_api_key=api_key,
            model=model_name,
            temperature=temperature,
            timeout=timeout_seconds,
            max_retries=0,
        )
