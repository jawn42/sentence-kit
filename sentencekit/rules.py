"""Surface evidence for editing questions. No inferred meaning or automatic rewrites."""

import re
from collections import Counter
from .readability import tokenize

# Wording suggestions are deliberately short and local. A reviewer chooses the
# tense and decides whether a phrase has a special meaning in context.
_PHRASES = [
    (r"conduct(?:s|ed|ing)? (?:a|the) review of", "review", "action_verb"),
    (r"(?:make|makes|made|making) a decision (?:on|about)", "decide on", "action_verb"),
    (r"perform(?:s|ed|ing)? (?:a|an|the) (?:check|inspection) of", "check or inspect", "action_verb"),
    (r"give (?:your )?approval (?:to|for)", "approve", "action_verb"),
    (r"in order to", "to", "wordiness"),
    (r"due to the fact that", "because", "wordiness"),
    (r"at this (?:point in time|moment in time)", "now", "wordiness"),
    (r"in the event that", "if", "wordiness"),
    (r"prior to", "before", "wordiness"),
    (r"with (?:regard|respect) to", "about", "wordiness"),
]
_PHRASES = [(re.compile(r"\b" + pat.replace(" ", r"\s+") + r"\b", re.I), alt, code)
            for pat, alt, code in _PHRASES]

_SCOPE = re.compile(
    r"\b(?:every|each|all)\s+(?:[\w-]+\s+){1,4}"
    r"(?:must|should|will|can|needs? to|has to|have to)\s+"
    r"(?:[\w-]+\s+){1,3}?(?:a|an|one)\s+"
    r"(?!(?:different|assigned|unique|separate|specific|designated|individual|of)\b)[\w-]+", re.I)
_ACTION = (r"(?:open|enter|click|select|choose|go|fill|review|submit|save|sign|send|"
           r"upload|download|attach|check|confirm|switch|return|log|close|copy|verify|"
           r"update|approve|test|create|record|delete|add|complete|find|share|read|edit)")
_MORE_ACTION = re.compile(r"\b(?:and|then|and then)\s+(?:please\s+)?" + _ACTION + r"\b", re.I)
_START = re.compile(r"^(?:please\s+|(?:could|can|would) you (?:please )?)?" + _ACTION + r"\b", re.I)
_STOP = set("""the an a to of on from by at with for if else so but or any in and when as that this
    these those it they is was have has do were are be been your our you its i my we me them their
    will would could can should must may shall would please then there what how why who which all
    each every into about after before up out also not just""".split())


def _hint(rule, suggestion, start, end, kind="review"):
    return {"rule": rule, "kind": kind, "suggestion": suggestion, "span": [start, end]}


def local_hints(words, profile):
    """Return hints on one sentence. All positions refer to the full input."""
    start, end = words[0].start(), words[-1].end()
    text = words[0].string[start:end]

    def mark(code, message, match):
        return _hint(code, message, start + match.start(), start + match.end())

    for regex, alt, code in _PHRASES:
        for m in regex.finditer(text):
            yield mark(code, f'Consider “{alt}” if it keeps the meaning. Match the original tense.', m)

    if m := _SCOPE.search(text):
        yield mark("assignment_scope", "Does everyone use the same item, an assigned item, or any one item? "
                   "State which applies.", m)
    # Count an additional command only when the first one is plausible too.
    command = _START.search(text)
    if not command and re.match(r"^(?:if|when|once|after|before)\b", text, re.I) and "," in text:
        command = _START.search(text.split(",", 1)[1].lstrip())
    # Hide quoted button labels while retaining offsets in the original string.
    commands = re.sub(r'“[^”]*”|"[^"]*"', lambda match: " " * len(match[0]),
                      words[0].string[start:words[-1].end()+1])
    if command and (m := _MORE_ACTION.search(commands)):
        yield mark("multiple_actions", "Consider one step for each action. Keep simultaneous actions together.", m)
    elif len(re.findall(r"\b(?:because|whereas|although)\b|,\s+(?:and|but|so|yet)\b|;", text, re.I)) >= 2:
        yield _hint("several_clauses", "Would a sentence break make the reason or result easier to follow?", start, end)

    if profile == "procedure":
        if command and (m := re.search(r"\b(?:only )?if\b.+$", text, re.I)) and m.start() > 0:
            if not re.search(r"\b(?:check|confirm|verify|see|find out)\s+$", text[:m.start()], re.I):
                yield mark("condition_order", "If this limits when the step applies, put the condition first. "
                           "Preserve any ‘only if’ restriction.", m)
        if m := re.match(r"^(?:the (?:user|tester|reader)|you) (?:should|must|need to|will need to)\b", text, re.I):
            yield mark("command", "For a step, consider starting with the action verb. Keep mandatory policy language intact.", m)


def term_in(term, words, first=None):
    """Compare word sequences ignoring punctuation and case."""
    needle = [w[0].casefold() for group in tokenize(term) for w in group]
    if not needle:
        raise ValueError("A context phrase needs at least one word.")
    haystack = [w[0].casefold() for w in words]
    stop = len(haystack) if first is None else min(first, len(haystack))
    return any(haystack[i:i+len(needle)] == needle for i in range(stop))


def flow_hint(previous, current):
    def content(sentence):
        return [w[0].casefold() for w in sentence if w[0].casefold() not in _STOP]

    # A demonstrative plus a noun is an explicit way to refer back to a concept.
    if current[0][0].casefold() in {"this", "that", "these", "those"}:
        return None
    left, right = content(previous)[-5:], content(current)[:5]
    if len(left) >= 2 and len(right) >= 2 and set(left).isdisjoint(right):
        return _hint("flow", "No repeated content word connects these sentences near the break. "
                     "If the link is unclear, name the shared topic. A synonym may already do this.",
                     current[0].start(), current[min(4, len(current)-1)].end())


def contains_literal(text, phrase):
    """Match verbatim text at word boundaries, avoiding 'must' inside 'mustard'."""
    left = r"(?<!\w)" if re.match(r"\w", phrase[0]) else ""
    right = r"(?!\w)" if re.match(r"\w", phrase[-1]) else ""
    if phrase[0].isdigit():
        left += r"(?<!\d[.,])"
    if phrase[-1].isdigit():
        right += r"(?![.,]\d)"
    return bool(re.search(left + re.escape(phrase) + right, text))


_WATCH = {
    "numbers": re.compile(r"(?<!\w)(?:[A-Za-z]+[-_]?)?[+$£€-]?\d+(?:[.,:/-]\d+)*(?:%|[a-z]+)?\b%?", re.I),
    "time_words": re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|"
                             r"today|yesterday|noon|midnight|tonight|january|february|march|april|june|"
                             r"july|august|september|october|november|december|may(?=\s+\d)|[ap]\.m)\b"
                             r"|(?<=\d)\s*[ap]m\b", re.I),
    "modals": re.compile(r"\b(?:must|shall|may(?!\s+\d)|might|should|could|would|can|will|required|optional|"
                         r"ought to|needs? to|has to|have to|cannot|"
                         r"(?:must|sha|might|should|could|would|ca|wo)n['’]t)\b", re.I),
    "negation": re.compile(r"\b(?:not|no|never|without|cannot|neither|nor|unless|except)\b|n['’]t\b", re.I),
    "limits": re.compile(r"\b(?:before|after|within|by|until|at least|at most|only|all|each|every|any)\b", re.I),
}


def changes(original, text):
    """Report surface changes, never claim two drafts have equivalent meaning."""
    differences = {}
    for label, regex in _WATCH.items():
        def bag(s):
            return Counter(m[0].strip().casefold() for m in regex.finditer(s))
        old, new = bag(original), bag(text)
        if old != new:
            differences[label] = {"removed": sorted((old - new).elements()), "added": sorted((new - old).elements())}
    return differences
