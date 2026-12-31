"""Public tool handlers shared by the CLI, Python callers and MCP adapter."""

from .check_sentence import check_sentence
from .make_sentence import make_sentence

__all__ = ["call", "check_sentence", "make_sentence"]


def call(name: str, arguments: dict) -> dict:
    handlers = {"make_sentence": make_sentence, "check_sentence": check_sentence}
    if name not in handlers or not isinstance(arguments, dict):
        raise ValueError("Provide make_sentence or check_sentence and a JSON object of arguments.")
    return handlers[name](**arguments)
