"""Evidence-based review of short reasons and abstract claims. Never infer intent."""

import re

from .inflection import BASE_VERBS, MODALS, inflected_base

# Compare small clauses, retaining concrete nouns, actors, quantities and negation.
# Only strip grammar shared by common active, passive and necessity constructions.
_FUNCTION = set("""a an the i we you it this that is am are was were be been being have has had
                   need needs needed to do does did please should must""".split())
_NEGATIVE = re.compile(r"\b(?:not|never|cannot)\b|n['’]t\b", re.I)
_GENERIC = re.compile(r"(?:it|this|that) (?:is|was) (?:very )?(?:important|necessary|essential|needed|required)$")
_ABSTRACT = (r"(?:driv(?:e[sd]?|ing)|drove|deliver(?:s|ed|ing)?|creat(?:e[sd]?|ing)|"
             r"generat(?:e[sd]?|ing)|unlock(?:s|ed|ing)?|achiev(?:e[sd]?|ing)) "
             r"(?:(?:meaningful|positive|real|lasting|measurable|greater|significant|business|tangible) ){0,2}"
             r"(?:value|impact|change|outcomes?|results?|success|growth|benefits?)")
_EMPTY_GOAL = re.compile(rf"\b{_ABSTRACT} (?:to|and) {_ABSTRACT}$", re.I)
_EMPTY_TASK = re.compile(
    r"^(?:(?:can|could|will|would) you |let['’]s )?(?:please )?"
    r"(?:drive|deliver|improve|enable|support|advance|accelerate|foster|enhance|achieve) "
    r"(?:(?:strategic|cross-functional|meaningful|transformative|operational|organizational|business) )?"
    r"(?:transformation|alignment|synergy|value|impact|results|excellence|outcomes|innovation|collaboration)$", re.I)
_ACTOR = re.compile(r"^(i|we|you|he|she|they)\b")


def _content(clause):
    terms = []
    for token in clause.split():
        if token in _FUNCTION or token in MODALS:
            continue
        base = inflected_base(token) or token
        # Match only derivations whose root is a supported verb.
        if base.endswith("ment") and base[:-4] in BASE_VERBS:
            base = base[:-4]
        terms.append(base)
    return sorted(terms)


def _repeats_claim(point, reason):
    if not all(re.fullmatch(r"[a-z0-9'’ -]+", part) for part in (point, reason)):
        return False
    if len(point.split()) > 14 or len(reason.split()) > 14:
        return False
    if point == reason:
        return True
    actor, other = _ACTOR.match(point), _ACTOR.match(reason)
    if actor and other and actor[1] != other[1]:
        return False
    # Mere shared words are weak evidence. Require the same action, no new
    # content, and a repeated obligation, request, or passive restatement.
    if not re.search(r"\b(?:needs?|should|must|recommend|please|required|necessary)\b", point + " " + reason):
        return False
    # In a recommendation the matrix verb and its subject wrap the claim.
    point = point.removeprefix("i recommend that ")
    left = _content(point)
    return bool(BASE_VERBS.intersection(left)) and left == _content(reason)


def clarity_hints(words, surface):
    """Give review prompts with offsets into the draft, never automatic rewrites."""
    start = words[0].start()

    def hint(rule, prompt, offset):
        return {"rule": rule, "kind": "review", "suggestion": prompt,
                "span": [start + offset, words[-1].end()]}

    if match := _EMPTY_GOAL.search(surface):
        yield hint("vague_benefit", "What specific change will someone observe? Name the result.", match.start())
    elif _EMPTY_TASK.fullmatch(surface):
        yield hint("vague_task", "Which specific action should the reader take, and what would count as done?", 0)
    because = re.search(r"\s+because\s+", surface, re.I)
    if not because or "\0" in surface or re.search(r"\bbecause\b", surface[because.end():], re.I):
        return
    point, reason = (s.strip().lower() for s in (surface[:because.start()], surface[because.end():]))
    if _NEGATIVE.search(point) and "," not in point:
        yield hint("negation_scope", "Is the action negated, or is the reason disputed? "
                   "If the reason explains the negative action, put the reason first.", 0)
    if _repeats_claim(point, reason):
        yield hint("circular_reason", "The reason appears to repeat the claim. What fact explains it?", because.end())
    elif _GENERIC.fullmatch(reason):
        yield hint("vague_reason", "What makes this necessary? Give a cause or consequence.", because.end())
