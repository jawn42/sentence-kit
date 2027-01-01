"""Check existing text without rewriting it."""

from ..services.enforcement import evaluate
from ..services.readability import MAX_CHARACTERS
from .base import SafeTool
from .schema import COMMON, PLAN_CHECKS, inputs, string

CHECK = {
    "text": string("One English sentence or a short passage. Line breaks separate steps.", MAX_CHARACTERS),
    "previous_text": string("Optional preceding text. The last sentence gives pronoun and handoff context for "
                            "the first sentence. Excluded from counts and checks.", MAX_CHARACTERS),
    **COMMON,
    **PLAN_CHECKS,
    "heads": dict(type="array", items=dict(type="integer", minimum=0), minItems=1, maxItems=1000,
                  description="Optional single-sentence dependency heads from a parser. One 1-based head "
                  "per word, 0 for root. Use the tokens returned with include_tokens. Never invent a tree."),
    "include_tokens": dict(type="boolean", default=False, description="Include the list of words for each sentence."),
}


class CheckSentenceTool(SafeTool):
    name = "check_sentence"
    description = (
        "Check English prose without editing it. Review grammar, requests, references "
        "and style. Read output for a cleared version or null if held. "
        "Returns counts, likely links and quoted findings. Use keep and original when checking an edit. "
        "An empty findings list does not verify meaning or tone."
    )
    input_schema = inputs(required=["text"], properties=CHECK)

    def _run(self, arguments: dict) -> dict:
        return evaluate(**arguments)


CHECK_SENTENCE = CheckSentenceTool()


def check_sentence(text: str, **options) -> dict:
    """Inspect a draft with the same validation used by the MCP server."""
    return CHECK_SENTENCE.invoke({"text": text, **options})
