"""Surface differences between drafts. Claims and intent still need review."""

import re
from collections import Counter

from .decision_logic import decision_changes, same_prerequisite
from .inflection import BASE_VERBS, past_participle, realize, verb_form
from .quantities import COUNT, DURATION, THRESHOLD, normalize_limits, number_counts, quantity_changes
from .readability import tokenize
from .roles import role_changes
from .scope import SCOPE_QUESTION, compare_scope
from .ui_labels import QUOTED, compare_sequence, label_diff, labels, mask_labels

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
    prose = QUOTED.sub("…", _URL.sub("…", text))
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
    r"\d{1,2}(?::\d{2})?\s*[ap]\.?m|\d{1,2}:\d{2}|" + DURATION + r")\b"
)
_AMOUNT = r"(?<!\w)[$£€]\s*\d+(?:,\d{3})*(?:\.\d+)?(?:[kmb])?\b"
_SHORT_CONDITION = r"\b(?:only if|if|unless)(?: [\w'-]+){1,6}(?=,|$)"
_ORDINAL_EVENT = (r"\b(?:by|before|after|until|at|on) (?:the )?"
                  r"(?:first|second|third|last|final|initial|next) [a-z]+\b")
_BOUND = re.compile("|".join((_SHORT_CONDITION, _DEADLINE, _AMOUNT, THRESHOLD, _ORDINAL_EVENT,
                              _CONDITIONS.pattern, _WATCH["modals"].pattern, _WATCH["negation"].pattern)), re.I)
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

    protected = QUOTED.sub(mask, _URL.sub(mask, text))
    for group in tokenize(protected):
        start, end = group[0].start(), group[-1].end()
        if protected[end:end+1] == "%":
            end += 1  # tokenize() stops at the last digit.
        for separator in _SPLIT.finditer(protected, start, end):
            yield text[start:separator.start()]
            start = separator.end()
        yield text[start:end]


def _clauses(text, pattern):
    clauses = {}
    for fragment in _fragments(text):
        clause = fragment.strip(" ,\t")
        if not clause or len(clause) > 180 or _URL.search(clause):
            continue
        controls = tuple(labels(clause))
        bare, quoted = QUOTED.subn(" label ", clause)
        if quoted != len(controls):
            continue  # Never interpret quoted speech as the writer's instructions.
        normalized = " ".join(bare.casefold().replace("’", "'").split())
        normalized = _DO_NOT.sub(_affirmative, normalized)
        if pattern is COUNT:
            # Move only an explicit count adjunct. An ordinary leading
            # subject, condition or identifier must stay in its own slot.
            adjunct, comma, rest = normalized.partition(", ")
            if (comma and COUNT.search(adjunct)
                    and re.match(r"(?:at|after|before|with|for|over|under|above|below|on|by) ", adjunct)):
                normalized = f"{rest} {adjunct}"
        words = tuple(re.findall(r"[\w'-]+", pattern.sub(" ", normalized)))
        if words:
            # Repeated wording cannot be paired with a unique counterpart.
            key = words, controls
            markers = tuple(sorted(m[0] for m in pattern.finditer(normalized)))
            clauses[key] = None if key in clauses else (markers, clause)
    return clauses


def _assignments(original, text, pattern=_BOUND):
    """Report a redistribution only when at least two unique clauses match."""
    old, new = _clauses(original, pattern), _clauses(text, pattern)
    moved = sorted(key for key in old.keys() & new.keys()
                   if old[key] and new[key] and old[key][0] != new[key][0])
    if len(moved) < 2:
        return {}
    before = Counter(m for key in moved for m in old[key][0])
    after = Counter(m for key in moved for m in new[key][0])
    if before != after:
        return {}
    return {"removed": [old[key][1] for key in moved], "added": [new[key][1] for key in moved]}


def _shared_count_actions(original, text):
    """Recognize a swap in a short coordination with one shared subject.

    In “We printed 15 copies and mailed 4”, moving the verbs leaves the
    counts in place. The second object can be implicit. Require an exact
    exchange of phrases and unchanged wording everywhere else.
    """
    def parse(line):
        if len(line) > 180 or QUOTED.search(line) or _URL.search(line):
            return
        line = " ".join(line.casefold().split()).removesuffix(".")
        counts = list(COUNT.finditer(line))
        if len(counts) != 2 or counts[0][0] == counts[1][0]:
            return
        first, last = counts
        head = line[:first.start()].split()
        middle = line[first.end():last.start()].strip()
        rest = line[last.end():]
        split = re.fullmatch(r"([\w -]*?),? ?(and|but) ([a-z-]+(?: [a-z-]+){0,2})", middle)
        if split and head and not re.search(r"[.!?;]", line):
            frame = first[0], split[1], split[2], last[0], rest
            return frame, head, split[3].split()

    a, b = parse(original), parse(text)
    if not a or not b or a[0] != b[0] or a[2] == b[2]:
        return {}
    # Both first actions must end in the other draft's second action.
    if (a[1][-len(b[2]):] == b[2] and b[1][-len(a[2]):] == a[2]
            and a[1][:-len(b[2])] == b[1][:-len(a[2])]):
        return {"removed": [original], "added": [text]}
    return {}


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


def compare_revision(original, text, *, preserve_voice=True):
    """Return marker changes and whether two explicit UI steps retained their order."""
    if original == text:
        return {}, False
    same_steps, order = compare_sequence(original, text)
    if same_steps or order:
        return order, same_steps
    return _compare_markers(original, text, preserve_voice), False


def changes(original, text, *, preserve_voice=True):
    """Compare drafts without the extra context needed by local style checks."""
    return compare_revision(original, text, preserve_voice=preserve_voice)[0]


def _compare_markers(original, text, preserve_voice):
    """Compare selected markers as multisets. Keep case for exact UI labels."""
    equivalent, scope = compare_scope(original, text)
    if equivalent or same_prerequisite(original, text):
        return {}
    same_agent = _agent_by(original, text) or _agent_by(text, original)
    differences = {}
    old_masked, new_masked = mask_labels(original, text), mask_labels(text, original)
    old_prose = normalize_limits(old_masked)
    new_prose = normalize_limits(new_masked)
    markers = dict(_WATCH)
    if preserve_voice:
        markers["uncertainty"] = _UNCERTAINTY
    for label, regex in markers.items():
        if label == "numbers":
            old, new = number_counts(old_prose, regex), number_counts(new_prose, regex)
        else:
            old, new = _bag(regex, old_prose), _bag(regex, new_prose)
        if label == "limits" and same_agent:
            if new["by"] > old["by"]:
                new["by"] -= 1
            else:
                old["by"] -= 1
        if old != new:
            differences[label] = {"removed": sorted((old - new).elements()), "added": sorted((new - old).elements())}
    removed, added = label_diff(original, text)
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
    # A separate pass for counts preserves distinguishing numbers such as
    # form IDs when comparing two dates or obligations.
    elif assignments := _assignments(original, text) or _assignments(original, text, COUNT):
        differences["assignments"] = assignments
    else:
        for key, evidence in scope.items():
            differences.setdefault(key, evidence)
    decisions = decision_changes(original, text)
    quantities = quantity_changes(original, text, old_masked, new_masked)
    if not quantities and "assignments" not in differences and "scope_ambiguity" not in scope:
        if shared := _shared_count_actions(original, text):
            differences["assignments"] = shared
    # The comparator excerpts already identify the exact wording on both sides.
    # Avoid also quoting synthetic "at least"/"at most" normalization tokens.
    if "comparators" in quantities and "limits" in differences:
        limits = differences["limits"]
        if set(limits["removed"] + limits["added"]) <= {"at least", "at most"}:
            del differences["limits"]
    for name, delta in {**quantities, **decisions}.items():
        # A reciprocal swap may also look like two individual substitutions.
        assigned = differences.get("assignments")
        if assigned and all(set(delta[side]) <= set(assigned[side]) for side in delta):
            continue
        differences[name] = delta
    return differences


def revision_hints(differences):
    if differences.keys() & _WATCH.keys():
        yield dict(rule="revision",
                   suggestion="Check the added or removed terms in changed_markers against the writer’s intent.")
    for marker, rule, prompt in (
        ("uncertainty", "uncertainty_change", "Does the new wording convey the same level of certainty?"),
        ("ui_labels", "ui_label_change", "Check the exact label against the screen."),
        ("sequence", "sequence_change", "Check the order of the steps and which control each action uses."),
        ("dimensions", "dimension_change", "Which measurement belongs to each dimension?"),
        ("roles", "role_change", "Confirm who performs the action and who receives it."),
        ("conditions", "condition_change", "Check when the action applies and whether the condition is required."),
        ("attribution", "attribution_change", "Check who made the claim and which source supports it."),
        ("assignments", "assignment_change", "Check which action each condition, requirement, amount or deadline belongs to."),
        ("scope_ambiguity", "scope_ambiguity", SCOPE_QUESTION),
        ("units", "unit_change", "Check the amount, unit and any qualifier such as business days."),
        ("comparators", "comparator_change", "Did the limit change direction or include a boundary value?"),
        ("bases", "basis_change", "What does each amount or percentage apply to?"),
        ("events", "event_change", "Check which event each amount or threshold applies to."),
        ("logic", "logic_change", "Does the rule require both conditions or just one?"),
        ("actions", "action_change", "Did the intended action reverse?"),
        ("states", "state_change", "Check which state the rule requires or produces."),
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
