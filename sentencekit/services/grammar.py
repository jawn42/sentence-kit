"""Conservative word-order checks for short embedded English questions."""

from itertools import pairwise

from .inflection import BASE_VERBS, MODALS, inflected_base, verb_form

_CUES = set("know knows knew wonder wondering wondered remember explain confirm clarify understand".split())
_OBJECT_CUES = {"tell", "show", "remind", "ask", "told", "asked"}
_ADVERBIAL = {"when", "where", "why", "how"}
_WH = _ADVERBIAL | {"what", "who"}
_BE = {"is", "are", "am", "was", "were"}
_MODALS = frozenset(MODALS)
_DO = {"do", "does", "did"}
_PRONOUNS = {"i", "we", "you", "he", "she", "it", "they"}
_DEFINITE = {"the", "my", "our", "your", "his", "her", "their", "its"}
_BREAK = set("and or but so if that because as for of to by at in on with from after before".split())


# Look for a predicate boundary after a noun group only with these familiar verbs.
_BOUNDARIES = frozenset("""start end begin finish open close leave arrive go come work meet
    do need mean cost say take happen change""".split())
_DETERMINERS = _DEFINITE | {"a", "an"}


def _cue(tokens, i):
    """Require a local introducing verb directly before the question word."""
    return (tokens[i-1] in _CUES or
            i >= 2 and (tokens[i-2:i] == ["find", "out"] or
                        tokens[i-2] in _OBJECT_CUES and tokens[i-1] in {"me", "us", "them", "him", "her"}))


def _subject_end(wh, verb, body):
    # “Who will help” and “who did the design work” can already be correct.
    # Only move a modal past an explicit pronoun in a short object question.
    if wh == "who":
        if verb in _MODALS and len(body) == 2 and body[0] in _PRONOUNS and body[1] in BASE_VERBS:
            return 1
        return 0
    # Subject questions like “what is required” have no overt second subject.
    if body[0] in _PRONOUNS:
        return 1
    if body[0] not in _DEFINITE or len(body) < 2:
        return 0
    if verb not in _BE:
        return next((i for i in range(2, len(body)) if body[i] in _BOUNDARIES), 0)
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


def _suggestion(clause):
    wh, aux, *rest = clause
    verb = aux.casefold()
    body = [word.casefold() for word in rest]
    if verb not in _BE | _MODALS | _DO or _BREAK.intersection(body):
        return None
    # A short subject between question-only do and a final verb provides
    # structural evidence even when the verb is absent from the dictionary.
    short_subject = (wh.casefold() in _ADVERBIAL and verb in _DO and len(body) == 3
                     and body[0] in _DETERMINERS and body[1].isalpha()
                     and body[1] not in _PRONOUNS | _DETERMINERS)
    cut = 2 if short_subject else _subject_end(wh.casefold(), verb, body)
    if not 1 <= cut <= 5:
        return None
    subject, predicate = rest[:cut], rest[cut:]
    if verb in _DO:
        if not predicate:
            return None
        if short_subject and predicate[0] not in BASE_VERBS:
            word = predicate[0]
            if (not word.isalpha() or not word.islower() or inflected_base(word)
                    or word in _DO | _BE | _MODALS | _PRONOUNS | _DETERMINERS | {"not", "never"}):
                return None
            return (f"Check the order of this embedded question. Put “{' '.join(subject)}” "
                    f"after “{wh}” and check the tense of “{word}”.")
        if verb != "do":
            base = predicate[0]
            # A pronoun followed by a known verb and an overt object gives
            # us a second reliable boundary, as in “they brought the keys”.
            has_object = (body[0] in _PRONOUNS and len(predicate) >= 3
                          and predicate[1].casefold() in _DETERMINERS)
            if verb == "does" and body[0] in {"i", "we", "you", "they"}:
                return None
            if base not in BASE_VERBS or base == "be" or not (short_subject or base in _BOUNDARIES or has_object):
                return None
            predicate[0] = verb_form(base, past=verb == "did")
    else:
        if verb in _MODALS and not predicate:
            return None
        predicate.insert(0, aux)
    proposal = " ".join([wh, *subject, *predicate])
    return f"Use statement word order in the embedded question. Try “{proposal}”."


def indirect_hints(words, surface):
    """Yield a review hint for a final embedded clause, with absolute offsets."""
    if len(words) < 4:
        return
    text = words[0].string
    tokens = [word[0].casefold() for word in words]
    # Do not edit a quotation or bridge punctuation between the cue and clause.
    gaps = [text[a.end():b.start()] for a, b in pairwise(words)]
    for i in range(max(1, len(words) - 10), len(words) - 2):
        if tokens[i] not in _WH or not _cue(tokens, i):
            continue
        start = words[max(0, i-2)].start() - words[0].start()
        if "\0" in surface[start:] or any(not gap.isspace() for gap in gaps[max(0, i-2):]):
            continue
        if suggestion := _suggestion([word[0] for word in words[i:]]):
            yield {"rule": "indirect_question", "kind": "review",
                   "span": [words[i].start(), words[-1].end()],
                   "suggestion": suggestion}
            return
