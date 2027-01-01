"""English word spans and a deterministic, approximate Flesch Reading Ease score."""

import re

MAX_SENTENCES = 50
MAX_CHARACTERS = 5000
WORD_LIMITS = {"everyday": 25, "procedure": 20}


def word_limit(profile, override):
    """Use the supplied limit or the default for this writing profile."""
    return override if override is not None else WORD_LIMITS.get(profile, WORD_LIMITS["everyday"])


# Keep the last period of an abbreviation in the gap between words. This lets
# us distinguish an initialism followed by a new sentence from a decimal point.
_WORD = re.compile(
    r"(?P<marker>^[ \t]*\d+[.)][ \t]+)"
    r"|(?:[A-Za-z]\.)+[A-Za-z]\b"
    r"|[^\W_]+(?:[-'’‐‑][^\W_]+|(?<=\d)[.,]\d+)*",
    re.MULTILINE,
)
_HONORIFICS = {"mr", "mrs", "ms", "mx", "dr", "prof", "rev", "sr", "jr"}
_CONTINUATIONS = {"e.g", "i.e", "vs", "fig", "approx"}
_TIME_SUFFIXES = set("monday tuesday wednesday thursday friday saturday sunday "
                     "et ct mt pt est edt cst cdt mst mdt pst pdt utc gmt".split())


def _boundary(previous: re.Match[str], current: re.Match[str]) -> bool:
    gap = previous.string[previous.end():current.start()]
    if re.search(r"[\r\n!?]", gap):
        return True
    if "." not in gap and "…" not in gap:
        return False
    word = previous.group()
    lower = word.casefold()
    if lower in _HONORIFICS or lower in _CONTINUATIONS:
        return False
    if lower == "no" and current.group()[0].isdigit():
        return False
    if lower in {"a.m", "p.m"} and current.group().casefold() in _TIME_SUFFIXES:
        return False
    if gap == "." and current.group()[0].islower():  # e.g. a domain name
        return False
    if lower in {"u.s", "u.k"} and current.group() in {"Department", "Government", "Office"}:
        return False
    # Common case of an abbreviation within a clause, e.g. "the U.S. portal".
    if ("." in word or lower in {"etc", "inc", "dept"}) and current.group()[0].islower():
        return False
    return True


def tokenize(text: str) -> list[list[re.Match[str]]]:
    """Split at sentence punctuation and line breaks, preserving source offsets."""
    sentences: list[list[re.Match[str]]] = []
    for word in _WORD.finditer(text):
        if word.lastgroup == "marker":
            continue
        if not sentences or _boundary(sentences[-1][-1], word):
            sentences.append([])
        sentences[-1].append(word)
    return sentences


def _syllables(part: str) -> int:
    """Count vowel groups with common silent endings and a one-syllable floor."""
    letters = part.replace(".", "")
    if letters.isalpha() and ("." in part or (letters.isupper() and len(letters) <= 3)):
        return len(letters) + letters.lower().count("w")
    word = part.casefold().replace("’", "'").split("'")[0]
    count = len(re.findall(r"[aeiouy]+", word))
    if re.search(r"[^aeiouy]e$", word) and not re.search(r"[^aeiouy]le$", word):
        count -= 1
    elif re.search(r"[^aeiouydt]ed$", word):
        count -= 1
    elif re.search(r"[^aeiouyszcgx]es$", word) and not word.endswith(("shes", "ches")):
        count -= 1
    return max(1, count)


def metrics(sentences: list[list[re.Match[str]]]) -> dict:
    """Use the unbounded Flesch formula. No readable words means no score."""
    words = sum(map(len, sentences))
    syllables = sum(
        _syllables(part)
        for sentence in sentences
        for word in sentence
        for part in re.split(r"[-‐‑]", word.group())
    )
    score = None
    if words:
        score = round(206.835 - 1.015 * words / len(sentences) - 84.6 * syllables / words, 1)
    return {
        "words": words,
        "sentences": len(sentences),
        "estimated_syllables": syllables,
        "estimated_flesch_reading_ease": score,
    }
