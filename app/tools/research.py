"""Research tools for web search, URL content extraction, and source normalization."""

import html
import ipaddress
import re
import socket
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field, HttpUrl

from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigurationError
from app.tools.base import BaseTool

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


class NormalizedSource(BaseModel):
    """Normalized research source metadata and content."""

    title: str
    url: str
    snippet: str
    score: float | None = None


def normalize_search_results(raw_results: list[dict[str, Any]]) -> list[NormalizedSource]:
    """Normalize raw search API results into a list of NormalizedSource objects."""
    normalized: list[NormalizedSource] = []
    for item in raw_results:
        url = str(item.get("url", "")).strip()
        if not url:
            continue
        title = str(item.get("title", "Untitled Source")).strip()
        snippet = str(item.get("content") or item.get("snippet") or "").strip()
        score = item.get("score")
        normalized.append(
            NormalizedSource(
                title=title,
                url=url,
                snippet=snippet,
                score=float(score) if score is not None else None,
            )
        )
    return normalized


class WebSearchInput(BaseModel):
    """Input schema for TavilySearchTool."""

    query: str = Field(..., min_length=2, max_length=1000)
    max_results: int = Field(default=5, ge=1, le=20)


class TavilySearchTool(BaseTool):
    """Web search tool backed by the Tavily Search API."""

    name = "web_search"
    description = (
        "Search the web for up-to-date information and return normalized source references."
    )
    args_schema = WebSearchInput

    def __init__(self, settings: Settings | None = None, timeout_seconds: float = 20.0) -> None:
        self._settings = settings or get_settings()
        self._timeout = timeout_seconds

    async def _run(self, validated_args: WebSearchInput) -> list[dict[str, Any]]:
        api_key = self._settings.tavily_api_key.get_secret_value().strip()
        if not api_key:
            raise ConfigurationError("TAVILY_API_KEY is not configured.")

        payload = {
            "api_key": api_key,
            "query": validated_args.query,
            "max_results": validated_args.max_results,
            "include_answer": False,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post("https://api.tavily.com/search", json=payload)
            response.raise_for_status()
            body = response.json()

        sources = normalize_search_results(body.get("results", []))
        return [s.model_dump() for s in sources]


class URLExtractInput(BaseModel):
    """Input schema for URLContentExtractorTool."""

    url: HttpUrl
    max_chars: int = Field(default=8000, ge=200, le=50000)


class URLContentExtractorTool(BaseTool):
    """Extracts clean text and title metadata from a target URL."""

    name = "extract_url_content"
    description = "Fetch a web page URL and extract its title and clean text content."
    args_schema = URLExtractInput

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        self._timeout = timeout_seconds

    async def _run(self, validated_args: URLExtractInput) -> dict[str, Any]:
        url_str = str(validated_args.url)
        parsed = urlparse(url_str)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Only http/https URLs with a valid hostname are allowed.")
        try:
            resolved_ip = ipaddress.ip_address(socket.gethostbyname(parsed.hostname))
            if resolved_ip.is_private or resolved_ip.is_loopback or resolved_ip.is_link_local:
                raise ValueError(
                    "Access to private or loopback addresses is blocked (SSRF protection)."
                )
        except socket.gaierror:
            pass

        async with httpx.AsyncClient(timeout=self._timeout, follow_redirects=False) as client:
            response = await client.get(url_str)
            response.raise_for_status()
            raw_html = response.text

        title_match = _TITLE_RE.search(raw_html)
        title = html.unescape(title_match.group(1)).strip() if title_match else url_str
        text = _TAG_RE.sub(" ", raw_html)
        text = html.unescape(_WHITESPACE_RE.sub(" ", text)).strip()
        truncated = text[: validated_args.max_chars]

        return {
            "url": url_str,
            "title": title,
            "content": truncated,
            "content_length": len(truncated),
        }
