"""Local FastMCP server and console entry point."""

import asyncio

from fastmcp import FastMCP

from .contracts import INSTRUCTIONS
from .core.mcp import register_tools
from .version import __version__


def create_server() -> FastMCP:
    server = FastMCP("sentencekit", version=__version__, instructions=INSTRUCTIONS,
                     strict_input_validation=True)
    register_tools(server)
    return server


mcp = create_server()


async def serve():
    await mcp.run_async(transport="stdio", show_banner=False, log_level="WARNING")


def main():
    asyncio.run(serve())
