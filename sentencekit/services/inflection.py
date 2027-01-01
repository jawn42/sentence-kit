"""Realize a supported English base verb using only caller-supplied grammar."""

# Spelling rules apply only to these known bases. Guessing from an arbitrary
# string risks accepting an already inflected verb or a second clause.
_REGULAR = frozenset("""
    accept access acknowledge activate add adjust agree align allow analyze answer appear apply
    approve archive arrive ask assess assign attach attend audit automate avoid
    back believe block browse calculate call cancel carry change charge check clarify
    clean clear click close collect compare complete comply configure confirm connect contact contain
    continue cook copy correct count create cross
    decide decline define delay delete deliver deny depend deploy describe design detect develop
    disable discuss display distribute document download draft
    edit email enable end enter escalate estimate evaluate execute expect explain export
    fail file fill finish fix follow forward generate grant handle hand help hope identify import
    implement improve include inform install invite issue join launch link list live load lock look
    mail manage mark match mention merge migrate monitor move need notice notify offer open order organize
    park pass pause perform pick place play point post postpone prepare print prioritize process provide publish pull push
    reach receive reassign recommend record reduce refresh register reject release remain remember
    remind remove reopen replace reply report request require reschedule resolve respond restart restore
    return review revise save schedule search seem select share show sign sort start stay store study
    support switch sync talk test track translate travel try turn unblock unlock update upload use validate
    verify view visit wait walk want wash watch work
    act admire approach bake bark belong breathe brush care celebrate climb
    compete consider cover cry dance decrease demonstrate discover enjoy explore
    float gather greet happen hire hover imagine increase introduce jump laugh learn like listen love
    measure observe orbit own paint participate practice promise rain raise rattle relax repair
    recruit repeat rest smile snow solve sound struggle tie train volunteer wish wonder worry
    boil bounce buckle burn camp carve cheer cool crack drain dry dust empty escape exercise expand fasten
    fetch fold fry glance glide guide heat hike hunt hurry knock land leak lift march melt miss mix pack peel
    plant pour race recycle refill roll rotate sail scratch seal shout slow sneeze spray stretch taste tighten
    touch twist untie water wave weigh wipe
    absorb advertise alert annotate arrange balance blend capture circulate classify consume
    convert damage divide expose extract filter film negotiate operate polish pressurize
    produce promote protect rinse sample shape shift stamp treat unpack
    accompany assist borrow chase coach contrast examine face inspect interview kiss knead
    lean locate phone praise rescue slice soak stack thank tow transport welcome whisper
""".split())
_DOUBLE = frozenset("""
    admit chat commit control defer drop flag format log map omit permit plan prefer refer
    resubmit ship skip stop submit transfer clap jog shop step
    chop drip fit flip grab hop hug nod pat rub scrub slip snap stir tap trip wrap
""".split())
_PAST = {
    "bend": "bent", "bite": "bit", "blow": "blew", "dig": "dug", "feed": "fed", "hang": "hung",
    "shake": "shook", "sink": "sank", "spill": "spilled", "spin": "spun", "tear": "tore",
    "become": "became", "begin": "began", "break": "broke", "bring": "brought", "build": "built",
    "buy": "bought", "catch": "caught", "choose": "chose", "come": "came", "cost": "cost", "cut": "cut",
    "do": "did", "draw": "drew", "drive": "drove", "eat": "ate", "fall": "fell", "feel": "felt",
    "find": "found", "forget": "forgot", "freeze": "froze", "get": "got", "give": "gave",
    "go": "went", "grow": "grew",
    "have": "had", "hear": "heard", "hide": "hid", "hold": "held", "keep": "kept", "know": "knew",
    "lead": "led", "leave": "left", "lend": "lent", "let": "let", "lose": "lost", "make": "made",
    "mean": "meant", "meet": "met", "pay": "paid", "put": "put", "read": "read", "redo": "redid", "resend": "resent",
    "reset": "reset",
    "run": "ran", "say": "said", "see": "saw", "sell": "sold", "send": "sent", "set": "set",
    "shut": "shut", "sleep": "slept", "speak": "spoke", "spend": "spent", "stand": "stood",
    "take": "took", "teach": "taught", "tell": "told", "think": "thought", "understand": "understood",
    "undo": "undid", "wear": "wore", "win": "won", "withdraw": "withdrew", "write": "wrote",
    "drink": "drank", "fly": "flew", "hit": "hit", "hurt": "hurt", "ride": "rode", "ring": "rang",
    "rise": "rose", "sing": "sang", "sit": "sat", "swim": "swam", "throw": "threw", "wake": "woke",
}
# Most past participles match the simple past. List only exceptions.
_PARTICIPLE = {
    "bite": "bitten", "blow": "blown", "shake": "shaken", "sink": "sunk", "tear": "torn",
    "be": "been", "become": "become", "begin": "begun", "break": "broken", "choose": "chosen",
    "come": "come", "do": "done", "draw": "drawn", "drink": "drunk", "drive": "driven",
    "eat": "eaten", "fall": "fallen", "fly": "flown", "forget": "forgotten", "freeze": "frozen",
    "get": "gotten", "give": "given", "go": "gone", "grow": "grown", "hide": "hidden", "know": "known",
    "redo": "redone", "ride": "ridden", "ring": "rung", "rise": "risen", "run": "run", "see": "seen",
    "show": "shown", "sing": "sung", "speak": "spoken", "swim": "swum", "take": "taken",
    "throw": "thrown", "undo": "undone", "wake": "woken", "wear": "worn", "withdraw": "withdrawn",
    "write": "written",
}
_DOUBLE_ING = _DOUBLE | set("begin cut dig forget get hit let put reset run set shut sit spin swim win".split())
_STATIVE = {"belong", "know", "mean", "own", "prefer", "seem", "understand"}
BASE_VERBS = _REGULAR | _DOUBLE | frozenset(_PAST) | {"be"}
PARTICLES = {
    "fill": ("in", "out"), "turn": ("in", "on", "off"), "carry": ("out",),
    "hand": ("in", "out", "over"), "send": ("back", "out"), "set": ("up",),
    "pick": ("up",), "put": ("off", "away", "down"), "take": ("down",), "point": ("out",),
    "write": ("down",), "look": ("up",), "call": ("off",), "bring": ("up",),
    "check": ("in", "off", "out"), "switch": ("on", "off"), "drop": ("off",),
    "shut": ("down", "off"), "cross": ("out",), "print": ("out",),
}
SEPARABLE = frozenset(f"{base} {p}" for base, parts in PARTICLES.items() for p in parts)
_PHRASES = SEPARABLE | {
    "agree on", "agree to", "agree with", "apply for", "ask for", "build on",
    "arrive at", "arrive in", "fill in for", "listen for", "move on", "carry on", "go on",
    "move on to", "move on from", "carry on with", "go on to", "go on with",
    "check on", "check with", "comply with", "depend on", "follow up", "follow up on", "follow up with",
    "get back to", "go to", "log in", "log in to", "log into", "log out", "look at", "look for",
    "look into", "pay for", "prepare for", "reach out to", "refer to", "reply to", "respond to",
    "run into", "sign in", "sign in to", "sign off on", "sign out", "sign up", "sign up for",
    "speak to", "speak with", "talk to", "wait for", "work on",
    "belong to", "care about", "care for", "come back", "go back", "grow up", "learn about",
    "learn from", "listen to", "look after", "participate in", "sit down", "stand up",
    "struggle with", "think about", "train for", "worry about",
}
MODALS = ("must", "can", "may", "will", "should", "could", "might", "would")
CONTRACTIONS = {
    "cannot": "can't", "will not": "won't", "would not": "wouldn't", "must not": "mustn't",
    "should not": "shouldn't", "could not": "couldn't", "do not": "don't", "does not": "doesn't",
    "has not": "hasn't", "have not": "haven't", "had not": "hadn't",
    "did not": "didn't", "is not": "isn't", "are not": "aren't", "was not": "wasn't", "were not": "weren't",
}
ASPECTS = ("simple", "progressive", "perfect", "perfect_progressive")


def regular_plural(word):
    if len(word) >= 2 and word.endswith("y") and word[-2] not in "aeiou":
        return word[:-1] + "ies"
    if word.endswith(("s", "sh", "ch", "x", "z")):
        return word + "es"
    return word + "s"


def verb_form(base, past):
    if past:
        if base in _PAST:
            return _PAST[base]
        if base in _DOUBLE:
            return base + base[-1] + "ed"
        if base.endswith("e"):
            return base + "d"
    elif base == "have":
        return "has"
    elif base.endswith(("s", "sh", "ch", "x", "o")):
        return base + "es"
    if base.endswith("y") and base[-2] not in "aeiou":
        return base[:-1] + ("ied" if past else "ies")
    return base + ("ed" if past else "s")


def past_participle(base: str) -> str:
    """Return the past participle of a supported base verb."""
    return _PARTICIPLE[base] if base in _PARTICIPLE else verb_form(base, True)


def progressive_form(base):
    if base in _DOUBLE_ING:
        return base + base[-1] + "ing"
    if base.endswith("ie"):
        return base[:-2] + "ying"
    if base != "be" and base.endswith("e") and not base.endswith("ee"):
        return base[:-1] + "ing"
    return base + "ing"


def verb_forms(base: str, *, participle=False, progressive=False) -> frozenset[str]:
    """Recognize a known lemma and its finite forms, optionally including participles."""
    if base not in BASE_VERBS:
        raise ValueError(f"Unknown base verb: {base}")
    forms = ({"be", "am", "is", "are", "was", "were"} if base == "be"
             else {base, verb_form(base, False), verb_form(base, True)})
    if participle:
        forms.add(past_participle(base))
    if progressive:
        forms.add(progressive_form(base))
    return frozenset(forms)


def is_supported_base(verb):
    """Check the entire verb slot, including particles, against the closed lexicon."""
    if not isinstance(verb, str):
        return False
    phrase = verb.strip(" ").lower()
    return phrase in BASE_VERBS or phrase in _PHRASES


def _agreement(subject, number):
    pronoun = subject.strip().lower()
    if pronoun in ("you", "they"):
        return "plural"  # Both take "are" even for a single referent.
    if pronoun in ("i", "he", "she", "it", "this", "that"):
        inferred = "singular"
    elif pronoun in ("we", "these", "those"):
        inferred = "plural"
    else:
        return number
    if number and number != inferred:
        raise ValueError("The supplied number conflicts with the subject pronoun.")
    return "first" if pronoun == "i" else inferred


def needs_number(subject, verb, tense, aspect="simple"):
    """Whether a subject needs explicit agreement for the first finite verb."""
    if tense is None:
        return False
    finite_be = aspect == "progressive" or (aspect == "simple" and verb.strip().lower() == "be")
    return (bool(subject.strip()) and _agreement(subject, None) is None
            and (tense == "present" or (tense == "past" and finite_be)))


def _predicate(base, tail, aspect):
    """Only the first element takes tense or agreement. Keep particles last."""
    if aspect == "simple":
        return base, tail
    if aspect == "perfect":
        participle = past_participle(base)
        return "have", (participle + " " + tail).rstrip()
    if base in _STATIVE:
        raise ValueError("This verb has no supported progressive sense. Check the verb and aspect.")
    progressive = (progressive_form(base) + " " + tail).rstrip()
    if aspect == "progressive":
        return "be", progressive
    return "have", "been " + progressive


def _finite(head, past, agreement):
    if head == "be":
        if past:
            return "were" if agreement == "plural" else "was"
        return {"first": "am", "singular": "is", "plural": "are"}[agreement]
    return verb_form(head, past) if past or agreement == "singular" else head


def realize(*, intent: str, verb: str, subject: str = "", tense: str | None = None,
            modal: str | None = None, negative: bool = False, number: str | None = None,
            aspect: str = "simple", necessity: bool = False) -> str:
    """Return a verb phrase for compose(), without a subject or request prefix.

    For statements and uncertainty, supply exactly one tense or modal. Other
    intents use a bare verb. Noun subjects require number for present tenses
    and past forms with finite be. English spelling follows US usage.
    """
    if intent not in ("statement", "uncertainty", "instruction", "request", "recommendation"):
        raise ValueError("Unknown intent for verb realization.")
    if not isinstance(negative, bool):
        raise ValueError("negative must be a boolean.")
    if not isinstance(necessity, bool) or (necessity and (not tense or modal or aspect != "simple")):
        raise ValueError("Use necessity with a simple present or past verb.")
    if number not in (None, "singular", "plural"):
        raise ValueError("Use singular or plural for number.")
    if tense not in (None, "present", "past"):
        raise ValueError("Use present or past for tense.")
    if aspect not in ASPECTS:
        raise ValueError("Unsupported aspect. Choose from " + ", ".join(ASPECTS) + ".")
    if modal is not None and modal not in MODALS:
        raise ValueError("Unsupported modal. Choose from " + ", ".join(MODALS) + ".")
    if not isinstance(subject, str) or not isinstance(verb, str):
        raise ValueError("Use text for the subject and base verb.")
    if not is_supported_base(verb):
        raise ValueError("Use a supported base verb, or supply a verb phrase without inflection options.")
    phrase = verb.strip(" ").lower()
    base, _, tail = phrase.partition(" ")

    if intent in ("instruction", "request"):
        if subject.strip() or number is not None:
            raise ValueError("Omit subject and number when addressing the reader directly.")
    elif not subject.strip():
        raise ValueError("Supply the subject for this intent.")
    agreement = _agreement(subject, number)
    if intent in ("request", "instruction", "recommendation"):
        if aspect != "simple":
            raise ValueError("Use aspect only for statements and uncertainty.")
        if tense is not None or modal is not None:
            raise ValueError("Omit tense and modal for requests, instructions and recommendations.")
        if negative:
            return ("do not " if intent == "instruction" else "not ") + phrase
        return phrase

    if (tense is None) == (modal is None):
        raise ValueError("Supply exactly one of tense or modal for a statement or uncertainty.")
    head, rest = ("have", "to " + phrase) if necessity else _predicate(base, tail, aspect)
    if modal is not None:
        if negative and modal == "may":
            raise ValueError("Clarify whether 'may not' expresses a prohibition or uncertainty.")
        finite, rest = modal, (head + " " + rest).rstrip()
    else:
        if number is None and needs_number(subject, "have" if necessity else verb, tense, aspect):
            raise ValueError("Supply number (singular or plural) for this subject.")
        if negative and aspect == "simple" and head != "be":
            head, rest = "do", (head + " " + rest).rstrip()
        finite = _finite(head, tense == "past", agreement)
    if negative:
        finite = "cannot" if finite == "can" else finite + " not"
    return (finite + " " + rest).rstrip()


THIRD_BASES = {verb_form(v, False): v for v in BASE_VERBS - {"be"}}
FINITE_FORMS = frozenset(THIRD_BASES) | frozenset(verb_form(v, True) for v in BASE_VERBS - {"be"}) | {
    "am", "is", "are", "was", "were",
}


def _index_inflections():
    """Ignore spellings shared with a base verb and withhold ambiguous suggestions."""
    index = {}
    for base in BASE_VERBS:
        for form in verb_forms(base, participle=True, progressive=True) - BASE_VERBS:
            index[form] = base if form not in index else None
    return index


_INFLECTED = _index_inflections()
_NONFINITE = _INFLECTED.keys() - FINITE_FORMS


def inflected_base(word: str) -> str | None:
    """Return the unique base of a known inflection, never guess for a bare verb."""
    return _INFLECTED.get(word)


def check_base(verb):
    """Reject familiar inflections after an imperative or modal."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("Supply a base verb.")
    head = verb.casefold().split()[0]
    if head in _INFLECTED or head in MODALS:
        raise ValueError("Use a base verb for this sentence pattern.")
    if head in {"login", "logout", "signin", "signup", "setup"}:
        raise ValueError("Separate the verb from its particle, as in 'log in' or 'set up'.")


def agreement_conflict(subject, form):
    """Check the opening finite slot for agreement or an unaccompanied participle."""
    subject, form = subject.casefold(), form.casefold()
    # Some single nouns carry an explicit singular determiner.
    if len(subject.split()) == 2 and subject.split()[0] in {"a", "an", "each", "every", "this", "that"}:
        subject = "it"
    if subject not in {"i", "you", "we", "he", "she", "it", "they"}:
        return False
    if form in _NONFINITE:
        return True
    third = subject in {"he", "she", "it"}
    if form == "am":
        return subject != "i"
    if form == "are":
        return third or subject == "i"
    if form == "was":
        return not third and subject != "i"
    if form == "were":
        return third or subject == "i"
    if form == "is" or form in THIRD_BASES:
        return not third
    # "She cut the ribbon" and "She read the note" can both be past.
    return third and form in BASE_VERBS and form not in _PAST.values() and form != "be"
