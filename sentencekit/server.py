"""FastMCP stdio adapter. The CLI imports this module only for 'serve'."""

from typing import Any

from fastmcp import FastMCP
from fastmcp.tools import Tool, ToolResult
from mcp.types import ToolAnnotations

from . import __version__
from .contracts import INSTRUCTIONS, TOOLS
from .engine import call


class SentenceTool(Tool):
    """Use the same explicit JSON schemas and validation as the offline engine."""

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        try:
            result = call(self.name, arguments)
        except ValueError as exc:
            return ToolResult(content=str(exc), is_error=True)
        return ToolResult(structured_content=result)


mcp = FastMCP("sentencekit", version=__version__, instructions=INSTRUCTIONS,
              strict_input_validation=True)
for spec in TOOLS.values():
    mcp.add_tool(SentenceTool(
        name=spec["name"],
        description=spec["description"],
        parameters=spec["inputSchema"],
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                    idempotentHint=True, openWorldHint=False),
    ))


async def serve():
    await mcp.run_async(transport="stdio", show_banner=False, log_level="WARNING")
