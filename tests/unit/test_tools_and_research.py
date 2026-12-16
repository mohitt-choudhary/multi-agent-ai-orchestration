"""Unit tests for tool-calling registry, Tavily search, and URL extraction."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import ConfigurationError
from app.tools.base import ToolRegistry
from app.tools.research import (
    TavilySearchTool,
    URLContentExtractorTool,
    normalize_search_results,
)


def test_normalize_search_results():
    """Normalizes raw search results and skips entries without URLs."""
    raw = [
        {"title": "Doc 1", "url": "https://example.com/1", "content": "Snippet 1", "score": 0.9},
        {"title": "No URL", "content": "Should be skipped"},
    ]
    normalized = normalize_search_results(raw)
    assert len(normalized) == 1
    assert normalized[0].url == "https://example.com/1"
    assert normalized[0].score == 0.9


async def test_tavily_search_missing_key_raises():
    """TavilySearchTool raises ConfigurationError when TAVILY_API_KEY is missing."""
    settings = Settings(_env_file=None, tavily_api_key=SecretStr(""))
    tool = TavilySearchTool(settings=settings)
    with pytest.raises(ConfigurationError, match="TAVILY_API_KEY"):
        await tool.aexecute(query="multi-agent systems")


async def test_tavily_search_executes_and_normalizes():
    """TavilySearchTool returns normalized sources on valid API response."""
    settings = Settings(_env_file=None, tavily_api_key=SecretStr("tvly-test-key"))
    tool = TavilySearchTool(settings=settings)

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "results": [
            {"title": "LangGraph Docs", "url": "https://langchain.com", "content": "StateGraph"}
        ]
    }

    with patch("app.tools.research.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await tool.aexecute(query="LangGraph", max_results=3)

    assert result.success is True
    assert len(result.data) == 1
    assert result.data[0]["title"] == "LangGraph Docs"


async def test_url_extractor_and_registry():
    """URLContentExtractorTool extracts title/text and works via ToolRegistry."""
    tool = URLContentExtractorTool()
    registry = ToolRegistry([tool])

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.text = (
        "<html><head><title>Test Page</title></head><body><p>Hello</p></body></html>"
    )

    with patch("app.tools.research.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await registry.ainvoke(
            "extract_url_content",
            {"url": "https://example.com/article"},
        )

    assert result.success is True
    assert result.data["title"] == "Test Page"
    assert "Hello" in result.data["content"]


async def test_registry_unknown_tool_and_invalid_args():
    """ToolRegistry handles unknown tools and invalid arguments gracefully."""
    registry = ToolRegistry([URLContentExtractorTool()])
    unknown = await registry.ainvoke("nonexistent", {})
    assert unknown.success is False
    assert "Unknown tool" in (unknown.error or "")

    invalid = await registry.ainvoke("extract_url_content", {"url": "not-a-valid-url"})
    assert invalid.success is False
    assert "Invalid tool arguments" in (invalid.error or "")
