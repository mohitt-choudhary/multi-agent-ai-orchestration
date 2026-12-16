"""Reusable utilities for parsing and validating structured JSON LLM outputs."""

import json
import logging
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.exceptions import AppError
from app.llm.base import BaseLLMProvider

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def extract_json_text(raw_text: str) -> str:
    """Strip optional markdown code fences and whitespace from raw LLM output."""
    match = _CODE_FENCE_RE.search(raw_text)
    if match:
        return match.group(1).strip()
    return raw_text.strip()


def parse_structured_json(raw_text: str, schema: type[T]) -> T:
    """Parse raw text into JSON and validate against a Pydantic schema.

    Raises:
        ValueError: If JSON decoding or Pydantic validation fails.
    """
    cleaned = extract_json_text(raw_text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON output: {exc}") from exc

    try:
        return schema.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"Schema validation failed for {schema.__name__}: {exc}") from exc


async def generate_validated_json(
    provider: BaseLLMProvider,
    messages: list[dict[str, str]],
    schema: type[T],
    max_parse_retries: int = 2,
) -> T:
    """Invoke an LLM provider and parse/validate JSON with controlled retry on malformed output."""
    conversation = list(messages)
    last_error: Exception | None = None

    for attempt in range(max_parse_retries + 1):
        response = await provider.agenerate(conversation)
        try:
            return parse_structured_json(response.content, schema)
        except ValueError as exc:
            last_error = exc
            logger.warning(
                "Malformed structured output on attempt %d/%d (schema=%s): %s",
                attempt + 1,
                max_parse_retries + 1,
                schema.__name__,
                exc,
            )
            if attempt < max_parse_retries:
                conversation.append({"role": "assistant", "content": response.content})
                conversation.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your previous response could not be parsed as valid JSON "
                            f"matching {schema.__name__}. Error: {exc}. "
                            "Return ONLY valid JSON matching the required schema."
                        ),
                    }
                )

    raise AppError(
        f"Failed to obtain valid structured output for {schema.__name__}: {last_error}",
        status_code=422,
    )
