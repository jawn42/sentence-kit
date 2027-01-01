"""A split must carry each applicable qualifier into the second sentence."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.revision import changes


class SharedScopeTests(unittest.TestCase):
    def assert_scope_loss(self, source, draft):
        report = check_sentence(draft, original=source)
        self.assertEqual(report["status"], "flag", report)
        self.assertIsNone(report["output"])
        self.assertIn("scope_change", [item["rule"] for item in report["findings"]])
        evidence = report["changed_markers"]["scope"]
        self.assertTrue(all(part in source for part in evidence["removed"]))
        self.assertTrue(all(part in draft for part in evidence["added"]))

    def test_fronted_condition(self):
        source = "If the order is late, send an email and issue a refund."
        self.assert_scope_loss(source, "If the order is late, send an email. Issue a refund.")
        # The pre-existing assignment check catches a direct relocation of "if".
        moved = check_sentence("Send an email. If the order is late, issue a refund.", original=source)
        self.assertIn("assignment_change", [item["rule"] for item in moved["findings"]])
        self.assertIsNone(moved["output"])
        correct = "If the order is late, send an email. If the order is late, issue a refund."
        self.assertEqual(check_sentence(correct, original=source)["status"], "pass")
        self.assertEqual(changes(correct, source), {})
        self.assertEqual(changes(source, "Issue a refund if the order is late. Send an email if the order is late."), {})

    def test_different_subjects_keep_the_condition(self):
        for prefix in ("If the light is red", "Unless the light is red", "Only if the light is red"):
            with self.subTest(prefix=prefix):
                source = f"{prefix}, the driver stops and the passenger waits."
                self.assert_scope_loss(source, f"{prefix}, the driver stops. The passenger waits.")
                self.assertEqual(changes(source, f"{prefix}, the driver stops. {prefix}, the passenger waits."), {})
        old = "If the total is positive, the clerk must call and the manager may write."
        self.assertEqual(changes(old, "If the total is positive, the clerk must call. "
                                     "If the total is positive, the manager may write."), {})

    def test_reported_claim(self):
        source = "I read the tickets were sold out and the concert was canceled."
        self.assert_scope_loss(source, "I read the tickets were sold out. The concert was canceled.")
        correct = "I read that the tickets were sold out. I read that the concert was canceled."
        self.assertEqual(check_sentence(correct, original=source)["status"], "pass")
        self.assertEqual(changes(correct, source), {})
        old = "The report says that the road is closed and that the train is late."
        self.assert_scope_loss(old, "The report says that the road is closed. The train is late.")
        self.assertEqual(changes(old, "The report says the road is closed. The report says the train is late."), {})

    def test_modals_and_negative_commands(self):
        for old, wrong, correct in (
            ("Do not sign the form or send the letter.", "Do not sign the form. Send the letter.",
             "Do not sign the form. Do not send the letter."),
            ("You must not copy the notes or share the draft.", "You must not copy the notes. Share the draft.",
             "You must not copy the notes. You must not share the draft."),
            ("The chef must wash the dishes and clean the oven.", "The chef must wash the dishes. The chef cleans the oven.",
             "The chef must wash the dishes. The chef must clean the oven."),
            ("We may call the office and request a copy.", "We may call the office. We request a copy.",
             "We may call the office. We may request a copy."),
        ):
            with self.subTest(old=old):
                self.assert_scope_loss(old, wrong)
                self.assertEqual(changes(old, correct), {})

    def test_only_agreement_changes_are_normalized(self):
        for before, after in (
            ("The editor have to sign the proof.", "The editor has to sign the proof."),
            ("She arrives and have to wait.", "She arrives and has to wait."),
            ("The editor reviews the draft and have to sign the proof.",
             "The editor reviews the draft. The editor has to sign the proof."),
        ):
            with self.subTest(before=before):
                self.assertEqual(changes(before, after), {})
        original = "The editor have to sign the proof."
        for draft in ("The author has to sign the proof.", "The editor has to review the proof.",
                      "The editor has to sign the receipt."):
            with self.subTest(draft=draft):
                self.assertIn("modals", changes(original, draft))
        self.assert_scope_loss("The editor reviews the file and has to sign the proof.",
                               "The editor reviews the file. The author has to sign the proof.")
        self.assertIn("modals", changes("We may pay and leave.", "We must pay and leave."))

    def test_unchanged_and_uncertain(self):
        self.assertEqual(changes("I read the book and the letter.", "I read the letter and the book."), {})
        self.assertEqual(changes("We may leave and they must stay.", "They must stay. We may leave."), {})
        self.assertIn("ui_labels", changes("Select “Save” and continue.", "Select “Send” and continue."))
        self.assertIn("numbers", changes("If ready, pay 3 and leave.", "If ready, pay 4. If ready, leave."))
        self.assertIn("numbers", changes("1. Sign and wait.", "2. Sign and wait."))
        self.assertIn("numbers", changes("Sign and wait. -5 votes.", "Sign and wait. 5 votes."))
        self.assertIn("conditions", changes("If ready, open and read.", "Unless ready, open. Unless ready, read."))

    def test_ambiguous_merges_keep_existing_marker_checks(self):
        for source, draft, key in (
            ("Do not sign the note. Do not sign the note.", "Do not sign the note and sign the note.", "negation"),
            ("Do not read. Do not drive.", "Do not read and drive.", "negation"),
            ("You must sign. You must sign.", "You must sign and sign.", "modals"),
            ("If ready, call. If ready, call.", "If ready, call and call.", "conditions"),
            ("We do not have to sign or mail the form.", "We do not have to sign. We do not mail the form.", "negation"),
            ("We must try to sign and send the letter.", "We must try to sign. We must send the letter.", "modals"),
            ("If ready, pay and then ship.", "If ready, ship. If ready, pay.", "conditions"),
        ):
            with self.subTest(source=source):
                self.assertIn(key, changes(source, draft))
        self.assertEqual(changes("If ready, pay and then ship.", "If ready, pay. If ready, ship."), {})
        self.assertEqual(changes("Do not sign or send.", "Do not sign and do not send."), {})

    def test_repeated_actions_are_compared_across_actors(self):
        source = "If it rains, the child waits and the parent waits."
        self.assert_scope_loss(source, "If it rains, the child waits. The parent waits.")
        self.assertEqual(changes(source, "If it rains, the parent waits. If it rains, the child waits."), {})
        self.assert_scope_loss("Never click or write.", "Never click. Write.")
        self.assert_scope_loss("If ready, wait and call. If ready, wait and call.",
                               "If ready, wait. Call. If ready, wait. Call.")
