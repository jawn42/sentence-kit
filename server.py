"""FastMCP CLI entry point. Run from the repository with fastmcp run server.py."""

from sentencekit.server import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False, log_level="WARNING")
