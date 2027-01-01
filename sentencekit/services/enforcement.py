"""Release only clean text. Keep the caller's source and all evidence intact."""

import re

from .analysis import analyze_text
from .revision import changes

# Ambiguity, actor changes and tone never have automatic fixes. Avoid replacing
# an embedded noun ("the review") or a named deliverable. Match exact forms.
_REPLACEMENTS = {
    "conduct a review of": "review", "conducts a review of": "reviews",
    "conducted a review of": "reviewed", "conducting a review of": "reviewing",
    "perform an evaluation of": "evaluate", "performs an evaluation of": "evaluates",
    "performed an evaluation of": "evaluated", "performing an evaluation of": "evaluating",
    "perform a check of": "check", "performs a check of": "checks",
    "performed a check of": "checked", "performing a check of": "checking",
    "perform an inspection of": "inspect", "performs an inspection of": "inspects",
    "performed an inspection of": "inspected", "performing an inspection of": "inspecting",
    "in order to": "to",
}
_EDITABLE = {"wordiness", "action_verb", "weak_verb", "duplicate_word"}
_UI_CUE = re.compile(
    r"\b(?:click|tap|press|select|choose|pick|open|button|menu|label|option|command|link|titled|named)"
    r"(?:\s+(?:on|the|a|menu|item|option|button|label|called|named|reads|says|is)){0,4}\s*[:=]?\s*$", re.I)


def _safe_action(text, start, end, phrase):
    """Decline labels and cases where the noun may carry a separate meaning."""
    left = text[:start].rsplit("\n", 1)[-1]
    right, *following = re.split(r"[.!?;\n]+", text[end:], maxsplit=2)
    right = right.strip()
    if _UI_CUE.search(left) or left.rstrip().endswith(("[", ">", '"', "“", "‘", "'")):
        return False
    if re.search(r"\b(?:button|menu item|option|label)\b", right, re.I):
        return False
    # A modifier, a coordinated noun or a later pronoun can depend on the
    # inspection itself, as in “perform an inspection of the door and log it”.
    if re.search(r"\b(?:which|whose|that|lasting|named|called)\b|"
                 r"\b(?:and|or) (?:a|an|another|the) (?:check|inspection|review|evaluation)\b|"
                 r"\b(?:then|and|but)\b.*\b(?:it|one|this)\b", right, re.I):
        return False
    if following and re.search(r"\b(?:it|its|this|that|one)\b", following[0], re.I):
        return False
    if right.lower() in {"the", "a", "an"} or re.match(r"(?:if|whether|when|why|how|what|where|who|whom)\b", right, re.I):
        return False
    # A replacement cannot repair a pre-existing auxiliary mismatch.
    verb = phrase.split()[0].lower()
    if re.search(r"\b(?:must|can|could|will|would|may|might|should|do|does|did)(?: you)?(?: not)?\s+$", left, re.I):
        return verb in {"perform", "conduct"}
    if re.search(r"\b(?:have|has|had)(?: not)?\s+$", left, re.I):
        return verb.endswith("ed")
    if re.search(r"\b(?:am|is|are|was|were|been)(?: not)?\s+$", left, re.I):
        return verb.endswith("ing")
    return True


def reject(missing, questions):
    """Use data errors for incomplete plans and leave transport errors to the adapter."""
    rule = "missing_input" if missing else "invalid_input"
    return {"status": "reject", "text": None, "output": None, "missing": missing, "questions": questions,
            "findings": [{"kind": "constraint", "rule": rule, "suggestion": q} for q in questions]}


def _edit(text, masked, item):
    if item["rule"] not in _EDITABLE:
        return
    start, end = item["span"]
    phrase = masked[start:end]
    if "\0" in phrase or not re.match(r" +\w", masked[end:]):
        return
    if item["rule"] == "duplicate_word":
        replacement = phrase.split()[0]
        if replacement.lower() == "a":
            return  # A single letter can name a class or variable.
    else:
        replacement = _REPLACEMENTS.get(phrase.lower())
        if not replacement or phrase not in {phrase.lower(), phrase.capitalize()}:
            return
        if phrase.lower() != "in order to":
            if not _safe_action(text, start, end, phrase):
                return
        else:
            left = text[:start].rsplit("\n", 1)[-1].rstrip()
            # Allow only a leading purpose clause or a few non-sorting predicates.
            if left and not left.endswith((".", "?", "!")) and not re.search(
                    r"\b(?:waited|paused|stopped|met|called|wrote|traveled|restarted)$", left, re.I):
                return
        if phrase[0].isupper():
            replacement = replacement.capitalize()
    return {"rule": item["rule"], "span": [start, end], "before": phrase, "after": replacement}


def _repair(report, masked, options):
    # Token indices supplied by a parser belong to the original sentence.
    if "heads" in options or report.get("omitted_findings"):
        return
    text = report["text"]
    edits = []
    for item in report["findings"]:
        edit = _edit(text, masked, item)
        if edit:
            edits.append(edit)
        elif item["rule"] != "length":
            return
    if not edits:
        return
    proposal, right = text, len(text)
    for edit in sorted(edits, key=lambda e: e["span"][0], reverse=True):
        start, end = edit["span"]
        if end > right:
            return
        proposal = proposal[:start] + edit["after"] + proposal[end:]
        right = start
    if changes(text, proposal):
        return
    checked, _ = analyze_text(proposal, **options)
    if checked["findings"] or len(checked["sentences"]) != len(report["sentences"]):
        return
    # Advice describes the released wording. Original findings still document the edits.
    report.pop("observations", None)
    if "observations" in checked:
        report["observations"] = checked["observations"]
    report.update(status="repair", output=proposal, repairs=edits, output_metrics=checked["metrics"])


def evaluate(text, *, generating=False, expected_sentences=1, **options):
    """Check once, then recheck a bounded set of edits. Never publish a partial fix."""
    options.setdefault("style_checks", True)
    # Carry generation constraints into the independent check of any repaired text.
    options["generating"] = generating
    report, masked = analyze_text(text, **options)
    if generating and len(report["sentences"]) != expected_sentences:
        return reject([], ["Check the boundaries between the supplied sentences."])
    if report.get("missing_required"):
        report.update(status="reject", output=None)
    elif report["findings"]:
        report.update(status="flag", output=None)
        _repair(report, masked, options)
    else:
        report.update(status="pass", output=text)
    if generating:
        if report["status"] == "flag":
            questions = dict.fromkeys(f["suggestion"] for f in report["findings"] if "?" in f["suggestion"])
            if questions:
                report["questions"] = list(questions)
        if report["status"] == "repair":
            report["draft"] = text  # The evidence offsets belong to this pre-repair version.
        # Legacy consumers may read text. Only return cleared content through that key.
        report["text"] = report["output"]
    return report
