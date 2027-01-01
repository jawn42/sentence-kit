"""The same local evidence applies to drafts and generated prose."""

import unittest

from sentencekit import check_sentence, make_sentence
from sentencekit.services.morphology import noun_number


class ClauseTests(unittest.TestCase):
    def test_number_does_not_depend_on_the_last_two_letters(self):
        for word in ("pizzas", "cameras", "clinics", "topics", "teeth", "copies"):
            self.assertEqual(noun_number(word), "plural")
        for word in ("series", "news", "physics", "mathematics", "species"):
            self.assertIsNone(noun_number(word))
        for word in ("gas", "atlas", "analysis", "glass"):
            self.assertEqual(noun_number(word), "singular")

    def test_agreement_and_recheck(self):
        for phrase, wrong, correct in (
            ("Only one of these printers require ink.", "require", "requires"),
            ("By noon, each of the tables were empty.", "were", "was"),
            ("Both of our clinics offers evening visits.", "offers", "offer"),
            ("One of the cameras don't work.", "don't", "doesn't"),
            ("The bird sings a song and fly away.", "fly", "flies"),
            ("She counts the boxes, opens the van, and load the cargo.", "load", "loads"),
            ("The runners cross the line and then sits down.", "sits", "sit"),
        ):
            with self.subTest(phrase=phrase):
                text = "All done. 📝 " + phrase
                report = check_sentence(text)
                self.assertEqual(report["status"], "flag")
                issue, = report["findings"]
                self.assertEqual(issue["rule"], "subject_verb_agreement")
                start, end = issue["span"]
                self.assertEqual(text[start:end], wrong)
                self.assertIn(f"“{correct}”", issue["suggestion"])
                self.assertEqual(check_sentence(text[:start]+correct+text[end:])["status"], "pass")

    def test_avoid_unrelated_verbs_and_noun_lists(self):
        for text in (
            "One of the reasons we meet here is the view.",
            "Each of the nurses who work here has a key.",
            "One of the things people do is wait.",
            "If one of the boxes were missing, we would check the truck.",
            "The worker can inspect the panel and reset the switch.",
            "The clerk counts the coins and the manager checks the bills.",
            "We found the keys and locks in a drawer.",
            "We bought tools and supplies the day before.",
            "The editor checks the draft and reads the notes.",
            "The engine works, but do we need it?",
            "He is here, but are they?",
            "The parser skips empty lines but keeps spaces inside quotes.",
            "She opens the door and read the note yesterday.",
            "I saw “One of the windows face the street.”",
        ):
            with self.subTest(text=text):
                r = check_sentence(text)
                self.assertNotIn("subject_verb_agreement", [f["rule"] for f in r["findings"]+r.get("observations", [])])

    def test_same_sentence_candidates_do_not_claim_previous_context(self):
        for text, ref, candidates in (
            ("The teacher greeted the parent after she arrived.", "she", ["the teacher", "the parent"]),
            ("I moved the bowl next to the cup because it was hot.", "it", ["the bowl", "the cup"]),
            ("We compared the small bag with the large one and bought it.", "it", ["the small bag", "the large bag"]),
        ):
            for flow in (True, False):
                with self.subTest(text=text, flow=flow):
                    r = check_sentence(text, previous_text="I posted a letter.", check_flow=flow)
                    self.assertEqual(r["output"], text)
                    note, = r["observations"]
                    self.assertEqual(note["candidates"], candidates)
                    self.assertEqual(note["source_sentence"], note["sentence"])
                    self.assertEqual(note["source"], "text")
                    self.assertNotIn("previous_sentence", note)
                    self.assertEqual(text[slice(*note["span"])], ref)

    def test_sparse_evidence_and_masks(self):
        for text in (
            "I put the pencils beside the eraser and picked it up.",
            "The dancers spoke to the conductor when she arrived.",
            "I put a book beside the lamp. It was raining.",
            "I set the bag next to the case. The bag had a hole.",
            "The nurse visited the patient. “She spoke.”",
            "We compared the heavy crate with the light one and moved the heavy crate.",
        ):
            with self.subTest(text=text):
                self.assertNotIn("observations", check_sentence(text))
        text = "The teacher called the parent because she needed help."
        self.assertNotIn("observations", check_sentence(text, keep=["she"]))

    def test_passage_and_generation(self):
        r = make_sentence(intent="statement", subject="the clerks", verb="count",
                          object="the ballots and checks the tally")
        self.assertEqual(r["status"], "flag")
        self.assertEqual(r["findings"][0]["quote"], "checks")
        self.assertIsNone(r["output"])
        self.assertIsNone(r["text"])
        plan = [dict(intent="statement", subject="I", verb="placed", object="the file beside the folder"),
                dict(intent="statement", subject="it", verb="had", object="a label")]
        result = make_sentence(clauses=plan)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["observations"][0]["candidates"], ["the file", "the folder"])

    def test_repair_rebuilds_clause_offsets(self):
        text = "We perform a check of the oven. The cook met the baker after he arrived."
        r = check_sentence(text)
        self.assertEqual(r["status"], "repair")
        note, = r["observations"]
        self.assertEqual(note["source_sentence"], 2)
        self.assertEqual(r["output"][slice(*note["span"])], "he")
