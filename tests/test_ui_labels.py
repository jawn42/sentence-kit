"""Revision checks distinguish interface actions from quoted prose."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.ui_labels import label_diff, labels, mask_labels


class UILabelTests(unittest.TestCase):
    def test_action_forms(self):
        for cue in (
            "Select", "The customer selects", "The customer selected", "When selecting",
            "The reviewer chooses", "The reviewer chose", "The reviewer has chosen",
            "She clicked on the", "He taps", "They tapped", "She is pressing",
            "The reviewer opened", "He checked", "She unchecks", "They picked",
        ):
            with self.subTest(cue):
                old = f"{cue} “Save draft”."
                new = f"{cue} “Submit”."
                self.assertEqual(label_diff(old, new), (["Save draft"], ["Submit"]))

    def test_variants_and_chained_actions(self):
        self.assertEqual(list(labels('The status reads "On hold."')), ["On hold"])
        self.assertEqual(list(labels("Under the ‘Account’ menu, choose `Edit`.")), ["Account", "Edit"])
        self.assertEqual(list(labels("She selects “Yes” or “No” and then “Save”.")), ["Yes", "No", "Save"])
        self.assertEqual(label_diff("He selects “Go” and then “Go”.", "He selects “Go”."), (["Go"], []))
        self.assertEqual(label_diff("She chose “Edit”.", "She chose “EDIT”."), (["Edit"], ["EDIT"]))

    def test_quote_only_changes(self):
        for old, new in (
            ("The customer selects “Save draft”.", "The customer selects Save draft."),
            ("She clicked the Save button.", "She clicked the ‘Save’ button."),
        ):
            with self.subTest(old):
                self.assertEqual(label_diff(old, new), ([], []))

    def test_unquoting_a_control_does_not_create_a_prose_marker(self):
        for label in ("Not decided yet", "Submit by Friday", "All 20 items"):
            quoted, plain = f"Select “{label}”.", f"Select {label}."
            for before, after in ((quoted, plain), (plain, quoted)):
                with self.subTest(before):
                    self.assertEqual(check_sentence(after, original=before)["changed_markers"], {})

    def test_literal_counterparts_require_ui_context_and_matching_case(self):
        other = "Select “Not decided yet”."
        for text in ("We discussed Not decided yet.", "Select not decided yet.",
                     "He said “Select Not decided yet.”", "Select Not decided yet today."):
            with self.subTest(text):
                self.assertEqual(mask_labels(text, other), text)
                self.assertEqual(label_diff(other, text), (["Not decided yet"], []))
        text = "Do not select Not decided yet."
        self.assertEqual(mask_labels(text), text)
        self.assertEqual(mask_labels(text, other).replace("\0", ""), "Do not select .")

    def test_unquoted_counterpart_is_matched_only_once(self):
        other = "Click “No”."
        self.assertEqual(mask_labels("Click No. Click No.", other).count("No"), 1)
        self.assertEqual(mask_labels("Click “No”. Click No.", other).count("No"), 1)
        self.assertEqual(label_diff("Click “No”. Click “No”.", "Click No."), (["No"], []))

    def test_context_without_a_ui_action(self):
        for text in (
            "We discussed “Save draft”.", "The customer said “Save draft”.",
            "He explained “Save draft” and “Submit”.", "The press says “Save draft”.",
            "The reviewer chooses to “Save draft”.", "The labeler misselected “Save draft”.",
        ):
            with self.subTest(text):
                self.assertEqual(list(labels(text)), [])
                self.assertEqual(mask_labels(text), text)
                self.assertEqual(label_diff(text, text.replace("Save draft", "Submit")), ([], []))

    def test_only_interface_labels_are_masked(self):
        text = "He said “No”. Do not select “Not decided yet” or “Never”."
        masked = mask_labels(text)
        self.assertEqual(len(masked), len(text))
        self.assertEqual(masked.replace("\0", ""), "He said “No”. Do not select  or .")

    def test_rename_evidence(self):
        for cue in ("Select", "The customer selects", "The customer selected", "The reviewer chooses"):
            with self.subTest(cue):
                result = check_sentence(f"{cue} “Submit”.", original=f"{cue} “Save draft”.")
                self.assertEqual(result["status"], "flag")
                self.assertEqual([item["rule"] for item in result["findings"]], ["ui_label_change"])
                self.assertEqual(result["changed_markers"]["ui_labels"],
                                 {"removed": ["Save draft"], "added": ["Submit"]})
        self.assertEqual(check_sentence("We discussed “Submit”.",
                                        original="We discussed “Save draft”.")["status"], "pass")

    def test_label_and_sentence_negation_are_separate(self):
        original = "Choose “Not decided yet”."
        result = check_sentence("Choose “Skip”.", original=original)
        self.assertEqual(result["changed_markers"], {
            "ui_labels": {"removed": ["Not decided yet"], "added": ["Skip"]},
        })
        self.assertEqual([item["rule"] for item in result["findings"]], ["ui_label_change"])
        result = check_sentence("Do not choose “Skip”.", original=original)
        self.assertEqual(result["changed_markers"]["negation"], {"removed": [], "added": ["not"]})

    def test_keep_is_still_enforced(self):
        result = check_sentence("The customer selects “Submit”.",
                                original="The customer selects “Save draft”.", keep=["Save draft"])
        self.assertEqual(result["status"], "reject")
        self.assertEqual(result["missing_required"], ["Save draft"])
