"""Local English patterns and, separately, distances for a supplied dependency tree."""

# Only verbs with a separable sense. This small lexicon also serves the composer.
_PHRASALS = {
    "fill fills filled filling": "in out",
    "turn turns turned turning": "in on off",
    "carry carries carried carrying": "out",
    "hand hands handed handing": "in out over",
    "send sends sent sending": "back out",
    "set sets setting": "up",
    "pick picks picked picking": "up",
    "put puts putting": "off",
    "take takes took taken taking": "down",
    "point points pointed pointing": "out",
    "write writes wrote written writing": "down",
    "look looks looked looking": "up",
    "call calls called calling": "off",
    "bring brings brought bringing": "up",
    "check checks checked checking": "in off out",
    "switch switches switched switching": "on off",
    "drop drops dropped dropping": "off",
    "shut shuts shutting": "down off",
    "cross crosses crossed crossing": "out",
    "print prints printed printing": "out",
}
_FORMS = {form: (verbs.split()[0], particles.split())
          for verbs, particles in _PHRASALS.items() for form in verbs.split()}
SEPARABLE = frozenset(f"{base} {p}" for base, parts in _FORMS.values() for p in parts)

_DETERMINERS = set("a an the our my your its their his her this that these those each every".split())
OBJECT_PRONOUNS = frozenset("it them me us him her you".split())
_BOUNDARY = set("and or but so because if although while then".split())
_CLAUSE = _BOUNDARY | set("as once unless when until before after since where whether whenever".split())
_OBJECT_START = _DETERMINERS | OBJECT_PRONOUNS
_TAIL = _CLAUSE | set("by for to with from today tomorrow now please again too".split())
_RELATIVE = {"that", "which", "who", "whom"}
_MODIFIER = _RELATIVE | set("of for with from on in under during after before by".split())
_FINITE = set("am is are was were has have had do does did may might must will would "
              "can could should shall needs need requires require remains remain".split())


def particle_lemma(word: str) -> str:
    """Return the base verb for a known phrasal verb form, else lowercase the input."""
    word = word.casefold()
    return _FORMS[word][0] if word in _FORMS else word


def _link(kind, left, right, advice=""):
    return {"kind": kind, "left": left, "right": right, "distance": right - left,
            "intervening": right - left - 1, "flag": bool(advice), "advice": advice}


def _particle_links(words):
    # A later preposition often starts a new phrase ("fill the form in your browser").
    # Require a likely object start and a plausible end. Avoid counting a particle
    # twice when the object includes another verb ("the form I sent you ... out").
    claimed = set()
    for i, verb in enumerate(words[:-1]):
        if verb not in _FORMS:
            continue
        particles = _FORMS[verb][1]
        for j in range(i + 1, min(len(words), i + 32)):
            part = words[j]
            if part in _CLAUSE or j in claimed:
                break
            if part not in particles:
                continue
            following = words[j + 1] if j + 1 < len(words) else ""
            if part == "out" and following == "of":
                continue
            gap = j - i - 1
            if gap:
                if words[i + 1] not in _OBJECT_START or (following and following not in _TAIL):
                    continue
                # Prefer a nearer adjacent verb in “fill the form I sent out”.
                if words[j - 1] in _FORMS and part in _FORMS[words[j - 1]][1]:
                    continue
            advice = ""
            if gap >= 5:
                advice = f"Try moving “{part}” next to “{verb}” before the long object."
            elif not gap and following in OBJECT_PRONOUNS and j + 2 == len(words):
                advice = f"If “{following}” is the object, try “{verb} {following} {part}”."
            yield _link("verb_particle", i, j, advice)
            claimed.add(j)
            break


def _subject_link(words, limit):
    # Narrow shape: opening noun phrase + modifier + finite verb. A relative
    # clause can have its own auxiliary, as in “the plans that were sent ... are”.
    if not words or words[0] not in _DETERMINERS:
        return None
    for marker in range(1, min(6, len(words))):
        word = words[marker]
        if word in _MODIFIER:
            break
        if word in _FINITE | _BOUNDARY | {"said", "wrote", "made", "sent"} or word.endswith("ed"):
            return None
    else:
        return None
    if marker < 2:
        return None
    subject = marker - 1
    relative = words[marker] in _RELATIVE
    for i in range(marker + 1, len(words)):
        word = words[i]
        if word in _BOUNDARY | _RELATIVE:
            return None
        if word not in _FINITE:
            continue
        if relative and (i == marker + 1 or i == marker + 2 and words[i - 1] in
                         {"i", "we", "they", "he", "she", "it", "you"}):
            relative = False
            continue
        if i - subject - 1 > limit:
            return _link("subject_verb", subject, i,
                         f"Try moving the detail between “{words[subject]}” and “{word}” "
                         "to the end or a separate sentence.")
        return None
    return None


def _tree_metrics(heads, n):
    if not isinstance(heads, list) or len(heads) != n:
        raise ValueError(f"Expected one dependency head per word ({n} heads).")
    if any(type(h) is not int or not 0 <= h <= n for h in heads):
        raise ValueError(f"Dependency heads must be integers from 0 to {n}.")
    if heads.count(0) != 1:
        raise ValueError("Exactly one word must have head 0 (the root).")
    # A path to an already verified word also reaches the root. Mark it once
    # so even a deep chain takes linear time without recursive calls.
    verified = {0}
    for index in range(1, n + 1):
        path = set()
        node = index
        while node not in verified:
            if node in path:
                raise ValueError(f"Cycle in dependency heads at word {node}.")
            path.add(node)
            node = heads[node - 1]
        verified.update(path)
    total = sum(abs(i - h) for i, h in enumerate(heads, 1) if h)
    return {"total_distance": total, "mean_distance": total / (n - 1) if n > 1 else 0.0,
            "edges": n - 1, "root": heads.index(0) + 1}


def analyze(words: list[str], *, gap_limit: int = 5, heads: list[int] | None = None) -> dict:
    """Inspect one sentence. Pattern indexes are zero-based and are estimates.

    gap_limit permits that many words between an inferred subject and verb.
    A separable verb with five or more intervening words gets a review prompt.
    Full-tree distances use only supplied one-based head indexes, with 0 for root.
    """
    if type(gap_limit) is not int or gap_limit < 0:
        raise ValueError("gap_limit must be a nonnegative integer.")
    tree = None if heads is None else _tree_metrics(heads, len(words))
    lower = [w.casefold() for w in words]
    links = list(_particle_links(lower))
    if subject := _subject_link(lower, gap_limit):
        links.insert(0, subject)
    return {"links": links, "tree": tree}
