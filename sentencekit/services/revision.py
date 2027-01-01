"""Surface differences between drafts. Claims and intent still need review."""

import re
from collections import Counter

from .inflection import BASE_VERBS, past_participle, realize, verb_form
from .readability import tokenize
from .roles import role_changes
from .scope import SCOPE_QUESTION, compare_scope

_WATCH = {
    "numbers": re.compile(r"(?<!\w)(?:[A-Za-z]+[-_]?)?[+$£€-]?\d+(?:[.,:/-]\d+)*(?:%|[a-z]+)?\b%?", re.I),
    "time_words": re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|"
                             r"today|yesterday|noon|midnight|tonight|january|february|march|april|june|"
                             r"july|august|september|october|november|december|may(?=\s+\d)|[ap]\.m)\b"
                             r"|(?<=\d)\s*[ap]m\b", re.I),
    "modals": re.compile(r"\b(?:must|shall|may(?!\s+\d)|might|should|could|would|can(?!['’]t\b)|will|required|optional|"
                         r"ought to|needs? to|has to|have to|cannot|"
                         r"(?:must|sha|might|should|could|would|ca|wo)n['’]t)\b", re.I),
    "negation": re.compile(r"\b(?:not|no|never|without|cannot|neither|nor|unless|except)\b|n['’]t\b", re.I),
    "limits": re.compile(r"\b(?:before|after|within|by|until|at least|at most|only|all|each|every|any)\b", re.I),
}


_UNCERTAINTY = re.compile(
    r"\b(?:(?:i|we)\s+(?:(?:don['’]t|do not)\s+)?(?:think|believe|suspect|guess|assume|expect|estimate)"
    r"|i(?:['’]m| am)\s+(?:not\s+sure|unsure)|as far as (?:i|we) know"
    r"|it\s+(?:seems|appears)\s+that|perhaps|maybe|probably|possibly|apparently)\b", re.I)

# Use local UI cues so an edit to reported speech doesn't count as a renamed button.
_QUOTED = re.compile(
    r'''“([^”\n]{1,250})”|"([^"\n]{1,250})"|\x60([^\x60\n]{1,250})\x60'''
    r"""|‘([^’\n]{1,250})’|(?<!\w)'([^'\n]{1,250})'(?!\w)""")
_UI_BEFORE = re.compile(
    r"\b(?:select|click|choose|tap|press|open|check|uncheck|pick|labeled|labelled|"
    r"button|tab|menu|option|field|status|checkbox|link|dropdown|under)"
    r"(?:\s+on)?(?:\s+the)?(?:\s+(?:is|to|reads|says))?\s*[:=]?\s*$", re.I)
_UI_AFTER = re.compile(r"\s+(?:button|tab|menu|option|field|status|checkbox|link|dropdown)\b", re.I)
_NEXT_LABEL = re.compile(r"[ \t]*,?[ \t]*(?:and then|and|then|or)[ \t]*", re.I)

_CONDITIONS = re.compile(r"\b(?:if\s+and\s+only\s+if|only\s+if|unless|if)\b", re.I)
_URL = re.compile(r"""https?://[^\s<>"'“”‘’\x60]+""", re.I)
_SOURCE = r"[\w’'-]+(?:[ \t]+[\w’'-]+){0,4}"
_CREDIT = re.compile(
    rf"\b(?:according to[ \t]+|as reported by[ \t]+|per[ \t]+(?=the\b)|sources?[ \t]*:[ \t]*)"
    rf"({_SOURCE})(?=[ \t]*(?:[,;.!?(\n]|$))", re.I)
_REPORTING = re.compile(
    rf"(?:^|[.!?;\n])[ \t]*({_SOURCE})[ \t]+"
    r"(?:say|says|said|reported|states|stated|claimed|wrote|confirmed|noted|"
    r"(?:reports|claims|shows?|found|indicates?|suggests?)(?=[ \t]+that\b))"
    r"(?=[,:]|[ \t]+\S)", re.I)
_NON_SOURCE = set("""i we you he she they it this that is are was were be been have has had will must
    may can could would should do does did if unless when why how where who""".split())


def _sources(text):
    """Collect explicit credits and links. Keep case-sensitive URL paths intact."""
    sources = Counter()
    for match in _URL.finditer(text):
        url = match[0].rstrip(".,;:!?")
        if url.endswith(")") and url.count(")") > url.count("("):
            url = url[:-1]
        sources[url] += 1
    prose = _QUOTED.sub("…", _URL.sub("…", text))
    for pattern in (_CREDIT, _REPORTING):
        for match in pattern.finditer(prose):
            words = match[1].casefold().split()
            if pattern is _REPORTING and (_NON_SOURCE.intersection(words) or
                                          words[-1] in {"the", "a", "an", "of", "to", "by"}):
                continue
            if len(words) > 1 and words[0] in {"the", "a", "an"}:
                words = words[1:]
            if words:
                sources[" ".join(words)] += 1
    return prose, sources


# Strip only recognized markers to find an unchanged clause in the other draft.
# A weekday can move to the front of its own clause without changing its binding.
_DEADLINE = (
    r"\b(?:(?:by|before|after|on|until|at|within|no later than)\s+)?"
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|tonight|noon|midnight|"
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+"
    r"\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|"
    r"\d{1,2}(?::\d{2})?\s*[ap]\.?m|\d{1,2}:\d{2}|\d+\s+(?:business\s+)?(?:minutes?|hours?|days?|weeks?))\b"
)
_AMOUNT = r"(?<!\w)[$£€]\s*\d+(?:,\d{3})*(?:\.\d+)?(?:[kmb])?\b"
_SHORT_CONDITION = r"\b(?:only if|if|unless)(?: [\w'-]+){1,6}(?=,|$)"
_BOUND = re.compile("|".join((_SHORT_CONDITION, _DEADLINE, _AMOUNT, _CONDITIONS.pattern, _WATCH["modals"].pattern,
                              _WATCH["negation"].pattern)), re.I)
_DO_NOT = re.compile(r"\b(do|does|did)(?:\s+not|n't)\s+([a-z]+)\b")
_SPLIT = re.compile(r";|\b(?:and|but|while|then)\b", re.I)


def _affirmative(match):
    """Align 'does not sign' with 'signs' without modifying either draft."""
    aux, base = match.groups()
    if aux == "do":
        return "not " + base
    try:
        verb = realize(intent="statement", verb=base, subject="it",
                       tense="past" if aux == "did" else "present")
    except ValueError:
        return match[0]
    return "not " + verb


def _fragments(text):
    # Mask quoted punctuation and conjunctions before splitting. Equal-width
    # masks let the evidence retain the original wording and quote marks.
    def mask(match):
        return "x" * len(match[0])

    protected = _QUOTED.sub(mask, _URL.sub(mask, text))
    for group in tokenize(protected):
        start, end = group[0].start(), group[-1].end()
        for separator in _SPLIT.finditer(protected, start, end):
            yield text[start:separator.start()]
            start = separator.end()
        yield text[start:end]


def _clauses(text):
    clauses = {}
    for fragment in _fragments(text):
        clause = fragment.strip(" ,\t")
        if not clause or len(clause) > 180 or _URL.search(clause):
            continue
        labels = tuple(_labels(clause))
        bare, quoted = _QUOTED.subn(" label ", clause)
        if quoted != len(labels):
            continue  # Never interpret quoted speech as the writer's instructions.
        normalized = " ".join(bare.casefold().replace("’", "'").split())
        normalized = _DO_NOT.sub(_affirmative, normalized)
        words = tuple(re.findall(r"[\w'-]+", _BOUND.sub(" ", normalized)))
        if words:
            # Repeated wording cannot be paired with a unique counterpart.
            key = words, labels
            markers = tuple(sorted(m[0] for m in _BOUND.finditer(normalized)))
            clauses[key] = None if key in clauses else (markers, clause)
    return clauses


def _assignments(original, text):
    """Report a redistribution only when at least two unique clauses match."""
    old, new = _clauses(original), _clauses(text)
    moved = sorted(key for key in old.keys() & new.keys()
                   if old[key] and new[key] and old[key][0] != new[key][0])
    if len(moved) < 2:
        return {}
    before = Counter(m for key in moved for m in old[key][0])
    after = Counter(m for key in moved for m in new[key][0])
    if before != after:
        return {}
    return {"removed": [old[key][1] for key in moved], "added": [new[key][1] for key in moved]}


def _labels(text):
    last_end = None
    for m in _QUOTED.finditer(text):
        if (_UI_BEFORE.search(text[max(0, m.start()-50):m.start()]) or
                _UI_AFTER.match(text, m.end()) or
                (last_end is not None and _NEXT_LABEL.fullmatch(text[last_end:m.start()]))):
            last_end = m.end()
            label = m[m.lastindex].strip().rstrip(".,")
            if label:
                yield label


def _label_diff(original, text):
    old, new = Counter(_labels(original)), Counter(_labels(text))

    def changed(source, target, other):
        # If only quote marks disappeared or appeared, there was no rename.
        unquoted = _QUOTED.sub("\0", other)
        for label, count in (source - target).items():
            literal = re.compile(r"(?<!\w)" + re.escape(label) + r"(?!\w)")
            retained = sum(bool(_UI_AFTER.match(unquoted, m.end()) or
                                (_UI_BEFORE.search(unquoted[max(0, m.start()-50):m.start()])
                                 and re.match(r"[.,!?;:\n]|$|\s+(?:and|or|then)\b", unquoted[m.end():], re.I)))
                           for m in literal.finditer(unquoted))
            yield from [label] * max(0, count - retained)

    return sorted(changed(old, new, text)), sorted(changed(new, old, original))


_SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_CARDINAL = re.compile(r"\b(?:(?:" + "|".join(_TENS) + r")(?:[ -](?:" + "|".join(_SMALL[1:10]) +
                       r"))?|" + "|".join(_SMALL) + r")\b", re.I)


def _numbers(text):
    values = _bag(_WATCH["numbers"], text)
    for match in _CARDINAL.finditer(text):
        words = match[0].casefold().replace("-", " ").split()
        # “This one” and “one of us” are usually references, not measurements.
        if words == ["one"] and not re.search(
                r"\b(?:at least|at most|up to|only|exactly|within|over|under|limit of|no more than) +$",
                text[:match.start()], re.I):
            continue
        if words[0] in _TENS:
            amount = 20 + 10 * _TENS.index(words[0])
            if len(words) == 2:
                amount += _SMALL.index(words[1])
        else:
            amount = _SMALL.index(words[0])
        # Keep larger units visible. “Two hundred” must not collapse to “2”.
        unit = re.match(r" +(hundred|thousand|million|billion)\b", text[match.end():], re.I)
        values[str(amount) + (" " + unit[1].casefold() if unit else "")] += 1
    return values


_PARTICIPLES = {past_participle(v): verb_form(v, True) for v in BASE_VERBS - {"be"}}
_NP = r"(?:the|a|an|our|your|my|their)(?: [a-z-]+){1,3}"
_PASSIVE = re.compile(rf"({_NP}) (?:was|were) ([a-z]+)((?: (?:up|down|out|off|in|on|over))?) by "
                      rf"({_NP}?)((?: (?:at|on|before|after|by) [\w: -]+)?)\.?")


def _agent_by(active, passive):
    """Discount only the agent marker of a matched simple past passive."""
    match = _PASSIVE.fullmatch(passive.strip().casefold())
    if not match or match[2] not in _PARTICIPLES:
        return False
    obj, participle, particle, actor, time = match.groups()
    return active.strip().casefold().removesuffix(".") == (
        f"{actor} {_PARTICIPLES[participle]}{particle} {obj}{time}")


def _bag(regex, text):
    return Counter(" ".join(m[0].casefold().replace("’", "'").split()) for m in regex.finditer(text))


def changes(original, text, *, preserve_voice=True):
    """Compare selected markers as multisets. Keep case for exact UI labels."""
    if original == text:
        return {}
    equivalent, scope = compare_scope(original, text)
    if equivalent:
        return {}
    same_agent = _agent_by(original, text) or _agent_by(text, original)
    differences = {}
    markers = dict(_WATCH)
    if preserve_voice:
        markers["uncertainty"] = _UNCERTAINTY
    for label, regex in markers.items():
        if label == "numbers":
            old, new = _numbers(original), _numbers(text)
        else:
            old, new = _bag(regex, original), _bag(regex, text)
        if label == "limits" and same_agent:
            if new["by"] > old["by"]:
                new["by"] -= 1
            else:
                old["by"] -= 1
        if old != new:
            differences[label] = {"removed": sorted((old - new).elements()), "added": sorted((new - old).elements())}
    removed, added = _label_diff(original, text)
    if removed or added:
        differences["ui_labels"] = {"removed": removed, "added": added}
    differences.update(role_changes(original, text))
    before, sources = _sources(original)
    after, revised_sources = _sources(text)
    for label, old, new in (("conditions", _bag(_CONDITIONS, before), _bag(_CONDITIONS, after)),
                            ("attribution", sources, revised_sources)):
        if label == "attribution" and same_agent:
            continue
        if old != new:
            differences[label] = {"removed": sorted((old - new).elements()), "added": sorted((new - old).elements())}
    # Splitting on "and" would incorrectly attach a shared condition to its
    # nearest action. A position-only move is ambiguous in either direction.
    if "scope_ambiguity" in scope:
        differences.update(scope)
    elif assignments := _assignments(original, text):
        differences["assignments"] = assignments
    else:
        for key, evidence in scope.items():
            differences.setdefault(key, evidence)
    return differences


def revision_hints(differences):
    if differences.keys() & _WATCH.keys():
        yield dict(rule="revision",
                   suggestion="Check the added or removed terms in changed_markers against the writer’s intent.")
    for marker, rule, prompt in (
        ("uncertainty", "uncertainty_change", "Does the new wording convey the same level of certainty?"),
        ("ui_labels", "ui_label_change", "Check the exact label against the screen."),
        ("roles", "role_change", "Confirm who performs the action and who receives it."),
        ("conditions", "condition_change", "Check when the action applies and whether the condition is required."),
        ("attribution", "attribution_change", "Check who made the claim and which source supports it."),
        ("assignments", "assignment_change", "Check which action each condition, requirement, amount or deadline belongs to."),
        ("scope_ambiguity", "scope_ambiguity", SCOPE_QUESTION),
        ("scope", "scope_change", "Check who acts and whether the same condition, obligation or source applies to both parts."),
    ):
        if marker in differences:
            delta = differences[marker]
            details = []
            for key, verb in (("removed", "Removed"), ("added", "Added")):
                if delta[key]:
                    quoted = ", ".join(f"“{value}”" for value in delta[key][:3])
                    extra = len(delta[key]) - 3
                    details.append(f"{verb} {quoted}" + (f" and {extra} more." if extra > 0 else "."))
            yield dict(rule=rule, suggestion=" ".join([prompt, *details]))
