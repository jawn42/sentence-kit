import unittest

from sentencekit.services.agreement import agreement_hints
from sentencekit.services.readability import tokenize


def hints(text):
    return [item for group in tokenize(text) for item in agreement_hints(group)]


class InterveningAgreement(unittest.TestCase):
    def test_plural_subject_with_a_modifier(self):
        for sentence, head, verb, correction in [
            ("The keys to the shed is in the kitchen drawer.", "keys", "is", "are"),
            ("Our copies of the old map was damaged.", "copies", "was", "were"),
            ("The clothes in my bag has dried.", "clothes", "has", "have"),
            ("Those lights on the roof does flicker.", "lights", "does", "do"),
            ("The shop’s orders for the week has doubled.", "orders", "has", "have"),
            ("The photos from yesterday's trip was blurry.", "photos", "was", "were"),
            ("The spare keys near the driver’s seat is missing.", "keys", "is", "are"),
        ]:
            with self.subTest(sentence=sentence):
                text = "Done. 📝 " + sentence
                item, = hints(text)
                self.assertEqual(item["rule"], "subject_verb_agreement")
                self.assertEqual(item["kind"], "review")
                start = text.index(f" {verb} ") + 1
                self.assertEqual(item["span"], [start, start + len(verb)])
                self.assertIn(f"“{head}”", item["suggestion"])
                self.assertIn(f"“{correction}”", item["suggestion"])

    def test_singular_or_ambiguous_heads(self):
        for subject in ("news", "series", "species", "analysis", "basis", "business", "status",
                        "physics", "bus", "gas", "lens", "means", "headquarters", "James"):
            with self.subTest(subject=subject):
                self.assertEqual(hints(f"The {subject} from the city is familiar."), [])

    def test_other_subjects_and_quoted_text(self):
        for text in (
            "The keys to the shed are in the drawer.",
            "The box of keys is on the shelf.",
            "The neighbor’s shed has a lock.",
            "The keys to the room that is locked are gone.",
            "The photos from the trip she has planned are here.",
            "The group needs to know if the light is on.",
            "When the keys to the shed are lost, the lock is changed.",
            "“The keys to the shed is missing.”",
            "The news from the station is good.",
        ):
            with self.subTest(text=text):
                self.assertEqual(hints(text), [])
