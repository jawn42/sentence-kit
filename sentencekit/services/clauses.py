"""One offset-preserving view of a sentence for the local grammar rules."""

from dataclasses import dataclass
from itertools import pairwise

from .inflection import MODALS
from .morphology import noun_number
from .syntax import OBJECT_PRONOUNS

DETERMINERS = set("the an a our my your his her its their this that these those each every both".split())
SUBJECTS = set("i we you he she it they".split())
ADVERBS = set("""already usually often never always occasionally still sometimes also then only
                just finally later now even again seldom""".split())
PREPOSITIONS = set("""at in by to of from as inside near over on under for with between above below into
    through around behind past beside alongside against outside across before after during until""".split())
RELATIVE = {"who", "whom", "that", "which", "whose"}
SUBORDINATORS = set("if after before as when since once while until though although because that unless".split())
BOUNDARIES = SUBORDINATORS | {"and", "or", "but", "so", ",", ";"}
_NON_NOUN = (SUBJECTS | ADVERBS | PREPOSITIONS | RELATIVE | BOUNDARIES | DETERMINERS | set(MODALS)
             | OBJECT_PRONOUNS | set("am is are was were been being be has have had do does did not".split()))


@dataclass(frozen=True)
class NounPhrase:
    text: str
    head: str
    number: str | None


def noun_phrase(phrase):
    """A complete, short determiner phrase with no embedded clause boundaries."""
    if not 2 <= len(phrase) <= 5 or phrase[0] not in DETERMINERS:
        return None
    if _NON_NOUN.intersection(phrase[1:]) or not all(w.replace("-", "").isalpha() for w in phrase[1:]):
        return None
    head = phrase[-1]
    return NounPhrase(" ".join(phrase), head, noun_number(head))


@dataclass(frozen=True)
class Clause:
    """A masked sentence with punctuation boundaries. All evidence points to the original text."""

    surface: str
    words: tuple[str, ...]
    offsets: tuple[tuple[int, int], ...]
    boundaries: tuple[int, ...]

    @classmethod
    def read(cls, group, surface):
        start = group[0].start()
        offsets, words = [], []
        last = start
        for token in group:
            gap = surface[last-start:token.start()-start].strip()
            if gap:
                words.append("," if gap == "," else ";")
                offsets.append((last, token.start()))
            value = surface[token.start()-start:token.end()-start]
            words.append(value.lower() if "\0" not in value else "\0")
            offsets.append(token.span())
            last = token.end()
        return cls(surface, tuple(words), tuple(offsets),
                   tuple(i for i, word in enumerate(words) if word in BOUNDARIES))

    @property
    def start(self):
        return self.offsets[0][0]

    def span(self, i, end=None):
        return [self.offsets[i][0], self.offsets[i if end is None else end - 1][1]]

    def text(self, i, end=None):
        a, b = self.span(i, end)
        return self.surface[a-self.start:b-self.start]

    def noun(self, i, end):
        """Recognize a bounded determiner phrase up to a proposed grammatical boundary."""
        if not 0 <= i < end <= len(self.words) or not 2 <= end-i <= 5:
            return None
        return noun_phrase(self.words[i:end])

    def skip_adverbs(self, i):
        while i < len(self.words) and self.words[i] in ADVERBS:
            i += 1
        return i

    def main_start(self):
        """Step past a short opening prepositional phrase, never a conditional clause."""
        if self.words[0] in PREPOSITIONS and self.words[0] not in SUBORDINATORS:
            comma = next((i for i in self.boundaries if self.words[i] == ","), None)
            if comma and comma <= 5 and not SUBJECTS.intersection(self.words[:comma]):
                return comma + 1
        return 0

    def predicate_ranges(self):
        """Split short lists at commas or conjunctions. Callers must verify each predicate."""
        start = self.main_start()
        if not {"and", "but"}.intersection(self.words[start:]):
            return ()
        cuts = [i for i in self.boundaries if i >= start and self.words[i] in {",", "and", "but"}]
        if len(cuts) > 5:
            return ()
        return tuple((a+1, b) for a, b in pairwise([start-1, *cuts, len(self.words)]) if a+1 < b)
