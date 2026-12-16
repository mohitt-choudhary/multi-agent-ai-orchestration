"""Reusable tool-calling abstractions, input validation, and registry."""

import logging
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.exceptions import ConfigurationError

logger = logging.getLogger(__name__)


class ToolResult(BaseModel):
    """Normalized result returned by any tool execution."""

    tool_name: str
    success: bool
    data: Any = None
    error: str | None = None


class BaseTool(ABC):
    """Abstract base class for agent-independent tools."""

    name: str
    description: str
    args_schema: type[BaseModel]

    @abstractmethod
    async def _run(self, validated_args: BaseModel) -> Any:
        """Execute the tool with validated Pydantic arguments."""

    async def aexecute(self, **kwargs: Any) -> ToolResult:
        """Validate inputs, execute the tool, and normalize errors."""
        try:
            validated = self.args_schema.model_validate(kwargs)
        except ValidationError as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=f"Invalid tool arguments: {exc}",
            )

        try:
            data = await self._run(validated)
            return ToolResult(tool_name=self.name, success=True, data=data)
        except ConfigurationError:
            raise
        except Exception as exc:
            logger.error("Tool '%s' execution failed: %s", self.name, type(exc).__name__)
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=f"Tool execution error: {exc}",
            )

    def to_openai_tool(self) -> dict[str, Any]:
        """Export tool definition in OpenAI/LangChain JSON-schema function format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args_schema.model_json_schema(),
            },
        }


class ToolRegistry:
    """Registry for discovering and invoking tools by name."""

    def __init__(self, tools: list[BaseTool] | None = None) -> None:
        self._tools: dict[str, BaseTool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance."""
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        """Retrieve a tool by name."""
        return self._tools.get(name)

    def list_definitions(self) -> list[dict[str, Any]]:
        """Return OpenAI/LangChain-compatible tool definitions for all registered tools."""
        return [tool.to_openai_tool() for tool in self._tools.values()]

    async def ainvoke(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        """Invoke a registered tool by name with keyword arguments."""
        tool = self.get(name)
        if tool is None:
            return ToolResult(
                tool_name=name,
                success=False,
                error=f"Unknown tool: {name}",
            )
        return await tool.aexecute(**arguments)
