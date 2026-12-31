"""Conservative review prompts for open-ended requests in English."""

import re


# Keep the action at the end. A continuation often gives the precise output,
# e.g. "take a look and tell me which row is missing" or "advise whether ...".
_FEEDBACK = r"let\s+me\s+know\s+(?:what\s+you\s+think|your\s+thoughts)"
_ACTION = re.compile(
    r"\b(?P<action>"
    rf"{_FEEDBACK}|"
    r"(?P<thoughts>(?:any|your)\s+thoughts(?:\s+on\s+(?:this|that|it))?)|"
    r"(?:please\s+)?advise|handle\s+this|look\s+into\s+it|"
    r"(?P<look>take\s+a\s+(?:quick\s+)?look"
    r"(?:\s+at\s+(?:it|them|this|that|these|those|"
    r"(?:the|this|that|my|our|your)(?:\s+(?!(?:and|or|then|to|for|if|whether|which|so|by|when)\b)[\w-]+){1,4}?))?"
    rf"(?:\s+and\s+(?:advise|{_FEEDBACK}))?)"
    r")"
    r"(?:\s+(?:please|for\s+me|today|tomorrow|when\s+you\s+can|when\s+you\s+have\s+(?:time|a\s+chance)|"
    r"by\s+(?:noon|tomorrow|today|(?:mon|tues|wednes|thurs|fri|satur|sun)day)))?$",
    re.I,
)
_QUOTED = re.compile(r'''“[^”]*”|"[^"]*"|(?<!\w)['‘].*?['’](?!\w)|`[^`]*`''', re.S)
_INTRO = re.compile(
    r"^(?:(?:if|when|once|after|before)\b[^,]*|(?:hi|hello|hey)(?: [\w-]+){0,2}|[\w-]+),\s*"
)
_READER = re.compile(
    r"(?:(?:can|could|would|will) you(?: (?:please|kindly|also|just))?|"
    r"would you be able to|please|kindly|you (?:should|need to))?"
)
_THOUGHTS = re.compile(
    r"(?:do you have|what are|(?:please |(?:can|could|would|will) you (?:please )?)?share)?"
)
# In a permission question, "I" remains the subject after "and" unless a new
# actor is named. Do not turn a standalone offer by the writer into a request.
_HANDOFF = re.compile(
    r"(?:can|could|may) (?:i|we) (?:send|forward|show|share) "
    r"(?:you [^,;]+|[^,;]+ (?:to|with) you),? and(?: then)?"
    r"(?P<reader> (?:(?:can|could|would|will|have|let) )?you(?: please)?)?"
)


def response_hints(words):
    """Yield at most one hint, using positions in the full, unmodified text."""
    if not words:
        return
    source = words[0].string
    start, end = words[0].start(), words[-1].end()
    text = source[start:end]
    match = _ACTION.search(text)
    if not match:
        return
    left, right = match.span("action")
    if any(q.start() < start + left < q.end() for q in _QUOTED.finditer(source)):
        return

    prefix = " ".join(text[:left].casefold().split())
    prefix = _INTRO.sub("", prefix, count=1)
    handoff = _HANDOFF.fullmatch(prefix) if match["look"] else None
    if handoff and not handoff["reader"]:
        suggestion = (
            "Who should take a look? As written, the sender does both actions. "
            "If the reader should review the item, ask them directly and say what to check."
        )
    elif handoff or (_THOUGHTS if match["thoughts"] else _READER).fullmatch(prefix):
        suggestion = "If you need a decision or a specific reply, say what the reader should send or confirm."
    else:
        return
    yield {"rule": "response", "kind": "review", "suggestion": suggestion,
           "span": [start + left, start + right]}
