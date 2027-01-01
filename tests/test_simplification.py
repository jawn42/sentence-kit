"""Check and inspection edits must preserve case, agreement and context."""

import unittest

from sentencekit import check_sentence as check
from sentencekit import make_sentence as make


class SimplificationTests(unittest.TestCase):
    def test_conjugation_and_constraints(self):
        for source, expected in [
            ("Perform a check of the lock.", "Check the lock."),
            ("They perform an inspection of the roof.", "They inspect the roof."),
            ("The rider performs a check of each tire.", "The rider checks each tire."),
            ("She performs an inspection of the chain.", "She inspects the chain."),
            ("We performed a check of the brakes.", "We checked the brakes."),
            ("She had performed an inspection of the wheel.", "She had inspected the wheel."),
            ("I have been performing a check of the engine.", "I have been checking the engine."),
            ("We are performing an inspection of the oven.", "We are inspecting the oven."),
            ("Perform an inspection of the door before you leave.", "Inspect the door before you leave."),
            ("You should not perform a check of the brakes until Friday.",
             "You should not check the brakes until Friday."),
            ("She will perform an inspection of the machine only if the power is off.",
             "She will inspect the machine only if the power is off."),
        ]:
            with self.subTest(source):
                result = check(source, original=source)
                self.assertEqual(result["status"], "repair", result)
                self.assertEqual(result["text"], source)
                self.assertEqual(result["output"], expected)
                self.assertEqual([e["rule"] for e in result["repairs"]], ["action_verb"])
                self.assertEqual(check(expected, original=source)["status"], "pass")

    def test_generation_keeps_original_evidence(self):
        result = make(intent="request", verb="perform an inspection of", object="the wheels")
        self.assertEqual(result["status"], "repair")
        self.assertEqual(result["draft"], "Could you perform an inspection of the wheels?")
        self.assertEqual(result["text"], "Could you inspect the wheels?")
        self.assertEqual(result["output"], result["text"])

    def test_separate_edits_use_source_offsets(self):
        source = "We performed a check of the brakes. She performs an inspection of the chain."
        result = check(source, keep=["chain"])
        self.assertEqual(result["output"], "We checked the brakes. She inspects the chain.")
        self.assertEqual(len(result["repairs"]), 2)
        for edit in result["repairs"]:
            self.assertEqual(source[slice(*edit["span"])], edit["before"])

    def test_literals(self):
        for source, options in [
            ("Click “Perform an inspection of the lock”.", {}),
            ("Run `perform a check of the meter`.", {}),
            ("We perform an inspection of the lock.", {"keep": ["inspection"]}),
        ]:
            with self.subTest(source):
                result = check(source, **options)
                self.assertEqual(result["status"], "pass")
                self.assertEqual(result["output"], source)

    def test_no_partial_or_risky_repair(self):
        for source in [
            "Click the Perform a check of the brakes button.",
            "Select Perform an inspection of the tires.",
            "Press [Perform a check of the tires](https://example.org/test).",
            "Perform a check of the lights. Perform the inspection of the wheel.",
            "She performed the check of the wheel.",
            "Perform a inspection of the light.",
            "She performs a check of the oven, which takes a minute.",
            "We perform a check of the light and an inspection of the door.",
            "They performed an inspection of the bike and documented it.",
            "She performed an inspection of the seal. Record it.",
            "He perform a check of the road.",
            "The rider must performs a check of each tire.",
            "We have performing an inspection of the floor.",
            "We are performed a check of the ramp.",
        ]:
            with self.subTest(source):
                result = check(source)
                self.assertEqual(result["status"], "flag", result)
                self.assertIsNone(result["output"])
                self.assertNotIn("repairs", result)
