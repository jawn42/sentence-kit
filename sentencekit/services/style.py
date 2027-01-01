"""Optional English style prompts. Report evidence, never apply replacements."""

import re

# Keep offsets in the original string, including for quotes spanning sentences.
# A non-space mask stops multiword patterns from jumping over a protected span.
_PROTECTED = re.compile(
    r"^[ \t]*(?P<fence>`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*(?P=fence)[ \t]*\r?$|\Z)|"
    r'''“[^”]*”|"[^"]*"|(?<!\w)['‘].*?['’](?!\w)|`[^`]*`|'''
    r"^[ \t]*>[^\n]*|\b(?:https?://|www\.)\S+|(?<=\])\([^\n)]*\)", re.S | re.M | re.I)


def mask_protected(text, keep):
    chars = list(text)
    patterns = [_PROTECTED]
    for term in filter(None, keep):
        left = r"(?<!\w)" if re.match(r"\w", term[0]) else ""
        right = r"(?!\w)" if re.match(r"\w", term[-1]) else ""
        patterns.append(re.compile(left + re.escape(term) + right))
    for pattern in patterns:
        for m in pattern.finditer(text):
            chars[m.start():m.end()] = "\0" * len(m[0])
    return "".join(chars)


def _phrase(pattern):
    return re.compile(r"(?<![\w-])(?:" + pattern.replace(" ", r"\s+") + r")(?![\w-])", re.I)


_PATTERNS = [
    ("canned_transition", _phrase(
        r"^(?:that being said|with (?:all )?(?:of )?(?:that|this) (?:being )?said|"
        r"when all is said and done|without further ado|first and foremost|last but not least|"
        r"in conclusion|to sum (?:it|things) up|to make a long story short|in a nutshell)"
        r"(?=, \w)"),
     "Try starting with the next clause. Keep the transition if it signals a change the reader needs."),
    ("stacked_filler", _phrase(
        r"(?:(?:basically|essentially|fundamentally),? (?:basically|essentially|simply|just)|"
        r"(?:actually|really|just),? (?:basically|essentially) (?:just|simply)|"
        r"(?:the )?(?:simple )?(?:fact|truth) of the matter is that)"),
     "Try reading the sentence without this phrase. Keep any words that change the meaning or emphasis."),
    ("stacked_hedges", _phrase(
        r"(?:(?:may|might|could) (?:potentially|possibly|conceivably|perhaps)|"
        r"perhaps,? maybe|maybe,? perhaps|potentially (?:could|might))"
        r"(?! (?:not|never|only|ever)\b)"),
     "Do both words add information? Keep enough qualification to convey the original uncertainty."),
    ("indirect_request", _phrase(
        r"(?:^|(?<=,\sso\s))(?:(?:could|can|would|will) you (?:please )?|please )"
        r"(?:see (?:this|that|it)(?: one)? through|take care of (?:this|that|it)(?: one)?|"
        r"do the needful|work your magic(?: on this)?|do something about (?:this|that))$"),
     "If the reader needs more context, name the task and say what a finished result would look like."),
    ("indirect_request", _phrase(
        r"(?:would|will) be (?:very much|much|greatly) appreciated if you (?:can|could)"
        r"(?= (?:please )?[a-z])"),
     "Would a direct request be easier to follow? Keep the thanks and say what you need the reader to do."),
    ("empty_opener", _phrase(
        r"^(?:(?:it is|it['’]s) (?:(?:important|interesting|helpful|useful) to (?:note|mention|remember)|"
        r"worth (?:noting|mentioning)) that|it (?:should|must) be noted that|"
        r"here['’]s the thing(?=$|[,:])|needless to say|as we all know|"
        r"in today['’]s (?:fast-paced|ever-changing|rapidly changing) world)"),
     "Start with the point that follows. If it needs emphasis, explain why it matters to the reader."),
    ("weak_verb", _phrase(
        r"(?:do|does|did|doing) (?:(?:the|some) )?testing"
        r"(?=$|[,;:]| (?:for|on|in|of|at|with|to|before|after|during|by|and|today|tomorrow|yesterday)\b)"),
     "Could “test” name the action directly? Say what gets tested and preserve the original tense."),
    ("weak_verb", _phrase(r"perform(?:s|ed|ing)? (?:an|the) evaluation of"),
     "Consider “evaluate” with the original tense and the item being evaluated."),
    ("weak_verb", _phrase(r"(?:make|makes|made|making) a decision(?! (?:on|about)\b)"),
     "Would “decide” work here? Match the original tense."),
    ("weak_verb", _phrase(r"provid(?:e[sd]?|ing) (?:an|the) explanation of"),
     "Consider “explain” with the original tense. Keep any requirement for a written explanation."),
    ("weak_verb", _phrase(
        r"(?:has|have|had) the (?:ability|capability) to|(?:is|are) able to"),
     "Would “can” or “could” express the same ability? Keep the original tense and any limits."),
    ("weak_verb", _phrase(
        r"(?:plays?|played|playing) (?:a|an) "
        r"(?:(?:key|vital|important|significant|critical|crucial|pivotal|essential) )?role in|"
        r"(?:provides?|provided|providing) (?:support|assistance) (?:for|to)|"
        r"(?:has|have|had) an? (?:significant |major )?impact on"),
     "What does the person or system do? Consider using that action as the verb."),
    ("inflated_language", _phrase(r"utili[sz](?:e[sd]?|ing)|leverag(?:e[sd]?|ing)(?= (?:the|a|our|this|your|existing) )"),
     "Would “use” express the same action? Keep a technical term if it means something more specific."),
    ("inflated_language", _phrase(
        r"best[-\s]in[-\s]class|world[-\s]class|cutting[-\s]edge|game[-\s]changing|state[-\s]of[-\s]the[-\s]art|"
        r"empower(?:s|ed|ing)? (?:\w+ ){1,3}to streamline|improves? (?:efficiency|productivity)$|"
        r"(?:robust|seamless|holistic|innovative|transformative|comprehensive|powerful|scalable|streamlined) "
        r"(?:and (?:streamlined|seamless|scalable|robust) )?"
        r"(?:solutions?|platform|experience|integration|process|workflow|approach|framework|tool|system|capabilities)"),
     "What can someone do more easily? Name a step, feature or observed result that supports the claim."),
    ("vague_attribution", _phrase(
        r"^(?:(?:(?:some|many|several|most|leading) )?(?:experts|observers|critics|analysts|people|researchers) "
        r"(?:say|believe|argue|agree|suggest|claim|report)|(?:some|many) (?:say|believe|argue|claim)|"
        r"(?:recent |some |several )?(?:studies|reports|surveys) (?:show|suggest|indicate|find)|"
        r"(?:recent )?research (?:shows|suggests|indicates)|according to (?:some |many )?(?:experts|studies)|"
        r"(?:it is|it['’]s) (?:widely|generally|commonly) (?:believed|accepted|known))"),
     "Who said this, or which study supports it? Name the source if available and preserve its uncertainty."),
    ("empty_analysis", _phrase(
        r"(?:(?:underscor|emphasi[sz]|illustrat|demonstrat|reinforc)(?:es?|ing)|highlight(?:s|ing)?) "
        r"(?:(?:the|our|their|its) )?(?:(?:importance|significance|value) of|need for|commitment to)|"
        r"(?:serves? as|is) a testament to|(?:marks?|represents?|is) a (?:major|significant|key) (?:step forward|milestone)|"
        r"(?:has|have) far-reaching implications|only time will tell"),
     "What changed, and for whom? Connect the finding to a concrete consequence or decision."),
]
_PERSONAL = ("empty_opener", _phrase(
    r"^(?:i am|i['’]m|we are|we['’]re) writing to (?:let you know|inform you) that|"
    r"^(?:i|we) (?:would like|wanted) to (?:let you know that|take this opportunity to)"),
    "If the personal introduction is unnecessary, begin with the message itself.")

_CITATION = re.compile(r"https?://|\[\d+(?:[,\s-]+\d+)*\]|\([^)\n]{1,100}\b(?:19|20)\d{2}\b[^)\n]*\)"
                       r"|according to (?:the |a )?(?:[\w-]+ ){1,5}(?:report|survey|study)\b", re.I)
_BUTTON = re.compile(r"\b(?:select|click|choose|tap|press|open|pick)(?:\s+on)?(?:\s+the)?\s+$", re.I)


def _hint(rule, number, span, suggestion):
    return {"rule": rule, "sentence": number, "span": list(span), "suggestion": suggestion}


def _terms(rows, names):
    # Longest first so a preferred phrase cannot count as its own shorter alias.
    preferred = names[0]
    choices = [r"\s+".join(map(re.escape, name.split())) for name in sorted(names, key=len, reverse=True)]
    pattern = re.compile(r"(?<![\w-])(?:" + "|".join(choices) + r")(?![\w-])", re.I)
    first = {}
    for number, offset, text in rows:
        for m in pattern.finditer(text):
            key = " ".join(m[0].casefold().split())
            first.setdefault(key, (number, [offset + m.start(), offset + m.end()]))
    if len(first) > 1:
        for key, (number, span) in first.items():
            if key != " ".join(preferred.casefold().split()):
                yield _hint("terminology_drift", number, span,
                            f"If these names refer to the same thing, use “{preferred}” consistently. "
                            "If they differ, explain the distinction.")


_SUBJECT = re.compile(r"^the\s+(portal|system|application|app|platform|site)\s+"
                      r"(shows|displays|lists|saves|stores|opens|loads|sends|returns|records|tracks)\b", re.I)


def _repeated_subject(rows, source):
    # A narrow fallback. Three consecutive subjects and one repeated predicate
    # justify a question, never a general mapping between software terms.
    for a, b, c in zip(rows, rows[1:], rows[2:], strict=False):
        matches = [_SUBJECT.match(row[2]) for row in (a, b, c)]
        if not all(matches) or len({m[2].casefold() for m in matches}) != 1:
            continue
        names = [m[1] for m in matches]
        if len(set(map(str.casefold, names))) != 3 or re.search(r"\n\s*(?:\n|\d+[.)]|[-*•])", source[a[1]:c[1]]):
            continue
        span = [c[1] + pos for pos in matches[-1].span(1)]
        yield _hint("terminology_drift", c[0], span,
                    f"Do “{names[0]}”, “{names[1]}” and “{names[2]}” name the same thing? "
                    "If so, use one name. If they differ, explain how.")
        return


# A correction such as "the door isn't locked, it's stuck" needs both facts.
# Restrict this check to emphatic minimizers with a repeated subject and verb.
_CONTRAST = re.compile(
    r"^(?P<subject>it|this|that)(?:['’]s | is | )"
    r"(?P<lead>(?:not|isn['’]t) (?:merely|simply|just)(?: [a-z-]+){1,7})"
    r"(?:[,;.] | ?[—–] ?)(?P=subject)(?: is|['’]s) (?P<point>[^.!?]+)", re.I)
_OPENER = re.compile(
    r"^(?:it['’]s|we['’]re|you['’]re|you (?:get|gain|deserve|can)|we (?:offer|provide|"
    r"bring|give|make|build|want|need|can)|it (?:helps|makes|brings|offers|gives|delivers))\s+", re.I)
_TECHNICAL = re.compile(
    r"[\d_\x00]|\b[A-Z]{2,}\b|\b(?i:click|press|select|upload|download|submit|delete|"
    r"files?|fields?|buttons?|tabs?|servers?|errors?|requests?|commands?|settings?|"
    r"functions?|parameters?|endpoints?|responses?|permissions?|codes?|must|shall)\b")


def _rhetoric(rows, text):
    """Check short prose within one paragraph, never across list items or code."""
    previous, count = None, 0
    for number, start, sentence in rows:
        line_start = text.rfind("\n", 0, start) + 1
        if re.match(r"\s*(?:[-*•+]|\d+[.)])\s+", text[line_start:start]):
            previous, count = None, 0
            continue
        end = start + len(sentence)
        following = rows[number] if number < len(rows) else None
        # Include a second sentence only when it immediately follows a period.
        sample = sentence
        if following and text[end:following[1]] == ". ":
            sample += ". " + following[2]
        match = _CONTRAST.match(sample)
        if match and not _TECHNICAL.search(match[0]) and not re.search(
                r"\b(?:also|too|as well|even)\b", match["point"], re.I):
            # Quote the setup only. Leave the rest of the claim intact.
            span = [start + pos for pos in match.span("lead")]
            yield _hint("rhetorical_contrast", number, span,
                        "Do both halves add a fact? If the first only builds suspense, lead with the second.")

        if number > 1:
            _, offset, prior = rows[number-2]
            if text[offset + len(prior):start].strip(" \t") != ".":
                previous, count = None, 0
        opener = _OPENER.match(sentence)
        if (not opener or match or _TECHNICAL.search(sentence) or text[end:end+1] == "?"
                or len(sentence.split()) > 12):
            previous, count = None, 0
            continue
        key = opener[0].strip().casefold().replace("’", "'")
        count = count + 1 if previous == key else 1
        previous = key
        if count == 3:
            yield _hint("repeated_opening", number, [start, start + len(opener[0].rstrip())],
                        "Three consecutive sentences start the same way. If the rhythm is accidental, "
                        "combine related points. Keep deliberate emphasis.")


_HANDOFF = re.compile(
    r"^(?:thank you(?: so much)?|thanks(?: a lot)?) for (?:covering|handling|managing|taking over|"
    r"organizing|coordinating|leading|reviewing) (?:the|our|my|your|a|an) "
    r"(?!\b(?:thing|one|stuff|rest|other)\b)[\w-]+", re.I)


def _has_task(words):
    if not words:
        return False
    line = words[0].string[words[0].start():words[-1].end()]
    return bool(_HANDOFF.match(line)) and not re.search(r"\b(?:and|or)\b|[,;]", line, re.I)


def style_hints(groups, *, keep=(), profile="everyday", preserve_voice=True, term_groups=(), previous=None):
    """Yield optional prompts with original offsets and one-based sentence numbers."""
    if not groups:
        return
    source = groups[0][0].string
    text = mask_protected(source, keep)
    rows = [(n, words[0].start(), text[words[0].start():words[-1].end()])
            for n, words in enumerate(groups, 1)]
    patterns = _PATTERNS if preserve_voice else [*_PATTERNS, _PERSONAL]
    for number, offset, sentence in rows:
        seen = set()
        end = rows[number][1] if number < len(rows) else len(source)
        for rule, pattern, suggestion in patterns:
            if rule not in seen and (m := pattern.search(sentence)):
                # "Does testing in staging require access?" uses an auxiliary.
                if (m.start() == 0 and re.match(r"do(?:es)?\b|did\b", m[0], re.I)
                        and "?" in source[offset:end]):
                    continue
                if (rule == "indirect_request" and re.search(r"\b(?:this|that|it)\b", m[0], re.I)
                        and _has_task(groups[number-2] if number > 1 else previous)):
                    continue
                if rule == "stacked_hedges" and ("?" in source[offset:end] or
                        re.search(r"\b(?:you|anyone|anybody|ever|everything|anything)\s+$",
                                  sentence[:m.start()], re.I)):
                    continue
                if m[0][0].isupper() and _BUTTON.search(sentence[:m.start()]):
                    continue
                if rule == "vague_attribution":
                    # A period inside e.g. "(Jane Smith et al., 2025)" can split tokens.
                    evidence = _CITATION.search(source, offset)
                    if evidence and evidence.start() <= end:
                        continue
                seen.add(rule)
                yield _hint(rule, number, [offset + m.start(), offset + m.end()], suggestion)
    for names in term_groups:
        yield from _terms(rows, names)
    if not term_groups and profile != "procedure":
        yield from _repeated_subject(rows, source)
    if profile != "procedure":
        yield from _rhetoric(rows, text)
