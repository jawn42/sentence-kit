"""Cross-sentence pronouns, evidence strength and explicit generation links."""

import unittest

from sentencekit import check_sentence, make_sentence


class CompetingReferences(unittest.TestCase):
    def test_candidates_are_never_resolved_by_guessing(self):
        for prior, sentence, left, right in (
            ("I set the red mug beside the yellow mug.", "It had a crack along the rim.",
             "the red mug", "the yellow mug"),
            ("The smaller bowl sat inside the larger bowl.", "It held a peach.",
             "the smaller bowl", "the larger bowl"),
            ("We compared the old map with the new one.", "It showed a footpath across the marsh.",
             "the old map", "the new map"),
            ("The copper pot is heavier than the steel one.", "It needs a new handle.",
             "the copper pot", "the steel pot"),
            ("The editor met the manager.", "He arrived early.", "the editor", "the manager"),
            ("The analyst spoke to the engineer.", "She wanted help.", "the analyst", "the engineer"),
        ):
            for external in (True, False):
                with self.subTest(prior=prior, external=external):
                    text = sentence if external else prior + " " + sentence
                    report = check_sentence(text, check_flow=True, **(
                        {"previous_text": "Earlier. " + prior} if external else {}))
                    self.assertEqual(report["status"], "flag")
                    self.assertIsNone(report["output"])
                    self.assertNotIn("likely_references", report)
                    self.assertNotIn("observations", report)
                    hint, = report["findings"]
                    self.assertEqual(hint["rule"], "reference")
                    self.assertEqual(hint["candidates"], [left, right])
                    self.assertEqual(hint["source"], "previous_text" if external else "text")
                    self.assertEqual(hint["previous_sentence"], 2 if external else 1)
                    self.assertEqual(hint["sentence"], 1 if external else 2)
                    self.assertEqual(text[slice(*hint["span"])], sentence.split()[0])

    def test_weak_role_evidence_is_only_advice(self):
        for prior, phrase in (
            ("The coach called the captain after practice.", "She wanted to discuss the lineup."),
            ("The carpenter lent the plumber a wrench.", "He needed it back by noon."),
        ):
            for enabled in (True, False):
                with self.subTest(prior=prior, flow=enabled):
                    report = check_sentence(phrase, previous_text=prior, check_flow=enabled)
                    self.assertEqual(report["status"], "pass")
                    self.assertEqual(report["output"], phrase)
                    self.assertEqual(report["findings"], [])
                    note, = report["observations"]
                    self.assertEqual(note["rule"], "reference")
                    self.assertEqual(note["kind"], "observation")
                    self.assertEqual(note["quote"], phrase.split()[0])
                    self.assertEqual(note["source"], "previous_text")
        flagged = check_sentence("The florist called the baker. She asked me to send it.")
        self.assertEqual(flagged["status"], "flag")
        self.assertEqual(flagged["findings"][0]["quote"], "send it")

    def test_weak_evidence_and_a_repair_use_final_offsets(self):
        result = check_sentence("We perform a check of the lock. The cook thanked the farmer. She left early.")
        self.assertEqual(result["status"], "repair")
        note, = result["observations"]
        self.assertEqual(result["output"][slice(*note["span"])], "She")

    def test_one_singular_and_one_plural(self):
        for text in ("I placed the silver key beside the brass keys. It was bent.",
                     "I put the brass keys beside the silver key. It was bent."):
            with self.subTest(text=text):
                result = check_sentence(text)
                self.assertEqual(result["status"], "pass")
                self.assertEqual(result["likely_references"][0]["likely_antecedent"], "the silver key")

    def test_no_pair_or_no_referential_subject(self):
        for text in (
            "I replaced the old lock with a new one. It works perfectly.",
            "They chose the white car over the black one. It drove well.",
            "The guide thanked the hikers. She left at noon.",
            "The painter called the office. He needed supplies.",
            "The barber checked the clock. He had ten minutes left.",
            "The red pan sat beside the blue pan. The blue pan leaked.",
            "I set the green cup near the blue cup. It was raining.",
            "I set the green cup near the blue cup. It took an hour to get there.",
            "The orange flag hung beside the white flag. It snowed overnight.",
            "We compared the long rope with the short one. It was time to leave.",
            "We compared the old one with the new one. It weighed a pound.",
            "We compared the two clocks. It weighed one pound.",
            "The actor called the director. Lunch ended. She walked home.",
            "“The artist hugged the baker.” She smiled.",
            "The artist hugged the baker. “She smiled.”",
            "We compared the first coat with the second one. `It fitted well.`",
        ):
            with self.subTest(text=text):
                result = check_sentence(text)
                self.assertNotIn("reference", [i["rule"] for i in result["findings"] + result.get("observations", [])])

    def test_keep_cannot_hide_generated_reference(self):
        prior = "We compared the old map with the new one."
        text = "It showed the river."
        self.assertEqual(check_sentence(text, previous_text=prior, keep=["It"])["status"], "pass")
        result = make_sentence(intent="statement", subject="it", verb="show", tense="past",
                               object="the river", previous_text=prior, keep=["It"])
        self.assertEqual(result["status"], "flag")
        self.assertIsNone(result["text"])
        self.assertIsNone(result["output"])
        self.assertIn("the new map", result["questions"][0])

    def test_passage_distinguishes_either_object_or_rejects(self):
        left = dict(intent="instruction", verb="open", object="a red folder", object_id="first")
        right = dict(intent="instruction", verb="open", object="a blue folder", object_id="second")
        for key, color in (("first", "red"), ("second", "blue")):
            follow = dict(intent="instruction", verb="check", object_ref=key)
            report = make_sentence(clauses=[left, right, follow])
            self.assertEqual(report["output"], f"Open a red folder. Open a blue folder. Check the {color} folder.")
            self.assertEqual(report["plan"][-1]["reference_form"], "noun")
            for obj in ("the folder", "the red folder", "the red paper folder"):
                with self.subTest(key=key, obj=obj):
                    result = make_sentence(clauses=[left, dict(right, object=obj), follow])
                    self.assertEqual(result["status"], "reject")
                    self.assertIsNone(result["output"])

    def test_generated_passage_uses_same_evidence(self):
        result = make_sentence(clauses=[
            dict(intent="statement", subject="the editor", verb="call", tense="past", object="the manager"),
            dict(intent="statement", subject="she", verb="leave", tense="past"),
        ])
        self.assertEqual(result["status"], "flag")
        self.assertEqual(result["findings"][0]["candidates"], ["the editor", "the manager"])
        self.assertIsNone(result["output"])
