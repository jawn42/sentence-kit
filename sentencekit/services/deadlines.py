"""Validate supplied deadlines without consulting a clock or the system locale."""

import re
from datetime import date

_WEEKDAY = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
_MONTHS = "january february march april may june july august september october november december".split()
_MONTH = "(?:" + "|".join(_MONTHS) + ")"
_RELATIVE = re.compile(rf"today|tomorrow|tonight|(?:this|tomorrow) (?:morning|afternoon|evening)|"
                       rf"(?:this|next) (?:{_WEEKDAY}|week|month|quarter|year)", re.I)
_NAMED = re.compile(rf"(?:({_MONTH}) ([0-9]{{1,2}})(st|nd|rd|th)?|"
                    rf"([0-9]{{1,2}}) ({_MONTH}))(?:,? ([0-9]{{4}}))?")
_ISO = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_NUMERIC = re.compile(r"([0-9]{1,2})/([0-9]{1,2})(?:/([0-9]{2}|[0-9]{4}))?")
_CLOCK = (r"(?:noon|midnight|(?:0?[1-9]|1[0-2])(?::[0-5]\d)? ?[ap]\.?m\.?|(?:[01]?\d|2[0-3]):[0-5]\d)"
          r"(?: (?:UTC|GMT|[ECMP][SD]?T))?")
_PERIOD = re.compile(r"(?:the )?(?:end of (?:the )?(?:day|week|month|quarter|year)|close of business|EOD|COB)"
                     rf"(?: (?:on )?(?:(?:this|next) )?{_WEEKDAY})?", re.I)
_DURATION = re.compile(r"([1-9]\d*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|an?) "
                       r"((?:business )?(?:minutes?|hours?|days?|weeks?|months?))", re.I)
_MOMENT = re.compile(rf"{_CLOCK}(?: (on )?(.+))?", re.I)
_CALENDAR = re.compile(rf"(.+?)(?:,? (?:at )?{_CLOCK})?", re.I)
_PREFIX = re.compile(r"(by|before|on|at|within|no later than) +", re.I)


def _possible_date(year, month, day):
    # The 2000s contain every possible leap-year ending, including 00.
    # Use them only to test possibility, never to expand a supplied date.
    year = int(year) if year and len(year) == 4 else 2000 + int(year or 0)
    try:
        date(year, int(month), int(day))
    except ValueError:
        return False
    return True


def _calendar_date(value, *, on=False):
    if re.fullmatch(_WEEKDAY, value, re.I) or (not on and _RELATIVE.fullmatch(value)):
        return True
    if match := _ISO.fullmatch(value):
        return _possible_date(*match.groups())
    if match := _NUMERIC.fullmatch(value):
        # Preserve slash dates when either day/month or month/day is possible.
        a, b, year = match.groups()
        return _possible_date(year, a, b) or _possible_date(year, b, a)
    if match := _NAMED.fullmatch(value.lower()):
        month, day, ordinal, day_first, month_last, year = match.groups()
        day = int(day or day_first)
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day if day < 20 else day % 10, "th")
        if ordinal and ordinal != suffix:
            return False
        return _possible_date(year, _MONTHS.index(month or month_last) + 1, day)
    return False


def _duration(value):
    match = _DURATION.fullmatch(value.lower())
    if not match:
        return False
    count, unit = match.groups()
    if count in {"a", "an"}:
        return not unit.endswith("s") and count == ("an" if unit == "hour" else "a")
    return unit.endswith("s") == (count not in {"1", "one"})


def _moment(value, prep=""):
    if prep != "on":
        if _PERIOD.fullmatch(value):
            return True
        if match := _MOMENT.fullmatch(value):
            on, calendar = match.groups()
            return not calendar or _calendar_date(calendar, on=bool(on))
    if prep != "at" and (match := _CALENDAR.fullmatch(value)):
        return _calendar_date(match[1], on=prep == "on")
    return False


def is_time_expression(text: str) -> bool:
    """Recognize a date, clock, period or duration without a leading preposition."""
    return _moment(text) or _duration(text)


def deadline_phrase(text):
    """Choose 'by' only for a recognized date or time. Preserve explicit limits."""
    prefix = _PREFIX.match(text)
    prep = prefix[1].lower() if prefix else "by"
    value = text[prefix.end():] if prefix else text
    valid = _duration(value) if prep == "within" else _moment(value, prep)
    if not valid:
        raise ValueError("What date, time or interval applies? Use a deadline such as Friday, "
                         "before noon or within two days.")
    return prep + " " + value
