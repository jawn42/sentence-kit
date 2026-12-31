"""Compose one sentence or a passage from explicit facts."""

from ..contracts import COMMON, PLAN_CHECKS, validate
from ..services.enforcement import evaluate, reject
from ..services.passage import passage
from ..services.planning import plan


def make_sentence(**arguments) -> dict:
    """Render the legacy single intent or check a complete passage as one unit."""
    validate("make_sentence", arguments)
    options = {key: arguments.pop(key) for key in (*COMMON, *PLAN_CHECKS) if key in arguments}
    if not options.get("style_checks", True):
        return reject([], ["Generation requires style checks. Use check_sentence for a diagnostic without style."])
    if "clauses" in arguments:
        return passage(arguments["clauses"], options)
    if arguments.keys() & {"actions", "layout", "how"}:
        return passage([arguments], options)
    text, missing, questions = plan(**arguments)
    if text is None:
        return reject(missing, questions)
    return evaluate(text, generating=True, **options)
