"""Conservative number and finite verb analysis shared by the writing rules."""

from .inflection import BASE_VERBS, CONTRACTIONS, FINITE_FORMS, THIRD_BASES, agreement_conflict, verb_form

_IRREGULAR = set("children people men women teeth feet mice geese oxen criteria phenomena".split())
# Mass nouns and invariant forms give insufficient evidence for agreement.
_UNCERTAIN = set("""news series species means headquarters crossroads premises corps blues aids
    measles diabetes rabies mumps molasses physics mathematics economics statistics politics
    electronics logistics ethics linguistics genetics mechanics athletics acoustics classics
    dynamics optics robotics gymnastics analytics data staff police cattle sheep deer""".split())
_SINGULAR = set("lens chaos cosmos ethos pathos canvas gas bias atlas compass alias".split())
_NEGATIVE = {short: full.split()[0] for full, short in CONTRACTIONS.items()}
_AUX = {"are": "is", "were": "was", "is": "are", "was": "were"}


def noun_number(head):
    """Classify an isolated common noun. An ambiguous form can remain unclassified."""
    if head in _UNCERTAIN or not head.replace("-", "").isalpha():
        return None
    if head in _IRREGULAR:
        return "plural"
    if head in _SINGULAR or head.endswith(("ss", "us", "is")):
        return "singular"
    return "plural" if head.endswith("s") else "singular"


def finite(word):
    return word in BASE_VERBS or word in FINITE_FORMS or word.replace("’", "'") in _NEGATIVE


def agreement_form(number, word):
    """Return the agreeing form only when the supplied finite form conflicts."""
    raw = word.replace("’", "'")
    verb = _NEGATIVE.get(raw, word)
    if verb in {"am", "be"} or not number:
        return None
    if not agreement_conflict("it" if number == "singular" else "they", verb):
        return None
    if verb in _AUX:
        form = _AUX[verb]
    elif number == "singular" and verb in BASE_VERBS:
        form = verb_form(verb, False)
    else:
        form = THIRD_BASES.get(verb)
    if form and raw in _NEGATIVE:
        return CONTRACTIONS[form + " not"].replace("'", word[-2])
    return form
