"""The single registry used for discovery, validation and dispatch."""

from types import MappingProxyType
from typing import Mapping

from .base import SafeTool
from .check_sentence import CHECK_SENTENCE, check_sentence
from .make_sentence import MAKE_SENTENCE, make_sentence

__all__ = ["SAFE_TOOLS", "call", "check_sentence", "make_sentence"]


def build_registry(*tools: SafeTool) -> Mapping[str, SafeTool]:
    registry = {}
    for tool in tools:
        if not isinstance(tool, SafeTool):
            raise TypeError("Only explicitly read-only tools can be registered.")
        if tool.name in registry:
            raise ValueError(f"Duplicate tool name: {tool.name}")
        registry[tool.name] = tool
    return MappingProxyType(registry)


SAFE_TOOLS = build_registry(MAKE_SENTENCE, CHECK_SENTENCE)


def get_tool(name: str) -> SafeTool:
    tool = SAFE_TOOLS.get(name) if isinstance(name, str) else None
    if tool is None:
        raise ValueError("Unknown tool. Choose from " + ", ".join(SAFE_TOOLS) + ".")
    return tool


def call(name: str, arguments: dict) -> dict:
    return get_tool(name).invoke(arguments)
