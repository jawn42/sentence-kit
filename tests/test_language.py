"""Check additional everyday wording with minimal pairs and counterexamples."""
import unittest

from sentencekit import check_sentence, make_sentence
from sentencekit.services.revision import changes


class LanguageTests(unittest.TestCase):
    def test_active_and_passive_by(self):
        for active, passive in [
            ("The driver picked up the package at noon.", "The package was picked up by the driver at noon."),
            ("Our team tested the pump by Friday.", "The pump was tested by our team by Friday."),
            ("The class wrote the play.", "The play was written by the class."),
            ("The birds built the nest.", "The nest was built by the birds.")]:
            self.assertEqual(changes(active, passive), {})
            self.assertEqual(changes(passive, active), {})
        for edit in ["The pump was tested by our team.", "The pump was tested by our team by Friday."]:
            self.assertIn("limits", changes("Our team tested the pump at noon.", edit))
        self.assertIn("limits", changes("The train arrives on Friday.", "The train arrives by Friday."))

    def test_short_cardinals(self):
        for word, digit in [("three", 3), ("ninety-nine", 99), ("twenty two", 22), ("seventeen", 17)]:
            self.assertEqual(changes(f"Only {word} chairs fit.", f"Only {digit} chairs fit."), {})
            self.assertIn("numbers", changes(f"Only {word} chairs fit.", "Only one chair fits."))
        self.assertIn("numbers", changes("We ordered five hundred copies.", "We ordered five copies."))
        self.assertEqual(changes("Please repair this one.", "Please repair this chair."), {})

    def test_conservative_opening_and_splice(self):
        for sample, rule in [
            ("Would would you help me?", "repeated_opening_word"),
            ("Please please stay.", "repeated_opening_word"),
            ("The room is dark, turn the light on.", "comma_splice"),
            ("It was cold, close the window.", "comma_splice")]:
            report = check_sentence(text=sample)
            self.assertIn(rule, [f["rule"] for f in report["findings"]])
            self.assertIsNone(report["output"])
        for sample in ["Please, please wait.", "If the room is dark, turn the light on.",
                       "The room is dark, but the door is open.", "The room is cold, dark and quiet.",
                       "When the rain stops, bring the dog inside."]:
            self.assertFalse({"repeated_opening_word", "comma_splice"} &
                             {f["rule"] for f in check_sentence(text=sample)["findings"]})

    def test_motion_and_household_verbs(self):
        for base, past, perfect, continuing in [
            ("spin", "spun", "spun", "spinning"), ("blow", "blew", "blown", "blowing"),
            ("drip", "dripped", "dripped", "dripping"), ("shake", "shook", "shaken", "shaking"),
            ("dig", "dug", "dug", "digging"), ("untie", "untied", "untied", "untying")]:
            for tense, aspect, expected in [
                    ("past", "simple", past), ("present", "perfect", "has " + perfect),
                    ("present", "progressive", "is " + continuing)]:
                report = make_sentence(intent="statement", subject="she", verb=base, tense=tense, aspect=aspect)
                self.assertEqual(report["output"], f"She {expected}.")
