"""Narrow checks for modal questions, plural subjects and shared predicates."""

import re

from .inflection import BASE_VERBS, CONTRACTIONS, MODALS, inflected_base

_MODAL = re.compile(
    rf"^(?P<modal>{'|'.join(MODALS)})\s+(?P<subject>you|we|i|he|she|it|they)\s+"
    r"(?:please\s+)?(?:not\s+)?(?P<verb>(?P<to>to\s+)?(?P<word>[a-z]+))(?=\s|$)", re.I,
)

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
_SINGULAR = {"have": "has", "are": "is", "do": "does"}
_PLURAL = {"is": "are", "was": "were", "has": "have", "does": "do"}

# Anchor the head at the start of the sentence. Require a short noun phrase
# after the preposition, so "to" introducing an infinitive cannot start one.
_PLURAL_SUBJECT = re.compile(
    r"^(?:the|my|our|your|their|his|her|its|these|those|both|many|several|few)\s+"
    r"(?:[a-z-]+['’]s\s+)?(?:(?:new|old|other|remaining|missing|spare)\s+)?"
    r"(?P<head>[a-z-]{2,}s)\s+"
    r"(?P<modifier>(?:of|to|in|on|from|for|with|under|near|at|by|inside|outside)\s+"
    r"(?:(?:the|a|an|my|our|your|their|his|her|its|this|that|these|those)\s+|[a-z-]+['’]s\s+)"
    r"(?:[a-z-]+['’]s\s+)?(?:[a-z-]+\s+)?"
    r"(?!(?:that|who|which|he|she|it|they|i|we|you|and|or)\b)[a-z-]+\s+)?"
    r"(?P<verb>(?P<aux>is|was|has|does)(?P<negative>n['’]t)?)\b", re.I,
)
# A final s is weak evidence with mass nouns and invariant forms. Proper names
# and common singular endings are also outside this check.
_AMBIGUOUS = {"news", "series", "species", "means", "headquarters", "crossroads",
              "lens", "measles", "diabetes", "aids", "premises", "corps", "chaos",
              "cosmos", "ethos", "pathos", "blues", "rabies", "mumps", "molasses"}


def _plural_ending(head):
    return (head.islower() and head.endswith("s") and head not in _AMBIGUOUS
            and not head.endswith(("ss", "us", "is", "as", "ics")))


def likely_plural_subject(subject):
    """Use a supplied subject boundary, never the tail of a prepositional phrase."""
    words = subject.split()
    if not 2 <= len(words) <= 4 or words[0].lower() not in {"the", "our", "your", "my", "these", "those"}:
        return False
    if any(word.lower() in {"in", "at", "from", "of", "with", "near", "on", "for", "to", "and", "or"}
           or not word.isalpha() for word in words[1:]):
        return False
    return _plural_ending(words[-1])


def _modal_hint(surface, start):
    match = _MODAL.match(surface)
    if not match:
        return
    word = match["word"]
    base = word if match["to"] and word in BASE_VERBS else inflected_base(word)
    if not base:
        return
    # In "Can you cooks help?", "cooks" can name the people being addressed.
    if match["subject"].lower() in {"we", "you"} and match["verb"].endswith("s"):
        following = re.match(r"\s+(?:please\s+)?([a-z]+)\b", surface[match.end():], re.I)
        if following and following[1].lower() in BASE_VERBS:
            return
    yield {
        "rule": "modal_verb_form",
        "kind": "review",
        "span": [start + pos for pos in match.span("verb")],
        "suggestion": f'Use the base form “{base}” with the modal “{match["modal"]}”.',
    }


def agreement_hints(words: list[re.Match[str]], surface):
    """Quote only the verb for review. Leave ambiguous subjects alone."""
    if not words:
        return
    start = words[0].start()
    yield from _modal_hint(surface, start)
    match = _PLURAL_SUBJECT.match(surface)
    if match:
        head = match["head"]
        if _plural_ending(head):
            replacement = _PLURAL[match["aux"].lower()]
            if match["negative"]:
                replacement = CONTRACTIONS[replacement + " not"].replace("'", match["negative"][1])
            suggestion = f'If “{head}” is the plural subject, use “{replacement}”.'
            if match["modifier"]:
                suggestion += " The intervening phrase does not change the subject’s number."
            yield {
                "rule": "subject_verb_agreement",
                "kind": "review",
                "span": [start + pos for pos in match.span("verb")],
                "suggestion": suggestion,
            }
    for match in _PAIR.finditer(surface):
        replacement = _SINGULAR[match["second"].lower()]
        yield {
            "rule": "subject_verb_agreement",
            "kind": "review",
            "span": [start + match.start("second"), start + match.end("second")],
            "suggestion": f'If “{match["subject"]}” is the subject of both verbs, '
                          f'use “{replacement}” to agree with it.',
        }
