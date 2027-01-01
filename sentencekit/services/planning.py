"""Validate the roles in one sentence. Do not infer the writer's facts."""

import re

from .agreement import likely_plural_subject
from .compose import IMPLICIT_ACTORS, compose, fragment, inline_case
from .frames import RECIPIENT_PREP, normalize_frame, required_arguments, validate_fields
from .inflection import (
    CONTRACTIONS,
    MODALS,
    agreement_conflict,
    check_base,
    needs_number,
    realize,
)
from .roles import role_number
from .syntax import OBJECT_PRONOUNS

_CONDITIONS = ("if", "unless", "only_if", "when", "once", "after", "before")
_RELATIONS = {"because": "reason", "but": "contrast", "so": "consequence",
              **dict.fromkeys(_CONDITIONS, "condition")}
_QUESTIONS = {
    "verb": "What action or state should the sentence express?",
    "subject": "Who or what performs the action or has this property?",
    "statement": "What happened or what needs explaining?",
    "reason": "Why did this happen?",
    "contrast": "What contrasting point should follow?",
    "consequence": "What follows from this?",
    "condition": "Under what condition does this apply?",
    "recipient": "Who receives the help?",
    "action": "What will the recipient do?",
    "number": "Is the subject grammatically singular or plural?",
}
_DO = {"do", "does", "did"}
_NEGATIVE_HEADS = {short: full.split()[0] for full, short in CONTRACTIONS.items()
                   if full.split()[0] in {*MODALS, "cannot", *_DO}} | {"cannot": "cannot"}


def _action(intent, verb):
    """Identify the action for frame checks without rewriting a supplied phrase."""
    if intent in {"request", "instruction"}:
        verb = verb.removeprefix("please ")
    if intent == "instruction":
        return re.sub(r"^(?:do not|don't) ", "", verb)
    if intent in {"request", "recommendation"}:
        return verb.removeprefix("not ")
    if intent in {"statement", "uncertainty"}:
        head, _, rest = verb.partition(" ")
        if head in MODALS or (head in _DO and rest.startswith("not ")):
            return rest.removeprefix("not ")
        if head in _NEGATIVE_HEADS:
            return rest
    return verb


def _check_phrase(intent, verb, action, subject):
    """Check the finite verb first, then the base after a prefix or auxiliary."""
    if intent in {"statement", "uncertainty"}:
        head = verb.partition(" ")[0]
        if verb == "be" or agreement_conflict(subject, _NEGATIVE_HEADS.get(head, head)):
            raise ValueError("Check agreement or use the base verb with tense.")
        if action == verb:
            return
    if re.match(r"(?:to|not|do not|please)\b", action) or action.partition(" ")[0] in _NEGATIVE_HEADS:
        raise ValueError("Supply a base action. Use negative=true for negation.")
    check_base(action)


def _missing(intent, slots, frame):
    if intent == "appreciation":
        return {}
    if intent == "explanation":
        return {k: _QUESTIONS[k] for k in ("statement", "reason") if k not in slots}
    required = []
    if intent not in IMPLICIT_ACTORS:
        required.append("subject")
    required.append("verb")
    if intent == "purpose":
        required.extend(["recipient", "action"])
    if "relation" in slots:
        required.append(_RELATIONS[slots["relation"]])
    questions = {key: _QUESTIONS[key] for key in required}
    if intent != "purpose":
        questions.update(required_arguments(frame, slots))
    subject = slots.get("subject", "").strip().casefold()
    if subject and "modal" not in slots and needs_number(
            subject, "have" if slots.get("necessity") else frame, slots.get("tense"), slots.get("aspect", "simple")):
        questions["number"] = _QUESTIONS["number"]
    return {key: prompt for key, prompt in questions.items() if key not in slots}


def _explain(parts):
    if set(parts) - {"statement", "reason", "relation"} or parts.get("relation", "because") != "because":
        raise ValueError("An explanation takes a statement and reason joined by because.")
    point = fragment("statement", parts["statement"])
    reason = fragment("reason", parts["reason"])
    # A lone determiner phrase or a simple "noun of noun" heading has no
    # predicate. Decline these without trying to parse arbitrary clauses.
    for name, clause in (("statement", point), ("reason", reason)):
        if re.fullmatch(r"(?:the|an?|this|that|our|their|your|my) [\w-]+"
                        r"(?: of (?:(?:the|an?|our|their|your|my) )?[\w-]+)?", clause, re.I):
            raise ValueError(f"Supply a complete clause with a subject and verb for {name}.")
    if re.search(r"\bbecause$", point, re.I):
        raise ValueError("Omit the connector from statement.")
    if not re.match(r"[a-z][A-Z]", point):
        point = point[0].upper() + point[1:]
    sentence = point + " because " + inline_case(reason)
    return sentence if sentence.endswith(".") else sentence + "."


def _render(intent, parts, verb, action, frame):
    if parts.get("subject", "").strip().casefold() in {"me", "him", "her", "us", "them"}:
        raise ValueError("Use a subject pronoun for subject.")
    if any(parts.get(slot, "").strip().casefold() in {"i", "he", "she", "we", "they"}
           for slot in ("recipient", "object")):
        raise ValueError("Use an object pronoun for the recipient or direct object.")
    if intent == "appreciation":
        if parts:
            raise ValueError("Appreciation takes no other fields.")
        return "Thanks!"
    if intent == "explanation":
        return _explain(parts)
    if intent == "purpose":
        if parts["verb"].strip().casefold() != "help" or parts.keys() & {"object", "complement", "purpose"}:
            raise ValueError("A purpose uses help, recipient and action.")
        if not parts.keys() & {"modal", "tense"}:
            raise ValueError("Specify a tense or modal for the purpose. Do not assume a commitment.")
        parts["object"] = parts.pop("recipient")
        parts["complement"] = parts.pop("action")
        if re.match(r"^(?:to|not|do not|don't|don’t)\b", parts["complement"].strip(), re.I):
            raise ValueError("Supply a positive base action after help and recipient.")
        check_base(parts["complement"])
        intent = "statement"
    elif "action" in parts:
        raise ValueError("Use action only with intent purpose.")
    if "purpose" in parts:
        if parts.keys() & {"contrast", "consequence", "reason"}:
            raise ValueError("Do not combine a purpose and another trailing clause.")
        check_base(parts["purpose"])
    polite = parts.pop("polite", False)
    if polite and intent not in {"instruction", "request"}:
        raise ValueError("Use polite with an instruction or request.")
    adverb = parts.pop("adverb", "")
    if adverb and (intent not in {"statement", "uncertainty"} or parts.get("negative")):
        raise ValueError("Use an adverb with an affirmative statement or uncertainty.")
    if "statement" in parts:
        raise ValueError("Use statement only for the explanation intent.")
    relation = parts.pop("relation", None)
    if relation in _CONDITIONS:
        parts["condition_type"] = relation
    negative = parts.get("negative") or re.search(r"\b(?:not|never|cannot)\b|n['’]t\b", verb)
    if re.match(r"may not\b", verb):
        raise ValueError("Clarify whether 'may not' expresses a prohibition or uncertainty.")
    if relation == "only_if" and (negative or
                                  parts.keys() & {"deadline", "reason", "contrast", "consequence"}):
        raise ValueError("Separate the only-if restriction from negation, a deadline or a second relation.")
    features = {key: parts.pop(key) for key in ("tense", "modal", "negative", "number", "aspect", "necessity")
                if key in parts}
    if intent in {"permission", "invitation"}:
        if set(features) - {"negative"} or features.get("negative"):
            raise ValueError("Use a positive base verb without added features for permission or invitation.")
        features = {}
    if negative and "deadline" in parts:
        raise ValueError("Clarify whether the deadline limits the action or the prohibition.")
    subject = parts.get("subject", "").strip()
    number = role_number(subject)
    if not number and likely_plural_subject(subject):
        number = "plural"
    if number and "number" in features and features["number"] != number:
        raise ValueError("The supplied number conflicts with the subject.")
    if not features:
        agreement = {"singular": "it", "plural": "they"}.get(number, subject)
        _check_phrase(intent, verb, action, agreement)
    if "recipient" in parts:
        if frame not in RECIPIENT_PREP:
            raise ValueError("This verb has no supported recipient pattern. Specify the preposition explicitly.")
        if "complement" not in parts and parts["object"].strip().casefold() in OBJECT_PRONOUNS:
            prep = RECIPIENT_PREP[frame]
            recipient = fragment("recipient", parts.pop("recipient"))
            if re.match(r"^(to|for)\b", recipient, re.I):
                raise ValueError("Supply a bare recipient.")
            parts["complement"] = f"{prep} {recipient}"
    if features:
        if features.get("number") == "plural" and parts.get("subject", "").lower().startswith(
                ("a ", "an ", "each ", "every ", "this ", "that ")):
            raise ValueError("Check the plural number against the singular determiner.")
        parts["verb"] = realize(intent=intent, verb=parts["verb"], subject=parts.get("subject", ""), **features)
    if parts.pop("contract", False):
        if not features.get("negative"):
            raise ValueError("Use contract only with negative=true.")
        for full, short in CONTRACTIONS.items():
            if parts["verb"] == full or parts["verb"].startswith(full + " "):
                parts["verb"] = short + parts["verb"][len(full):]
                break
        else:
            raise ValueError("No supported contraction fits this verb.")
    if adverb:
        head, space, rest = parts["verb"].partition(" ")
        if (head in {"am", "are", "is", "was", "were"} or "modal" in features or
                features.get("aspect") in {"perfect", "perfect_progressive"}):
            parts["verb"] = head + " " + adverb + space + rest
        else:
            parts["verb"] = adverb + " " + parts["verb"]
    if polite:
        if re.match(r"(?:to|please|could you)\b", verb):
            raise ValueError("Supply a bare action without to, please or a request prefix.")
        parts["verb"] = "please " + parts["verb"]
    return compose(intent=intent, **parts)


def plan(intent, **slots):
    """Return the rendered sentence or a structured question about the input."""
    for key, value in slots.items():
        if isinstance(value, str) and not any(c.isalnum() for c in value):
            return None, [], [f"Supply words or numbers for {key}."]
    verb = " ".join(slots.get("verb", "").casefold().replace("’", "'").split())
    action = _action(intent, verb)
    frame = normalize_frame(action, slots)
    missing = _missing(intent, slots, frame)
    if missing:
        return None, list(missing), list(missing.values())
    try:
        validate_fields(intent, frame, slots)
        return _render(intent, slots, verb, action, frame), [], []
    except ValueError as exc:
        return None, [], [str(exc)]
