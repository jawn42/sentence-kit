"""Revision checks compare drafts and never replace the supplied text."""
import unittest

from sentencekit import check_sentence, make_sentence


class RevisionTests(unittest.TestCase):
    def test_uncertainty(self):
        for qualifier in ("I think", "We believe", "Maybe", "As far as I know", "I’m unsure"):
            with self.subTest(qualifier):
                original = f"{qualifier} the exhibit is open."
                draft = "The exhibit is open."
                result = check_sentence(draft, original=original)
                self.assertEqual(result["text"], draft)
                issue, = result["findings"]
                self.assertEqual(issue["rule"], "uncertainty_change")
                self.assertEqual(result["changed_markers"]["uncertainty"]["added"], [])
                reverse = check_sentence(original, original=draft)
                self.assertEqual(reverse["changed_markers"]["uncertainty"]["added"],
                                 result["changed_markers"]["uncertainty"]["removed"])

    def test_preservation_controls(self):
        original = "I think the group must arrive before Friday."
        draft = "The group may arrive before Friday."
        result = check_sentence(draft, original=original, preserve_voice=False)
        self.assertEqual(set(result["changed_markers"]), {"modals"})
        self.assertEqual(result["findings"][0]["rule"], "revision")
        default = check_sentence(draft, original=original)
        self.assertEqual(set(default["changed_markers"]), {"modals", "uncertainty"})
        self.assertEqual(check_sentence("I’m unsure.", original="I'm unsure.")["changed_markers"], {})
        made = make_sentence(intent="uncertainty", subject="the exhibit", verb="opens", object="today",
                             original="I think the exhibit opens today.", style_checks=True)
        self.assertEqual(made["changed_markers"], {})
        self.assertEqual(made["findings"], [])

    def test_in_context_labels(self):
        for before, after, removed, added in [
            ('Click “Save.”', 'Press "Save draft".', "Save", "Save draft"),
            ('Select "Plan details".', "Tap ‘Plan Details’.", "Plan details", "Plan Details"),
            ("Open the 'Budget' tab.", 'Open the “Invoice” tab.', "Budget", "Invoice"),
            ('Check the status is “Submitted.”', 'Check the status is “Open.”', "Submitted", "Open"),
            ("Use the ‘First’ menu.", 'Use the “Next” menu.', "First", "Next"),
            ('Select “One,” then continue.', 'Select "Two", then continue.', "One", "Two"),
            ("Select ‘Hold’ and then ‘Save’.", "Select ‘Hold’ and then ‘Cancel’.", "Save", "Cancel"),
        ]:
            with self.subTest(before):
                report = check_sentence(after, original=before, profile="procedure")
                self.assertEqual(report["changed_markers"]["ui_labels"],
                                 {"removed": [removed], "added": [added]})
                self.assertIn("ui_label_change", [i["rule"] for i in report["findings"]])

    def test_no_label_changes(self):
        for before, after in [
            ('Click “Save.”', 'Click Save.'),
            ('Click the “Save” button.', 'Click the Save button.'),
            ('Select "Print".', 'Choose “Print.”'),
            ("She said ‘Done’ yesterday.", "She said ‘Okay’ yesterday."),
            ("Open the draft.", "Open the new draft."),
        ]:
            with self.subTest(before):
                self.assertEqual(check_sentence(after, original=before)["changed_markers"], {})

    def test_role_with_obligation(self):
        for aux in ("has to", "needs to", "must", "must not"):
            with self.subTest(aux):
                original = f"The editor {aux} sign the proof."
                result = check_sentence(f"The manager {aux} sign the proof.", original=original)
                self.assertEqual(result["changed_markers"]["roles"]["added"], ["manager → sign"])

    def test_combined_comparison(self):
        result = check_sentence("The buyer must wait. The editor sends the proof to the manager. Select “Hold”.",
                                original="I think the buyer can wait. The manager sends the proof to the editor. "
                                         "Select “Send”.", keep=["Send"], style_checks=True)
        self.assertEqual(set(result["changed_markers"]), {"modals", "uncertainty", "roles", "ui_labels"})
        self.assertEqual([f["rule"] for f in result["findings"]],
                         ["missing_required", "revision", "uncertainty_change", "ui_label_change", "role_change"])
        self.assertEqual(result["changed_markers"]["roles"]["added"], ["editor → sends → manager"])
        self.assertEqual(result["missing_required"], ["Send"])
