"""Shared field definitions and JSON validation for the offline and MCP entry points."""

from typing import Any

from ..services.readability import MAX_CHARACTERS, WORD_LIMITS


def string(description, limit=250, **kwargs):
    return dict(type="string", description=description, minLength=1, maxLength=limit, **kwargs)


def phrases(description):
    return dict(type="array", description=description, items=string("A word or phrase."),
                minItems=1, maxItems=20, uniqueItems=True)


COMMON = {
    "previous_text": string("Optional preceding text. The last sentence gives pronoun and handoff context for "
                            "the first sentence. Excluded from counts and checks.", MAX_CHARACTERS),
    "profile": string(f"Everyday flags over {WORD_LIMITS['everyday']} words. "
                      f"Procedure flags over {WORD_LIMITS['procedure']} and checks step structure.",
                      enum=list(WORD_LIMITS), default="everyday"),
    "max_words": dict(type="integer", minimum=1, maximum=500, description="Override the profile's word limit."),
    "max_gap": dict(type="integer", minimum=0, maximum=50, default=5,
                    description="Maximum intervening words for a likely subject and verb."),
    "keep": phrases("Exact case-sensitive phrases that must appear, such as 'must not' or 'Friday'."),
    "original": string("Earlier draft. Compare numbers, time, obligations, limits, negation, "
                       "uncertainty, quoted UI labels and some explicit roles.", MAX_CHARACTERS),
    "style_checks": dict(type="boolean", default=True,
                         description="Flag wordy openings, weak verbs, generic claims, vague sources, "
                         "canned transitions, forced contrasts, repetition and terminology changes. "
                         "Required for generation."),
    "preserve_voice": dict(type="boolean", default=True,
                           description="Compare uncertainty phrases when original is supplied. "
                           "Allow conversational wording during style checks."),
    "term_groups": dict(type="array", minItems=1, maxItems=20,
                        description="With style_checks=true, group names for the same concept. "
                        "Put the preferred wording first in each group.",
                        items=dict(type="array", minItems=2, maxItems=8, uniqueItems=True,
                                   items=string("One term or phrase.", 100))),
}
PLAN_CHECKS = {
    "main_point": string("Optional phrase expected in sentence one, matched as words ignoring case."),
    "expected_action": string("Optional action phrase to look for anywhere, e.g. 'send the form'."),
    "known_terms": phrases("Check for at least one familiar phrase near the start of sentence one."),
    "check_flow": dict(type="boolean", default=False,
                       description="Report possible topic shifts between adjacent sentences as nonblocking observations."),
}


def inputs(**fields) -> dict:
    """Build a closed object schema for a tool or one of its nested records."""
    return dict(type="object", additionalProperties=False, **fields)


_TYPES = {"string": str, "array": list, "integer": int, "boolean": bool, "object": dict}


def _validate(key: str, value: Any, rule: dict):
    wanted = rule["type"]
    if type(value) is not _TYPES[wanted]:
        raise ValueError(f"{key} must be a JSON {wanted}.")
    if "enum" in rule and value not in rule["enum"]:
        raise ValueError(f"{key} must be one of {', '.join(rule['enum'])}.")
    if wanted == "string":
        if not value.strip() or len(value) > rule["maxLength"]:
            raise ValueError(f"{key} must have 1 to {rule['maxLength']} characters and contain text.")
        if any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
            raise ValueError(f"{key} contains an invalid Unicode character.")
    if wanted == "integer" and not rule["minimum"] <= value <= rule.get("maximum", float("inf")):
        raise ValueError(f"{key} is outside its allowed range.")
    if wanted == "object":
        for name in rule["required"]:
            if name not in value:
                raise ValueError(f"Missing required field {key}.{name}.")
        for name, item in value.items():
            if name not in rule["properties"]:
                raise ValueError(f"Unknown field {key}.{name}.")
            _validate(f"{key}.{name}", item, rule["properties"][name])
    if wanted == "array":
        if not rule["minItems"] <= len(value) <= rule["maxItems"]:
            raise ValueError(f"{key} needs {rule['minItems']} to {rule['maxItems']} items.")
        for i, item in enumerate(value):
            _validate(f"{key}[{i}]", item, rule["items"])
        if rule.get("uniqueItems") and len(set(value)) != len(value):
            raise ValueError(f"{key} contains duplicates.")


def validate_inputs(name: str, schema: dict, args: dict) -> None:
    """Check the schema subset emitted by inputs(), including nested fields."""
    if not isinstance(args, dict):
        raise ValueError("Provide a JSON object of arguments.")
    if "oneOf" in schema:
        choices = [branch["required"][0] for branch in schema["oneOf"]]
        if sum(key in args for key in choices) != 1:
            raise ValueError("Supply exactly one of " + " or ".join(choices) + ".")
    for key in schema["required"]:
        if key not in args:
            raise ValueError(f"Missing required field {key}.")
    for key, value in args.items():
        if key not in schema["properties"]:
            raise ValueError(f"Unknown argument {key} for {name}.")
        _validate(key, value, schema["properties"][key])

    # Normalized duplicates across term groups cannot be expressed with uniqueItems.
    if "term_groups" in args:
        if not args.get("style_checks", True):
            raise ValueError("Use style_checks=true with term_groups.")
        seen = set()
        for group in args["term_groups"]:
            for term in group:
                key = " ".join(term.casefold().split())
                if key in seen or not any(ch.isalnum() for ch in key):
                    raise ValueError("Each term must be distinct across groups and contain a letter or digit.")
                seen.add(key)
