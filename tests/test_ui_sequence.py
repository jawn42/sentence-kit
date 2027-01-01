"""Review exact setting names and compare the order of two explicit steps."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.ui_labels import compare_sequence, label_diff, labels


class UISequenceTests(unittest.TestCase):
    def test_configuration_cues_and_inflections(self):
        for cue in ("Enable", "The operator enables", "She disabled", "After enabling",
                    "He configured", "She toggles", "They deactivated", "She activated",
                    "We switched to", "Turn off", "He turned on", "Switch off", "She sets",
                    "After resetting", "When deselecting", "Untick", "The default setting is"):
            with self.subTest(cue):
                source = f"{cue} “Quick-View”."
                result = check_sentence(source.replace("Quick-View", "Quick View"), original=source)
                self.assertIn("ui_label_change", [f["rule"] for f in result["findings"]])
                self.assertEqual(result["changed_markers"]["ui_labels"],
                                 {"removed": ["Quick-View"], "added": ["Quick View"]})

    def test_setting_context_and_neutral_quotes(self):
        self.assertEqual(list(labels("Turn “Pin preview” off.")), ["Pin preview"])
        self.assertEqual(list(labels("Edit the “Cloud” setting.")), ["Cloud"])
        self.assertEqual(label_diff("Turn “Night mode” off.", "Turn Night mode off."), ([], []))
        self.assertEqual(label_diff("Set “Zoom” to “Page width”.", "Set “Zoom” to “Fit”."),
                         (["Page width"], ["Fit"]))
        self.assertEqual(label_diff("Enable “Logs”.", "When enabling 'Logs', check disk space."), ([], []))
        for prose in ("Turn “cold” into “hot”.", "They discussed “Fast mode”.",
                      "The technician enabled us to say “Done”.", "She said “Enable backup”."):
            self.assertEqual(list(labels(prose)), [], prose)

    def test_execution_order_independent_of_word_order(self):
        source = "After you open “Files”, choose “Import”."
        for target in ("Open “Files” and then choose “Import”.",
                       "Open “Files”, then choose “Import”.",
                       "First, open “Files”. Then choose “Import”.",
                       "Open “Files.” Choose “Import.”",
                       "After opening 'Files,' choose 'Import.'",
                       "Before you choose “Import”, open “Files”.",
                       "Choose “Import” after opening “Files”.",
                       "Open “Files” before choosing “Import”."):
            with self.subTest(target):
                self.assertEqual(compare_sequence(source, target), (True, {}))
                self.assertEqual(compare_sequence(target, source), (True, {}))

    def test_controls_and_particles(self):
        for source, target in (
            ("Before tapping “Now”, click the “Today” tab.", "Click on the “Today” tab, then tap “Now”."),
            ("Turn off “Music” before pressing “Record”.", "Turn “Music” off and then press “Record”."),
            ("After selecting “Save and then quit”, tap “No”.", "Select “Save and then quit”. Then tap “No”."),
            ("Enable “Mute” after choosing “Alerts”.", "Choose “Alerts” before enabling “Mute”."),
        ):
            self.assertEqual(compare_sequence(source, target), (True, {}))

    def test_order_and_action_reassignment(self):
        source = "After you press “Start”, select “Track”."
        for changed in ("Select “Track”, then press “Start”.",
                        "Before pressing “Start”, select “Track”.",
                        "Press “Track”, then select “Start”.",
                        "Select “Start” before pressing “Track”."):
            with self.subTest(changed):
                self.assertEqual(compare_sequence(source, changed),
                                 (False, {"sequence": {"removed": [source], "added": [changed]}}))
        original = "Choose “Red”. Then choose “Green”."
        self.assertIn("sequence", compare_sequence(original, "Choose “Green”. Choose “Red”.")[1])

    def test_uncertain_edits_do_not_waive_review(self):
        source = "After clicking “Send”, select “Receipt”."
        for target in ("Click “Send” and select “Receipt”.",
                       "Click “Send” or select “Receipt”.",
                       "Do not click “Send”, then select “Receipt”.",
                       "Click “Send”, then select “Receipt” if needed.",
                       "Click “Send”, then you may select “Receipt”.",
                       "Click “Send” by Friday, then select “Receipt”.",
                       "Click “Send”, then select “Receipt” twice.",
                       "After Pat clicks “Send”, select “Receipt”.",
                       "After clicking “Send”, select “receipt”.",
                       "After clicking “Send”, select “Receipt” and wait.",
                       "Click “Send”, then select “Receipt”. Delete “Sent”.",
                       "Click “Send” before selecting the “Receipt” checkbox.",
                       "If you click “Send”, select “Receipt”.",
                       "We discussed “Send” and then “Receipt”."):
            with self.subTest(target):
                self.assertEqual(compare_sequence(source, target), (False, {}))

    def test_value_after_plain_setting_or_quoted_target(self):
        for phrase in ("Set the download location to", "She sets screen brightness to",
                       "After resetting the device profile to", "Please change “Color space” to",
                       "On the display, change “White balance” to"):
            with self.subTest(phrase):
                before = phrase + " “Custom”."
                after = phrase + " “Automatic”."
                self.assertEqual(label_diff(before, after), (["Custom"], ["Automatic"]))
                self.assertEqual(check_sentence(after, original=before)["status"], "flag")
        self.assertEqual(label_diff('Change “Category” to “Local”.', 'Change “Region” to “Local”.'),
                         (["Category"], ["Region"]))
        for sentence in ("The editor changed “show” to “tell”.", "We changed our wording to “clear”.",
                         "The poster said “Set the size to small.”", "She set a timer and said “Begin”."):
            self.assertEqual(list(labels(sentence)), [])

    def test_simple_unquoted_targets_and_completed_steps(self):
        for source, target in (
            ("Open the report, then tap Share.", "Tap Share after opening the report."),
            ("Press the Tools button, then tap Export.", "Once you have pressed the Tools button, tap Export."),
            ("After you’ve chosen Archive, click Apply.", "Choose Archive and then click Apply."),
            ("After selecting “Details”, press Print.", "Press Print once you've selected “Details”."),
            ("Save the image, then click Done.", "Before clicking Done, save the image."),
            ("Click “Get File”, then select Review.", "Select Review after you click Get File."),
        ):
            with self.subTest(source):
                self.assertEqual(compare_sequence(source, target), (True, {}))
                self.assertEqual(compare_sequence(target, source), (True, {}))
                self.assertEqual(check_sentence(target, original=source)["status"], "pass")
        self.assertIn("sequence", compare_sequence("Open the report, then tap Share.",
                                                   "Open the report after tapping Share.")[1])

    def test_no_waiver_on_unqualified_or_modified_plain_targets(self):
        original = "Open the report, then tap Share."
        for changed in ("Once you have opened it, tap Share.",
                        "Once you have opened the report, do not tap Share.",
                        "Once you have opened the report, tap Share before noon.",
                        "After you open the report twice, tap Share.",
                        "Once they have opened the report, tap Share.",
                        "After opening the report, you must tap Share.",
                        "After opening the report, tap SHARE."):
            self.assertEqual(compare_sequence(original, changed), (False, {}))
        self.assertEqual(compare_sequence("Open the door, then close the box.",
                                          "Close the box after opening the door."), (False, {}))
