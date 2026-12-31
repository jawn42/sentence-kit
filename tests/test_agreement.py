import unittest

from sentencekit.services.agreement import agreement_hints
from sentencekit.services.readability import tokenize


def hints(text):
    return [hint for words in tokenize(text) for hint in agreement_hints(words)]


class AgreementTests(unittest.TestCase):
    def test_global_span_and_suggestion(self):
        text = "It’s quiet. We take turns, and sometimes a new helper joins in and have to learn."
        hint, = hints(text)
        self.assertEqual(hint["rule"], "subject_verb_agreement")
        self.assertEqual(hint["kind"], "review")
        self.assertEqual(hint["span"], [text.index("have"), text.index("have") + 4])
        self.assertIn("a new helper", hint["suggestion"])
        self.assertIn("“has”", hint["suggestion"])

    def test_singular_forms(self):
        for text, wrong, right in [
            ("We manage and often times a new member signs up and have to wait.", "have", "has"),
            ("The editor reviews the draft and have to sign it.", "have", "has"),
            ("She arrives early but are still tired.", "are", "is"),
            ("Each runner signs in and then do warmups.", "do", "does"),
        ]:
            with self.subTest(text=text):
                hint, = hints(text)
                self.assertEqual(text[slice(*hint["span"])], wrong)
                self.assertIn(f"“{right}”", hint["suggestion"])

    def test_avoid_uncertain_or_correct_cases(self):
        for text in [
            "The editor reviews the draft and has to sign it.",
            "The helpers work when a new runner arrives and have to wait.",
            "The editor reviews the draft and the writers have to sign it.",
            "The editor can review the draft and have a break.",
            "She checks in and may have to wait.",
            "The child starts to eat and have fun.",
            "The children arrive and have lunch.",
            "The helpers bring the supplies and have extra time.",
            "“The driver arrives and have to wait.”",
            'He wrote, "She arrives early and do warmups."',
            "They read ‘She arrives and are ready’ aloud.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(hints(text), [])
