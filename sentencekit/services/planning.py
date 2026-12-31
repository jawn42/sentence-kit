"""Validate the roles in one sentence. Do not infer the writer's facts."""

import re

from .compose import _fragment, _inline, compose
from .inflection import agreement_conflict, check_base, needs_number, realize
from .roles import role_number

_CONDITIONS = ("if", "unless", "only_if", "when", "once", "after", "before")
_RELATIONS = {"because": "reason", "but": "contrast", "so": "consequence",
              **dict.fromkeys(_CONDITIONS, "condition")}
_QUESTIONS = {
    "verb": "What action or state should the sentence express?",
    "subject": "Who or what performs the action or has this property?",
    "object": "What does the action apply to?",
    "complement": "What description or state completes the sentence?",
    "statement": "What happened or what needs explaining?",
    "reason": "Why did this happen?",
    "contrast": "What contrasting point should follow?",
    "consequence": "What follows from this?",
    "condition": "Under what condition does this apply?",
    "recipient": "Who receives the help?",
    "action": "What will the recipient do?",
    "number": "Is the subject grammatically singular or plural?",
}
# Only enforce familiar frames. Many English verbs have intransitive uses.
_TRANSITIVE = set("""have has had send submits submit sent sends attaches attach attached selects select selected
    uploads upload uploaded publishes publish published approve approves approved
    review reviews reviewed provide provides provided include includes included
    require requires required contain contains contained give gives gave""".split()) | {"fill out", "fill in"}
_LINKING = {"am", "be", "is", "are", "was", "were", "seem", "seems", "seemed", "become", "becomes", "became"}
_TO = set("give send show offer tell lend teach read write bring hand mail pass sell forward".split())
_FOR = set("buy make get find".split())
_INDIRECT = _TO | _FOR | set("""gave gives sent sends showed shows offered offers told tells lent lends taught teaches
    reads wrote writes brought brings handed hands mailed mails passed passes sold sells forwarded forwards
    bought buys made makes got gets found finds""".split())
_PRONOUNS = {"me", "you", "him", "her", "it", "us", "them"}
_CONTRACTIONS = {
    "cannot": "can't", "will not": "won't", "would not": "wouldn't", "must not": "mustn't",
    "should not": "shouldn't", "could not": "couldn't", "do not": "don't", "does not": "doesn't",
    "has not": "hasn't", "have not": "haven't", "had not": "hadn't",
    "did not": "didn't", "is not": "isn't", "are not": "aren't", "was not": "wasn't", "were not": "weren't",
}


def _missing(intent, slots):
    if intent == "appreciation":
        return []
    if intent == "explanation":
        return [k for k in ("statement", "reason") if k not in slots]
    required = []
    if intent not in {"request", "instruction", "invitation", "permission"}:
        required.append("subject")
    required.append("verb")
    if intent == "purpose":
        required.extend(["recipient", "action"])
    if "relation" in slots:
        required.append(_RELATIONS[slots["relation"]])
    action = slots.get("verb", "").strip().casefold()
    bare = re.sub(r"^(?:(?:must|might|may|will|should|would|can|could)(?: not)?|cannot|"
                  r"do not|don['’]t|not) ", "", action)
    if intent != "purpose" and (bare in _TRANSITIVE or "recipient" in slots or re.search(r" (?:to|with|for|on|about|into|of|at)$", bare)):
        required.append("object")
    if bare in _LINKING and "object" not in slots:
        required.append("complement")
    subject = slots.get("subject", "").strip().casefold()
    if subject and "modal" not in slots and needs_number(
            subject, "have" if slots.get("necessity") else action, slots.get("tense"), slots.get("aspect", "simple")):
        required.append("number")
    return [field for field in required if field not in slots]


def _explain(parts):
    if set(parts) - {"statement", "reason", "relation"} or parts.get("relation", "because") != "because":
        raise ValueError("An explanation takes a statement and reason joined by because.")
    point = _fragment("statement", parts["statement"])
    reason = _fragment("reason", parts["reason"])
    if re.search(r"\bbecause$", point, re.I):
        raise ValueError("Omit the connector from statement.")
    if not re.match(r"[a-z][A-Z]", point):
        point = point[0].upper() + point[1:]
    sentence = point + " because " + _inline(reason)
    return sentence if sentence.endswith(".") else sentence + "."


def _render(intent, parts):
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
    verb = parts["verb"].strip().casefold()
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
    if number and "number" in features and features["number"] != number:
        raise ValueError("The supplied number conflicts with the subject.")
    if not features:
        if intent in {"request", "recommendation", "instruction", "invitation", "permission"}:
            if intent != "instruction" and re.match(r"do(?: not|n['’]t)\b", verb):
                raise ValueError("Supply the base verb with negative=true.")
            bare = re.sub(r"^(?:not|do not|don['’]t|please) ", "", verb)
            if bare == verb and verb in {"do not", "don't", "don’t", "not", "please"}:
                raise ValueError("Supply a main verb.")
            check_base(bare)
        else:
            agreement = {"singular": "it", "plural": "they"}.get(number, subject)
            if verb == "be" or agreement_conflict(agreement, verb.split()[0]):
                raise ValueError("Check agreement or use the base verb with tense.")
            modal = re.match(r"^(?:(?:must|might|may|will|should|would|can|could)(?: not)?|cannot) (.+)", verb)
            if modal:
                check_base(modal[1])
    if "recipient" in parts:
        if verb not in _INDIRECT:
            raise ValueError("This verb has no supported recipient pattern. Specify the preposition explicitly.")
        if ("complement" not in parts and parts["object"].strip().casefold() in _PRONOUNS
                and verb in _TO | _FOR):
            prep = "to" if verb in _TO else "for"
            recipient = _fragment("recipient", parts.pop("recipient"))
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
        for full, short in _CONTRACTIONS.items():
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
    if "qualification" in slots:
        if "condition" in slots or "relation" in slots or not re.fullmatch(
                r"if +\S.*", slots["qualification"], re.I):
            return None, [], ["Supply qualification as an if-clause without another condition or relation."]
        slots["condition"] = slots.pop("qualification").split(maxsplit=1)[1]
    missing = _missing(intent, slots)
    if missing:
        return None, missing, [_QUESTIONS[key] for key in missing]
    try:
        return _render(intent, slots), [], []
    except ValueError as exc:
        return None, [], [str(exc)]
