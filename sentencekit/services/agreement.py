"""Agreement across short subject phrases and coordinated predicates."""

import re

from .clauses import (
    BOUNDARIES,
    DETERMINERS,
    PREPOSITIONS,
    RELATIVE,
    SUBJECTS,
    Clause,
    NounPhrase,
)
from .frames import starts_time_phrase
from .inflection import BASE_VERBS, MODALS, THIRD_BASES, inflected_base, verb_form
from .morphology import agreement_form, finite, noun_number
from .syntax import OBJECT_PRONOUNS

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

_AUXILIARIES = set(MODALS) | set("is are was were am do did does have had has be been being".split())
_PARTICLES = set("up down back out off away home here there".split())


def likely_plural_subject(subject):
    """Use a supplied subject boundary, never the tail of a prepositional phrase."""
    words = subject.split()
    if not 2 <= len(words) <= 4 or words[0].lower() not in {"the", "our", "your", "my", "these", "those"}:
        return False
    if any(word.lower() in {"in", "at", "from", "of", "with", "near", "on", "for", "to", "and", "or"}
           or not word.isalpha() for word in words[1:]):
        return False
    return words[-1].islower() and noun_number(words[-1]) == "plural"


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


def _review(subject, span, replacement, *, tentative=False, number=None, modifier=False, multiple=False):
    scope = f"{number} subject" if number else "subject of both verbs"
    if multiple:
        scope = "subject of these verbs"
    suggestion = f'If “{subject}” is the {scope}, use “{replacement}”' + ("." if number else " to agree with it.")
    if modifier:
        suggestion += " The intervening phrase does not change the subject’s number."
    return {
        "rule": "subject_verb_agreement",
        "kind": "observation" if tentative else "review",
        "span": span,
        "suggestion": suggestion,
    }


def _partitive(clause):
    """The quantifier controls agreement, even with an intervening plural noun."""
    w = clause.words
    i = clause.skip_adverbs(clause.main_start())
    if w[i:i+2] == ("every", "one"):
        i += 1
    if i+3 >= len(w) or w[i] not in {"one", "each", "both"} or w[i+1] != "of":
        return
    head = w[i]
    first = i+2
    if w[first] in {"us", "them", "you"}:
        end = first+1
    else:
        # Stop before a second subject, as in "one of the games children play".
        for end in range(first+2, min(first+5, len(w)-1)+1):
            phrase = clause.noun(first, end)
            if not phrase:
                return
            if phrase.number == "plural":
                break
        else:
            return
    j = clause.skip_adverbs(end)
    if j >= len(w) or not finite(w[j]) or w[j] in MODALS:
        return
    # "One of you do the dishes" may be an instruction.
    if w[first] == "you" and w[j] in BASE_VERBS:
        return
    if (j+1 < len(w) and w[j].isalpha() and w[j] not in _AUXILIARIES
            and (finite(w[j+1]) or w[j+1] in RELATIVE)):
        return
    number = "plural" if head == "both" else "singular"
    if replacement := agreement_form(number, w[j]):
        begin = i-1 if i and w[i-1] == "every" else i
        subject = clause.text(begin, i+1)
        yield _review(subject, clause.span(j), replacement, number=number, modifier=True)


def _first_predicate(clause, start, end):
    """Find the subject and its finite verb. Abstain on two plausible boundaries."""
    w = clause.words
    if w[start] in SUBJECTS:
        head = w[start]
        phrase = NounPhrase(clause.text(start), head, "singular" if head in {"it", "he", "she"} else "plural")
        return phrase, clause.skip_adverbs(start+1)
    for j in range(start+2, min(start+6, end)):
        phrase = clause.noun(start, j)
        if not phrase:
            return
        i = clause.skip_adverbs(j)
        if i >= end or w[i] in _AUXILIARIES | RELATIVE | PREPOSITIONS | SUBJECTS:
            return
        if finite(w[i]):
            if i+1 < end and w[i] in THIRD_BASES and finite(w[i+1]):
                return
            return phrase, i
        # An unknown action after an explicit plural subject is weak evidence.
        if phrase.number == "plural" and w[i].isalpha() and not w[i].endswith(("s", "ed", "ing")):
            return phrase, i


def _object_evidence(tail):
    """Distinguish a second action from a noun list or a time expression."""
    if not tail or starts_time_phrase(" ".join(tail[:3])):
        return None
    if tail[0] in OBJECT_PRONOUNS:
        return "object"
    if tail[0] in DETERMINERS and len(tail) > 1:
        if len(tail) > 2 and finite(tail[2]):  # "plans the committee approved"
            return None
        return "object"
    if tail[0] in _PARTICLES and (len(tail) == 1 or tail[1] in PREPOSITIONS):
        return "particle"
    if len(tail) > 1 and tail[0].isalpha() and tail[0] not in PREPOSITIONS and tail[1] in PREPOSITIONS:
        return "possible"


def _coordinated(clause):
    w = clause.words
    ranges = clause.predicate_ranges()
    if len(ranges) < 2:
        return
    start, end = ranges[0]
    first = _first_predicate(clause, start, end)
    if not first:
        return
    subject, index = first
    if not subject.number or index >= end or w[index] in _AUXILIARIES or not w[index].isalpha():
        return
    verb = w[index]
    if agreement_form(subject.number, verb) or (subject.number == "singular" and verb not in THIRD_BASES):
        return
    # Infinitives and embedded clauses may have their own subject or scope.
    stop = RELATIVE | (SUBJECTS - {"it"}) | BOUNDARIES | _AUXILIARIES | {"to", "\0"}
    if end-index > 7 or stop.intersection(w[index+1:end]):
        return
    for pos, (start, end) in enumerate(ranges[1:], 1):
        j = clause.skip_adverbs(start)
        if j >= end or w[j] in DETERMINERS | SUBJECTS | _AUXILIARIES | PREPOSITIONS:
            return
        action = w[j]
        tail = w[j+1:end]
        if not action.isalpha() or "\0" in tail:
            return
        evidence = _object_evidence(tail)
        if replacement := agreement_form(subject.number, action):
            if not evidence or (evidence == "possible" and subject.number == "singular"):
                return
            yield _review(subject.text, clause.span(j), replacement,
                          tentative=not finite(verb) or evidence == "possible", multiple=len(ranges) > 2)
        elif not finite(action):
            # Two parallel finite verbs and a third explicit object can justify a question.
            if (pos >= 2 and verb in THIRD_BASES and evidence == "object"
                    and not action.endswith(("s", "ed", "ing")) and len(action) > 1):
                yield _review(subject.text, clause.span(j), verb_form(action, False), tentative=True, multiple=True)
            return
        if stop.intersection(tail):
            return


def agreement_hints(clause: Clause):
    surface, start = clause.surface, clause.start
    yield from _modal_hint(surface, start)
    if (match := _PLURAL_SUBJECT.match(surface)) and match["head"].islower():
        if noun_number(match["head"]) == "plural":
            replacement = agreement_form("plural", match["verb"].lower())
            yield _review(match["head"], [start + p for p in match.span("verb")], replacement,
                          number="plural", modifier=bool(match["modifier"]))
    yield from _partitive(clause)
    # This also handles a second subject introduced after a conjunction.
    for match in _PAIR.finditer(surface):
        # An inverted question can introduce its own subject after “but”.
        if re.match(r"\s+(?:i|we|you|he|she|they)\b", surface[match.end():], re.I):
            continue
        if replacement := agreement_form("singular", match["second"].lower()):
            yield _review(match["subject"], [start + p for p in match.span("second")], replacement)
    yield from _coordinated(clause)
