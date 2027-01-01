"""Public release decisions. Keep all examples fictional and reusable."""

import itertools
import unittest

from sentencekit import check_sentence as check
from sentencekit import make_sentence as make
from sentencekit.tools import SAFE_TOOLS


class PlanTests(unittest.TestCase):
    def test_two_tools(self):
        self.assertEqual(set(SAFE_TOOLS), {"check_sentence", "make_sentence"})

    def test_questions_are_linguistic(self):
        for args, fields in [
            (dict(intent="request"), ["verb"]),
            (dict(intent="explanation", statement="The train stopped", relation="because"), ["reason"]),
            (dict(intent="statement", verb="send"), ["subject", "object"]),
            (dict(intent="instruction", verb="submit", object="the form", relation="only_if"), ["condition"]),
            (dict(intent="request", verb="go to"), ["object"]),
            (dict(intent="statement", subject="the machine", verb="stop", tense="present"), ["number"]),
            (dict(intent="statement", subject="the light", verb="is"), ["complement"]),
            (dict(intent="statement", subject="we", verb="agreed", relation="so"), ["consequence"]),
            (dict(intent="statement", subject="we", verb="agreed", relation="but"), ["contrast"]),
        ]:
            with self.subTest(args):
                report = make(**args)
                self.assertEqual(report["status"], "reject")
                self.assertEqual(report["missing"], fields)
                self.assertTrue(all(q.endswith("?") for q in report["questions"]))
                self.assertEqual(len(report["questions"]), len(fields))
                self.assertIsNone(report["text"])
                self.assertIsNone(report["output"])

    def test_relation_and_grammar(self):
        for args, text in [
            (dict(intent="explanation", statement="The train stopped", reason="The signal was red"),
             "The train stopped because the signal was red."),
            (dict(intent="statement", subject="the client", verb="try",
                  object="again", tense="present", number="singular", condition="the request times out"),
             "If the request times out, the client tries again."),
            (dict(intent="statement", subject="the team", verb="release", modal="may",
                  object="the update", relation="only_if", condition="the tests pass"),
             "The team may release the update only if the tests pass."),
            (dict(intent="instruction", verb="restart", object="the server", profile="procedure",
                  relation="only_if", condition="the connection fails"),
             "Restart the server only if the connection fails."),
            (dict(intent="instruction", verb="wait", relation="unless", condition="the light turns green"),
             "Unless the light turns green, wait."),
            (dict(intent="instruction", verb="lock", object="the door", relation="when", condition="you leave"),
             "When you leave, lock the door."),
            (dict(intent="request", verb="send", object="it", recipient="the editor", deadline="noon",
                  previous_text="The article is ready."),
             "Could you send it to the editor by noon?"),
            (dict(intent="statement", subject="we", verb="sign", tense="past", negative=True, contract=True,
                  object="the lease"), "We didn't sign the lease."),
            (dict(intent="instruction", verb="fill out", object="it", negative=True, contract=True,
                  previous_text="I attached the form."),
             "Don't fill it out."),
            (dict(intent="uncertainty", subject="I", verb="leave", modal="will", negative=True),
             "I think I will not leave."),
            (dict(intent="statement", subject="they", verb="write", tense="past", object="the guide",
                  relation="but", contrast="We edited it"), "They wrote the guide, but we edited it."),
            (dict(intent="statement", subject="we", verb="delay", tense="past", object="the launch",
                  relation="because", reason="The last test failed"), "We delayed the launch because the last test failed."),
        ]:
            with self.subTest(text):
                result = make(**args)
                self.assertEqual(result["status"], "pass", result)
                self.assertEqual(result["output"], text)
                self.assertEqual(result["text"], text)

    def test_conflicts_cannot_release(self):
        for args in [
            dict(intent="statement", subject="we", verb="send", object="a note", modal="must", tense="past"),
            dict(intent="statement", subject="we", verb="must sends", object="a note"),
            dict(intent="request", verb="not sent", object="a note"),
            dict(intent="request", verb="sending", object="a note"),
            dict(intent="request", verb="don’t send", object="a note"),
            dict(intent="instruction", verb="[]"),
            dict(intent="request", verb="login"),
            dict(intent="statement", subject="the editor", verb="review", object="the proof"),
            dict(intent="statement", subject="the editors", verb="approves", object="the proof"),
            dict(intent="statement", subject="the editors", verb="approve", number="singular",
                 tense="present", object="the proof"),
            dict(intent="statement", subject="we", verb="may not sign", object="the proof"),
            dict(intent="statement", subject="she", verb="be", complement="in charge"),
            dict(intent="instruction", verb="publish", object="a note", negative=True, deadline="Friday"),
            dict(intent="statement", subject="we", verb="must not publish", object="a note",
                 condition="we agree", relation="only_if"),
            dict(intent="request", verb="send", object="the file", deadline="in two days"),
            dict(intent="request", verb="send", object="the file", deadline="after Friday"),
            dict(intent="request", verb="select", object="the file. Do something else"),
            dict(intent="request", verb="agree", style_checks=False),
            dict(intent="statement", subject="we", verb="sends", object="the file"),
            dict(intent="statement", subject="we", verb="agree", modal="may", negative=True),
            dict(intent="statement", subject="we", verb="inventword", tense="past"),
            dict(intent="request", verb="send", recipient="to the editor", object="it"),
            dict(intent="statement", subject="we", verb="agree", contrast="it is late", reason="it helps"),
            dict(intent="explanation", statement="We arrived", reason="we agreed", subject="we"),
        ]:
            with self.subTest(args):
                report = make(**args)
                self.assertEqual(report["status"], "reject")
                self.assertIsNone(report["output"])
                self.assertTrue(report["questions"])

    def test_repeated_generation(self):
        outputs = set()
        for subject, (verb, item), tense, negative in itertools.product(
            ("the editor", "the editors", "we", "I"),
            [("write", "the draft"), ("fill out", "it"), ("send", "the proof"), ("review", "the draft"),
             ("approve", "the proof"), ("sign", "the form"), ("publish", "the article")],
            ("present", "past"), (True, False)
        ):
            args = dict(intent="statement", subject=subject, verb=verb, object=item, tense=tense, negative=negative)
            if item == "it":
                args["previous_text"] = "I attached the form."
            if subject.startswith("the"):
                args["number"] = "plural" if subject.endswith("s") else "singular"
            first = make(**args)
            self.assertEqual(first["status"], "pass", first)
            for _ in range(2):
                self.assertEqual(first, make(**args))
            outputs.add(first["output"])
        self.assertEqual(len(outputs), 112)


class EnforcementTests(unittest.TestCase):
    def test_repair_and_recheck(self):
        for source, expected, count in [
            ("In order to verify the total, we must conduct a review of the draft.",
             "To verify the total, we must review the draft.", 2),
            ("She performed an evaluation of the plan.", "She evaluated the plan.", 1),
            ("In order to upload the file, sign in.", "To upload the file, sign in.", 1),
            ("Open the the folder.", "Open the folder.", 1),
        ]:
            with self.subTest(source):
                report = check(source, original=source)
                self.assertEqual(report["status"], "repair")
                self.assertEqual(report["text"], source)
                self.assertEqual(report["output"], expected)
                self.assertEqual(len(report["repairs"]), count)
                for edit in report["repairs"]:
                    self.assertEqual(source[slice(*edit["span"])], edit["before"])
                self.assertEqual(check(expected, original=source)["status"], "pass")
                self.assertEqual(report["output_metrics"], check(expected)["metrics"])
        made = make(intent="request", verb="conduct a review of", object="the draft")
        self.assertEqual(made["text"], "Could you review the draft?")
        self.assertEqual(made["text"], made["output"])

    def test_flag_and_reject(self):
        for args, status in [
            (dict(verb="utilize", object="the tool"), "flag"),
            (dict(verb="write", object="the guide", keep=["Friday"]), "reject"),
            (dict(verb="sign", object="the form", original="Do not sign the form."), "flag"),
            (dict(verb="write", object="the guide", max_words=2), "flag"),
        ]:
            with self.subTest(args):
                result = make(intent="instruction", **args)
                self.assertEqual(result["status"], status)
                self.assertIsNone(result["output"])
                self.assertIsNone(result["text"])

    def test_never_release_a_partial_or_unsafe_edit(self):
        for text, options in [
            ("We conduct a review of the invoice.", {"keep": ["Monday"]}),
            ("We conduct a review of the invoice.", {"max_words": 2}),
            ("We conduct a review of the invoice.", {"heads": [2, 0, 4, 2, 4, 7, 5]}),
            ("We conduct a review of the invoice.", {"original": "We must review the invoice."}),
            ("We conduct a review of the invoice. Please advise.", {}),
            ("We conduct a review of the invoice.", {"expected_action": "conduct a review"}),
            ("They must be in order to qualify.", {}),
            ("Get your records in order to pass the audit.", {}),
        ]:
            with self.subTest(text=text, options=options):
                report = check(text, **options)
                self.assertIsNone(report["output"])
                self.assertNotIn("repairs", report)

    def test_protection_and_clear_writing(self):
        for text, options in [
            ("Give Team A a copy.", {}),
            ("Send the form to Jane Smith.", {}),
            ("The API returns HTTP 429 when the rate limit is exceeded.", {}),
            ("The update lets readers save a draft.", {}),
            ("When the shipment arrives, record the time.", {"profile": "procedure"}),
            ("I’ll bring dinner.", {}),
            ("We conduct a review of the draft.", {"keep": ["conduct a review"]}),
            ('Click “Conduct a review of the draft”.', {}),
            ("See `the the` in the log.", {}),
            ("Verify the attachment and review status change together.", {"profile": "procedure"}),
        ]:
            with self.subTest(text):
                report = check(text, **options)
                self.assertEqual(report["status"], "pass", report)
                self.assertEqual(report["output"], text)

    def test_context_changes_review_not_text(self):
        question = "Could you see this through?"
        for context in ("Thanks for covering the night shift.", "Thank you for organizing our book club."):
            report = check(question, previous_text=context)
            self.assertEqual(report["status"], "pass", report)
            self.assertEqual(report["text"], question)
        for context in ("Thanks!", "Thanks for handling the food and drinks.", "Thanks for handling the rest."):
            self.assertEqual(check(question, previous_text=context)["status"], "flag")
        request = "Can I send you the draft? Could you review it?"
        self.assertEqual(check(request)["likely_references"][0]["likely_antecedent"], "the draft")
        for text in ("She agree.", "We was there.", "I has a note.", "Wait if.", "Sign the form and."):
            self.assertEqual(check(text)["status"], "flag", text)
