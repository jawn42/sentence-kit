"""Compare explicit measurements and their local relationships across drafts."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import pairwise

from .style import mask_protected

_SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_WORDS = (r"(?:(?:" + "|".join(_TENS) + r")(?:[ -](?:" + "|".join(_SMALL[1:10]) +
          r"))?|" + "|".join(_SMALL) + r")")
_CARDINAL = re.compile(r"\b" + _WORDS + r"\b", re.I)
# Only normalize an isolated numerical range. In particular, preserve dates,
# signed values, model numbers and compound identifiers.
_RANGE = re.compile(r"(?<![\w./:+-])(\d+(?:\.\d+)?%?)(?:[ \t]*[–-][ \t]*|[ \t]+to[ \t]+)(\d+(?:\.\d+)?%?)(?![\w/:-]|\.\d)")
_DIGIT = r"\d+(?:,\d{3})*(?:\.\d+)?"
_VALUE = rf"(?:{_DIGIT}(?:%?(?:[ \t]*[-–][ \t]*|[ \t]+to[ \t]+){_DIGIT})?|{_WORDS})"
_TIME = (r"(?:(?:business|working|calendar|banking|school)[ -])?"
         r"(?:milliseconds?|seconds?|minutes?|hours?|days?|weeks?|months?|quarters?|years?|secs?|mins?|hrs?)")
# Count only standalone quantities. Keep dates, signed expressions, item codes
# and percentages available to their existing literal and assignment checks.
COUNT = re.compile(rf"(?<![\w./:+$£€-]){_VALUE}(?![\w:/%–-]|\.\d)", re.I)
DURATION = rf"{_VALUE}[ -]{_TIME}\b"
_UNITS = (rf"(?:{_TIME}|kilograms?|grams?|milligrams?|(?:kilo|milli|centi)?met(?:er|re)s?|"
          r"miles?|feet|foot|inches|inch|pounds?|ounces?|(?:milli)?lit(?:er|re)s?|gallons?|"
          r"teaspoons?|tablespoons?|tsp|tbsp|°[cf]|degrees? (?:celsius|fahrenheit)|"
          r"kg|mg|km|mm|cm|m|yd|ft|yards?|ml|lbs?|oz|ms|gb|mb|kb|dollars?|euros?|cents?)")
_UNIT = re.compile(rf"(?<![\w$£€])({_VALUE})[ -]?({_UNITS})\b", re.I)
_RATE = re.compile(
    rf"(?<!\w)([$£€]?{_DIGIT})\s*(?:(hundred|thousand|million|billion)\b|(?:(?:each|per|every) +|/ *)({_TIME})\b)", re.I)
_PER_ITEM = re.compile(
    rf"(?<!\w)([$£€]?{_DIGIT})[ \t]+per[ \t]+([a-z]+(?:-[a-z]+)*)\b", re.I)
_PERIOD = re.compile(rf"\b(?:each|per|every) ({_TIME})\b", re.I)
_ALIAS = {"hr": "hour", "min": "minute", "sec": "second", "ms": "millisecond",
          "m": "meter", "ft": "foot", "yd": "yard", "mm": "millimeter", "cm": "centimeter", "ml": "milliliter",
          "tsp": "teaspoon", "tbsp": "tablespoon", "degree celsius": "°c",
          "degrees celsius": "°c", "degree fahrenheit": "°f", "degrees fahrenheit": "°f",
          "kg": "kilogram", "mg": "milligram", "km": "kilometer", "lb": "pound",
          "oz": "ounce", "feet": "foot", "inches": "inch", "working day": "business day"}
_COMPARATORS = {
    ">=": ("at least", "no less than", "no fewer than", "no lower than", "a minimum of", ">=", "≥"),
    "<=": ("at most", "no more than", "no greater than", "no higher than", "up to", "a maximum of", "<=", "≤"),
    ">": ("more than", "greater than", "higher than", "longer than", "above", "over", "older than", "exceed", "exceeds",
          "exceeded", "exceeding", "surpass", "surpasses", "surpassed", ">"),
    "<": ("less than", "fewer than", "lower than", "shorter than", "below", "under", "younger than", "<"),
    "=": ("exactly", "equal to", "equals", "="),
}
_DIRECTION = {op: sign for sign, ops in _COMPARATORS.items() for op in ops}


def _either(phrases):
    return "(?:" + "|".join(re.escape(op) for op in sorted(phrases, key=len, reverse=True)) + ")"


# The union of equality and a strict inequality includes the endpoint. Match
# the whole coordination before considering a shorter comparison at its end.
_EQUAL = r"(?:at|equal(?:s|ed|led|ing)?(?: to)?|meet(?:s|ing)?|met|reach(?:es|ed|ing)?)"
_STRICT = {
    ">=": r"(?:exceed(?:s|ed|ing)?|surpass(?:es|ed|ing)?|above|over|greater than|higher than|more than)",
    "<=": r"(?:below|under|less than|lower than|fewer than|(?:fall(?:s|ing)?|fell|drop(?:s|ped|ping)?) below)",
}


def _inclusive(sign):
    strict = _STRICT[sign]
    combined = rf"(?:{_EQUAL} or {strict}|{strict} or {_EQUAL})"
    return rf"(?:{combined}|{_either(_COMPARATORS[sign])})"


_NEGATED = r"(?:(?:do|does|did) not|(?:do|does|did)n['’]t|not)"
_LOWER = rf"(?:{_inclusive('>=')}|{_NEGATED} (?:less than|lower than|below|under|fall below))"
_UPPER = rf"(?:{_inclusive('<=')}|{_NEGATED} (?:exceed|surpass|greater than|higher than|more than|above))"
_SIMPLE = _either(op for op, sign in _DIRECTION.items() if sign not in {">=", "<="})
_OPERATOR = rf"{_LOWER}|{_UPPER}|{_SIMPLE}"
_LOWER_BOUND = re.compile(_LOWER, re.I)
_UPPER_BOUND = re.compile(_UPPER, re.I)


def _direction(op):
    if not op:
        return "="  # A bare amount and “equal to” state the same value.
    if _LOWER_BOUND.fullmatch(op):
        return ">="
    if _UPPER_BOUND.fullmatch(op):
        return "<="
    return _DIRECTION[op.lower()]


# Allow leading comparisons of counts, percentages with or without an explicit
# comparison, and explicit totals (e.g. "all of the funds").
_PERCENT = r"(?:%|percent\b|per cent\b)"
_APPROXIMATE = re.compile(r"\b(?:approximately|about|around|roughly|nearly|almost)\s+$", re.I)
_SUFFIX = re.compile(
    rf"(?<!\w)([$£€]?{_VALUE}(?:[ \t]*{_PERCENT}|[ \t]+(?:{_UNITS}|[a-z]+s)\b)?)[ \t]+"
    r"(?:or|and) (more|above|over|older|higher|greater|less|lower|fewer|below|under|younger)\b(?! than\b)", re.I)
_START = r"(?:(?<!\w)|(?=[<>=≤≥]))"
THRESHOLD = rf"{_START}(?:(?:{_OPERATOR})[ \t]*)?{_VALUE}[ \t]*{_PERCENT}"
_MEASURE = re.compile(
    rf"{_START}(?:(?P<op>{_OPERATOR})[ \t]*)?(?P<value>[$£€]?{_VALUE})"
    rf"(?:[ \t]*(?P<percent>{_PERCENT})|[ -]?(?P<unit>{_UNITS})\b|(?!\w))"
    rf"|\b(?P<total>all|the full|the entire)\b", re.I)
_EVENT = re.compile(r"\b(before|after|until|upon|prior to|during|when|by|at(?! least| most)|on)\s+", re.I)
_EDGE = re.compile(r",(?=\s)|[;!?\n]|\.(?!\d)|\b(?:and|or|but|then|alongside|while|provided|unless|if)\b(?! (?:more|less|under|over|older|younger|above|below|fewer|higher|greater|lower)\b)", re.I)
_STOP = re.compile(r"\b(?:to|has|had|have|is|are|was|were|be|must|may|shall|can|will|should|would|"
                   r"before|after|upon|during|until|when|prior|by|at|on|for|from|in|with|per|each|every)\b|[,;.!?\n]", re.I)


def _leading_bound(text):
    """Read expressions such as ‘12 and under’ as inclusive bounds."""
    def expand(m):
        higher = m[2].lower() in {"more", "above", "over", "older", "higher", "greater"}
        return ("at least " if higher else "at most ") + m[1]

    return _SUFFIX.sub(expand, text)


def normalize_limits(text):
    """Normalize explicit numeric synonyms before counting sentence negatives."""
    def canonical(m):
        direction = "at least" if _direction(m[1]) == ">=" else "at most"
        return (" " if m.start() and text[m.start()-1].isalnum() else "") + direction + " "

    text = _PERIOD.sub(r"each \1", _leading_bound(text))
    return re.sub(rf"{_START}({_LOWER}|{_UPPER})[ \t]*(?=[$£€]?{_VALUE}(?!\w))", canonical, text, flags=re.I)


def _value(s):
    s = s.casefold()
    if not _CARDINAL.fullmatch(s):
        return _RANGE.sub(r"\1-\2", s)
    words = s.replace("-", " ").split()
    if words[0] in _SMALL:
        return str(_SMALL.index(words[0]))
    return str(20 + 10 * _TENS.index(words[0]) + (_SMALL.index(words[1]) if len(words) == 2 else 0))


def number_counts(text, pattern):
    """Preserve the original literal number check, including short cardinals."""
    text = _RANGE.sub(r"\1-\2", text)
    # Unit identity is compared separately. Normalize spacing only for a
    # recognized measurement, never for ordinary alphanumeric identifiers.
    def separate_unit(match):
        if (match.start(2) == match.end(1) and match[1][-1].isdigit()
                and not (match.start() and text[match.start()-1] in "$£€-_/")):
            return match[1] + " " + match[2]
        return match[0]
    text = _UNIT.sub(separate_unit, text)
    text = re.sub(r"(?<=\d)[ \t]+(?:percent\b|per cent\b|%)", "%", text, flags=re.I)
    values = Counter(m[0].casefold() for m in pattern.finditer(text))
    for match in _CARDINAL.finditer(text):
        if match[0].casefold() == "one" and not re.search(
                r"\b(?:at least|at most|up to|only|exactly|within|over|under|limit of|no more than) +$",
                text[:match.start()], re.I):
            continue
        unit = re.match(r" +(hundred|thousand|million|billion)\b", text[match.end():], re.I)
        values[_value(match[0]) + (" " + unit[1].casefold() if unit else "")] += 1
    return values


def _unit_name(name):
    name = name.lower().replace("-", " ")
    if name not in _ALIAS:
        name = name.removesuffix("s")
    if name.endswith(("metre", "litre")):
        name = name[:-2] + "er"
    return _ALIAS.get(name, name)


def _units(text):
    for match in _UNIT.finditer(text):
        yield (_value(match[1]), _unit_name(match[2])), match[0]
    bound_periods = set()
    for match in _RATE.finditer(text):
        if match[3]:
            bound_periods.add(match.end())
        unit = match[2].lower() if match[2] else "per " + _unit_name(match[3])
        yield (match[1], unit), match[0]
    for match in _PER_ITEM.finditer(text):
        if not re.fullmatch(_TIME, match[2], re.I) and match[2].lower() != "cent":
            yield (match[1], "per " + match[2].casefold()), match[0]
    for match in _PERIOD.finditer(text):
        if match.end() not in bound_periods:
            yield ("period", _unit_name(match[1])), match[0]


def _noun(s):
    """Keep short, explicit bases. Do not infer a missing one."""
    words = _STOP.split(s.strip(), 1)[0].casefold().split()
    words = [w for w in words if w not in ("its", "their", "the", "a", "an", "required")]
    if not words or len(words) > 6 or any("\0" in word for word in words):
        return ""
    if words[0] in {"what", "how", "who", "where", "which"}:
        return ""  # Relative clauses cannot reliably identify a calculation basis.
    name = " ".join(words)
    return "match" if name in ("matching funds", "matches", "match") else name


def _event(raw, start, end):
    """Read a single leading or trailing time phrase without crossing another claim."""
    left, right = raw[:start], raw[end:]
    match = _EVENT.search(right)
    if match:
        cue, obj = match[1], right[match.end():]
    else:
        match = _EVENT.search(left)
        if not match:
            return ""
        cue, obj = match[1], left[match.end():]
    cue = "before" if cue.lower() == "prior to" else cue.lower()
    if cue in {"at", "by"} and (_UNIT.match(obj) or re.match(r"(?:once|a time)\b", obj, re.I)):
        return ""  # A setting or adverb of frequency is not a named event.
    name = _noun(obj)
    if not name:
        return ""
    # Collapse a passive disbursement only with an explicit payment verb.
    # A generic reference to "funds" is not evidence of a payment.
    if re.search(r"\bfunds\s+(?:(?:are|were|will be)\s+)?(?:disbursed|paid)\b", obj, re.I):
        name = re.sub(r"\bfunds$", "payment", name)
    name = re.sub(r"\bdisbursement$", "payment", name)
    return cue + " " + name


# Only attach an explicit axis to a physical length. A duration in “a
# week long” or a rating in “points high” is not a spatial measurement.
_LENGTHS = {"meter", "centimeter", "millimeter", "kilometer", "inch", "foot", "yard", "mile"}
_AXES = {
    word: axis
    for axis, terms in {
        "length": "length long", "width": "width breadth wide broad",
        "height": "height high tall", "depth": "depth deep", "thickness": "thickness thick",
        "diameter": "diameter", "radius": "radius", "circumference": "circumference",
    }.items()
    for word in terms.split()
}
_AXIS = _either(_AXES)
_BEFORE_LENGTH = re.compile(rf"\b({_AXIS})\b\s*(?:is|of|measures|=|:)?\s*$", re.I)
_AFTER_LENGTH = re.compile(rf"(?:\s+|-)(?:in\s+)?({_AXIS})\b", re.I)


def _dimension(part, match):
    if not match["unit"] or _unit_name(match["unit"]) not in _LENGTHS:
        return ""
    axis = _AFTER_LENGTH.match(part, match.end()) or _BEFORE_LENGTH.search(part[:match.start()])
    return _AXES[axis[1].lower()] if axis else ""


@dataclass(frozen=True)
class _Measure:
    value: str
    operator: str
    basis: str
    event: str
    dimension: str
    excerpt: str


def _parts(text):
    """Keep a leading time phrase with the clause after its comma."""
    # Separate coordinated rules only where both sides have a measurement.
    for sentence in re.split(r"[;!?\n]|\.(?!\d)", text):
        if not sentence.strip():
            continue
        # "of all members" belongs to the percentage before it.
        matches = [m for m in _MEASURE.finditer(sentence)
                   if not (m["total"] and re.search(r"\bof\s+$", sentence[:m.start()], re.I))]
        start = 0
        for prev, cur in pairwise(matches):
            gap = sentence[prev.end():cur.start()]
            edge = _EDGE.search(gap)
            if edge:
                yield sentence[start:prev.end() + edge.start()].strip()
                start = prev.end() + edge.end()
        yield sentence[start:].strip()


def _measures(text, source):
    cursor = 0
    for part in _parts(text):
        start = text.index(part, cursor)
        cursor = start + len(part)
        excerpt = source[start:cursor]
        part = _leading_bound(part)
        for m in _MEASURE.finditer(part):
            total = m["total"]
            if not (total or m["op"] or m["percent"] or m["unit"] or m["value"][0] in "$£€"):
                continue
            tail = part[m.end():].lstrip()
            of = re.match(r"of\s+", tail, re.I)
            basis = _noun(tail[of.end():]) if of else (_noun(tail) if total else "")
            value = "all" if total else _value(m["value"]) + ("%" if m["percent"] else "")
            operator = _direction(m["op"])
            if not m["op"] and _APPROXIMATE.search(part[:m.start()]):
                operator = "~"
            event = _event(part, *m.span())
            if m["unit"]:
                value += " " + _unit_name(m["unit"])
            if total and not (basis and event):
                continue
            yield _Measure(value, operator, basis, event, _dimension(part, m), excerpt)


def _delta(old, new):
    """Pair changed evidence, ignoring the order of intact expressions."""
    def excess(rows, others):
        remaining = Counter(k for k, _ in others)
        for k, raw in rows:
            if remaining[k]:
                remaining[k] -= 1
            else:
                yield raw

    return {"removed": list(excess(old, new)), "added": list(excess(new, old))}


def _relations(rows, attr):
    result = defaultdict(list)
    for row in rows:
        result[row.value].append((getattr(row, attr), row.excerpt))
    return result


def _shortened(left, right):
    """A literal deletion or addition at an edge is stronger evidence than a paraphrase."""
    if len(left) != 1 or bool(left[0][0]) == bool(right[0][0]):
        return False
    short, full = sorted((left[0][1].casefold(), right[0][1].casefold()), key=len)
    return full.startswith(short + " ") or full.endswith(" " + short) or full.endswith(", " + short)


def _same_event_words(left, right):
    """A pronoun and its noun may trade places in otherwise identical clauses."""
    if len(left) != 1:
        return False

    def tokens(row):
        words = re.findall(r"[a-z]+", row[1].casefold())
        return Counter(_unit_name(w) if re.fullmatch(_TIME, w, re.I) else w for w in words)

    first, second = left[0], right[0]
    return (first[0].split()[:2] == second[0].split()[:2]
            and any(x[0].endswith((" it", " them")) for x in (first, second))
            and tokens(first) == tokens(second))


def _compare(old, new, attr):
    # Match by amount, never by sentence position.
    before, after = _relations(old, attr), _relations(new, attr)
    change = {"removed": [], "added": []}
    for anchor, left in before.items():
        right = after.get(anchor, [])
        if len(left) != len(right):
            continue
        if (attr != "operator" and any(not s for s, _ in left + right)
                and not _shortened(left, right)):
            continue
        if attr == "event" and _same_event_words(left, right):
            continue
        delta = _delta(left, right)
        for side in change:
            change[side].extend(delta[side])
    return change


def _swapped_pairs(old, new):
    """Check joint bindings when several rules use the very same amount."""
    def pairs(rows):
        return [((r.value, r.operator, r.basis, r.event), r.excerpt) for r in rows]

    if len(old) < 2 or len(old) != len(new):
        return
    for field in ("operator", "basis", "event"):
        if (Counter((r.value, getattr(r, field)) for r in old) !=
                Counter((r.value, getattr(r, field)) for r in new)):
            return
    delta = _delta(pairs(old), pairs(new))
    if delta["removed"]:
        return delta


def quantity_changes(original, text, masked_original=None, masked_text=None):
    """Evidence for changed units, bounds, percentage bases and event attachments."""
    a = mask_protected(masked_original if masked_original is not None else original, ())
    b = mask_protected(masked_text if masked_text is not None else text, ())
    out = {}
    old_units, new_units = list(_units(a)), list(_units(b))
    units = _delta(old_units, new_units)
    if units["removed"] or units["added"]:
        out["units"] = units
    old, new = list(_measures(a, original)), list(_measures(b, text))
    for field, name in (("operator", "comparators"), ("basis", "bases"),
                        ("event", "events"), ("dimension", "dimensions")):
        delta = _compare(old, new, field)
        if delta["removed"]:
            out[name] = delta
    if swapped := _swapped_pairs(old, new):
        out["assignments"] = swapped
    return out
