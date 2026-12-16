"""Common LLM provider interface and normalized response models."""

from abc import ABC, abstractmethod
from typing import Any, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


class LLMResponse(BaseModel):
    """Normalized response returned by any LLM provider."""

    content: str
    model: str
    provider: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    usage: dict[str, Any] = Field(default_factory=dict)


class BaseLLMProvider(ABC):
    """Abstract base class for configurable LLM providers."""

    provider_name: str
    model_name: str

    @abstractmethod
    async def agenerate(
        self,
        messages: list[dict[str, str]],
        tools: list[Any] | None = None,
    ) -> LLMResponse:
        """Generate an asynchronous completion from chat messages."""

    @abstractmethod
    async def agenerate_structured(
        self,
        messages: list[dict[str, str]],
        schema: type[T],
    ) -> T:
        """Generate an asynchronous completion validated against a Pydantic schema."""
