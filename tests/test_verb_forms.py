"""Supported verb forms should agree across generation and review."""

import unittest

from sentencekit import check_sentence, make_sentence
from sentencekit.services.inflection import SEPARABLE, inflected_base, verb_forms
from sentencekit.services.syntax import particle_lemma


class VerbForms(unittest.TestCase):
    def test_finite_and_participle_forms_are_distinct(self):
        self.assertEqual(verb_forms("give"), {"give", "gives", "gave"})
        self.assertEqual(verb_forms("give", participle=True), {"give", "gives", "gave", "given"})
        self.assertEqual(verb_forms("be"), {"be", "am", "is", "are", "was", "were"})
        self.assertEqual(inflected_base("were"), "be")
        self.assertEqual(inflected_base("writing"), "write")
        for ambiguous in ("put", "read", "run", "unknown"):
            self.assertIsNone(inflected_base(ambiguous))
        with self.assertRaises(ValueError):
            verb_forms("given")

    def test_particle_recognition_in_all_supported_forms(self):
        for base in {phrase.split()[0] for phrase in SEPARABLE}:
            for form in verb_forms(base, participle=True, progressive=True):
                with self.subTest(form=form):
                    self.assertEqual(particle_lemma(form), base)

    def test_simple_past_generation(self):
        for base, obj, expected in (("mean", "no harm", "We meant no harm."),
                                    ("park", "the bikes", "We parked the bikes.")):
            with self.subTest(base=base):
                report = make_sentence(intent="statement", subject="we", verb=base, tense="past", object=obj)
                self.assertEqual(report["output"], expected)

    def test_embedded_questions_reuse_known_inflections(self):
        for text, suggestion in (
            ("Do you remember where did we park the van?", "where we parked the van"),
            ("Please explain why does she carry a bag.", "why she carries a bag"),
            ("I wonder where did they hide our keys.", "where they hid our keys"),
            ("Can you tell me what did it mean?", "what it meant"),
        ):
            with self.subTest(text=text):
                report = check_sentence(text)
                hint, = [f for f in report["findings"] if f["rule"] == "indirect_question"]
                self.assertIn(suggestion, hint["suggestion"])
                self.assertIsNone(report["output"])
                left, right = hint["span"]
                self.assertEqual(check_sentence(text[:left] + suggestion + text[right:])["status"], "pass")

    def test_embedded_questions_require_a_clear_boundary_and_known_base(self):
        for text in ("Do you know where did she hide the?", "Where did we park the van?",
                     "I wonder when did the shuttle service stop.", "I wonder where did we glorp the book.",
                     "Do you know where does they park the car?", "I wonder when did we parked the van.",
                     "I wonder where did we be the guide.", "She asked “Where did we park the car?”"):
            with self.subTest(text=text):
                self.assertNotIn("indirect_question", [f["rule"] for f in check_sentence(text)["findings"]])
