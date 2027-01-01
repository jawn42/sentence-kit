"""Guard the binding of a measurement, including rewrites with unchanged words."""

import unittest

from sentencekit import check_sentence, make_sentence


class MeasurementRevisionTests(unittest.TestCase):
    def change(self, before, after, marker, **options):
        out = check_sentence(after, original=before, style_checks=False, **options)
        self.assertEqual(out["status"], "flag", out["findings"])
        self.assertIsNone(out["output"])
        evidence = out["changed_markers"][marker]
        for side, source in (("removed", before), ("added", after)):
            self.assertTrue(evidence[side])
            for snippet in evidence[side]:
                self.assertIn(snippet, source)
        return evidence

    def test_split_thresholds_and_total(self):
        original = ("Spend at least 30% of the required matching funds before any funds are disbursed, "
                    "and check that all matches have been spent before final disbursement.")
        first, last = "before any payment", "before final disbursement"
        for a, b, swapped in ((first, last, False), (last, first, True)):
            revised = f"Spend at least 30% of the required match {a}. Check all matching funds {b}."
            if swapped:
                evidence = self.change(original, revised, "events",
                                       keep=[first, last, "at least 30%", "all matching funds"])
                self.assertEqual(len(evidence["removed"]), 2)
                self.assertEqual(len(evidence["added"]), 2)
            else:
                self.assertEqual(check_sentence(revised, original=original)["status"], "pass")

    def test_identical_rates_and_different_events(self):
        first = "Pay 25% of the match before signup."
        last = "Pay 25% of funding before launch."
        original = first + " " + last
        self.change(original, "Pay 25% of the match before launch. Pay 25% of funding before signup.",
                    "assignments")
        self.assertEqual(check_sentence(last + " " + first, original=original)["status"], "pass")

    def test_direction_boundary_and_basis(self):
        for low, high in (("at least", "at most"), ("less than", "no more than"), ("<", "<="), ("≥", ">")):
            with self.subTest(low):
                self.change(f"Pay {low} 8.5%.", f"Pay {high} 8.5%.", "comparators")
        self.change("Pay 25% of the cost.", "Pay 25% of the invoice.", "bases")

    def test_compact_bound_and_missing_terms(self):
        self.change("Allow if score>=50%.", "Allow if score<=50%.", "comparators")
        for tail, marker in ((" of the cost", "bases"), (" upon approval", "events")):
            self.change(f"Pay 25%{tail}.", "Pay 25%.", marker)
        self.change("Pay $250 per month.", "Pay $250 per year.", "units")
        self.change("Pay $10 million.", "Pay $10 billion.", "units")

    def test_quantity_reassignment(self):
        self.change("Submit the form within 5 days and sign the agreement within 3 days.",
                    "Submit the form within 3 days and sign the agreement within 5 days.", "assignments")
        self.change("Set payroll to 60%. Set travel to 40%.",
                    "Set payroll to 40%. Set travel to 60%.", "assignments")

    def test_qualified_units(self):
        for old, new in (("3 business days", "3 days"), ("3 days", "3 weeks"),
                         ("15 hours", "15 minutes"), ("2 grams", "2 kilograms")):
            with self.subTest(old):
                self.change(f"Allow {old}.", f"Allow {new}.", "units")

    def test_safe_measurement_variants(self):
        for before, after in (
            ("Pay at least 25%.", "Pay no less than 25 percent."),
            ("Use 20-40 grams.", "Use 20–40 grams."),
            ("Use 20-40 grams.", "Use 20 to 40 grams."),
            ("Pay 25% of the cost before signing.", "Before signing, pay 25% of the cost."),
            ("Wait 15 minutes.", "Wait fifteen minutes."),
            ("Select “Wait 30 days”.", "Select Wait 30 days."),
        ):
            with self.subTest(before):
                self.assertEqual(check_sentence(after, original=before)["status"], "pass")

    def test_real_number_changes(self):
        for old, new in (("20-40", "20–50"), ("2027-05-02", "2027-05-03"),
                         ("ABC-10", "ABC-20"), ("-20", "20")):
            with self.subTest(old):
                result = check_sentence(f"Use {new}.", original=f"Use {old}.")
                self.assertIn("numbers", result["changed_markers"])

    def test_quoted_object_is_opaque_but_outside_action_is_checked(self):
        source = "Approve the report if the status is “Ready”."
        self.change(source, source.replace("Approve", "Reject"), "actions")
        self.assertEqual(check_sentence("Click “Wait 30 days”. Wait 2 hours.",
                                        original="Click “Wait 3 days”. Wait 2 hours.")["changed_markers"],
                         {"ui_labels": {"removed": ["Wait 3 days"], "added": ["Wait 30 days"]}})

    def test_generated_output_requires_review_too(self):
        out = make_sentence(intent="instruction", verb="reject", object="the report",
                            original="Approve the report.")
        self.assertEqual([f["rule"] for f in out["findings"]], ["action_change"])
        self.assertIsNone(out["output"])

    def test_bound_on_either_side_of_the_value(self):
        self.change("Admit children under 10.", "Admit children 10 and under.", "comparators")
        self.assertEqual(check_sentence("Spend $75 or more.", original="Spend at least $75.")["status"], "pass")

    def test_physical_units_and_substance_assignments(self):
        self.change("Chill to 4°C.", "Chill to 4°F.", "units")
        self.change("Use 2 teaspoons of oil and 2 tablespoons of water.",
                    "Use 2 tablespoons of oil and 2 teaspoons of water.", "bases")
        for before, after in (
            ("Cut a 10 cm strip.", "Cut a 10 centimetre strip."),
            ("Bake for 15 minutes at 170°C.", "Bake at 170 °C for 15 minutes."),
        ):
            self.assertEqual(check_sentence(after, original=before)["status"], "pass")

    def test_rates_and_non_event_phrases(self):
        self.change("Pay $40 per course.", "Pay $40 per student.", "units")
        self.change("Send 10 kg of flour per week.", "Send 10 kg of flour per month.", "units")
        for before, after in (
            ("Serve 4 people at once.", "Serve 4 people at a time."),
            ("Charge $50 per week.", "Charge $50 each week."),
            ("We need 25 kg of salt per week.", "Each week we need 25 kilograms of salt."),
            ("Let the loaf sit for 10 minutes before cutting it.",
             "Before cutting the loaf, let it sit for 10 min."),
        ):
            with self.subTest(before):
                self.assertEqual(check_sentence(after, original=before)["status"], "pass")

    def test_total_after_percentage_stays_with_its_basis(self):
        original = "We need 55% or more of the eligible votes."
        revised = "We need 55% or more of all votes."
        self.assertEqual(self.change(original, revised, "bases")["added"], [revised[:-1]])
        self.assertNotIn("comparators", check_sentence(revised, original=original)["changed_markers"])
