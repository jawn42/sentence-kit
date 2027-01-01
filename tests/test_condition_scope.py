"""Distinguish a shifted qualifier from a confirmed change to an action."""

import unittest

from sentencekit import check_sentence, make_sentence
from sentencekit.services.readability import tokenize
from sentencekit.services.revision import changes
from sentencekit.services.scope import ambiguity_hints
from sentencekit.services.style import mask_protected


class ConditionScope(unittest.TestCase):
    def test_generation_keeps_a_shared_condition_explicit(self):
        clear = make_sentence(intent="instruction", condition="the screen freezes", actions=[
            {"verb": "close", "object": "the app"}, {"verb": "restart", "object": "the phone"}])
        self.assertEqual(clear["output"], "If the screen freezes, close the app. If the screen freezes, restart the phone.")
        unsafe = make_sentence(intent="instruction", verb="close",
                               object="the app and restart the phone if the screen freezes")
        self.assertIn(unsafe["status"], {"flag", "reject"})
        self.assertIsNone(unsafe["output"])

    def test_position_only_changes_are_ambiguous_in_both_directions(self):
        for front, tail in [
            ("If the screen freezes, close the app and restart the phone.",
             "Close the app and restart the phone if the screen freezes."),
            ("When the bell rings, stop the pump and close the valve.",
             "Stop the pump and close the valve when the bell rings."),
            ("Stay nearby. Unless it rains, we walk and then visit the park.",
             "Stay nearby. We walk and then visit the park unless it rains."),
        ]:
            for source, draft in [(front, tail), (tail, front)]:
                with self.subTest(source=source):
                    report = check_sentence(draft, original=source)
                    self.assertIsNone(report["output"])
                    self.assertEqual(report["status"], "flag")
                    self.assertEqual(set(report["changed_markers"]), {"scope_ambiguity"})
                    hints = [h for h in report["findings"] if h["rule"] == "scope_ambiguity"]
                    self.assertEqual(len(hints), 1)
                    self.assertIn("both actions", hints[0]["suggestion"])

    def test_condition_words_changed_even_when_the_connector_did_not(self):
        first = "If the screen freezes, close the app and restart the phone."
        second = "Close the app and restart the phone if the screen flickers."
        for source in (first, second.replace("flickers", "freezes")):
            report = check_sentence(second, original=source)
            self.assertIsNone(report["output"])
            self.assertIn("condition_change", [h["rule"] for h in report["findings"]])
            self.assertEqual(report["changed_markers"]["conditions"],
                             {"removed": ["if the screen freezes"], "added": ["if the screen flickers"]})

    def test_evidence_of_other_changes_is_preserved(self):
        front = "If it rains, lock the gate and close the window."
        for draft, marker in [
            ("Lock the gate. If it rains, close the window.", "assignments"),
            ("Lock the gate and close the window only if it rains.", "conditions"),
            ("Lock the gate and do not close the window if it rains.", "negation"),
            ("Lock the gate and close the window by Friday if it rains.", "time_words"),
        ]:
            with self.subTest(draft=draft):
                delta = changes(front, draft)
                self.assertIn(marker, delta)
                self.assertNotIn("scope_ambiguity", delta)
        self.assertIn("assignments", changes(
            "If it rains, lock the gate by noon and close the window.",
            "Lock the gate and close the window by noon if it rains."))
        self.assertEqual(changes(front, "If it rains, lock the gate. If it rains, close the window."), {})

    def test_ambiguity_spans_skip_quoted_and_uncoordinated_text(self):
        sentence = "Send an email and issue a refund if the delivery is late"
        text = f"“{sentence}.”\n{sentence}."
        masked = mask_protected(text, ())
        hints = [hint for group in tokenize(text)
                 for hint in ambiguity_hints(group, masked[group[0].start():group[-1].end()])]
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["span"], [text.rindex(sentence), len(text) - 1])
        for safe in ("If it rains, wait and call", "Lock the gate if it rains",
                     "Read the terms and conditions if necessary", "Open the log and verify if the task is complete",
                     "Check the account and review status if necessary"):
            with self.subTest(safe=safe):
                self.assertEqual(list(ambiguity_hints(tokenize(safe)[0], safe)), [])
