"""Conservative, one-sentence lookback for a named item and its pronoun."""
import re

from .antecedents import EXPLETIVE, paired_reference
from .frames import RECIPIENT_PREP
from .inflection import inflected_base
from .readability import tokenize
from .roles import PEOPLE, role_number

_REFERENCE = re.compile(
    r"^(?P<subject>this|that|it|they|these|those)\s+(?:is|are|was|were|will|can|must|should|"
    r"needs?|means?|blocks?|requires?|seems?|looks?)\b|"
    r"\b(?:send|review|submit|approve|update|check|share|fix|change|finish|do)\s+(?P<object>it|this|that|them)$",
    re.I)
# Recognize an introduced object ("I attached a ...") or a topic with a
# simple status ("The ... is ready"). Do not guess from the last noun alone.
_INTRO = re.compile(
    r"^(?:(?:i|we|you|they|he|she)(?:['’]ve| have| has| had)? (?:also |just |already )?"
    r"(?:made|created|attached|sent|shared|prepared|reviewed|updated|recorded|uploaded|"
    r"received|wrote|written|included|provided|added|found|posted|drafted|published|built|opened|"
    r"downloaded|saved|saw|finished|checked)|"
    r"(?:can|could|may) (?:i|we) (?:send|show|forward|pass|hand|give|lend) you|"
    r"here (?:is|are)|there (?:is|are)|(?:please )?(?:open|select|download|find|read|review|check)) ")
_STATUS = re.compile(r" (?:is|are|was|were) (?:now |already )?"
                     r"(?:ready|available|attached|complete|missing|open|closed|updated|submitted|approved|"
                     r"dry|wet|clean|dirty|damaged|broken|empty|full|locked|unlocked)$")
_DETERMINER = set("a an the this that these those my our their your one".split())
_CONNECTORS = set("and or nor but while as which who whose with if because than before after when "
                  "along except since through although".split())
_NON_NOUN = set("a an the it they this these that those is are was were has have from into in to at "
                "on of for by about under over we you he she i me her him us them".split())
# Only resolve familiar concrete things. A singular person could be 'they'.
_ITEMS = set("""account attachment article assignment audit budget calendar change chart checklist clip
    copy dashboard dataset demo diagram document draft email example file folder form formletter
    field graph guide image instruction invoice item letter link list map memo message model note
    package page payment photo plan policy portal presentation project proposal question questionnaire
    receipt record recording report request response schedule screenshot script sheet slide spreadsheet
    summary survey table task template test ticket tool update version video walkthrough window workbook
    workflow worksheet bag book box bowl camera card chair compass envelope key manual menu notebook
    pencil plate remote sample suitcase tablet umbrella catalog catalogue poem story essay chapter
    contract proof lease stamp parcel apron blanket cloth coat dress glove jacket napkin
    pillow shirt sock sweater towel uniform basket cup dish drawer lamp shelf tray""".split())


def _topic(words):
    """Return a single likely introduced noun phrase and its number, or abstain."""
    if not words or len(words) > 32:
        return None
    surfaces = [word[0].casefold() for word in words]
    sentence = " ".join(surfaces)
    raw = words[0].string[words[0].start():words[-1].end()]
    if _CONNECTORS.intersection(surfaces) or re.search(r"[,;:/()—]", raw):
        return None
    intro = _INTRO.match(sentence)
    status = _STATUS.search(sentence)
    if intro:
        first, last = intro[0].count(" "), len(words)
        # A purpose phrase can name another item. Retain the direct object,
        # never the noun inside that phrase ("a guide for the new system").
        if "for" in surfaces[first:]:
            last = surfaces.index("for", first)
    elif status:
        first, last = 0, len(words) - status[0].count(" ")
    else:
        return None
    noun = surfaces[first:last]
    if not noun or len(noun) > 7:
        return None
    body = noun[1:] if noun[0] in _DETERMINER else noun
    if not body or _NON_NOUN.intersection(body):
        return None
    head = body[-1]
    plural = head.endswith("s") and head not in _ITEMS
    base = head.removesuffix("s") if plural else head
    if base.endswith("ie") and plural:
        base = base[:-2] + "y"
    if base not in _ITEMS:
        return None
    if plural and noun[0] in {"a", "an", "this", "that", "one"}:
        return None
    if not plural and noun[0] in {"these", "those"}:
        return None
    return words[first].string[words[first].start():words[last-1].end()], plural


def object_pronoun(previous, noun):
    """Shorten only a single recognized object from the adjacent sentence."""
    topic = _topic(tokenize(previous)[-1])
    if topic:
        mention, plural = topic
        head = noun.casefold().split(" for ", 1)[0]
        if mention.casefold() == head:
            return "them" if plural else "it"
    return None


_OBJECT = re.compile(r"\b(?P<head>[a-z]+)\s+(?P<ref>it|them|this|that|these|those|him|her)(?=\s|$|,)", re.I)
_FOLLOW = re.compile(r"(?:$|,|\s+(?:to|for|by|on|at|in|within|before|after|if|and|but|so|because|"
                     r"up|out|off|down|back|over|with|from|about|into|until|again|now|today|tomorrow)\b)", re.I)
_CLAUSE_OPENERS = set("if when once unless after before until because whether as since that while though".split())


def _plural_audience(previous):
    if not previous:
        return None
    text = previous[0].string[previous[0].start():previous[-1].end()]
    match = re.fullmatch(r"(the ([a-z]+)) (?:are|were) ([a-z]+)(?: (?:a|an|the) ([a-z]+))?", text, re.I)
    if not match or (role_number(match[1]) != "plural" and match[2].lower() not in PEOPLE):
        return None
    predicate = match[3].lower()
    if not match[4] and predicate in {"ready", "available", "here", "waiting", "present"}:
        return match[1]
    if (match[4] and not match[4].lower().endswith("s") and predicate.endswith("ing")
            and inflected_base(predicate)):
        return match[1]


def _generated_object(surface, start, previous):
    """Check object pronouns even with a particle, recipient or deadline after them."""
    # Only examine the main predicate. A following embedded clause can refer
    # back to a noun introduced within this very sentence.
    main = re.split(r"\s+because\s+|,\s+(?:but|so)\s+|\s+how\s+", surface, maxsplit=1, flags=re.I)[0]
    link = None
    for match in _OBJECT.finditer(main):
        head, ref = (w.lower() for w in match.groups())
        verb = inflected_base(head) or head
        if head in _CLAUSE_OPENERS:
            continue
        tail = surface[match.end():]
        # For an unfamiliar verb, a bare final object is still observable.
        # Exclude an embedded subject ("I hope it works") and determiners.
        indirect = (verb in RECIPIENT_PREP and bool(tail) and not _FOLLOW.match(tail)
                    and (ref in {"him", "them"} or ref == "her" and
                         re.match(r"\s+(?:a|an|the|my|your|our|this|that|these|those)\b", tail, re.I)))
        if not indirect and not _FOLLOW.match(tail):
            continue  # "this invoice", "her draft", "know that we can"
        recipient = head in {"to", "for"} or indirect
        noun = None
        if ref == "them" and recipient:
            noun = _plural_audience(previous)
        elif ref in {"it", "them"} and not recipient:
            topic = _topic(previous)
            if topic and topic[1] == (ref == "them"):
                noun = topic[0]
        if not noun:
            role = "recipient" if recipient else "person or item"
            return {"rule": "reference", "kind": "review",
                    "suggestion": f"Which {role} does “{ref}” refer to? Name it or supply clear preceding context.",
                    "span": [start + n for n in match.span("ref")]}, None
        link = {"pronoun": match["ref"], "likely_antecedent": noun}
    return None, link


def check_reference(clause, previous, prior, *, generating=False):
    """Return (review hint, likely link). At most one is present."""
    start, surface = clause.start, clause.surface
    match = _REFERENCE.search(surface)
    link = None
    if generating:
        hint, link = _generated_object(surface, start, previous)
        if hint:
            return hint, None
    # Never let advice about "she" suppress a separate unresolved object.
    if EXPLETIVE.search(surface):
        return None, link
    if not link and not (match and match["object"]):
        evidence = paired_reference(prior, clause, _ITEMS)
        if evidence:
            hint, _ = evidence
            # Advice must never downgrade a separately unresolved reference.
            if not match or not hint or hint["kind"] == "review":
                return evidence
    if link and not (match and match["subject"]):
        return None, link
    if not match:
        return None, None
    pronoun = match["subject"] or match["object"]
    topic = _topic(previous)
    simple = match["subject"] or re.fullmatch(
        r"(?:(?:could|would|can|will) you )?(?:please )?", surface[:match.start()], re.I)
    if topic and simple:
        phrase, plural = topic
        if pronoun.casefold() in ({"they", "them"} if plural else {"it"}):
            return None, {"pronoun": pronoun, "likely_antecedent": phrase}
    return {"rule": "reference", "kind": "review",
            "suggestion": "Can the reader identify the person or item? If several are possible, name it.",
            "span": [start + match.start(), start + match.end()]}, None
