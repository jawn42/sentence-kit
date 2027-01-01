"""Flow evidence is advisory, even when the tool edits, flags or rejects a passage."""

import unittest

from sentencekit import check_sentence, make_sentence


class FlowTests(unittest.TestCase):
    def compare(self, tool=check_sentence, **inputs):
        baseline = tool(**inputs)
        report = tool(check_flow=True, **inputs)
        self.assertEqual({k: v for k, v in report.items() if k != "observations"}, baseline)
        for note in report.get("observations", []):
            self.assertEqual(note["rule"], "flow")
            self.assertEqual(note["kind"], "observation")
            self.assertEqual(note["sentence"], note["previous_sentence"] + 1)
            source = report["output"] or inputs.get("text")
            if source:
                self.assertEqual(source[slice(*note["span"])], note["quote"])
        return report

    def test_whole_sentence_and_regular_noun_forms(self):
        for text in (
            "The gallery offers guided tours for school groups on weekday mornings. The gallery closes at sunset.",
            "The weather report arrived. The report predicts snow.",
            "We plan to release an update. The product update includes bug fixes.",
            "We stopped at the harbor. Could you bring a jacket? Thanks!",
            "The workers stacked crates. Each crate needs a label.",
            "The staff filed reports. Each report lists a total.",
            "We need a battery. The batteries are upstairs.",
            "A box fell. The boxes were empty.",
            "We shipped a parcel. The parcel’s weight was wrong.",
            "Open the lid. Remove the seal.",
            "Book a ticket. Arrive ten minutes early.",
            "I attached a draft. It needs a signature.",
        ):
            with self.subTest(text=text):
                self.assertNotIn("observations", self.compare(text=text))

    def test_require_a_new_topic_cue_in_addition_to_missing_overlap(self):
        for text in ("We ordered dinner. I asked for extra plates.",
                     "The streetlights flickered. By dawn we had power again.",
                     "The oven is hot. Use a mitt.",
                     "We lost the keys. The caretaker found them.",
                     "I ordered a coat. The courier delivered it."):
            self.assertNotIn("observations", self.compare(text=text))
        self.assertIn("observations", self.compare(text="The lights went out. Dinosaurs ate plants."))

    def test_a_shared_verb_or_demonstrative_alone_is_insufficient(self):
        for text in (
            "The bakery sells bread. The museum sells postcards.",
            "Today the train arrives. Tomorrow the museum closes.",
            "The battery failed. This restaurant serves soup.",
            "The river froze. The dance begins at noon.",
            "The bus leaves at noon. The concert begins at dusk.",
        ):
            with self.subTest(text=text):
                report = self.compare(text=text)
                self.assertEqual(report["status"], "pass")
                self.assertEqual(report["observations"][0]["sentence"], 2)

    def test_respect_line_boundaries_and_skip_reference_duplicates(self):
        for gap in ("\n", "\r", "\r\n\r\n"):
            report = self.compare(text="The river froze." + gap + "The dance begins at noon.")
            self.assertNotIn("observations", report)
        report = self.compare(text="I sent a form and a letter. It needs a signature.")
        self.assertEqual([f["rule"] for f in report["findings"]], ["reference"])
        self.assertNotIn("observations", report)
        self.assertIsNone(report["output"])

    def test_glossary_links_do_not_weaken_terminology_checks(self):
        text = "The parcel arrived. The shipping box was wet."
        self.assertIn("observations", self.compare(text=text))
        report = self.compare(text=text, term_groups=[["parcel", "shipping box"]])
        self.assertNotIn("observations", report)
        self.assertEqual([f["rule"] for f in report["findings"]], ["terminology_drift"])
        self.assertIsNone(report["output"])

    def test_repair_reports_observations_against_final_wording(self):
        report = self.compare(text="We conduct a review of the café. The moon rose.")
        self.assertEqual(report["status"], "repair")
        self.assertEqual(report["output"], "We review the café. The moon rose.")
        self.assertEqual(report["observations"][0]["quote"], "The moon rose")
        self.assertEqual(report["findings"][0]["quote"], "conduct a review of")

    def test_generation_rechecks_repairs_without_suppressing_advice(self):
        report = self.compare(make_sentence, clauses=[
            dict(intent="statement", subject="the lake", verb="froze"),
            dict(intent="statement", subject="the board", verb="conducts a review of", object="the draft"),
        ])
        self.assertEqual(report["status"], "repair")
        self.assertEqual(report["output"], "The lake froze. The board reviews the draft.")
        self.assertEqual(report["observations"][0]["quote"], "The board reviews the draft")

    def test_previous_text_is_for_reference_context_only(self):
        report = self.compare(text="The train arrived.", previous_text="We cooked dinner.")
        self.assertNotIn("observations", report)

    def test_observations_cannot_hide_blockers_or_exhaust_their_budget(self):
        text = "The river froze. The orchestra played. " * 24 + "We might possibly miss the bus."
        report = self.compare(text=text)
        self.assertEqual(report["status"], "flag")
        self.assertIsNone(report["output"])
        self.assertGreater(len(report["observations"]), 40)
        self.assertEqual([f["rule"] for f in report["findings"]], ["stacked_hedges"])
        self.assertNotIn("omitted_findings", report)
        report = self.compare(text="The path ends. Birds sing.", keep=["until noon"])
        self.assertEqual(report["status"], "reject")
        self.assertIsNone(report["output"])

    def test_generation_preserves_a_change_of_subject_and_real_blockers(self):
        clauses = [dict(intent="statement", subject="we", verb="bought", object="a map"),
                   dict(intent="statement", subject="the bell", verb="rang")]
        report = self.compare(make_sentence, clauses=clauses)
        self.assertEqual(report["output"], "We bought a map. The bell rang.")
        self.assertIn("observations", report)
        report = self.compare(make_sentence, clauses=clauses, keep=["Friday"])
        self.assertEqual(report["status"], "reject")
        self.assertIsNone(report["output"])
        report = self.compare(make_sentence, clauses=[clauses[1], dict(intent="request", verb="send", object="it")])
        self.assertEqual(report["status"], "flag")
        self.assertNotIn("observations", report)
        self.assertIsNone(report["output"])

    def test_explicit_reuse_and_grouped_actions(self):
        report = self.compare(make_sentence, clauses=[
            dict(intent="statement", subject="we", verb="bought", object="a map", object_id="item"),
            dict(intent="statement", subject="the bell", verb="rang"),
            dict(intent="request", verb="review", object_ref="item"),
        ])
        self.assertEqual([x["sentence"] for x in report["observations"]], [2])
        self.assertEqual(report["output"], "We bought a map. The bell rang. Could you review the map?")
        report = self.compare(make_sentence, intent="statement", subject="we", tense="past", layout="separate",
                              actions=[dict(verb="buy", object="a compass"), dict(verb="find", object="the trail")])
        self.assertEqual(report["status"], "pass")
        self.assertNotIn("observations", report)
