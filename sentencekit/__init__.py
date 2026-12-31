"""Deterministic English sentence construction and review."""
__version__ = "1.2.0"

from .engine import call, check_sentence, make_sentence

__all__ = ["call", "check_sentence", "make_sentence"]
