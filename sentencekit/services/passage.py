"""Plan explicit English clauses. Never guess a task owner or split a raw conjunction."""

import re

from .antecedents import distinct_descriptions
from .compose import IMPLICIT_ACTORS, inline_case
from .enforcement import evaluate, reject
from .inflection import is_supported_base
from .planning import plan
from .readability import MAX_CHARACTERS, MAX_SENTENCES, tokenize, word_limit
from .references import object_pronoun

_HOW = set("""show explain teach describe demonstrate tell learn know understand see check remember
              decide discuss examine ask document compare discover find verify""".split())
_BOUNDARY = re.compile(
    r"\b(?:and|or|if|unless|not|never|only|except|without|no|when|once|as|while|by|until|"
    r"before|after|since|during|because|otherwise|then|but)\b|[,;:]|[.]\w+[.]", re.I)
_GROUP_OPTIONS = {
    "intent", "subject", "number", "tense", "aspect", "modal", "negative", "contract",
    "polite", "condition", "relation", "deadline", "intro", "necessity",
}


class PlanError(ValueError):
    """Report the path to a failed clause without exposing a partial message."""

    def __init__(self, path, message, missing=()):
        self.missing = [f"{path}.{key}" for key in missing]
        super().__init__(f"{path}: {message}")


def _sentence(fields, path):
    text, missing, questions = plan(**fields)
    if not text:
        raise PlanError(path, " ".join(questions), missing)
    if len(tokenize(text)) != 1:
        raise PlanError(path, "Use one sentence per clause.")
    return text


def _embedded(fields, path):
    """Realize each embedded subject and predicate with its own number and polarity."""
    if fields.keys() & {"object", "complement", "actions"}:
        raise PlanError(path, "Use how in place of the object.")
    if fields["intent"] not in {"instruction", "request", "invitation", "statement", "uncertainty"}:
        raise PlanError(path, "This intent does not take how clauses.")
    if fields.get("verb", "").strip().casefold() not in _HOW:
        raise PlanError(path, "Use a supported base verb such as show or explain with how.", ["verb"])
    if fields["intent"] in {"statement", "uncertainty"} and not fields.keys() & {"modal", "tense"}:
        raise PlanError(path, "Supply a tense or modal for the main verb.")
    parts = []
    for i, child in enumerate(fields.pop("how")):
        key = f"{path}.how[{i}]"
        if not child.keys() & {"tense", "modal"}:
            raise PlanError(key, "Supply a tense or modal for this action.")
        text = _sentence({"intent": "statement", **child}, key)
        subject = child["subject"].strip()
        # Restore the supplied subject's case (e.g. a plural common noun or acronym).
        body = inline_case(subject) + text[len(subject):]
        # An abbreviation can already supply the final period.
        if not re.search(r"\b(?:[a-z]\.){2,}$", body, re.I):
            body = body.removesuffix(".")
        parts.append("how " + body)
    fields["object"] = _join(parts)


def _join(items):
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def _group(fields, path, limit):
    actions = fields.pop("actions")
    layout = fields.pop("layout", "auto")
    if fields.keys() - _GROUP_OPTIONS or fields["intent"] not in {*IMPLICIT_ACTORS, "statement", "uncertainty", "recommendation"}:
        raise PlanError(path, "Use actions in place of verb and object. Only shared modifiers belong outside actions.")
    if fields["intent"] in {"statement", "uncertainty"} and not fields.keys() & {"modal", "tense"}:
        raise PlanError(path, "Give the actions a common tense or modal.")
    # Every separate action inherits the complete context, including prohibitions,
    # condition strength, speaker and deadline. No prose is split on the word 'and'.
    rows = []
    for i, action in enumerate(actions):
        key = f"{path}.actions[{i}]"
        if not is_supported_base(action["verb"]):
            raise PlanError(key, "Use a supported base verb. Set actor and negation on the group.")
        rows.append(_sentence({**fields, **action}, key))
    # Combine short predicates only when the caller explicitly grouped them and
    # there is no qualifier whose scope a reader might misunderstand.
    if (layout == "auto" and fields["intent"] == "statement"
            and not fields.keys() - {"intent", "subject", "number", "tense"}
            and not any(_BOUNDARY.search(sentence) for sentence in rows)):
        start = len(fields["subject"].strip()) + 1
        combined = rows[0][:start] + _join([x[start:-1] for x in rows]) + "."
        groups = tokenize(combined)
        if len(groups) == 1 and len(groups[0]) <= min(20, limit):
            return [combined]
    return rows


def _scope(fields):
    if fields.get("negative") or re.search(r"\b(?:not|never|cannot)\b|n['’]t\b", fields.get("verb", ""), re.I):
        return None
    condition = fields.get("condition", "")
    return (fields.get("relation", "if"), condition.strip()) if condition else ()


def _head(noun):
    return re.split(r"\s+(?:for|of|in|on|from|with)\s+", noun.strip().casefold())[0].split()[-1]


def _reference(fields, path, position, objects, previous, mentions):
    key = fields.pop("object_ref")
    if fields.keys() & {"object_id", "object", "how", "actions"}:
        raise PlanError(path, "Choose a direct object or one earlier object reference.")
    if key not in objects:
        raise PlanError(path, "Name an object introduced in an earlier clause.", ["object_ref"])
    index, noun, scope = objects[key]
    if scope is None or (scope and scope != _scope(fields)):
        raise PlanError(path, "An earlier action was negative or conditional. Verify existence and repeat any condition.")
    # A key supplies the writer’s choice, but the reader cannot see the key.
    # Retain the distinguishing words even for the most recent object.
    others = [other for i, group in enumerate(mentions) if i != index
              for other in group if _head(other) == _head(noun)]
    if any(not distinct_descriptions(noun, other) for other in others):
        raise PlanError(path, "Another object has the same head noun. Use a distinct explicit description.")
    pronoun = None
    if not others and index == position - 1 and not fields.keys() & {"condition", "intro", "recipient"}:
        pronoun = object_pronoun(previous, noun)
    if pronoun:
        fields["object"] = pronoun
    else:
        # Reusing an indefinite article could accidentally introduce a second item.
        fields["object"] = re.sub(r"^(?:an?|some)\s+", "the ", noun, flags=re.I)
    return {"object_ref": key, "reference_form": "pronoun" if pronoun else "noun"}


def passage(clauses, options):
    """Return the checked passage, or withhold it as a whole on any problem."""
    rows, trace, objects, mentions = [], [], {}, []
    limit = word_limit(options.get("profile"), options.get("max_words"))
    try:
        for i, clause in enumerate(clauses):
            path = f"clauses[{i}]"
            fields = dict(clause)
            item = {"clause": i + 1, "intent": fields["intent"]}
            actor = IMPLICIT_ACTORS.get(fields["intent"], fields.get("subject"))
            if actor:
                item["actor"] = actor
            if "object_ref" in fields:
                item.update(_reference(fields, path, i, objects, rows[-1] if rows else "", mentions))
            if "object_id" in fields:
                key = fields.pop("object_id")
                if key in objects or "object" not in fields or re.fullmatch(
                        r"it|them|that|this|these|those|you|me|us|him|her", fields["object"].strip(), re.I):
                    raise PlanError(path, "Use a unique object_id with an explicit noun phrase.")
                objects[key] = i, fields["object"].strip(), _scope(fields)
            mentions.append([part["object"] for part in [clause, *fields.get("actions", []),
                                                        *fields.get("how", [])] if "object" in part])
            if "how" in fields:
                _embedded(fields, path)
            if "actions" in fields:
                item["action_count"] = len(fields["actions"])
                parts = _group(fields, path, limit)
                item["layout"] = "joined" if len(parts) == 1 else "separate"
            elif "layout" in fields:
                raise PlanError(path, "Layout requires grouped actions.")
            else:
                parts = [_sentence(fields, path)]
            item["sentences"] = list(range(len(rows)+1, len(rows)+1+len(parts)))
            rows.extend(parts)
            trace.append(item)
    except PlanError as exc:
        return reject(exc.missing, [str(exc)])
    text = " ".join(rows)
    if len(rows) > MAX_SENTENCES or len(text) > MAX_CHARACTERS:
        return reject([], [f"Keep the passage within {MAX_SENTENCES} sentences and {MAX_CHARACTERS:,} characters."])
    # An explicit object link or a shared action group already connects these sentences.
    linked = set()
    if options.get("check_flow"):
        for item in trace:
            if "object_ref" in item:
                linked.add(item["sentences"][0])
            linked.update(item["sentences"][1:])
    report = evaluate(text, generating=True, expected_sentences=len(rows), linked_sentences=linked, **options)
    report["plan"] = trace
    return report
