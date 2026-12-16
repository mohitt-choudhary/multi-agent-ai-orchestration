"""Unit tests for structured output parsing, retries, and prompt templates."""

from unittest.mock import AsyncMock

import pytest
from pydantic import BaseModel

from app.core.exceptions import AppError
from app.llm.base import LLMResponse
from app.llm.prompts import PromptTemplate
from app.llm.structured_output import generate_validated_json, parse_structured_json


class SampleOutput(BaseModel):
    topic: str
    score: float


def test_parse_structured_json_with_code_fence():
    """Extracts and validates JSON wrapped in markdown code fences."""
    raw = '```json\n{"topic": "LangGraph", "score": 9.5}\n```'
    parsed = parse_structured_json(raw, SampleOutput)
    assert parsed.topic == "LangGraph"
    assert parsed.score == 9.5


def test_parse_structured_json_invalid_json_raises():
    """Raises ValueError on malformed JSON."""
    with pytest.raises(ValueError, match="Invalid JSON"):
        parse_structured_json("{bad json", SampleOutput)


async def test_generate_validated_json_retries_on_malformed_output():
    """Controlled retry succeeds when LLM fixes malformed JSON on second attempt."""
    mock_provider = AsyncMock()
    mock_provider.agenerate = AsyncMock(
        side_effect=[
            LLMResponse(content="not json", model="m", provider="openai"),
            LLMResponse(content='{"topic": "AI", "score": 8.0}', model="m", provider="openai"),
        ]
    )

    result = await generate_validated_json(
        provider=mock_provider,
        messages=[{"role": "user", "content": "Analyze AI"}],
        schema=SampleOutput,
        max_parse_retries=1,
    )
    assert result.topic == "AI"
    assert mock_provider.agenerate.await_count == 2


async def test_generate_validated_json_exhausts_retries():
    """Raises AppError(422) when retries are exhausted."""
    mock_provider = AsyncMock()
    mock_provider.agenerate = AsyncMock(
        return_value=LLMResponse(content="still bad", model="m", provider="openai")
    )

    with pytest.raises(AppError) as exc_info:
        await generate_validated_json(
            provider=mock_provider,
            messages=[{"role": "user", "content": "Analyze"}],
            schema=SampleOutput,
            max_parse_retries=1,
        )
    assert exc_info.value.status_code == 422


def test_prompt_template_formatting_with_schema():
    """PromptTemplate formats system/user messages and appends JSON schema."""
    tpl = PromptTemplate(
        role_name="Researcher",
        system_instruction="You are a research assistant.",
        user_template="Research: {query}",
    )
    msgs = tpl.format_messages({"query": "Quantum computing"}, output_schema=SampleOutput)
    assert len(msgs) == 2
    assert msgs[0]["role"] == "system"
    assert "SampleOutput" in msgs[0]["content"] or "topic" in msgs[0]["content"]
    assert msgs[1]["content"] == "Research: Quantum computing"
