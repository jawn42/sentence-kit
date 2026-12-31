"""Local tool handlers. Only the MCP adapter needs an external dependency."""

from .agreement import agreement_hints
from .compose import compose
from .contracts import COMMON, validate
from .grammar import indirect_hints
from .readability import metrics, tokenize
from .references import check_reference
from .requests import response_hints
from .rules import changes, contains_literal, flow_hint, local_hints, term_in
from .syntax import analyze


def _candidate(text, words, link, keep):
    """Offer one reversible particle move, only in a simple unpunctuated span."""
    if link["kind"] != "verb_particle" or link["intervening"] < 5:
        return None
    verb = words[link["left"]]
    particle = words[link["right"]]
    between = text[verb.end():particle.start()]
    expected = " " + " ".join(m[0] for m in words[link["left"]+1:link["right"]]) + " "
    if between != expected or not particle[0].islower():
        return None
    result = text[:verb.end()] + " " + particle[0] + between[:-1] + text[particle.end():]
    if all(contains_literal(result, phrase) for phrase in keep):
        return result


def _check(text, *, profile="everyday", max_words=None, max_gap=5, keep=(), original=None,
           main_point=None, expected_action=None, known_terms=(), check_flow=False, heads=None,
           include_tokens=False, previous_text=None):
    groups = tokenize(text)
    if not groups:
        raise ValueError("Supply at least one word of English text.")
    if len(groups) > 50:
        raise ValueError("Check no more than 50 sentences at a time.")
    if heads is not None and len(groups) != 1:
        raise ValueError("Supply heads for exactly one sentence at a time.")
    limit = max_words if max_words is not None else (20 if profile == "procedure" else 25)
    rows, findings = [], []
    report = {"text": text, "metrics": metrics(groups), "sentences": rows, "findings": findings}
    context = tokenize(previous_text) if previous_text else []

    def add(rule, suggestion, kind="review", span=None, sentence=None):
        issue = {"rule": rule, "kind": kind, "suggestion": suggestion}
        if sentence is not None:
            issue["sentence"] = sentence
        if span is not None:
            issue.update(span=span, quote=text[span[0]:span[1]])
        findings.append(issue)

    if keep:
        missing = [phrase for phrase in keep if not contains_literal(text, phrase)]
        report["missing_required"] = missing
        for phrase in missing:
            add("missing_required", f"Restore the required wording “{phrase}” or confirm a change.", "constraint")
    if original is not None:
        report["changed_markers"] = differences = changes(original, text)
        if differences:
            add("revision", "Check the added or removed terms in changed_markers against the writer’s intent.")
    if main_point and not term_in(main_point, groups[0]):
        add("main_point", f"Sentence one lacks “{main_point}”. Check whether the purpose is clear up front.", sentence=1)
    if expected_action and not any(term_in(expected_action, ws) for ws in groups):
        add("expected_action", f"The phrase “{expected_action}” is absent. Can the reader tell what to do?")
    if known_terms and not any(term_in(t, groups[0], first=5) for t in known_terms):
        add("familiar_start", "No supplied familiar term begins in the first five words. "
            "Would a known topic help the reader?", sentence=1)

    for number, group in enumerate(groups, 1):
        words = [m[0] for m in group]
        row = {"number": number, "words": len(words)}
        rows.append(row)
        if include_tokens or heads is not None:
            row["tokens"] = words
        if len(words) > limit:
            add("length", f"{len(words)} words exceed the {limit}-word target. Consider a break at a change of idea.",
                "measurement", [group[0].start(), group[-1].end()], number)
        result = analyze(words, gap_limit=max_gap, heads=heads)
        if result["tree"] is not None:
            row["supplied_tree"] = result["tree"]
        for link in result["links"]:
            i, j = link["left"], link["right"]
            row.setdefault("likely_links", []).append({
                "kind": link["kind"], "pair": [words[i], words[j]], "positions": [i+1, j+1],
                "distance": link["distance"], "intervening": link["intervening"],
            })
            if link["flag"]:
                add(link["kind"], link["advice"], span=[group[i].start(), group[j].end()], sentence=number)
                if len(groups) == 1 and (candidate := _candidate(text, group, link, keep)):
                    findings[-1]["candidate"] = candidate
        for hint in local_hints(group, profile):
            add(**hint, sentence=number)
        for check in (agreement_hints, indirect_hints, response_hints):
            for hint in check(group):
                add(**hint, sentence=number)
        previous = groups[number-2] if number > 1 else (context[-1] if context else None)
        reference, link = check_reference(group, previous)
        if reference:
            add(**reference, sentence=number)
        if link:
            report.setdefault("likely_references", []).append({
                "sentence": number, "source": "text" if number > 1 else "previous_text",
                "source_sentence": number-1 if number > 1 else len(context), **link,
            })
        if check_flow and not link and number > 1 and (hint := flow_hint(previous, group)):
            add(**hint, sentence=number)
    if len(findings) > 40:
        report["omitted_findings"] = len(findings) - 40
        del findings[40:]
    return report


def check_sentence(text: str, **options) -> dict:
    """Inspect text verbatim. The JSON schema describes optional keyword arguments."""
    validate("check_sentence", {"text": text, **options})
    return _check(text, **options)


def make_sentence(*, intent: str, verb: str, **slots) -> dict:
    """Compose a sentence, then run the same analysis offered by check_sentence."""
    validate("make_sentence", {"intent": intent, "verb": verb, **slots})
    options = {key: slots.pop(key) for key in COMMON if key in slots}
    text = compose(intent=intent, verb=verb, **slots)
    report = _check(text, **options)
    if len(report["sentences"]) != 1:
        raise ValueError("Use fragments for a single sentence. Check periods and abbreviations.")
    return report


def call(name: str, arguments: dict) -> dict:
    handlers = {"make_sentence": make_sentence, "check_sentence": check_sentence}
    if name not in handlers or not isinstance(arguments, dict):
        raise ValueError("Provide make_sentence or check_sentence and a JSON object of arguments.")
    return handlers[name](**arguments)
