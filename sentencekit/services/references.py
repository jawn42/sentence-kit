"""Conservative, one-sentence lookback for a named item and its pronoun."""
import re

from .readability import tokenize

_REFERENCE = re.compile(
    r"^(?P<subject>this|that|it|they|these|those)\s+(?:is|are|was|were|will|can|must|should|"
    r"needs?|means?|blocks?|requires?|seems?|looks?)\b|"
    r"\b(?:send|review|submit|approve|update|check|share|fix|change|finish|do)\s+(?P<object>it|this|that|them)$",
    re.I)
_EXPLETIVE = re.compile(
    r"^it (?:is|was|seems) (?:\w+ )?(?:to|that|raining|snowing|late|early)\b", re.I)

# Recognize an introduced object ("I attached a ...") or a topic with a
# simple status ("The ... is ready"). Do not guess from the last noun alone.
_INTRO = re.compile(
    r"^(?:(?:i|we|you|they|he|she)(?:['’]ve| have| had)? (?:also |just |already )?"
    r"(?:made|created|attached|sent|shared|prepared|reviewed|updated|recorded|uploaded|"
    r"received|wrote|included|provided|added|found|posted|drafted|published|built|opened|"
    r"downloaded|saved|saw|finished|checked)|"
    r"(?:can|could|may) (?:i|we) (?:send|show|forward|pass|hand|give|lend) you|"
    r"here (?:is|are)|there (?:is|are)|(?:please )?(?:open|select|download|find|read|review|check)) ")
_STATUS = re.compile(r" (?:is|are|was|were) (?:now |already )?"
                     r"(?:ready|available|attached|complete|missing|open|closed|updated|submitted|approved)$")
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
    pencil photo plate remote sample suitcase tablet ticket tool umbrella window""".split())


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


def check_reference(words, previous):
    """Return (review hint, likely link). At most one is present."""
    start, end = words[0].start(), words[-1].end()
    text = words[0].string[start:end]
    match = _REFERENCE.search(text)
    if not match or _EXPLETIVE.search(text):
        return None, None
    pronoun = match["subject"] or match["object"]
    topic = _topic(previous)
    simple = match["subject"] or re.fullmatch(
        r"(?:(?:could|would|can|will) you )?(?:please )?", text[:match.start()], re.I)
    if topic and simple:
        phrase, plural = topic
        if pronoun.casefold() in ({"they", "them"} if plural else {"it"}):
            return None, {"pronoun": pronoun, "likely_antecedent": phrase}
    return {"rule": "reference", "kind": "review",
            "suggestion": "Can the reader identify the person or item? If several are possible, name it.",
            "span": [start + match.start(), start + match.end()]}, None
