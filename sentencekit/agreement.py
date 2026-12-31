"""A narrow agreement check for two predicates with a shared subject."""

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


def agreement_hints(words: list[re.Match[str]]):
    """Suggest a singular verb only when the first predicate supports that reading."""
    if not words:
        return
    source = words[0].string
    start, end = words[0].start(), words[-1].end()
    if any(q.start() < end and q.end() > start for q in _QUOTED.finditer(source)):
        return
    for match in _PAIR.finditer(source[start:end]):
        replacement = _SINGULAR[match["second"].lower()]
        yield {
            "rule": "subject_verb_agreement",
            "kind": "review",
            "span": [start + match.start("second"), start + match.end("second")],
            "suggestion": f'If “{match["subject"]}” is the subject of both verbs, '
                          f'use “{replacement}” to agree with it.',
        }
