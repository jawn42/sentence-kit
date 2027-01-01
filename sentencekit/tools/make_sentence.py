"""Compose one sentence or a passage from explicit facts."""

import re

from ..services.enforcement import evaluate, reject
from ..services.inflection import ASPECTS, MODALS
from ..services.passage import passage
from ..services.planning import plan
from .base import SafeTool
from .schema import COMMON, PLAN_CHECKS, inputs, string

CLAUSE = {
    "intent": string("Statement, request (Could you), instruction, recommendation (I recommend that), "
                     "uncertainty, explanation, permission (Can I), invitation (let’s), appreciation or purpose.",
                     enum=["statement", "request", "instruction", "recommendation", "uncertainty", "explanation",
                           "permission", "invitation", "appreciation", "purpose"]),
    "verb": string("Supply a base verb with tense or modal. Without verb features, supply the inflected "
                   "verb for statements or uncertainty and the base verb otherwise."),
    "statement": string("For explanation only, supply a clause without final punctuation instead of verb slots.", 500),
    "aspect": string("Use a base verb with tense or modal. Progressive and perfect are explicit.",
                     enum=list(ASPECTS)),
    "intro": string("Optional introductory phrase without a comma, such as Right now.", 120),
    "adverb": string("Frequency or focus adverb. Keep logical negation in negative.",
                     enum=["always", "usually", "often", "sometimes", "rarely", "still", "already", "also"]),
    "polite": dict(type="boolean", description="Add please to a request or instruction."),
    "qualification": string("An if-clause with the word if. Alternative to condition.", 250),
    "action": string("For purpose, the bare action that the subject helps the recipient perform.", 350),
    "purpose": string("Optional base verb phrase expressing a goal. The tool supplies to.", 350),
    "tense": string("Tense for a supported base verb in a statement or uncertainty. Excludes modal.",
                    enum=["present", "past"]),
    "modal": string("A supplied modal for a statement or uncertainty. Excludes tense.",
                    enum=list(MODALS)),
    "negative": dict(type="boolean", description="Negate the base verb. Supply tense or modal for statements."),
    "necessity": dict(type="boolean", description="Use have to with a simple present or past action. "
                      "A negative means the action is optional."),
    "number": string("Grammatical number of a noun subject for inflection. Pronouns usually supply this.",
                     enum=["singular", "plural"]),
    "contract": dict(type="boolean", description="Use supported negative contractions with negative=true."),
    "relation": string("Name a required relationship. Provide its condition, reason, contrast or consequence. "
                       "Plain condition defaults to if. Use only_if explicitly for necessary conditions.",
                       enum=["if", "only_if", "unless", "when", "once", "after", "before", "because", "but", "so"]),
    "subject": string("Required for statements, recommendations, uncertainty and purpose. Omit otherwise."),
    "object": string("Direct object with any needed article, e.g. 'the form'.", 500),
    "recipient": string("Recipient for object, how or purpose. Excludes complement."),
    "complement": string("Subject or object description, e.g. 'confusing'."),
    "condition": string("Condition without a connector. Use relation for only_if or unless.", 500),
    "reason": string("Reason without 'because'. Choose only one of reason, contrast or consequence.", 500),
    "contrast": string("Contrasting clause without 'but'.", 500),
    "consequence": string("Result clause without 'so'.", 500),
    "deadline": string("Only if supplied. 'Friday' becomes 'by Friday'. May include 'by' or 'before'."),
}


def subset(keys):
    return {k: CLAUSE[k] for k in keys.split()}


ACTION = inputs(properties=subset("verb object recipient complement"), required=["verb"])
HOW = inputs(properties=subset("subject verb object recipient complement number tense modal aspect negative necessity"),
             required=["subject", "verb"])
CLAUSE.update({
    "actions": dict(type="array", minItems=2, maxItems=6, items=ACTION,
                    description="Actions with one shared actor, condition, polarity and verb features. Omit verb."),
    "layout": string("Auto joins short compatible predicates. Separate repeats shared scope.",
                     enum=["auto", "separate"]),
    "how": dict(type="array", minItems=1, maxItems=3, items=HOW,
                description="Ordered how-clauses for an explanation or demonstration. Replaces object."),
})
REFS = {
    "object_id": string("Unique local key for a nonhuman direct object.", 60),
    "object_ref": string("Reuse the object from an earlier clause by key. Excludes object.", 60),
}
MAKE = {
    **CLAUSE,
    "clauses": dict(type="array", minItems=1, maxItems=16,
                    items=inputs(properties={**CLAUSE, **REFS}, required=["intent"]),
                    description="Ordered clauses, each with its own intent. Omit top-level sentence fields."),
    **COMMON,
    **PLAN_CHECKS,
}


def _normalize_clause(fields, path=""):
    """Resolve equivalent inputs before checking roles, references or shared scope."""
    # All clause switches opt into a feature. Check options such as style_checks
    # live outside the clause and keep their explicit false values.
    clause = {key: value for key, value in fields.items() if value is not False}
    if "qualification" in clause:
        match = re.fullmatch(r"if +(\S.*)", clause.pop("qualification"), re.I)
        if not match or clause.keys() & {"condition", "relation"}:
            raise ValueError(path + "Supply qualification as an if-clause without another condition or relation.")
        clause["condition"] = match[1]
    if "how" in clause:
        clause["how"] = [_normalize_clause(child) for child in clause["how"]]
    return clause


class MakeSentenceTool(SafeTool):
    name = "make_sentence"
    description = (
        "Compose one sentence or a passage from supplied facts. "
        "Use clauses for new multi-sentence writing. Use previous_text only for existing context. "
        "Supply fragments without final punctuation. Read output only on pass or repair. "
        "Reject and flag withhold output. Check missing and questions before retrying."
    )
    input_schema = inputs(required=[], properties=MAKE, oneOf=[{"required": ["intent"]}, {"required": ["clauses"]}])

    def validate(self, arguments: dict) -> None:
        super().validate(arguments)
        if "clauses" in arguments and CLAUSE.keys() & arguments.keys():
            raise ValueError("Put sentence fields inside clauses.")

    def _run(self, arguments: dict) -> dict:
        options = {key: arguments.pop(key) for key in (*COMMON, *PLAN_CHECKS) if key in arguments}
        if not options.get("style_checks", True):
            return reject([], ["Generation requires style checks. Use check_sentence for a diagnostic without style."])
        multiple = "clauses" in arguments
        try:
            clauses = [_normalize_clause(clause, f"clauses[{i}]: " if multiple else "")
                       for i, clause in enumerate(arguments.get("clauses", [arguments]))]
        except ValueError as exc:
            return reject([], [str(exc)])
        if multiple or clauses[0].keys() & {"actions", "layout", "how"}:
            return passage(clauses, options)
        text, missing, questions = plan(**clauses[0])
        if text is None:
            return reject(missing, questions)
        return evaluate(text, generating=True, **options)


MAKE_SENTENCE = MakeSentenceTool()


def make_sentence(**arguments) -> dict:
    """Compose one sentence or check a complete passage as one unit."""
    return MAKE_SENTENCE.invoke(arguments)
