"""Word order inside a question depends on the role of the question word."""

import unittest

from sentencekit import check_sentence, make_sentence


class EmbeddedQuestions(unittest.TestCase):
    def test_proposals_keep_tense_and_accurate_offsets(self):
        for draft, clause in [
            ("I wonder why did the dog bark.", "why the dog barked"),
            ("Please confirm when did a bell ring.", "when a bell rang"),
            ("Do you remember where did the cat sleep?", "where the cat slept"),
            ("Do you know why does the pump leak?", "why the pump leaks"),
            ("We need to know who will they hire.", "who they will hire"),
            ("Please tell me who can I call.", "who I can call"),
            ("Can you explain who might they invite?", "who they might invite"),
        ]:
            with self.subTest(draft=draft):
                text = "Thanks. " + draft
                result = check_sentence(text)
                self.assertEqual(result["status"], "flag")
                self.assertIsNone(result["output"])
                hint, = result["findings"]
                self.assertEqual(hint["rule"], "indirect_question")
                self.assertEqual(hint["sentence"], 2)
                start, end = hint["span"]
                self.assertEqual(text[start:end], hint["quote"])
                self.assertIn(f"“{clause}”", hint["suggestion"])
                self.assertEqual(check_sentence(text[:start] + clause + text[end:])["status"], "pass")

    def test_unknown_tense_gets_review_without_guessed_spelling(self):
        result = check_sentence("Do you know why did the motor sputter?")
        hint, = result["findings"]
        self.assertEqual(hint["rule"], "indirect_question")
        self.assertIn("the motor", hint["suggestion"])
        self.assertNotIn("sputtered", hint["suggestion"])
        self.assertIsNone(result["output"])

    def test_no_inversion_of_subject_questions_or_direct_speech(self):
        for text in (
            "I know who did the design work.",
            "We need to know who will help.",
            "I wonder who can fix the gate.",
            "Do you know who did it yesterday?",
            "I know who will be hired.",
            "Please tell me who they should invite.",
            "Who will they hire?",
            "Why did the dog bark?",
            "I wonder, why did the dog bark?",
            "Please ask, “Who will they hire?”",
            "Do you know who will they?",
            "I wonder why did the dog bark and the cat hide.",
        ):
            with self.subTest(text=text):
                self.assertNotIn("indirect_question", [f["rule"] for f in check_sentence(text)["findings"]])
        for quote in ("who will they hire", "why did the dog bark"):
            with self.subTest(quote=quote):
                self.assertEqual(check_sentence(f"I wonder {quote}.", keep=[quote])["findings"], [])

    def test_generation_withholds_supplied_inversions(self):
        for subject, verb, obj in [
            ("I", "wonder", "why did the dog bark"),
            ("we", "need", "to know who will they hire"),
        ]:
            with self.subTest(object=obj):
                result = make_sentence(intent="statement", subject=subject, verb=verb,
                                       tense="present", object=obj)
                self.assertIn(result["status"], ("reject", "flag"))
                self.assertIsNone(result["output"])
                self.assertIsNone(result["text"])
