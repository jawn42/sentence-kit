"""Conditions, source credits and reassignment of unchanged markers."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.revision import changes


class RevisionSafety(unittest.TestCase):
    def test_condition_strength_and_removal(self):
        for old, new in (("if", "only if"), ("only if", "unless"), ("unless", "if"), ("if", "")):
            with self.subTest(old=old, new=new):
                before = f"Wait {old} the light is red."
                after = f"Wait {new} the light is red." if new else "Wait."
                result = check_sentence(after, original=before, preserve_voice=False)
                self.assertEqual(result["changed_markers"]["conditions"],
                                 {"removed": [old], "added": [new] if new else []})
                self.assertIn("condition_change", [item["rule"] for item in result["findings"]])

    def test_unchanged_conditions(self):
        self.assertEqual(changes("If it rains, wait.", "Wait if it rains."), {})
        self.assertEqual(changes("Only if it rains, wait.", "Wait only if it rains."), {})
        self.assertNotIn("conditions", changes('Select “If”.', 'Select “When”.'))

    def test_attribution_loss_and_substitution(self):
        for before in ("According to the report, sales rose.", "The report says sales rose.",
                       "Per the report, sales rose.", "The report found that sales rose.",
                       "Sales rose. Source: the report.", "Sales rose, according to the report."):
            with self.subTest(before=before):
                result = check_sentence("Sales rose.", original=before)
                self.assertEqual(result["changed_markers"]["attribution"], {"removed": ["report"], "added": []})
                self.assertIn("attribution_change", [item["rule"] for item in result["findings"]])
        change = changes("The team reported that sales rose.", "The board said that sales rose.")
        self.assertEqual(change["attribution"], {"removed": ["team"], "added": ["board"]})

    def test_urls_preserve_case_and_counts(self):
        url = "https://example.org/Guide"
        self.assertEqual(changes(f"See [the guide]({url}).", f"See {url}."), {})
        self.assertEqual(changes(f"See {url}. Also {url}.", f"See {url}.")["attribution"],
                         {"removed": [url], "added": []})
        self.assertEqual(changes(f"Source: {url}", f"Source: {url.lower()}")["attribution"],
                         {"removed": [url], "added": [url.lower()]})

    def test_rephrasing_source(self):
        self.assertEqual(changes("The team said that sales rose.", "Sales rose, according to the team."), {})
        self.assertEqual(changes("The result was confirmed yesterday.", "Yesterday the result was confirmed."), {})
        self.assertEqual(changes("Keep the reports.", "Save the reports."), {})
        self.assertEqual(changes("Keep reports here.", "Save reports here."), {})

    def test_negation_moves(self):
        for old, new in (
            ("Do not publish the draft. Archive the notes.", "Publish the draft. Do not archive the notes."),
            ("The editor does not approve. The author signs.", "The editor approves. The author does not sign."),
            ("The editor did not approve. The author signed.", "The editor approved. The author did not sign."),
            ("We can’t leave but we can stay.", "We can leave but we can’t stay."),
            ("We must not call and we must write.", "We must call and we must not write."),
        ):
            with self.subTest(old=old):
                changed = changes(old, new)
                self.assertEqual(set(changed), {"assignments"})
                self.assertEqual(len(changed["assignments"]["removed"]), 2)
                self.assertEqual(changes(new, old)["assignments"]["added"], changed["assignments"]["removed"])

    def test_obligation_moves_across_clauses(self):
        before = "You must sign the form, but you may keep the copy."
        after = "You may sign the form, but you must keep the copy."
        result = check_sentence(after, original=before, preserve_voice=False)
        self.assertEqual(set(result["changed_markers"]), {"assignments"})
        self.assertIn("assignment_change", [f["rule"] for f in result["findings"]])
        self.assertIn("You must sign the form", result["changed_markers"]["assignments"]["removed"])
        self.assertIn("You may sign the form", result["changed_markers"]["assignments"]["added"])

    def test_deadline_moves(self):
        for first, second in (("by Friday", "by Monday"), ("before June 3", "before June 7"),
                              ("within 3 days", "within 2 days"), ("by 5 pm", "by 7 pm"),
                              ("on 2027-03-01", "on 2027-03-03")):
            with self.subTest(first=first):
                old = f"Open {first}; close {second}."
                self.assertEqual(set(changes(old, f"Open {second}; close {first}.")), {"assignments"})
                self.assertEqual(changes(old, f"Close {second}. Open {first}."), {})

    def test_quoted_labels_stay_with_their_actions(self):
        for first, second in (
            ("Select “Save”. Do not select “Send”.", "Do not select “Save”. Select “Send”."),
            ('Click "Save and close" by Friday. Click "Send" by Monday.',
             'Click "Save and close" by Monday. Click "Send" by Friday.'),
            ("You must select ‘Draft’. You may select ‘Final’.",
             "You may select ‘Draft’. You must select ‘Final’."),
        ):
            with self.subTest(first=first):
                report = check_sentence(second, original=first)
                self.assertEqual(set(report["changed_markers"]), {"assignments"})
                self.assertIsNone(report["output"])
                for fragment in report["changed_markers"]["assignments"]["removed"]:
                    self.assertIn(fragment, first)

    def test_amounts_stay_with_recipients(self):
        old = "Pay the editor $30. Pay the author $60."
        new = "Pay the editor $60. Pay the author $30."
        self.assertEqual(set(changes(old, new)), {"assignments"})
        self.assertEqual(changes(old, "Pay the author $60. Pay the editor $30."), {})
        self.assertIn("assignments", changes("Pay Team A €1,200.50. Pay Team B €100.",
                                             "Pay Team A €100. Pay Team B €1,200.50."))

    def test_short_conditions_remain_bound_to_the_action(self):
        old = "Approve if complete. Reject if incomplete."
        self.assertEqual(set(changes(old, "Approve if incomplete. Reject if complete.")), {"assignments"})
        self.assertEqual(changes(old, "If incomplete, reject. If complete, approve."), {})
        self.assertEqual(changes("Select “Save”. Do not select “Send”.",
                                 'Do not select "Send". Select "Save".'), {})

    def test_no_guessing_about_unmatched_or_reordered_clauses(self):
        for old, new in (
            ("You must sign. You may leave.", "You may leave. You must sign."),
            ("By Monday, open. By Friday, close.", "Close by Friday. Open by Monday."),
            ("The door is open. The door is not open.", "The door is not open. The door is open."),
            ("Do not move. Wait.", "Wait. Do not move."),
            ("It may rain. You must wait.", "It must rain. You may leave."),
        ):
            with self.subTest(old=old):
                self.assertEqual(changes(old, new), {})
