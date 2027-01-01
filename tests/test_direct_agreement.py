import unittest

from sentencekit import check_sentence


class DirectAgreement(unittest.TestCase):
    def check_review(self, sentence, rule, form, correction):
        text = "We arrived. 📝 " + sentence
        result = check_sentence(text=text)
        self.assertEqual(result["status"], "flag")
        self.assertIsNone(result["output"])
        issue, = result["findings"]
        self.assertEqual(issue["rule"], rule)
        self.assertEqual(issue["kind"], "review")
        self.assertEqual(issue["quote"], form)
        self.assertEqual(issue["sentence"], 2)
        self.assertEqual(text[slice(*issue["span"])], form)
        self.assertIn(f"“{correction}”", issue["suggestion"])

    def test_modal_questions(self):
        for text, form, base in [
            ("Could you brings the spare towels?", "brings", "bring"),
            ("Can she tries again?", "tries", "try"),
            ("Will they please sent me a copy?", "sent", "send"),
            ("Should we not waited for the bus?", "waited", "wait"),
            ("Would he going home?", "going", "go"),
            ("Must I am there?", "am", "be"),
            ("May I has a seat?", "has", "have"),
            ("Could we please not to mention the delay?", "to mention", "mention"),
            ("Can you to move the chair?", "to move", "move"),
        ]:
            with self.subTest(text=text):
                self.check_review(text, "modal_verb_form", form, base)

    def test_plural_heads(self):
        for text, form, plural in [
            ("The kittens has found a warm spot.", "has", "have"),
            ("Our spare keys was missing.", "was", "were"),
            ("Those lights does flicker.", "does", "do"),
            ("Your photos is out of focus.", "is", "are"),
            ("The neighbor’s dogs has not returned.", "has", "have"),
            ("Both copies wasn’t signed.", "wasn’t", "weren’t"),
            ("Several windows isn't locked.", "isn't", "aren't"),
            ("The files hasn’t changed.", "hasn’t", "haven’t"),
            ("These cars doesn't start.", "doesn't", "don't"),
        ]:
            with self.subTest(text=text):
                self.check_review(text, "subject_verb_agreement", form, plural)

    def test_ambiguous_and_correct_forms(self):
        for text in (
            "Could you bring the spare towels?",
            "Could you please not move the sign?",
            "Can you cooks help with dinner?",
            "Could you cooks please help with dinner?",
            "Should they have brought the towels?",
            "Will she be working late?",
            "Could we read it again?",
            "May I have a seat?",
            "Would you mind taking a break?",
            "Could you, after working late, stay a little longer?",
            "The kittens have found a warm spot.",
            "The kitten has found a warm spot.",
            "The sales team is ready.",
            "The news is out.",
            "The series has ended.",
            "The physics is hard.",
            "The chaos is over.",
            "The address was wrong.",
            "The news isn’t good.",
            "Both doors were locked.",
            "Should I, to save time, start now?",
            "The Oaks is a neighborhood.",
            "The GPS is on.",
        ):
            with self.subTest(text=text):
                rules = {issue["rule"] for issue in check_sentence(text=text)["findings"]}
                self.assertFalse({"subject_verb_agreement", "modal_verb_form"} & rules)

    def test_quoted_code_and_kept_spans(self):
        for text, keep in [
            ("“Could you brings the towels?”", []),
            ("`The kittens has a ball.`", []),
            ("Could you brings the towels?", ["brings"]),
            ("The kittens has a ball.", ["The kittens"]),
        ]:
            with self.subTest(text=text):
                report = check_sentence(text=text, **({"keep": keep} if keep else {}))
                rules = {issue["rule"] for issue in report["findings"]}
                self.assertFalse({"subject_verb_agreement", "modal_verb_form"} & rules)
