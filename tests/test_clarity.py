import unittest

from sentencekit import check_sentence, make_sentence


class Clarity(unittest.TestCase):
    def test_a_heading_cannot_stand_in_for_an_explanation(self):
        for point in ("The cost of travel", "An invoice", "The number of delays"):
            result = make_sentence(intent="explanation", statement=point, reason="the road was closed")
            self.assertEqual(result["status"], "reject")
            self.assertIsNone(result["output"])

    def test_concrete_cause_or_restatement(self):
        for point, reason, rule in [
            ("the delivery was late", "the delivery was late", "circular_reason"),
            ("we need to fix this", "it needs to be fixed", "circular_reason"),
            ("we need to improve the process", "the process needs improvement", "circular_reason"),
            ("we should do this", "it is important", "vague_reason"),
            ("we did not sign the lease", "the rent increased", "negation_scope"),
        ]:
            with self.subTest(reason=reason):
                report = make_sentence(intent="explanation", statement=point, reason=reason)
                self.assertEqual(report["status"], "flag")
                self.assertIsNone(report["output"])
                self.assertIn(rule, [f["rule"] for f in report["findings"]])
                self.assertTrue(report["questions"])

    def test_negated_reason_and_scope_have_distinct_prompts(self):
        report = make_sentence(intent="statement", subject="we", tense="past", negative=True,
                               verb="send", object="the draft", reason="the deadline changed")
        self.assertEqual(report["findings"][0]["rule"], "negation_scope")
        self.assertIsNone(report["output"])
        report = check_sentence("Close the door and turn off the light if the room is empty.")
        self.assertIn("scope_ambiguity", [f["rule"] for f in report["findings"]])

    def test_abstract_goal_and_task_need_more_information(self):
        for args, rule in [
            (dict(intent="statement", subject="we", tense="present", verb="drive",
                  object="meaningful outcomes", purpose="deliver value"), "vague_benefit"),
            (dict(intent="statement", subject="our approach", number="singular", verb="drive",
                  tense="present", object="meaningful impact", purpose="deliver lasting value"), "vague_benefit"),
            (dict(intent="request", verb="improve", object="operational alignment"), "vague_task"),
        ]:
            with self.subTest(args=args):
                report = make_sentence(**args)
                self.assertIsNone(report["text"])
                self.assertEqual(report["findings"][0]["rule"], rule)
        text = "We agreed. We deliver value to drive growth."
        item, = check_sentence(text)["findings"]
        self.assertEqual(item["sentence"], 2)
        self.assertEqual(item["quote"], text[slice(*item["span"])])

    def test_no_rewrite_of_protected_text_or_factual_reasons(self):
        for text in [
            "The car stopped because the motor overheated.",
            "We need to replace the pump because the pump leaks.",
            "The passengers did not leave.",
            "You should run because I run.",
            "Because the train was late, we did not leave.",
            "We delayed the launch because the tests did not pass.",
            "We deliver groceries to reduce travel time.",
            "Could you improve the alignment of the rear wheels?",
            "“The room was cold because the room was cold.”",
        ]:
            with self.subTest(text=text):
                self.assertEqual(check_sentence(text)["status"], "pass")

    def test_short_noun_subjects_keep_their_number(self):
        for subject, verb, tail in [
            ("the concert tickets", "is", "available"),
            ("our new filing cabinets", "needs", "labels"),
        ]:
            self.assertIsNone(make_sentence(intent="statement", subject=subject,
                                            verb=verb, complement=tail)["output"])
        for subject in ("the box of files", "the news", "the security lens", "the sales team"):
            self.assertEqual(make_sentence(intent="statement", subject=subject,
                                           verb="is", complement="ready")["status"], "pass")
