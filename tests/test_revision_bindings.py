"""Metamorphic checks for boundary, count, dimension and step assignments."""

import unittest
from itertools import product

from sentencekit import check_sentence, make_sentence
from sentencekit.services.revision import changes


class BindingTests(unittest.TestCase):
    def assert_changed(self, before, after, marker):
        for a, b in ((before, after), (after, before)):
            with self.subTest(a=a, b=b):
                report = check_sentence(b, original=a)
                self.assertEqual(report["status"], "flag")
                self.assertIsNone(report["output"])
                evidence = report["changed_markers"][marker]
                for side, source in (("removed", a), ("added", b)):
                    self.assertTrue(evidence[side])
                    self.assertTrue(all(x in source for x in evidence[side]))

    def test_strict_and_inclusive_bounds(self):
        pairs = [
            ("exceeds", "meets or exceeds"),
            ("exceeded", "reached or exceeded"),
            ("is greater than", "is greater than or equal to"),
            ("is below", "is at or below"),
            ("is less than", "is equal to or less than"),
            ("is less than", "does not exceed"),
            (">", "≥"), ("<", "<="),
        ]
        for (strict, inclusive), value in product(pairs, ("13", "€1,250.50", "62.5%", "24 kg")):
            a = f"Review if the total {strict} {value}."
            b = f"Review if the total {inclusive} {value}."
            self.assert_changed(a, b, "comparators")

    def test_equivalent_comparisons(self):
        for before, after in (
            ("The fee is 4% of the cost.", "The fee is equal to 4% of the cost."),
            ("The package weighs at most 8 kg.", "The package weighs 8 kg or less."),
            ("The cap is no higher than 18.", "The cap is at or below 18."),
            ("Pay when the total does not exceed $65.", "Pay when the total is at most $65."),
            ("The score is 21 points or more.", "The score is at least 21 points."),
            ("Wait until the total meets or exceeds 20.", "Wait until the total is at least 20."),
        ):
            with self.subTest(before):
                self.assertEqual(check_sentence(after, original=before)["status"], "pass")

    def test_swaps_between_actions_and_reordering_intact_instructions(self):
        for first, last, unit in (("17", "42", "packages"), ("two", "ten", "requests"),
                                  ("125", "1,040", "entries")):
            before = f"Notify us at {first} {unit}. Pause intake at {last} {unit}."
            swap = f"At {last} {unit}, notify us. At {first} {unit}, pause intake."
            safe = f"At {last} {unit}, pause intake. At {first} {unit}, notify us."
            self.assert_changed(before, swap, "assignments")
            self.assertEqual(changes(before, safe), {})

    def test_opposite_placements_with_shared_objects(self):
        for first, last in (("printed", "filed"), ("sent out", "received"), ("packed", "set aside")):
            a = f"Our office {first} 13 forms and {last} 5."
            b = f"Our office {last} 13 forms and {first} 5."
            self.assert_changed(a, b, "assignments")
            safe = f"Our office {last} 5 forms and {first} 13."
            self.assertEqual(changes(a, safe), {})
        self.assertEqual(changes("The team reviewed 6 forms and sent 6.",
                                 "The team sent 6 forms and reviewed 6."), {})

    def test_numerical_anchors_do_not_hide_deadline_swaps(self):
        before = "Sign form 4 by Monday. Sign form 8 by Friday."
        self.assert_changed(before, "Sign form 4 by Friday. Sign form 8 by Monday.", "assignments")
        self.assertEqual(changes(before, "Sign form 8 by Friday. Sign form 4 by Monday."), {})

    def test_dimensions_in_either_order(self):
        for (first, last), unit in product(
            (("deep", "wide"), ("tall", "thick"), ("long", "high")), ("ft", "cm", "meters")
        ):
            source = f"The case is 16 {unit} {first} and 9 {unit} {last}."
            unsafe = f"The case is 16 {unit} {last} and 9 {unit} {first}."
            safe = f"The case is 9 {unit} {last} and 16 {unit} {first}."
            self.assert_changed(source, unsafe, "dimensions")
            self.assertEqual(changes(source, safe), {})

    def test_qualified_dimensions(self):
        self.assert_changed("The radius is 20 cm.", "The diameter is 20 cm.", "dimensions")
        self.assert_changed("Cut a strip 30mm wide.", "Cut a strip 30mm thick.", "dimensions")
        for original, text in (
            ("The box is 12cm high.", "The box is 12 centimeters tall."),
            ("The beam is 11 ft long.", "The beam has a length of 11 feet."),
            ("The tank is 3 m deep by 2 m wide.", "The tank is 2 m wide by 3 m deep."),
        ):
            self.assertEqual(changes(original, text), {})

    def test_ui_order_and_specific_warnings(self):
        source = "Before choosing “Archive”, open “Messages”."
        rewritten = "Open “Messages” and then choose “Archive”."
        swapped = "Choose “Archive” and then open “Messages”."
        self.assertEqual(check_sentence(rewritten, original=source)["status"], "pass")
        self.assertEqual(changes(source, rewritten), {})
        self.assert_changed(source, swapped, "sequence")
        self.assertIn("multiple_actions", [f["rule"] for f in check_sentence(rewritten)["findings"]])
        self.assertEqual(check_sentence(rewritten, original=source, keep=["Before"])["status"], "reject")
        self.assertIn("length", [f["rule"] for f in check_sentence(
            rewritten, original=source, max_words=5)["findings"]])
        self.assertIn("negation", changes(source, "Do not open “Messages” and then choose “Archive”."))
        self.assertIn("ui_labels", changes(source, rewritten.replace("Archive", "Delete")))

    def test_generation_uses_the_same_comparison(self):
        r = make_sentence(intent="instruction", verb="return", object="the keys",
                          original="Retain the keys.")
        self.assertEqual(r["status"], "flag")
        self.assertIn("actions", r["changed_markers"])
        self.assertIsNone(r["output"])
