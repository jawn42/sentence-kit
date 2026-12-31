"""Check existing text without rewriting it."""

from ..contracts import validate
from ..services.enforcement import evaluate


def check_sentence(text: str, **options) -> dict:
    """Inspect text verbatim. The JSON schema describes optional keyword arguments."""
    validate("check_sentence", {"text": text, **options})
    return evaluate(text, **options)
