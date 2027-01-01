"""Compare opposite choices only in matching, short decision rules."""

import re
from collections import defaultdict

from .inflection import BASE_VERBS, progressive_form, verb_form, verb_forms
from .readability import tokenize
from .style import mask_protected

_CONDITION = re.compile(r"\b(only if|only when|if|when|unless|until|before|after|while)\b")
_REQUEST = re.compile(
    r"^(?:please |you must )?(?:show|bring|submit|provide|include|attach|supply|present|upload|enter) ")
_STATE_VERB = re.compile(r"\b(?:keep|leave|set|turn|switch)(?:s|ing|ed)?\b")
_LINK = re.compile(r"\b(?:is|are|was|were|be|been|remains?|remained|stays?|stayed)$")
_PROPERTY = re.compile(
    r"([\w'-]+(?: [\w'-]+){0,4}?) "
    r"(is|are|was|were|stays?|remains?|seems?|appears?|has|have|contains?|needs?|requires?|belongs?) "
    r"([\w'-]+(?: [\w'-]+){0,5})")
_LINK_BASE = {"is": "be", "are": "be", "was": "were", "has": "have"}
_EVENT = r"(?:during|throughout|while|when|before|after|until|if|unless|in|on|at|for|by)"
_EVENT_FIRST = re.compile(rf"^({_EVENT} [^,]+), (.+)$")
_GATE = re.compile(r"\b(?:blocks?|allows?|prevents?|permits?|requires?)\b")
_JOIN = re.compile(r",? (and|or) ")

_REVIEW_PAST = {"withhold": "withheld", "repay": "repaid", "uphold": "upheld"}


def _decision_forms(base):
    return base, verb_form(base, False), _REVIEW_PAST.get(base, verb_form(base, True)), progressive_form(base)


# Alternate terms on the same side are not reversals. Use the same forms as
# the rest of the grammar engine, including "denies" and "permitted".
_ACTIONS = {
    form: (family, side)
    for family, pair in enumerate([
        ("approve accept grant allow permit unblock authorize uphold",
         "reject decline deny block prevent cancel revoke"),
        ("enable", "disable"),
        ("lock", "unlock"),
        ("keep retain hold withhold",
         "remove delete discard return refund release transfer surrender repay reimburse forfeit"),
        ("open", "close"),
        ("go start proceed", "stop halt"),
    ])
    for side, bases in enumerate(pair)
    for base in bases.split()
    for form in _decision_forms(base)
}
_ACTIONS["cancelled"] = _ACTIONS["cancelling"] = _ACTIONS["canceled"]
_DIRECTIONS = {
    form: (family, direction)
    for family, pair in enumerate([
        ("lend", "borrow"), ("give send", "receive"), ("sell", "buy purchase"),
        ("connect", "disconnect"), ("attach", "detach"), ("link", "unlink"),
        ("add", "remove"), ("upload", "download"),
    ])
    for direction, bases in zip(("to", "from"), pair, strict=True)
    for base in bases.split()
    for form in _decision_forms(base)
}
_TRANSFER_PARTICLES = {
    form: particles
    for base, particles in (("give", {"back", "away"}), ("hand", {"back", "over"}),
                            ("send", {"back"}), ("pay", {"back", "out"}))
    for form in verb_forms(base, participle=True, progressive=True)
}
_STATES = {
    word: (family, side)
    for family, pair in enumerate([
        ("resolved", "unresolved"), ("confirmed", "unconfirmed"),
        ("complete", "incomplete"), ("valid", "invalid"),
        ("verified", "unverified"), ("signed", "unsigned"),
        ("eligible", "ineligible"), ("enabled", "disabled"),
        ("present", "missing"), ("paid", "unpaid"),
        ("approved", "rejected"), ("approval", "rejection"),
        ("full", "empty"), ("open", "closed"), ("on", "off"),
        ("running", "stopped"), ("locked", "unlocked"), ("available", "unavailable"),
        ("visible", "hidden"), ("online", "offline"), ("connected", "disconnected"),
        ("occupied", "vacant"), ("lit", "unlit"), ("armed", "disarmed"),
    ])
    for side, word in enumerate(pair)
}
_STATES["absent"] = _STATES["missing"]
_STATES["active"], _STATES["inactive"] = _STATES["on"], _STATES["off"]
_EVENT_LAST = re.compile(rf"^((?:.+? )?(?:{'|'.join(_STATES)})) ({_EVENT} [^,]+)$")


_PREREQUISITE = re.compile(
    r"([a-z]+) ((?:a|an|the|your)(?: [\w-]+){1,4}) only if you have "
    r"((?:a|an|the|your)(?: [\w-]+){1,4})\.?", re.I)


def same_prerequisite(original, text):
    """Recognize just the literal imperative and its mandatory prerequisite."""
    for source, target in ((original, text), (text, original)):
        match = _PREREQUISITE.fullmatch(source.strip())
        if not match or match[1].lower() not in BASE_VERBS:
            continue
        if re.search(r"\b(?:and|or|if|when|unless|to|not|must|may)\b", match[2] + " " + match[3], re.I):
            continue
        equivalent = f"you must have {match[3]} to {match[1]} {match[2]}"
        if target.strip().removesuffix(".").casefold() == equivalent.casefold():
            return True
    return False


def _rule(line):
    """Keep the outcome separate from the conditions, in either order."""
    split = _CONDITION.split(line)
    # "If A or if B" repeats the same cue, not another condition level.
    if len(split) == 5 and split[1] == split[3] and split[2].endswith((" or ", " and ")):
        split = [split[0], split[1], split[2] + split[4].lstrip()]
    if len(split) == 3:
        effect, cue, test = split
        if not effect:
            test, _, effect = test.partition(",")
        return cue, test.strip(), effect.strip(" ,")
    if len(split) == 1:
        # Two other unambiguous layouts: "A or B blocks ..." and
        # "Only people who ... can ...". Avoid comparing arbitrary lists.
        gate = re.search(r"\b(?:can|may)\b", line) if line.startswith("only ") else _GATE.search(line)
        if gate and gate.start():
            subject = line[:gate.start()].strip()
            if _JOIN.search(subject) or any(word in _STATES for word in subject.split()):
                return "", subject, line[gate.start():]
        # Explicit requirements may name two alternatives without "if".
        request = _REQUEST.match(line)
        if request and _JOIN.search(line):
            return "request", line[request.end():], request[0].strip()
        return "", "", line


def _slots(words, terms):
    """A review requires the same words on both sides of a single opposite."""
    for i, word in enumerate(words):
        if word in terms:
            family, side = terms[word]
            yield (words[:i], family, words[i+1:]), side


def _coordinated(effect, state_verb):
    """Match two decisions with explicit objects and one shared actor."""
    clauses = re.split(r",? (?:and|but) ", effect)
    if len(clauses) != 2:
        return
    first, second = (c.split() for c in clauses)
    if len(second) < 2 or second[0] not in _ACTIONS or (state_verb and second[0] in _STATES):
        return
    for i, verb in enumerate(first[:-1]):
        if verb in _ACTIONS and not (state_verb and verb in _STATES):
            actor = tuple(first[:i])
            for action in (first[i:], second):
                family, side = _ACTIONS[action[0]]
                yield (actor, family, tuple(action[1:])), side
            return


def _state_bindings(line):
    """Bind states to explicit subjects or events, independent of clause order."""
    bindings = []
    subject = ""
    for clause in re.split(r",? (?:and|but|whereas) ", line):
        if front := _EVENT_FIRST.fullmatch(clause):
            event, assertion = front.groups()
        elif tail := _EVENT_LAST.fullmatch(clause):
            assertion, event = tail.groups()
        else:
            event, assertion = "", clause
        prefix, _, state = assertion.rpartition(" ")
        if state not in _STATES or " or " in event:
            return
        if not event and (not _LINK.search(prefix) or _LINK.fullmatch(prefix)):
            return  # An unqualified state needs its own explicit subject.
        if prefix and not _LINK.fullmatch(prefix):
            if not (_LINK.search(prefix) or _STATE_VERB.search(prefix)):
                return
            subject = prefix
        if not subject:
            return
        family, side = _STATES[state]
        bindings.append((subject, event, family, side))
    if len({bool(event) for _, event, _, _ in bindings}) == 1:
        # Mixing a named event with a bare state leaves its scope unclear.
        for subject, event, family, side in bindings:
            yield ("states", "event", subject, event, family), side


def _reciprocal_states(line):
    """Detect two intact predicates trading subjects without guessing synonyms."""
    clauses = re.split(r",? (?:and|but|while|whereas) ", line)
    if len(clauses) != 2 or re.search(r"\b(?:if|when|unless|or|who|which)\b", line):
        return
    pair = []
    for clause in clauses:
        match = _PROPERTY.fullmatch(clause)
        if not match:
            return
        subject, link, complement = match.groups()
        link = _LINK_BASE.get(link, link.removesuffix("s"))
        pair.append((subject, (link, complement)))
    (a, first), (b, second) = sorted(pair)
    if a != b and first[1] != second[1]:
        yield ("states", "reciprocal", a, b, tuple(sorted((first, second)))), first


def _directions(words):
    """Compare matched directional verbs only if both endpoints stay put."""
    if set(words) & {"and", "but", "or"}:
        return
    for i, word in enumerate(words):
        if word not in _DIRECTIONS:
            continue
        family, direction = _DIRECTIONS[word]
        tail = words[i+1:]
        if tail.count(direction) != 1:
            continue
        cut = tail.index(direction)
        item, peer = tail[:cut], tail[cut+1:]
        if not peer or {"to", "from"} & set(item + peer):
            continue
        yield (words[:i], family, item, peer), direction


def _transfer_phrases(words):
    """Match both positions of a separable particle around a short object."""
    for i, word in enumerate(words):
        if word not in _TRANSFER_PARTICLES:
            continue
        tail = words[i+1:]
        if not 2 <= len(tail) <= 7 or {"and", "or", "but"} & set(tail):
            continue
        particles = _TRANSFER_PARTICLES[word]
        if tail[0] in particles or tail[-1] in particles:
            obj = tail[1:] if tail[0] in particles else tail[:-1]
            return words[:i] + ("transfer",) + obj
    return words


def _markers(cue, test, effect):
    if not effect or (cue and not test):
        return
    parts = _JOIN.split(test)
    if len(set(parts[1::2])) > 1:
        return  # Mixed connectors may have different scopes.
    join = parts[1] if len(parts) > 1 else ""
    if join:
        parts[0] = parts[0].removeprefix("both " if join == "and" else "either ")
    operands = tuple(sorted(parts[::2]))
    if join and len(set(operands)) > 1:
        yield ("logic", cue, operands, effect), join
    # "Approve the grant" contains two potential verbs. The words outside
    # the changing slot must still match, including the full object.
    words = _transfer_phrases(tuple(effect.split()))
    state_verb = _STATE_VERB.search(effect) or any(_LINK.fullmatch(w) for w in words)
    for context, side in _directions(words):
        yield ("actions", cue, operands, join, "direction", context), side
    for context, side in _slots(words, _ACTIONS):
        prefix, family, suffix = context
        verb = words[len(prefix)]
        if state_verb and verb in _STATES:
            continue
        if prefix and prefix[-1] in {"a", "an", "the", "this", "that", "our", "their", "your"}:
            continue
        if _ACTIONS[verb] == _ACTIONS["keep"] and suffix[-2:] == ("in", "place"):
            context = prefix, family, suffix[:-2]
        yield ("actions", cue, operands, join, context), side
    if state_verb:
        for context, side in _slots(words, _STATES):
            yield ("states", cue, operands, join, "result", context), side
    for context, side in _coordinated(effect, state_verb):
        yield ("actions", cue, operands, join, "directive", context), side
    for i, operand in enumerate(operands):
        siblings = operands[:i] + operands[i+1:]
        for context, side in _slots(tuple(operand.split()), _STATES):
            yield ("states", cue, siblings, join, effect, context), side


def _index(text, literals):
    index = defaultdict(dict)
    masked = mask_protected(text, ())
    for group in tokenize(masked.replace(";", "\n").replace("\0", "x")):
        a, b = group[0].start(), group[-1].end()
        if b - a > 280 or text[b:].lstrip().startswith("?"):
            continue
        raw = text[a:b]
        # Preserve the identity of quoted objects without parsing speech or
        # instructions inside them. Evidence always uses the original offsets.
        def literal(m, raw=raw):
            key = raw[m.start():m.end()]
            return f"\0{literals.setdefault(key, len(literals))}\0"

        visible = re.sub(r"\x00+", literal, masked[a:b])
        line = " ".join(visible.casefold().split())
        for key, value in _state_bindings(line):
            index[key][value] = raw
        for key, value in _reciprocal_states(line):
            index[key][value] = raw
        if rule := _rule(line):
            for key, value in _markers(*rule):
                index[key][value] = raw
    return index


def decision_changes(original: str, text: str) -> dict:
    """Return paired source excerpts, independent of sentence and operand order."""
    literals = {}
    old, new = _index(original, literals), _index(text, literals)
    changes = {}
    for key, before in old.items():
        after = new.get(key, {})
        if len(before) != 1 or len(after) != 1 or before.keys() == after.keys():
            continue
        delta = changes.setdefault(key[0], {"removed": [], "added": []})
        for field, matches in (("removed", before), ("added", after)):
            excerpt = next(iter(matches.values()))
            if excerpt not in delta[field]:
                delta[field].append(excerpt)
    return changes
