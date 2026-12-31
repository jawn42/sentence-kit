"""Narrow English agreement checks for shared predicates and short modifiers."""

import re

# Start only at a sentence or coordination boundary. An embedded noun after
# “when” or “if” may not be the subject of the verb after “and”.
_PAIR = re.compile(
    r"(?:^|;\s*|\b(?:and|but)\s+)"
    r"(?:(?:sometimes|often(?:\s*times)?|usually|occasionally|then)\s+)?"
    r"(?P<subject>he|she|it|someone|everyone|anyone|nobody|"
    r"(?:a|an|the|each|every|one|this|my|our|your|their)\s+"
    r"(?:(?:new|first|next|last|other|second|only|main|team|project)\s+){0,2}"
    r"(?!(?:people|children|men|women|police|staff|team)\b)[a-z-]+(?<!s))\s+"
    r"(?P<first>joins|comes|goes|arrives|starts|begins|works|leaves|returns|"
    r"reviews|checks|opens|reads|writes|signs|sends|submits|approves|receives|"
    r"enters|logs|completes|handles|updates|runs|finishes|helps|takes|gets|has|is|does)"
    # Allow a particle, a short adverb or a simple object. Avoid infinitives
    # such as “needs to rest and have lunch” and clauses with another subject.
    r"(?:\s+(?:in|out|on|up|back|here|there|early|late|first|it|them|"
    r"(?:the|a|an|this|that|their|her|his|our|your)\s+[a-z-]+))?"
    r",?\s+(?:and|but)\s+(?:(?:also|then|still)\s+)?"
    r"(?P<second>have|are|do)\b", re.I,
)
_QUOTED = re.compile(r'''"[^"]*"|“[^”]*”|(?<!\w)'[^']*'(?!\w)|‘[^’]*’|`[^`]*`''')
_SINGULAR = {"have": "has", "are": "is", "do": "does"}
_PLURAL = {"is": "are", "was": "were", "has": "have", "does": "do"}

# Anchor the head at the start of the sentence. Require a short noun phrase
# after the preposition, so "to" introducing an infinitive cannot start one.
_INTERVENING = re.compile(
    r"^(?:the|my|our|your|their|his|her|its|these|those)\s+"
    r"(?:[a-z-]+['’]s\s+)?(?:(?:new|old|other|remaining|missing|spare)\s+)?"
    r"(?P<head>[a-z-]{2,}s)\s+"
    r"(?:of|to|in|on|from|for|with|under|near|at|by|inside|outside)\s+"
    r"(?:(?:the|a|an|my|our|your|their|his|her|its|this|that|these|those)\s+|[a-z-]+['’]s\s+)"
    r"(?:[a-z-]+['’]s\s+)?(?:[a-z-]+\s+)?"
    r"(?!(?:that|who|which|he|she|it|they|i|we|you|and|or)\b)[a-z-]+\s+"
    r"(?P<verb>is|was|has|does)\b", re.I,
)
# A final s is weak evidence with mass nouns and invariant forms. Proper names
# and common singular endings are also outside this check.
_AMBIGUOUS = {"news", "series", "species", "means", "headquarters", "crossroads",
              "lens", "measles", "diabetes", "aids", "premises", "corps"}


def agreement_hints(words: list[re.Match[str]]):
    """Quote only the verb for review. Leave ambiguous subjects alone."""
    if not words:
        return
    source = words[0].string
    start, end = words[0].start(), words[-1].end()
    if any(q.start() < end and q.end() > start for q in _QUOTED.finditer(source)):
        return
    match = _INTERVENING.match(source[start:end])
    if match:
        head = match["head"]
        if head.islower() and head not in _AMBIGUOUS and not head.endswith(("ss", "us", "is", "as", "ics")):
            replacement = _PLURAL[match["verb"].lower()]
            yield {
                "rule": "subject_verb_agreement",
                "kind": "review",
                "span": [start + pos for pos in match.span("verb")],
                "suggestion": f'If “{head}” is the plural subject, use “{replacement}”. '
                              "The intervening phrase does not change the subject’s number.",
            }
    for match in _PAIR.finditer(source[start:end]):
        replacement = _SINGULAR[match["second"].lower()]
        yield {
            "rule": "subject_verb_agreement",
            "kind": "review",
            "span": [start + match.start("second"), start + match.end("second")],
            "suggestion": f'If “{match["subject"]}” is the subject of both verbs, '
                          f'use “{replacement}” to agree with it.',
        }
