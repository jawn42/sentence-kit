"""Conservative word-order checks for short embedded English questions."""

from itertools import pairwise

_CUES = set("know knows knew wonder wondering wondered remember explain confirm clarify understand".split())
_OBJECT_CUES = {"tell", "show", "remind", "ask", "told", "asked"}
_WH = {"what", "when", "where", "why", "how"}
_BE = {"is", "are", "am", "was", "were"}
_MODALS = {"can", "could", "will", "would", "should", "must"}
_DO = {"do", "does", "did"}
_PRONOUNS = {"i", "we", "you", "he", "she", "it", "they"}
_DEFINITE = {"the", "my", "our", "your", "his", "her", "their", "its"}
_BREAK = set("and or but so if that because as for of to by at in on with from after before".split())
_QUOTES = ('"', "'", "“", "”", "‘", "’", "`")

# A closed list marks likely predicate boundaries after noun phrases. Explicit
# forms avoid inventing past tenses when removing question-only do/does/did.
_FORMS = {
    "start": ("starts", "started"), "end": ("ends", "ended"),
    "begin": ("begins", "began"), "finish": ("finishes", "finished"),
    "open": ("opens", "opened"), "close": ("closes", "closed"),
    "leave": ("leaves", "left"), "arrive": ("arrives", "arrived"),
    "go": ("goes", "went"), "come": ("comes", "came"),
    "work": ("works", "worked"), "meet": ("meets", "met"),
    "do": ("does", "did"), "need": ("needs", "needed"),
    "mean": ("means", "meant"), "cost": ("costs", "cost"),
    "say": ("says", "said"), "take": ("takes", "took"),
    "happen": ("happens", "happened"), "change": ("changes", "changed"),
}


def _cue(tokens, i):
    """Require a local introducing verb directly before the question word."""
    return (tokens[i-1] in _CUES or
            i >= 2 and (tokens[i-2:i] == ["find", "out"] or
                        tokens[i-2] in _OBJECT_CUES and tokens[i-1] in {"me", "us", "them", "him", "her"}))


def _subject_end(wh, verb, body):
    # Subject questions like “what is required” have no overt second subject.
    if body[0] in _PRONOUNS:
        return 1
    if body[0] not in _DEFINITE or len(body) < 2:
        return 0
    if verb not in _BE:
        return next((i for i in range(2, len(body)) if body[i] in _FORMS), 0)
    if wh == "what" and body[0] == "the" and body[1] in {"same", "matter", "case", "opposite"}:
        return 0
    if len(body) >= 4 and body[-2:] in (["being", "held"], ["taking", "place"]):
        return len(body) - 2
    if len(body) > 2 and body[-1] in {"due", "ready", "available", "scheduled", "held",
                                      "late", "open", "closed", "doing", "missing"}:
        return len(body) - 1
    # An unfamiliar participle could be a predicate, as in “the band playing”.
    # Do not strand it before the auxiliary when a boundary is uncertain.
    if len(body) > 2 and (body[-1].endswith(("ing", "ed")) or
                          body[-1] in {"now", "today", "tomorrow", "yesterday", "again"}):
        return 0
    return len(body) if wh in {"what", "when", "where"} else 0


def _order(clause):
    wh, aux, *rest = clause
    verb = aux.casefold()
    body = [word.casefold() for word in rest]
    if verb not in _BE | _MODALS | _DO or _BREAK.intersection(body):
        return None
    cut = _subject_end(wh.casefold(), verb, body)
    if not 1 <= cut <= 5:
        return None
    subject, predicate = rest[:cut], rest[cut:]
    if verb in _DO:
        if not predicate:
            return None
        if verb != "do":
            forms = _FORMS.get(predicate[0])
            if not forms:
                return None
            predicate[0] = forms[0 if verb == "does" else 1]
    else:
        if verb in _MODALS and not predicate:
            return None
        predicate.insert(0, aux)
    return " ".join([wh, *subject, *predicate])


def indirect_hints(words):
    """Yield a review hint for a final embedded clause, with absolute offsets."""
    if len(words) < 4:
        return
    text = words[0].string
    tokens = [word[0].casefold() for word in words]
    # Do not edit a quotation or bridge punctuation between the cue and clause.
    gaps = [text[a.end():b.start()] for a, b in pairwise(words)]
    if (text[:words[0].start()].rstrip().endswith(_QUOTES)
            or text[words[-1].end():].lstrip(".!?").startswith(_QUOTES)
            or any(c in gap for gap in gaps for c in _QUOTES)):
        return
    for i in range(max(1, len(words) - 10), len(words) - 2):
        if tokens[i] not in _WH or not _cue(tokens, i):
            continue
        if any(not gap.isspace() for gap in gaps[max(0, i-2):]):
            continue
        proposal = _order([word[0] for word in words[i:]])
        if proposal:
            yield {"rule": "indirect_question", "kind": "review",
                   "span": [words[i].start(), words[-1].end()],
                   "suggestion": f"Use statement word order in the embedded question. Try “{proposal}”."}
            return
