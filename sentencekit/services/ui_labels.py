"""Recognize quoted UI labels by their local cues and compare their exact wording."""

import re
from collections import Counter

from .inflection import past_participle, progressive_form, verb_form, verb_forms

QUOTED = re.compile(
    r'''“([^”\n]{1,250})”|"([^"\n]{1,250})"|\x60([^\x60\n]{1,250})\x60'''
    r"""|‘([^’\n]{1,250})’|(?<!\w)'([^'\n]{1,250})'(?!\w)""")

# Keep the lemma for sequence comparisons and use every inflection as a UI cue.
_ACTIONS = {
    form: base
    for base in ("select", "click", "choose", "tap", "open", "check", "pick", "enable", "disable",
                 "activate", "configure", "set", "reset", "turn", "switch")
    for form in verb_forms(base, participle=True, progressive=True)
}
# These regular forms are understood by the reader only. Do not extend the
# generation lexicon or guess at unknown verbs.
for _base in ("press", "uncheck", "toggle", "deactivate", "deselect", "tick", "untick"):
    for _form in (_base, verb_form(_base, False), verb_form(_base, True), progressive_form(_base)):
        _ACTIONS[_form] = _base
_CONTROL = r"(?:button|tab|menu|option|field|status|checkbox|link|dropdown|setting|switch|toggle|slider)"
_DIRECT = "|".join(sorted(v for v, base in _ACTIONS.items() if base != "turn"))
_TURN = "|".join(sorted(verb_forms("turn", progressive=True)))
_SWITCH = "|".join(sorted(verb_forms("switch", progressive=True)))
_UI_BEFORE = re.compile(
    rf"\b(?:(?:{_DIRECT}|labeled|labelled|under)(?:\s+on)?(?:\s+the)?|"
    rf"(?:(?:{_TURN})\s+(?:on|off)|(?:{_SWITCH})\s+(?:off|to))(?:\s+the)?|"
    rf"{_CONTROL}(?:\s+(?:is|to|reads|says))?)\s*[:=]?\s*$", re.I)
_TURN_BEFORE = re.compile(rf"\b(?:{_TURN})(?:\s+the)?\s+$", re.I)
_PARTICLE = re.compile(r"\s+(?:on|off)\b", re.I)
_UI_AFTER = re.compile(rf"\s+{_CONTROL}\b", re.I)
_NEXT_LABEL = re.compile(r"[ \t]*,?[ \t]*(?:and then|and|then|or)[ \t]*", re.I)
_SET_CUE = re.compile(r"\b(?:sets?|setting|resets?|resetting|switch(?:es|ed|ing)?)(?:\s+the)?\s+$", re.I)
_SET_VALUE = re.compile(
    r"\b(?:sets?|setting|resets?|resetting) (?:the |your )?"
    r"(?:(?!(?:if|and|or|but|not|to|for|before|after|when|said)\b)[\w-]+ ){1,4}to +$", re.I)
_CHANGE = re.compile(
    r"(?:^|[.,;:]\s*|\b(?:then|you|please|must|should|can|to|user|operator) )"
    r"change[sd]? (?:the )?$", re.I)
_TO_QUOTE = re.compile(r"""\s+to\s+(?=["“‘'\x60])""", re.I)
_LABEL_END = re.compile(r"[.,!?;:\n]|$|\s+(?:and|or|then|before|after|once)\b", re.I)


def _preceded(text, start, end):
    left = text[max(0, start - 50):start]
    # Keep ordinary phrasing like "turn X into Y" outside the UI rules.
    return (_UI_BEFORE.search(left) or _SET_VALUE.search(left) or
            (_TURN_BEFORE.search(left) and _PARTICLE.match(text, end)))


def _matches(text):
    last_end = None
    setting = False
    for m in QUOTED.finditer(text):
        # A bare mention of changing a word need not describe a setting.
        change = _TO_QUOTE.match(text, m.end()) and _CHANGE.search(text, 0, m.start())
        if (change or _preceded(text, *m.span()) or _UI_AFTER.match(text, m.end()) or
                (setting and text[last_end:m.start()].strip().lower() == "to") or
                (last_end is not None and _NEXT_LABEL.fullmatch(text, last_end, m.start()))):
            label = m[m.lastindex].strip().rstrip(".,")
            if label:
                setting = bool(change or _SET_CUE.search(text[max(0, m.start() - 50):m.start()]))
                last_end = m.end()
                yield m, label


def labels(text):
    """Yield recognized UI labels in document order, retaining capitalization."""
    for _, label in _matches(text):
        yield label


def _counterparts(text, missing):
    """Pair exact unquoted controls only against unmatched labels in the other draft."""
    if not missing:
        return
    # Block matches in quotations, including reported speech. Keep the offsets.
    unquoted = QUOTED.sub(lambda m: "\0" * len(m[0]), text)
    for label in sorted(missing, key=len, reverse=True):
        literal = re.compile(r"(?<!\w)" + re.escape(label) + r"(?!\w)")
        remaining = missing[label]
        for m in literal.finditer(unquoted):
            cue = _preceded(unquoted, *m.span())
            if _UI_AFTER.match(unquoted, m.end()) or (cue and (
                    _LABEL_END.match(unquoted, m.end()) or cue.re is _PARTICLE)):
                yield m, label
                # Do not count a shorter label embedded in a longer one.
                unquoted = unquoted[:m.start()] + "\0" * len(label) + unquoted[m.end():]
                remaining -= 1
                if not remaining:
                    break


def mask_labels(text, counterpart=""):
    """Hide quoted labels and their matched unquoted counterparts, preserving offsets."""
    chars = list(text)
    matches = list(_matches(text))
    if counterpart:
        missing = Counter(labels(counterpart)) - Counter(label for _, label in matches)
        matches.extend(_counterparts(text, missing))
    for match, _ in matches:
        start, end = match.span()
        chars[start:end] = "\0" * (end - start)
    return "".join(chars)


def _changed(source, target, other):
    # If only quote marks disappeared or appeared, there was no rename.
    missing = source - target
    retained = Counter(label for _, label in _counterparts(other, missing))
    return (missing - retained).elements()


def label_diff(original, text):
    """Return removed and added UI labels, counting repeated occurrences."""
    old, new = Counter(labels(original)), Counter(labels(text))
    return sorted(_changed(old, new, text)), sorted(_changed(new, old, original))


# Keep quoted controls opaque so their commas and conjunctions cannot supply
# the order of the instructions. Allow short plain targets with a UI cue.
_STEP_FORMS = _ACTIONS | {
    form: base
    for base in ("close", "save", "submit", "enter", "edit", "delete", "launch", "load", "download",
                 "upload", "confirm", "refresh", "send", "print", "expand", "copy", "clear")
    for form in verb_forms(base, participle=True, progressive=True)
}
_STEP = re.compile(
    rf"(?:(you have|you|you['’]ve|having|please) )?([a-z]+)(?: (on|off|to))?(?: the)? "
    rf"(\x00[01]|[\w-]+(?: [\w-]+){{0,3}}?)(?: ({_CONTROL}))?(?: (on|off))?", re.I)
_LINK = re.compile(r"[,.;]? (?:and )?then,? | (?:before|after|once) |[.;] ", re.I)
_MODIFIER = re.compile(
    r"\b(?:not|do|never|without|unless|only|except|by|from|at|in|on|until|within|during|after|before|"
    r"if|as|and|or|but|when|while|once|twice|times|then|must|can|should|may|will|would|could|might|"
    r"it|this|that|them|you|they|he|she|again|first|last|immediately|later|now|today|tomorrow)\b", re.I)


def _step(phrase, names, dependent):
    match = _STEP.fullmatch(phrase)
    if not match:
        return
    subject, form, particle, target, control, post = (s.lower() if s else s for s in match.groups())
    base = _STEP_FORMS.get(form)
    if not base:
        return
    if subject and subject not in {"you", "please"}:
        if not dependent or form != past_participle(base):
            return
    elif form != base and not (dependent and not subject and form == progressive_form(base)):
        return
    if particle and post:
        return
    direction = particle or post
    if base in {"turn", "switch"}:
        if direction not in {"on", "off"} and not (base == "switch" and particle == "to"):
            return
    elif direction:
        if base not in {"click", "tap", "press"} or particle != "on":
            return
        direction = None
    if target.startswith("\0"):
        label = names[int(target[1])]
    elif _MODIFIER.search(target):
        return
    else:
        label = match[4]  # Preserve the spelling and case of unquoted labels too.
    if label:
        return (base, direction), (label, control)


def _sequence(text):
    """Parse exactly two addressed steps with an explicit order and no modifiers."""
    if "\0" in text:
        return
    names = []

    def placeholder(match):
        # A comma or period may sit inside the closing quotation mark.
        name = match[match.lastindex].strip()
        names.append(name.rstrip(".,"))
        end = name[-1] if name.endswith((",", ".")) else ""
        return f"\0{len(names)-1}{end}"

    line = " ".join(QUOTED.sub(placeholder, text).split()).removesuffix(".")
    if len(names) > 2:
        return
    leading = line.lower().startswith(("before ", "after ", "once "))
    if leading:
        cue, _, rest = line.partition(" ")
        first, _, second = rest.partition(", ")
        reverse = cue.lower() == "before"
        trailing = False
    else:
        line, initial = re.subn(r"^first,? ", "", line, flags=re.I)
        join = _LINK.search(line)
        if not join:
            return
        first, second = line[:join.start()], line[join.end():]
        cue = join[0].strip().lower()
        reverse = cue in {"after", "once"}
        if initial and reverse:
            return
        trailing = reverse or cue == "before"
    a, b = _step(first, names, leading), _step(second, names, trailing)
    if not a or not b:
        return
    # Do not treat any two ordinary commands as an interface sequence.
    if (not names and not any(control or re.fullmatch(_CONTROL, label, re.I)
                              or verb in {"click", "select", "toggle", "uncheck", "deselect"}
                              or (verb in {"tap", "press", "choose"} and label[0].isupper())
                              for (verb, _), (label, control) in (a, b))):
        return
    return (b, a) if reverse else (a, b)


def compare_sequence(original: str, text: str) -> tuple[bool, dict]:
    """Compare execution order and action-to-control bindings in two UI steps."""
    before, after = _sequence(original), _sequence(text)
    if not before or not after:
        return False, {}
    if before == after:
        return True, {}
    # A reversed order or a reassignment preserves both inventories. Leave
    # label renames and other edits to the dedicated revision checks.
    if all(Counter(step[i] for step in before) == Counter(step[i] for step in after) for i in (0, 1)):
        return False, {"sequence": {"removed": [original], "added": [text]}}
    return False, {}
