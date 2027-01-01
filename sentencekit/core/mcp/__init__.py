"""Expose the same handlers and contracts to FastMCP as the local CLI."""

from typing import Any

from fastmcp import FastMCP
from fastmcp.tools import Tool, ToolResult
from mcp.types import ToolAnnotations

from ...tools import SAFE_TOOLS, call


class SentenceTool(Tool):
    """Use the same explicit JSON schemas and validation as the offline engine."""

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        try:
            result = call(self.name, arguments)
        except ValueError as exc:
            return ToolResult(content=str(exc), is_error=True)
        return ToolResult(structured_content=result)


def register_tools(mcp: FastMCP) -> None:
    """Register the two tools with read-only annotations and strict schemas."""
    for tool in SAFE_TOOLS.values():
        spec = tool.describe()
        mcp.add_tool(SentenceTool(
            name=spec["name"],
            description=spec["description"],
            parameters=spec["inputSchema"],
            annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                        idempotentHint=True, openWorldHint=False),
        ))
