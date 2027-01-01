"""Optional evidence about transitions. Missing overlap cannot establish incoherence."""

from .inflection import BASE_VERBS, FINITE_FORMS, MODALS, inflected_base, regular_plural
from .readability import tokenize

_DETERMINERS = set("a an the this that these those my your our their its his her each every both".split())
_SKIP = _DETERMINERS | set(MODALS) | set("""
    to of on from by at with for if else so but or any in and when as then because while
    i me we us you it they them he him she is was have has had do does did were are be been being
    shall please there what how why who which all into about after before up out also not just
    than over under through again more most only next however therefore now first last finally still same too very
""".split())


def glossary(groups):
    """Index caller-supplied aliases once per passage, including multiword terms."""
    index = {}
    for key, names in enumerate(groups):
        for name in names:
            words = tuple(w[0].casefold() for sentence in tokenize(name) for w in sentence)
            if words:
                index.setdefault(words[0], []).append((words, key))
    return index


def _aliases(words, index):
    return {key for i, word in enumerate(words) for term, key in index.get(word, ())
            if words[i:i + len(term)] == term}


def _topics(words):
    """Require a plausible noun use on at least one side of a match.

    'The weather report' can match 'the report' even if 'report' is also
    a known verb. A predicate like 'sells' alone does not connect two subjects.
    """
    candidates, likely = set(), set()
    for i, word in enumerate(words):
        if word in _SKIP or not any(c.isalpha() for c in word):
            continue
        forms = {word.removesuffix("'s").removesuffix("’s")}
        if len(word) >= 3 and word.isalpha():
            forms.add(regular_plural(word))
        candidates.update(forms)
        if (i and words[i - 1] in _DETERMINERS) or not (word in BASE_VERBS or inflected_base(word)):
            likely.update(forms)
    return candidates, likely


def _introduces_topic(words):
    """Only raise a possible shift for a recognizable new noun subject.

    Commands, pronouns and introductory phrases often continue a thought
    without repeating words. Absence of overlap alone is too weak a cue.
    """
    # A verb followed by an object pronoun can also carry the topic forward.
    # This only silences weak flow advice. It never resolves the reference.
    for i in range(1, len(words)):
        if words[i] in {"it", "them", "him", "her"} and (
            words[i - 1] in FINITE_FORMS or words[i - 1] in BASE_VERBS
        ):
            return False
    first, second = words[:2]
    if first in _DETERMINERS:
        return len(words) >= 3 and second not in _SKIP
    if first in _SKIP or first in BASE_VERBS:
        return False
    if second in _DETERMINERS:
        # An initial time expression can precede the subject ("Tomorrow the ...").
        return len(words) >= 4 and any(w in FINITE_FORMS or w in MODALS for w in words[3:6])
    return second in FINITE_FORMS or second in MODALS


def flow_observation(previous, current, number, aliases):
    """Compare adjacent statements within a line. Never infer a change of meaning."""
    source = current[0].string
    gap = source[previous[-1].end():current[0].start()]
    if "\n" in gap or "\r" in gap or min(len(previous), len(current)) < 2:
        return
    left, right = (tuple(w[0].casefold() for w in group) for group in (previous, current))
    if not _introduces_topic(right):
        return
    a, topics_a = _topics(left)
    b, topics_b = _topics(right)
    if not topics_a or not topics_b or topics_a & b or topics_b & a:
        return
    if aliases and _aliases(left, aliases) & _aliases(right, aliases):
        return
    start, end = current[0].start(), current[min(4, len(current) - 1)].end()
    return {
        "rule": "flow", "kind": "observation", "sentence": number, "previous_sentence": number - 1,
        "span": [start, end], "quote": source[start:end],
        "suggestion": "The subject may have changed. If the connection is unclear, name the link.",
    }
