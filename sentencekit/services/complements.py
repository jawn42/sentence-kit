"""Recognize local verb complements, keeping uncertain noun boundaries advisory."""

import re

from .frames import starts_time_phrase
from .inflection import (
    BASE_VERBS,
    FINITE_FORMS,
    THIRD_BASES,
    inflected_base,
    past_participle,
    progressive_form,
    verb_forms,
)
from .morphology import noun_number
from .roles import PEOPLE, role_number
from .syntax import OBJECT_PRONOUNS

_BARE = ("base form", str)
_TO = ("to-infinitive", "to {}".format)
_PATTERNS = {"let": _BARE, "make": _BARE, "ask": _TO, "allow": _TO, "avoid": ("-ing form", progressive_form)}
_HEADS = {form: verb for verb in _PATTERNS for form in verb_forms(verb, progressive=True)}
_OBJECT = OBJECT_PRONOUNS | set("a an the my your our his their its these those".split())
_POSSIBLE_RELATIVE = re.compile(r"\b(?:what|which|that)\b|\w\s+(?:i|you|we|he|she|it|they)\s+$", re.I)
_REPORTED = re.compile(r"\b(?:think|thought|know|knew|say|said|believe|believed)\s+that\s+\w+\s+$", re.I)
_STANDALONE = {"go", "come", "stay", "wait", "arrive", "be"}


def _actions(clause, i, head):
    """Yield possible action starts and the object noun, if one was inferred."""
    w = clause.words
    if head == "avoid":
        yield i + 1, None
    elif w[i+1] in OBJECT_PRONOUNS:
        yield i + 2, None
    else:
        if noun_number(w[i+1]) == "plural":
            yield i + 2, w[i+1]
        for end in range(i+3, min(i+6, len(w))):
            if noun := clause.noun(i+1, end):
                yield end, noun.head


def _evidence(head, noun, obj, word, base, to, tail):
    """Require an action where a word could also name an object, time or state."""
    following = tail[0] if tail else ""
    direct = following in _OBJECT and not starts_time_phrase(" ".join(tail[:3]))
    if noun:
        # A purpose or destination can follow a thing (“made signs to guide visitors”).
        person = noun in PEOPLE or role_number(noun)
        if head in {"make", "let"} and not person:
            return False
        if base in {"access", "leave", "work", "time"} and not direct:
            return False
        return (direct or base in _STANDALONE or
                head == "allow" and person and following.isalpha() and noun_number(following) == "plural")
    if to:
        return not (head == "make" and obj in {"it", "them"})
    # “Made her plans the priority” has a possessive determiner and a plural noun.
    if head == "make" and obj == "her" and word in THIRD_BASES and direct:
        return False
    if direct or (word in FINITE_FORMS and word not in THIRD_BASES and word != past_participle(base)):
        return True
    if head == "let":
        return obj != "her"  # “let her plants dry”
    return head != "avoid" and base in _STANDALONE and (word == base or word in THIRD_BASES)


def complement_hints(clause):
    """Use the original offsets for both a suggested action and its governing phrase."""
    w = clause.words
    for i, governor in enumerate(w[:-1]):
        head = _HEADS.get(governor)
        if not head:
            continue
        label, realize = _PATTERNS[head]
        for start, noun in _actions(clause, i, head):
            if start >= len(w):
                continue
            to = w[start] == "to"
            pos = start + int(to)
            if pos >= len(w) or not w[pos].isalpha():
                continue
            word = w[pos]
            base = word if word in BASE_VERBS else inflected_base(word)
            # A productive prefix is supporting evidence only. Keep it out of generation's lexicon.
            if not base and to and head == "let" and pos+1 < len(w) and w[pos+1] in _OBJECT and any(
                    word.startswith(p) and word[len(p):] in BASE_VERBS for p in ("un", "re", "dis", "mis", "over")):
                base = word
            if not base:
                continue
            expected = realize(base)
            actual = " ".join(w[start:pos+1])
            if expected == actual:
                break
            begin = clause.span(i)[0] - clause.start
            if (to and head in {"make", "avoid"} and _POSSIBLE_RELATIVE.search(clause.surface, 0, begin)
                    and not _REPORTED.search(clause.surface, 0, begin)):
                continue
            if not _evidence(head, noun, w[i+1], word, base, to, w[pos+1:pos+4]):
                continue
            span = clause.span(start, pos+1)
            cue = clause.surface[begin:span[0]-clause.start].strip()
            advisory = noun is not None or base not in BASE_VERBS
            suggestion = (f'If “{cue}” introduces an action, change “{actual}” to “{expected}”.' if advisory else
                          f'After “{cue}”, use the {label} “{expected}” for the action.')
            yield {"rule": "verb_complement", "kind": "observation" if advisory else "review",
                   "span": span, "suggestion": suggestion}
            break
