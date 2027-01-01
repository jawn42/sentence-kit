"""Validate familiar English verb patterns before rendering a plan."""

import re

from .compose import IMPLICIT_ACTORS
from .deadlines import is_time_expression
from .inflection import BASE_VERBS, CONTRACTIONS, inflected_base, is_supported_base

_OBJECT = frozenset("""have send submit resubmit attach select upload publish approve review
    provide include require contain give put place assign reassign forward postpone reschedule""".split()) | {
    "fill out", "send back", "send out", "put off", "put away", "put down", "carry out", "take down",
}
_LINK = {"be", "seem", "become"}
RECIPIENT_PREP = {
    base: prep
    for prep, bases in (
        ("to", "give send show offer tell lend teach read write bring hand mail pass sell forward assign reassign"),
        ("for", "buy make get find"),
    )
    for base in bases.split()
}
_PREPOSITIONS = {
    "listen": ("to", "for"),
    "arrive": ("at", "in"),
    "depend": ("on", "upon"),
    "belong": ("to",),
    "participate": ("in",),
    "comply": ("with",),
}
# These expressions can stand alone in conversation, but an isolated plan
# needs the object or the context that distinguishes the intended use.
_CONTEXT = {
    "fill in": ("for",),
    "move on": ("to", "from"),
    "carry on": ("with",),
    "go on": ("to", "with"),
}
_LOCATION = (r"(?:on|in|at|under|over|onto|into|inside|outside|near|by|between|behind|beside|"
             r"above|below|next to|in front of|back in|back on)")
_PLACE = re.compile(rf"(?:{_LOCATION} (?P<target>\S.*)|away|back|down|here|there|inside|outside)")
# Vague times can also follow a locative preposition, even though they would
# fail the stricter deadline grammar.
_TIME_ONLY = re.compile(r"(?:the )?(?:(?:same|next|following|last|this) )?"
                        r"(?:morning|afternoon|evening|night|weekend|day|week|month|year)|\d{1,2}")
# The caller may supply the entire object and location together. Require two
# short noun phrases so “the file on Friday” cannot accidentally satisfy put.
_NOUN = r"(?:a|an|the|our|your|their|his|her|my|this|that|these|those)(?: [a-z'-]+){1,4}"
_INLINE_PLACE = re.compile(rf"(?:{_NOUN}|it|them) {_LOCATION} (?P<target>{_NOUN})")
# In these expressions, “place” describes the transaction itself.
_TRANSACTION = re.compile(
    r"(?:(?:a|an|another|the|our|your|their|his|her|my|this|that|these|those) (?:[a-z-]+ ){0,2})?"
    r"(?:orders?|calls?|bids?|bets?|wagers?|holds?|reservations?|ads?|advertisements?)"
    r"(?: (?:for|on|to|with) .+)?")
_END_PREP = re.compile(r" (?:to|with|for|on|about|into|of|at|from)$")
_EXPAND = {short: full for full, short in CONTRACTIONS.items()}
_OBJECT_PRONOUN = {"i": "me", "we": "us", "you": "you"}
_SECOND_ACTION = re.compile(
    r"\b(?:and(?: then)?|then|or) (?:please )?([a-z]+) "
    r"(?:the|a|an|this|that|these|those|my|your|their|our|it|them)\b")


def _plain(text):
    return " ".join(text.casefold().replace("’", "'").split())


def normalize_frame(action, fields):
    """Resolve one lexical verb for raw, inflected and split-particle plans."""
    if not action:
        return ""
    # A raw auxiliary can contain a participle. Leave passive constructions
    # alone, as the patient is already represented by the passive subject.
    first, space, rest = action.partition(" ")
    lexical = _EXPAND.get(first, first) + space + rest
    lexical = re.sub(r"^(?:have|has|had)(?: not)? (?:to )?(?=\w+)", "", lexical)
    lexical = re.sub(r"^(?:am|is|are|was|were|be|been)(?: not)? (?=\w+ing\b)", "", lexical)
    head, space, tail = lexical.partition(" ")
    frame = (inflected_base(head) or head) + space + tail
    # plan() owns its kwargs. Merge only a known particle so later agreement
    # and pronoun placement see the same construction as the required slots.
    for field in ("complement", "object"):
        part = _plain(fields.get(field, ""))
        if part and " " not in part and fields[field].isprintable() and is_supported_base(f"{frame} {part}"):
            fields["verb"] = fields["verb"].strip(" ") + " " + part
            del fields[field]
            frame += " " + part
    return frame


def _begins(text, prepositions):
    return any(text.startswith(prep + " ") for prep in prepositions)


def starts_time_phrase(tail):
    """A phrase like “the next day” can modify a verb without being its object."""
    tail = tail.lstrip().casefold()
    match = _TIME_ONLY.match(tail)
    return bool(match and (match.end() == len(tail) or tail[match.end()].isspace()))


def _location(match):
    if not match or not match["target"]:
        return match is not None
    target = match["target"]
    when, _, part = target.rpartition(" ")
    if part in {"morning", "afternoon", "evening", "night"} and when and is_time_expression(when):
        return False
    return not (_TIME_ONLY.fullmatch(target) or is_time_expression(target))


def _needs_location(frame, obj):
    if frame not in {"put", "place"} or (frame == "place" and _TRANSACTION.fullmatch(obj)):
        return False
    return not _location(_INLINE_PLACE.fullmatch(obj))


def required_arguments(frame, fields):
    """Return field-specific questions. Never infer a destination or object."""
    required = {}
    complement = _plain(fields.get("complement", ""))
    if frame in _CONTEXT:
        if not _begins(complement, _CONTEXT[frame]):
            required["object"] = f"What object or context completes “{frame}”?"
    elif frame in _OBJECT or _END_PREP.search(frame) or frame == "arrive in":
        required["object"] = "What does the action apply to?"
    if "recipient" in fields:
        required.setdefault("object", "What does the action apply to?")
    if frame in _LINK and "object" not in fields:
        required["complement"] = "What description or state completes the sentence?"
    if _needs_location(frame, _plain(fields.get("object", ""))):
        required["complement"] = "Where does the object go?"
    return required


def validate_fields(intent, frame, fields):
    """Reject conflicting slots and extra predicates hidden in a fragment."""
    obj = _plain(fields.get("object", ""))
    complement = _plain(fields.get("complement", ""))
    actor = _plain(IMPLICIT_ACTORS.get(intent, fields.get("subject", "")))
    recipient = _plain(fields.get("recipient", ""))
    if frame in RECIPIENT_PREP and complement.startswith(RECIPIENT_PREP[frame] + " "):
        recipient = complement.partition(" ")[2]
    if recipient and (actor == recipient or _OBJECT_PRONOUN.get(actor) == recipient):
        raise ValueError("The actor and recipient match. Name another recipient or use an explicit reflexive.")
    if _needs_location(frame, obj) and complement and not _location(_PLACE.fullmatch(complement)):
        raise ValueError("Give the destination in complement, such as 'on the shelf'.")
    if frame in _PREPOSITIONS and obj and not _begins(obj, _PREPOSITIONS[frame]):
        choices = " or ".join(f"'{frame} {p}'" for p in _PREPOSITIONS[frame])
        raise ValueError(f"Use {choices} with the object. Choose the intended preposition.")
    if frame in _PREPOSITIONS and complement:
        prep, _, tail = complement.partition(" ")
        # A purpose infinitive ("arrived to help") and an adjunct such as
        # "on Monday" can follow a complete verb without a direct object.
        unlicensed = prep == "of" or (prep == "to" and "to" not in _PREPOSITIONS[frame]
                                      and tail.split(" ", 1)[0] not in BASE_VERBS)
        if prep in {"the", "an", "a"} or unlicensed or (prep in _PREPOSITIONS[frame] and not tail):
            choices = " or ".join(_PREPOSITIONS[frame])
            raise ValueError(f"Check the complement of “{frame}”. Use {choices} before its noun phrase.")
    if frame in {"move on", "go on"} and obj and not _begins(obj, _CONTEXT[frame]):
        raise ValueError(f"Supply a preposition before the object of “{frame}”.")
    if _END_PREP.search(frame) and obj.startswith(frame.rpartition(" ")[2] + " "):
        raise ValueError("Specify the preposition only once, in the verb field.")
    for key in ("verb", "object", "complement"):
        value = _plain(fields.get(key, ""))
        if any(m[1] in BASE_VERBS for m in _SECOND_ACTION.finditer(value)):
            raise ValueError(f"Use actions or clauses for separate predicates instead of combining them in {key}.")
    if re.search(r"\b(?:if|unless|because|and|but|then)\b", frame):
        raise ValueError("Use the condition, reason or actions fields instead of a clause in verb.")
    head, _, rest = frame.partition(" ")
    if rest and (head in _OBJECT or head in _PREPOSITIONS) and not is_supported_base(frame):
        raise ValueError("Supply the verb and its object in separate fields.")
