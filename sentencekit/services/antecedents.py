"""Find two competing noun phrases without deciding which one the writer meant."""

import re

from .clauses import BOUNDARIES, PREPOSITIONS, SUBJECTS, SUBORDINATORS, noun_phrase
from .inflection import MODALS, inflected_base, regular_plural
from .morphology import finite
from .roles import role_number

_ARTICLE = r"(?:the|an?|this|that|my|your|his|her|our|their)"
_PHRASE = rf"{_ARTICLE} (?:[a-z-]+ ){{0,2}}?[a-z-]+"
EXPLETIVE = re.compile(
    r"^it (?:(?:rain|snow|thunder)(?:s|ed)\b|(?:takes|took) (?:\w+ ){0,3}(?:time|seconds?|minutes?|hours?|days?)\b|"
    r"(?:is|was|seems|has been|had been|will be) (?:\w+ )?(?:to|that|raining|snowing|late|early|time|"
    r"noon|midnight|\d+(?::\d+| [ap]\.?m))\b)", re.I)

_SPATIAL = (r"beside|near|next to|alongside|above|below|behind|under|inside|outside|"
            r"in front of|across from|opposite|against|beneath")
# Two described objects, either side by side or explicitly compared.
_PAIR = re.compile(rf"\b(?P<verb>[a-z-]+) (?P<left>{_PHRASE}) "
                   rf"(?P<relation>{_SPATIAL}|with|to|and) (?P<right>{_PHRASE})$")
_LOCATION = re.compile(rf"^(?P<left>{_PHRASE}) (?:is|was|sits?|sat|stands?|stood|rests?|rested|"
                       rf"lies|lay|hangs?|hung|leans?|[a-z-]+ed|was [a-z-]+ed) (?:{_SPATIAL}) (?P<right>{_PHRASE})$")
_COMPARATIVE = re.compile(rf"^(?P<left>{_PHRASE}) (?:is|was|seems|appears|looks|feels|sounds|costs|weighs) "
                          rf"(?:[a-z]+er|(?:more|less)(?: [a-z-]+)?) than (?P<right>{_PHRASE})$")
_COMPARE = set("compare contrast weigh match pair check measure test review inspect examine hold try".split())

# The second participant can also be a recipient followed by the thing transferred.
_INTERACTION = re.compile(
    rf"^(?P<left>{_ARTICLE} (?:[a-z-]+ )??[a-z-]+) (?P<verb>[a-z-]+)(?: (?P<prep>to|with))? "
    rf"(?P<right>{_ARTICLE} (?:[a-z-]+ )??[a-z-]+)(?: (?P<item>{_PHRASE}))?"
    rf"(?: (?:at|after|before|during|on|in|for|about) (?:{_ARTICLE} )?[a-z-]+)?$")
_TRANSFER = set("lend tell give send show teach pay offer hand".split())
_INTERACT = _TRANSFER | set("""call ask meet help invite contact join thank greet notify hire inform
    interview visit hug praise rescue accompany assist phone follow welcome""".split())
_GROUPS = set("class staff team board office agency state family audience group crowd committee".split())


def _singular(phrase):
    noun = noun_phrase(phrase.split())
    return noun is not None and noun.number == "singular"


def distinct_descriptions(noun, other):
    """Recognize two explicit labels. A bare head or an article alone cannot disambiguate."""
    a, b = (phrase.strip().lower() for phrase in (noun, other))
    if not all(re.fullmatch(_PHRASE, p) and _singular(p) for p in (a, b)):
        return False
    left, right = a.split(), b.split()
    first, second = set(left[1:-1]), set(right[1:-1])
    return left[-1] == right[-1] != "one" and bool(first - second and second - first)


def _objects(prior, items):
    compared = False
    coordinated = False
    match = _LOCATION.fullmatch(prior) or _COMPARATIVE.fullmatch(prior)
    if not match:
        match = _PAIR.search(prior)
        if not match:
            return
        # 'Replaced the old ... with a new one' generally selects one topic.
        verb = inflected_base(match["verb"]) or match["verb"]
        compared = verb in _COMPARE
        if match["relation"] in {"with", "to"} and not compared:
            return
        coordinated = match["relation"] == "and" and not compared
    left, right = match["left"], match["right"]
    a, b = left.split(), right.split()
    if b[-1] == "one":
        right = " ".join([*b[:-1], a[-1]])
    if distinct_descriptions(left, right):
        # An implied head in a spatial description is weaker than an explicit comparison.
        implied = b[-1] == "one" and not compared and match.re is not _COMPARATIVE
        return left, right, "observation" if coordinated or implied else "review"
    if (not coordinated and a[-1] != b[-1] and b[-1] != "one"
            and _singular(left) and _singular(right)):
        return left, right, "observation"
    # A contrast in number can rule out one of two otherwise similar items.
    for single, plural in ((left, right), (right, left)):
        head = single.split()[-1]
        if (_singular(single) and head in items and regular_plural(head) == plural.split()[-1]
                and noun_phrase(plural.split())):
            return single, None, None


def _participants(prior, items):
    match = _INTERACTION.fullmatch(prior)
    if not match:
        return
    verb = inflected_base(match["verb"]) or match["verb"]
    if match["prep"]:
        if verb not in {"speak", "talk", "meet", "wave"}:
            return
    elif verb not in _INTERACT or (match["item"] and verb not in _TRANSFER):
        return
    left, right = match["left"], match["right"]
    if not (_singular(left) and _singular(right)) or left.split()[1:] == right.split()[1:]:
        return
    heads = [phrase.split()[-1] for phrase in (left, right)]
    if any(h in items or h in _GROUPS for h in heads):
        return
    # An unfamiliar noun can name a place or organization. Never infer gender.
    known = all(role_number(h) == "singular" and h not in {"client", "vendor", "sponsor"} for h in heads)
    return left, right, "review" if known else "observation"


def _sources(clause, i, prior):
    """Try the clause before a local boundary, or one adjacent sentence."""
    w = clause.words
    if i == 0 or (i <= 4 and w[0] in SUBJECTS and not BOUNDARIES.intersection(w[:i])):
        yield " ".join(prior.lower().split()), False
        return
    for cut in reversed(clause.boundaries):
        if cut >= i:
            continue
        if i-cut > 8 or w[cut] == ";":
            break
        start = int(w[0] in SUBORDINATORS)
        end = cut - int(cut > 0 and w[cut-1] == ",")
        yield " ".join(w[start:end]), True


def paired_reference(prior, clause, items):
    """Report one pair. Only adjacent, strongly supported subject pairs can block."""
    w = clause.words
    if len(w) > 64:
        return
    for i, ref in enumerate(w):
        if ref not in {"it", "he", "she"}:
            continue
        before = w[i-1] if i else ""
        j = clause.skip_adverbs(i+1)
        subject = (not i or before in BOUNDARIES) and j < len(w) and (
            finite(w[j]) or w[j] in MODALS or w[j].endswith(("s", "ed")))
        obj = (ref == "it" and i and (finite(before) or before == "of" or before.endswith(("ing", "ed")))
               and (i+1 == len(w) or w[i+1] in PREPOSITIONS))
        if not (subject or obj) or EXPLETIVE.search(" ".join(w[i:])):
            continue
        for source, local in _sources(clause, i, prior):
            if not source or len(source) > 240 or "\0" in source:
                continue
            pair = _objects(source, items) if ref == "it" else _participants(source, items)
            if not pair:
                continue
            left, right, kind = pair
            if not right:
                if not local and i == 0:
                    return None, {"pronoun": clause.surface[:len(ref)], "likely_antecedent": left}
                continue
            role = "subject" if subject else "item"
            hint = {"rule": "reference", "kind": "observation" if local or i else kind,
                    "span": clause.span(i), "candidates": [left, right], "same_sentence": local,
                    "suggestion": f"Does “{ref}” refer to “{left}” or “{right}”? Name the intended {role} if unclear."}
            return hint, None
