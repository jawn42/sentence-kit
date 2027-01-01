"""Shared text analysis for both offline tools."""

import re

from .agreement import agreement_hints
from .clarity import clarity_hints
from .clauses import Clause
from .complements import complement_hints
from .flow import flow_observation, glossary
from .grammar import indirect_hints
from .inflection import agreement_conflict, is_supported_base
from .readability import MAX_SENTENCES, metrics, tokenize, word_limit
from .references import check_reference
from .requests import response_hints
from .revision import compare_revision, revision_hints
from .rules import contains_literal, local_hints, term_in
from .scope import ambiguity_hints
from .style import mask_protected, style_hints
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


def analyze_text(text, *, profile="everyday", max_words=None, max_gap=5, keep=(), original=None, generating=False,
                 main_point=None, expected_action=None, known_terms=(), check_flow=False, heads=None, linked_sentences=(),
                 include_tokens=False, previous_text=None, style_checks=False, preserve_voice=True, term_groups=()):
    """Return the public report and its offset-preserving mask for the repair pass."""
    groups = tokenize(text)
    if not groups:
        raise ValueError("Supply at least one word of English text.")
    if len(groups) > MAX_SENTENCES:
        raise ValueError(f"Check no more than {MAX_SENTENCES} sentences at a time.")
    if heads is not None and len(groups) != 1:
        raise ValueError("Supply heads for exactly one sentence at a time.")
    limit = word_limit(profile, max_words)
    rows, findings = [], []
    report = {"text": text, "metrics": metrics(groups), "sentences": rows, "findings": findings}
    aliases = glossary(term_groups) if check_flow and term_groups else {}
    context = tokenize(previous_text) if previous_text else []

    def add(rule, suggestion, kind="review", span=None, sentence=None, candidates=None, same_sentence=False):
        issue = {"rule": rule, "kind": kind, "suggestion": suggestion}
        if sentence is not None:
            issue["sentence"] = sentence
        if span is not None:
            issue.update(span=span, quote=text[span[0]:span[1]])
        if candidates:
            issue["candidates"] = candidates
            if same_sentence:
                issue.update(source="text", source_sentence=sentence)
            else:
                issue["previous_sentence"] = sentence - 1 if sentence > 1 else len(context)
                issue["source"] = "text" if sentence > 1 else "previous_text"
        if kind == "observation":
            report.setdefault("observations", []).append(issue)
        else:
            findings.append(issue)

    if keep:
        missing = [phrase for phrase in keep if not contains_literal(text, phrase)]
        report["missing_required"] = missing
        for phrase in missing:
            add("missing_required", f"Restore the required wording “{phrase}” or confirm a change.", "constraint")
    same_steps = False
    if original is not None:
        differences, same_steps = compare_revision(original, text, preserve_voice=preserve_voice)
        report["changed_markers"] = differences
        for hint in revision_hints(differences):
            add(**hint)
    if main_point and not term_in(main_point, groups[:1]):
        add("main_point", f"Sentence one lacks “{main_point}”. Check whether the purpose is clear up front.", sentence=1)
    if expected_action and not term_in(expected_action, groups):
        add("expected_action", f"The phrase “{expected_action}” is absent. Can the reader tell what to do?")
    if known_terms and not any(term_in(t, groups[:1], first=5) for t in known_terms):
        add("familiar_start", "No supplied familiar term begins in the first five words. "
            "Would a known topic help the reader?", sentence=1)

    masked = mask_protected(text, keep)
    # Keeping exact wording can prevent edits. It cannot waive generation constraints.
    review = mask_protected(text, ()) if generating and keep else masked
    prior = ""
    if context:
        prior = mask_protected(previous_text, ())[context[-1][0].start():context[-1][-1].end()]
    revision_rules = {issue["rule"] for issue in findings}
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
            if link["flag"] and "\0" not in masked[group[i].start():group[j].end()]:
                add(link["kind"], link["advice"], span=[group[i].start(), group[j].end()], sentence=number)
                if len(groups) == 1 and (candidate := _candidate(text, group, link, keep)):
                    findings[-1]["candidate"] = candidate
        start, end = group[0].start(), group[-1].end()
        surface = masked[start:end]
        if match := re.match(r"(please|kindly|could|would|should|can|must|will|we|you|they|i) +\1\b", surface, re.I):
            add("repeated_opening_word", "Was the opening word repeated for emphasis?",
                sentence=number, span=[start, start + match.end()])
        # A complete copular statement followed by a bare command is a common
        # comma splice. Leave lists, introductory phrases and quotations alone.
        if surface.count(",") == 1 and "\0" not in surface:
            left, right = surface.lower().split(",")
            if (re.fullmatch(r"(?:(?:the|a|an|my|our|your|this|that)(?: +[a-z-]+){1,3}|it|they|we|you|i)"
                             r" +(?:is|are|was|were|am) +(?:not +)?[a-z-]+", left)
                    and (command := re.match(r" +(?:please +)?([a-z]+) +(?:a|an|the|it|them|your|my|our|me)\b", right))
                    and is_supported_base(command[1])):
                comma = start + len(left)
                add("comma_splice", "Check whether the command should start a new sentence.",
                    sentence=number, span=[comma, comma+1])
        if (len(group) > 1 and re.match(r"^\w+ +\w+\b", surface)
                and agreement_conflict(words[0], words[1])):
            add("subject_verb_agreement", "Check the verb form against the opening subject.",
                sentence=number, span=[group[1].start(), group[1].end()])
        for duplicate in re.finditer(r"(?<![\w-])(the|an?) +\1(?![\w-])", surface, re.I):
            first, second = duplicate[0].split()
            if first.isupper() or not second.islower() or (duplicate.start() and not first.islower()):
                continue
            add("duplicate_word", "Check for a repeated article.", sentence=number,
                span=[start + duplicate.start(), start + duplicate.end()])
        if (len(group) > 1 and not words[-1].isupper() and
                (tail := re.search(r"\b(?:because|unless|but|if|and then|and|or)$", surface, re.I))):
            add("unfinished_clause", "Complete the clause or remove the connector.", sentence=number,
                span=[start + tail.start(), end])
        for hint in local_hints(group, profile, surface):
            if same_steps and hint["rule"] == "multiple_actions":
                continue
            add(**hint, sentence=number)
        review_surface = review[start:end]
        clause = Clause.read(group, review_surface)
        for hint in agreement_hints(clause):
            add(**hint, sentence=number)
        for hint in complement_hints(clause):
            add(**hint, sentence=number)
        for check in (indirect_hints, response_hints, clarity_hints):
            for hint in check(group, review_surface):
                add(**hint, sentence=number)
        if not revision_rules.intersection({"scope_ambiguity", "condition_change"}):
            for hint in ambiguity_hints(group, review_surface):
                add(**hint, sentence=number)
        previous = groups[number-2] if number > 1 else (context[-1] if context else None)
        reference, link = check_reference(clause, previous, prior, generating=generating)
        prior = review_surface
        if reference:
            add(**reference, sentence=number)
        if link:
            report.setdefault("likely_references", []).append({
                "sentence": number, "source": "text" if number > 1 else "previous_text",
                "source_sentence": number-1 if number > 1 else len(context), **link,
            })
        # Observations never consume the findings budget or affect release and repair.
        if check_flow and number > 1 and not (link or reference) and number not in linked_sentences:
            if note := flow_observation(previous, group, number, aliases):
                report.setdefault("observations", []).append(note)
    if style_checks:
        for hint in style_hints(groups, masked, profile=profile, preserve_voice=preserve_voice,
                                term_groups=term_groups, previous=context[-1] if context else None):
            add(**hint)
    if len(findings) > 40:
        report["omitted_findings"] = len(findings) - 40
        del findings[40:]
    return report, masked
