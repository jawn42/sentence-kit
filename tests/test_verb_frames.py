"""Use the same verb frames for supplied phrases and generated forms."""

import unittest

from sentencekit import make_sentence


class VerbFrameTests(unittest.TestCase):
    def test_politeness_preserves_required_slots(self):
        for intent in ("instruction", "request"):
            for verb, slot in [("send", "object"), ("fill in", "object"), ("be", "complement")]:
                with self.subTest(intent=intent, verb=verb):
                    supplied = make_sentence(intent=intent, verb="Please " + verb)
                    self.assertEqual(supplied["missing"], [slot])
                    self.assertEqual(supplied, make_sentence(intent=intent, polite=True, verb=verb))
        held = make_sentence(clauses=[dict(intent="instruction", verb="please do not submit")])
        self.assertEqual(held["missing"], ["clauses[0].object"])
        self.assertIsNone(held["output"])

    def test_required_objects_after_inflection_or_auxiliaries(self):
        for subject, verb in [("we", "submitted"), ("she", "fills out"), ("they", "did not attach"),
                              ("he", "doesn't review"), ("we", "won’t send"), ("she", "cannot give")]:
            with self.subTest(verb=verb):
                result = make_sentence(intent="statement", subject=subject, verb=verb)
                self.assertEqual(result["missing"], ["object"])
        for subject, verb in [("she", "slept"), ("we", "waited"), ("we", "will rest")]:
            self.assertEqual(make_sentence(intent="statement", subject=subject, verb=verb)["status"], "pass")

    def test_pronoun_position_for_supplied_and_realized_verbs(self):
        for subject, base, features, supplied, prep in [
            ("we", "send", dict(tense="past"), "sent", "to"),
            ("she", "give", dict(tense="present"), "gives", "to"),
            ("he", "buy", dict(tense="past"), "bought", "for"),
            ("we", "make", dict(modal="will"), "will make", "for"),
            ("we", "bring", dict(tense="past", negative=True), "did not bring", "to"),
        ]:
            with self.subTest(supplied=supplied):
                slots = dict(intent="statement", subject=subject, object="it", recipient="the editor",
                             previous_text="The book is available.")
                result = make_sentence(**slots, verb=supplied)
                self.assertEqual(result["output"], f"{subject.title()} {supplied} it {prep} the editor.")
                self.assertEqual(result, make_sentence(**slots, verb=base, **features))
        self.assertEqual(make_sentence(intent="instruction", verb="Please don’t send", object="it",
                                       recipient="me", previous_text="The draft is ready.")["output"],
                         "Please don’t send it to me.")
        self.assertEqual(make_sentence(intent="request", verb="please send", recipient="me",
                                       object="the photo")["output"], "Could you please send me the photo?")

    def test_inactive_flags_keep_supplied_verb_phrases(self):
        for verb in ("agree", "agreed", "will agree"):
            slots = dict(intent="statement", subject="we", verb=verb)
            expected = make_sentence(**slots)
            self.assertEqual(expected["status"], "pass")
            for key in ("negative", "necessity"):
                self.assertEqual(make_sentence(**slots, **{key: False}), expected)
                self.assertEqual(make_sentence(**slots, **{key: True})["status"], "reject")

    def test_prefixes_do_not_bypass_guardrails(self):
        for clause in [
            dict(intent="request", verb="please sends"),
            dict(intent="request", verb="please do not send"),
            dict(intent="instruction", verb="please do not send", deadline="noon"),
            dict(intent="instruction", verb="please send", polite=True),
            dict(intent="statement", subject="she", verb="don't send"),
            dict(intent="statement", subject="we", verb="must gave"),
            dict(intent="statement", subject="we", verb="given"),
            dict(intent="statement", subject="we", verb="won't send", relation="only_if",
                 condition="you agree"),
            dict(intent="statement", subject="we", verb="will discuss"),
        ]:
            with self.subTest(clause=clause):
                report = make_sentence(**clause, object="it", recipient="the editor")
                self.assertEqual(report["status"], "reject")
                self.assertIsNone(report["output"])
