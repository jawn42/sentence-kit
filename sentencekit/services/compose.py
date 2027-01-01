"""Make one English sentence from caller-supplied fragments."""

import re

from .syntax import OBJECT_PRONOUNS, SEPARABLE, particle_lemma

_INTENTS = ("statement", "request", "instruction", "recommendation", "uncertainty", "invitation", "permission")
IMPLICIT_ACTORS = {"instruction": "you", "request": "you", "permission": "I", "invitation": "we"}
_JOINERS = {"reason": "because", "contrast": "but", "consequence": "so", "condition": "if"}


def fragment(name: str, value: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string.")
    if any(not c.isprintable() and c not in "\u00a0\u202f" for c in value):
        raise ValueError(f"Use one line of plain text for {name}.")
    value = value.strip()
    # Preserve times, initials and titles such as "5 p.m." and "Dr. Jane Smith".
    plain = re.sub(r"\b(?:(?:[a-z]\.){2,}|(?:mr|mrs|ms|dr|prof)\.)", "abbr", value, flags=re.I)
    if re.search(r"[.!?](?=\s|$)|[,;:]$", plain):
        raise ValueError(f"Use a fragment without sentence punctuation for {name}.")
    if name in _JOINERS and re.match(rf"{_JOINERS[name]}\b", value, re.I):
        raise ValueError(f"Omit the leading '{_JOINERS[name]}' from {name}.")
    return value


def inline_case(text: str) -> str:
    """Handle sentence-initial pronouns and articles moved after an introduction."""
    text = re.sub(r"^i\b", "I", text)
    return re.sub(
        r"^(We|They|It|You|He|She|The|A|An|This|That|These|Those|Our|Your|Their|My)(?=\s|['’]|$)",
        lambda match: match[0].lower(), text,
    )


def _predicate(verb: str, recipient: str, obj: str, complement: str) -> str:
    if recipient and (not obj or complement):
        raise ValueError("Use recipient with an object and without a complement.")
    if re.match(r"^(to|for)\b", recipient, re.I):
        raise ValueError("Supply a bare recipient, or put the prepositional phrase in complement.")
    if obj.lower() in OBJECT_PRONOUNS:
        if recipient:
            raise ValueError("For a pronoun object, put 'to …' or 'for …' in complement instead of recipient.")
        # Keep 'look at it' intact, but change 'fill out it' to 'fill it out'.
        action, _, particle = verb.rpartition(" ")
        if action and f"{particle_lemma(action.split()[-1])} {particle.lower()}" in SEPARABLE:
            verb, obj = f"{action} {obj} {particle}", ""
    return " ".join(part for part in (verb, recipient, obj, complement) if part)


def compose(
    *, intent: str, verb: str, subject: str = "", object: str = "",
    recipient: str = "", complement: str = "", reason: str = "",
    contrast: str = "", consequence: str = "", condition: str = "",
    deadline: str = "", condition_type: str = "if", intro: str = "", purpose: str = "",
) -> str:
    """Supply an inflected verb for statements and uncertainty, a base verb otherwise.

    Omit the subject for requests and instructions. Supply bare clauses without
    their connectors. A condition can precede any one of the three final clauses.
    """
    parts = {key: fragment(key, value) for key, value in locals().items()}
    intent, verb, subject = parts["intent"], parts["verb"], parts["subject"]
    if intent not in _INTENTS:
        raise ValueError(f"Choose an intent from {', '.join(_INTENTS)}.")
    if not verb:
        raise ValueError("Supply a verb.")
    implicit = intent in IMPLICIT_ACTORS
    if implicit and subject:
        raise ValueError(f"Omit subject for {intent}. The sentence pattern supplies the subject.")
    if not implicit and not subject:
        raise ValueError(f"Supply the subject for {intent}.")
    if sum(bool(parts[key]) for key in ("reason", "contrast", "consequence")) > 1:
        raise ValueError("Choose at most one of reason, contrast and consequence.")
    if intent == "request" and re.match(r"could you\b", verb, re.I):
        raise ValueError("Omit 'Could you' from the verb. A request already includes it.")
    if (implicit or intent == "recommendation") and re.match(r"to\b", verb, re.I):
        raise ValueError("Use a base verb without 'to'.")

    # Avoid str.capitalize(), which would also lowercase names and acronyms.
    if re.match(r"[A-Z][a-z]+(?:['’-][a-z]+)*(?=\s|$)", verb):
        verb = verb[0].lower() + verb[1:]
    subject = inline_case(subject)
    prefix = {
        "statement": subject,
        "instruction": "",
        "request": "could you",
        "permission": "can I",
        "invitation": "let’s",
        "recommendation": f"I recommend that {subject}",
        "uncertainty": f"I think {subject}",
    }[intent]
    predicate = _predicate(verb, parts["recipient"], parts["object"], parts["complement"])
    main = f"{prefix} {predicate}".strip()
    if parts["deadline"]:
        when = parts["deadline"]
        prep = re.match(r"(by|before|on|at|within|no later than)\b", when, re.I)
        if not prep:
            if re.match(r"(after|until|in|from|during|since|not|no|to|past|around|as|for|between)\b", when, re.I):
                raise ValueError("Specify an unambiguous deadline using by, before, on, at or within.")
            when = "by " + when
        elif prep.end() == len(when):
            raise ValueError("Supply a date or time in deadline.")
        else:
            when = prep[0].lower() + when[prep.end():]
        main += " " + when
    if parts["purpose"]:
        if re.match(r"^to\b", parts["purpose"], re.I):
            raise ValueError("Use a bare action without to for purpose.")
        main += " to " + parts["purpose"]
    if parts["condition"]:
        clause = inline_case(parts["condition"])
        if re.match(r"(?:only if|unless|when|once|after|before)\b", clause, re.I):
            raise ValueError("Omit the connector from condition and set relation explicitly.")
        if condition_type == "only_if":
            main += " only if " + clause
        elif condition_type in ("unless", "if", "when", "once", "after", "before"):
            main = f"{condition_type.title()} {clause}, {main}"
        else:
            raise ValueError("Unsupported condition type.")
    for key, joiner in (("reason", " because "), ("contrast", ", but "), ("consequence", ", so ")):
        if parts[key]:
            main += joiner + inline_case(parts[key])
    if parts["intro"]:
        if parts["condition"]:
            raise ValueError("Choose one introduction or condition.")
        main = parts["intro"] + ", " + main
    if not re.match(r"[a-z][A-Z]", main):
        main = main[0].upper() + main[1:]
    if intent in {"request", "permission"}:
        return main + "?"
    return main if main.endswith(".") else main + "."
