"""Compare inherited qualifiers when two short predicates are joined or split."""

import re
from collections import Counter
from dataclasses import dataclass

from .inflection import BASE_VERBS, verb_form
from .readability import tokenize

_ACTOR = re.compile(r"(?:[a-z-]+|(?:the|a|an|each|every|our|my|their|your|this|that) [a-z-]+(?: [a-z-]+)?)")
_FORCE = re.compile(
    r"(?:(?:must|shall|may|might|should|could|would|can|will|has to|have to|needs? to)(?: not)?|"
    r"cannot|never|(?:do|does|did) not|(?:do|does|did|must|should|could|would|ca|wo)n't) ")
_CONDITION = r"(?:only if|if|unless|when)(?: [\w'-]+){1,9}"
_FRONT = re.compile(rf"^({_CONDITION}), (.+)$")
_TAIL = re.compile(rf"^(.+?) ({_CONDITION})$")
_REPORT = re.compile(
    r"^((?:i|we) (?:read|heard|learned|was told|were told)|"
    r"(?:the [a-z-]+|they|she|he) (?:says?|said|reported|stated|confirmed)|"
    r"according to (?:the )?[a-z-]+,?) (?:that )?(.+)$")
_JOIN = re.compile(r",? (and|or) (?:then )?")
_NEGATIVE = ("not", "n't", "never")
_THIRD = {verb_form(base, False): base for base in BASE_VERBS - {"be"}}
_FINITE = set(_THIRD) | {verb_form(base, True) for base in BASE_VERBS - {"be"}} | {
    "am", "is", "are", "was", "were", "has", "had",
}


@dataclass(frozen=True)
class _Unit:
    condition: str
    report: str
    actor: str
    force: str
    predicate: str

    def action(self):
        # Match "she signs" with "she must sign" for review, never for equivalence.
        head, _, tail = self.predicate.partition(" ")
        return _THIRD.get(head, head), tail


def _predicate(part, inherit=None):
    """A known verb with an explicit short subject, or a bare action."""
    words = part.split()
    for cut in range(min(4, len(words))):
        actor = " ".join(words[:cut])
        if actor and (not _ACTOR.fullmatch(actor) or actor in {"the", "a", "an", "each", "every"}):
            continue
        body = " ".join(words[cut:])
        force = ""
        if m := _FORCE.match(body):
            force, body = m[0].strip(), body[m.end():]
        head = body.partition(" ")[0]
        if head in BASE_VERBS or (actor or inherit) and not force and head in _FINITE:
            if not actor and inherit:
                actor = inherit.actor
                if not force and head in BASE_VERBS:
                    force = inherit.force
            # Agreement repair is harmless only after the subject is resolved.
            if actor and force == "has to":
                force = "have to"
            return actor, force, body
    return None


def _parse(line):
    condition = report = ""
    if m := _FRONT.fullmatch(line):
        condition, line = m.groups()
    elif m := _TAIL.fullmatch(line):
        line, condition = m.groups()
        if _JOIN.search(line):
            return  # A trailing condition on a coordination can have narrow scope.
    if m := _REPORT.fullmatch(line):
        report, line = m.groups()
    parts = _JOIN.split(line)
    if len(parts) not in (1, 3) or "," in line.replace(", and ", " ").replace(", or ", " "):
        return
    first = _predicate(parts[0])
    if not first or (report and not first[0]):
        return
    left = _Unit(condition, report, *first)
    if len(parts) == 1:
        return [left]
    if parts[1] == "or" and not left.force.endswith(_NEGATIVE):
        return
    # Each claim needs its own subject. A list of nouns after "I read" is not a claim.
    second = _predicate(parts[2].removeprefix("that ") if report else parts[2],
                        None if report else left)
    if not second or (report and not second[0]):
        return
    return [left, _Unit(condition, report, *second)]


def _units(text):
    """Retain unparsed sentences verbatim so a partial match cannot clear a draft."""
    units, unchanged = [], []
    shared = False
    offset = 0
    for group in tokenize(text):
        # The tokenizer can skip numbered list prefixes or a leading minus sign.
        gap = text[offset:group[0].start()].strip(" \t\r\n.!?")
        if gap:
            unchanged.append(gap)
        offset = group[-1].end()
        raw = text[group[0].start():group[-1].end()]
        line = " ".join(raw.casefold().replace("’", "'").split())
        parsed = None
        if len(group) <= 36 and len(raw) <= 240 and re.fullmatch(r"[\w', -]+", line):
            parsed = _parse(line)
        if not parsed:
            unchanged.append(raw)
            continue
        if len(parsed) == 2:
            a, b = parsed
            shared |= bool(a.condition or a.report or (a.actor and a.actor == b.actor)
                           or (a.force and a.force == b.force))
            if a.force and a.force == b.force and not _FORCE.search(_JOIN.split(line)[-1]):
                # “Do not X and Y” can prohibit the combination alone.
                # “Do not have to X or Y” does not mean “do not Y”.
                negative_and = a.force.endswith(_NEGATIVE) and " and " in line
                nested = any(word in BASE_VERBS for word in re.findall(r"\bto ([a-z]+)", a.predicate))
                if negative_and or nested:
                    unchanged.append(raw)  # Never waive the original marker checks here.
        units.extend((unit, raw) for unit in parsed)
    if trailing := text[offset:].strip(" \t\r\n.!?"):
        unchanged.append(trailing)
    return units, Counter(unchanged), shared


def compare_scope(original, text):
    """Return exact expansion equivalence and evidence of a changed attachment."""
    drafts = original + "\n" + text
    if not re.search(r"\b(?:and|or|ha(?:s|ve) to)\b", drafts, re.I):
        return False, {}
    if re.search(r"[^\w\s',.?!’\-]|(?<!\w)['’]|['’](?!\w)", drafts):
        return False, {}
    old, skipped_a, split_a = _units(original)
    new, skipped_b, split_b = _units(text)
    if not old or not new:
        return False, {}
    source, draft = [u for u, _ in old], [u for u, _ in new]
    ordered = re.search(r"\band\s+then\b", drafts, re.I)
    if (skipped_a == skipped_b and len(set(source)) == len(source)
            and (source == draft if ordered else Counter(source) == Counter(draft))):
        return True, {}
    if not (split_a or split_b):
        return False, {}
    # Compare the distribution of qualifiers for each action, never position.
    # Two actors may have the same task, and either one can lose a condition.
    count_a, count_b = Counter(u.action() for u in source), Counter(u.action() for u in draft)

    def binding(unit):
        return unit.action(), unit.actor, unit.force, unit.report, unit.condition

    left, right = Counter(map(binding, source)), Counter(map(binding, draft))

    def evidence(units, missing):
        return list(dict.fromkeys(raw for u, raw in units if binding(u) in missing
                                  and count_a[u.action()] == count_b[u.action()]))

    removed, added = evidence(old, left - right), evidence(new, right - left)
    if removed:
        return False, {"removed": removed, "added": added}
    return False, {}
