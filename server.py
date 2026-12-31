"""Repository entry point for fastmcp run server.py."""

from sentencekit.server import main, mcp

__all__ = ["mcp"]

if __name__ == "__main__":
    main()
