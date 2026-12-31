"""Compare overt participants in short, active English statements."""

from collections import Counter, defaultdict
from itertools import pairwise

from .readability import tokenize

_ROLES = set("""admin administrator agency analyst applicant approver auditor board clerk client
    contractor coordinator customer director editor engineer grantee grantor inspector manager
    office owner recipient reviewer sender signer sponsor staff state subgrantee supervisor team
    tester user vendor""".split())
_ROLES |= {role + "s" for role in _ROLES if role not in {"agency", "staff"}} | {"agencies"}
_ARTICLES = {"the", "a", "an"}
_SKIP = set("""i you he she they we it me him her them us this that these those someone anyone
    who which and or but when while if unless because then is are was were be been being""".split())
_AUX = set("can could may might must shall should will would have has had do does did".split())
_DAYS = set("monday tuesday wednesday thursday friday saturday sunday today tomorrow yesterday".split())
_NON_NAMES = _AUX | _DAYS | set("please now first next finally later also only always never just".split())
_VERBS = {
    form: row.split()[0] for row in (
        "approve approves approved", "reject rejects rejected", "review reviews reviewed",
        "sign signs signed", "submit submits submitted", "upload uploads uploaded",
        "confirm confirms confirmed", "verify verifies verified", "update updates updated",
        "check checks checked", "create creates created", "complete completes completed",
        "send sends sent", "give gives gave given", "forward forwards forwarded",
        "return returns returned", "assign assigns assigned", "share shares shared",
        "deliver delivers delivered", "email emails emailed", "notify notifies notified",
        "contact contacts contacted", "inform informs informed", "pay pays paid",
    ) for form in row.split()
}
_DOUBLE = {"give", "send", "email", "pay"}
_TRANSFER = _DOUBLE | {"forward", "return", "assign", "share", "deliver", "submit"}
_DIRECT = {"notify", "contact", "inform", "email", "pay"}
_TARGET = {"approve", "reject", "review", "verify"}
_BOUNDARIES = _NON_NAMES | set("""to from with by of for at on in into about through before after
    until during between without as than not""".split())


def role_number(subject):
    """Return grammatical number only for a simple, noncollective role."""
    role = subject.casefold().removeprefix("the ")
    if role not in _ROLES or role in {"team", "staff", "board", "agency", "office", "state"}:
        return None
    return "plural" if role.endswith("s") else "singular"


def _role(words):
    """Accept known role nouns and short, unadorned names."""
    labels = [word.casefold() for word in words]
    if not labels or _SKIP.intersection(labels):
        return None
    bare = labels[1:] if labels[0] in _ARTICLES else labels
    if len(bare) == 1 and bare[0] in _ROLES:
        return bare[0]
    if (1 <= len(words) <= 2 and labels[0] not in _ARTICLES and not _NON_NAMES.intersection(labels) and
            all(w[0].isupper() and w.isalpha() and len(w) > 1 for w in words)):
        return " ".join(labels)
    return None


def _transfer_label(words):
    """A short noun group, usable only as evidence of a reciprocal swap."""
    bare = words[1:] if words and words[0] in _ARTICLES else words
    if not 1 <= len(bare) <= 3 or _BOUNDARIES.intersection(bare):
        return None
    # Reject embedded articles (e.g. "to print a copy"). Allow "Desk A".
    if _ARTICLES.intersection(bare[:-1]) or bare[-1] in {"the", "an"}:
        return None
    if not all(word.replace("-", "").isalpha() for word in bare):
        return None
    return " ".join(bare)


def _statement(group):
    if not 2 <= len(group) <= 20:
        return None
    source = group[0].string
    if (source[:group[0].start()].rstrip().endswith(('"', "'", "“", "‘", "`"))
            or source[group[-1].end():].lstrip().startswith("?")):
        return None
    if any(not source[a.end():b.start()].isspace() for a, b in pairwise(group)):
        return None
    words = [word[0] for word in group]
    lower = [word.casefold() for word in words]
    if _SKIP.intersection(lower):
        return None
    start = 2 if lower[0] in _ARTICLES else 1
    i = next((j for j in range(start, min(7, len(lower))) if lower[j] in _VERBS), None)
    if i is None:
        return None
    end = i
    if lower[end-1] == "not":
        end -= 1
    if end >= 2 and lower[end-1] == "to" and lower[end-2] in {"has", "had", "have", "need", "needs", "ought"}:
        end -= 2
    elif end and lower[end-1] in _AUX:
        end -= 1
    actor = _role(words[:end])
    swap_only = False
    form = lower[i]
    action = _VERBS[form]
    stop = len(lower)
    if lower[-1] in _DAYS:
        stop -= 1
        if lower[stop-1] in {"by", "on", "before", "after"}:
            stop -= 1
    obj, recipient = words[i+1:stop], None
    tail = lower[i+1:stop]
    prep = "with" if action == "share" else "to"
    if action in _TRANSFER and prep in tail:
        pos = tail.index(prep)
        recipient = _role(obj[pos+1:])
        if not (actor and recipient):
            # An unfamiliar label isn't sufficient evidence of a new actor.
            # Require an overt item and the exact reverse pair in the other draft.
            swap_only = True
            actor = _transfer_label(lower[:end])
            recipient = _transfer_label(tail[pos+1:])
            if not (actor and recipient and _transfer_label(tail[:pos])):
                return None
        obj = obj[:pos]
    elif not actor:
        return None
    elif action in _DIRECT and (recipient := _role(obj)):
        obj = []
    elif action in _TARGET and _role(obj) in _ROLES:
        # “approves the applicant” names a participant. An arbitrary
        # capitalized object after “approves” could just be a document title.
        recipient, obj = tail[-1], []
    elif action in _DOUBLE:
        # “send the reviewer the file” and “send the file to the reviewer”
        # describe the same transfer.
        for pos in range(1, min(3, len(tail))):
            if tail[pos] in _ARTICLES and (recipient := _role(obj[:pos])):
                obj = obj[pos:]
                break
    item = [word.casefold() for word in obj]
    if item and item[0] in _ARTICLES:
        item = item[1:]
    return (action, " ".join(item)), (actor, recipient), form, swap_only


def _frames(text):
    frames = defaultdict(dict)
    for group in tokenize(text):
        if parsed := _statement(group):
            key, pair, form, swap_only = parsed
            frames[key][pair] = form, swap_only
    return frames


def role_changes(original: str, text: str) -> dict:
    """Compare the same action on the same item, independent of sentence order.

    Report only one-for-one substitutions. Missing context, passive rewrites
    and changes in how many participants are explicit can obscure the roles.
    """
    before, after = _frames(original), _frames(text)
    removed, added = [], []
    common = sorted(before.keys() & after.keys())
    counts = Counter(action for action, item in common)
    for key in common:
        old, new = before[key], after[key]
        left, right = old.keys() - new.keys(), new.keys() - old.keys()
        if len(left) != 1 or len(right) != 1:
            continue
        a, b = left.pop(), right.pop()
        if bool(a[1]) != bool(b[1]):
            continue
        old_form, old_swap = old[a]
        new_form, new_swap = new[b]
        if (old_swap or new_swap) and a != b[::-1]:
            continue
        action, item = key
        context = f" ({item})" if counts[action] > 1 and item else ""
        for changes, pair, form in ((removed, a, old_form), (added, b, new_form)):
            changes.append(" → ".join(filter(None, (pair[0], form, pair[1]))) + context)
    return {"roles": {"removed": removed, "added": added}} if removed else {}
