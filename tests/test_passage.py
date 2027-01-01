"""Passage planning across everyday prose, requests, explanations and instructions."""

import unittest
from copy import deepcopy

from sentencekit import make_sentence
from sentencekit.tools.make_sentence import MAKE_SENTENCE

STEPS = [{"verb": "read", "object": "the card"}, {"verb": "open", "object": "the box"}]
INTRO = {"intent": "instruction", "verb": "open", "object": "a draft", "object_id": "d"}
FOLLOW = {"intent": "instruction", "verb": "review", "object_ref": "d"}


class PlanTests(unittest.TestCase):
    def test_unmixed_schema(self):
        for bad in [{}, {"clauses": []}, {"clauses": [INTRO]*17}, {"clauses": [INTRO], "object": "the box"},
                    {"clauses": [{"intent": "instruction", "actions": STEPS[:1]}]},
                    {"clauses": [{"intent": "instruction", "how": [{"verb": "work"}]}]},
                    {"clauses": [{"intent": "instruction", "actions": STEPS + [{"verb": "wait", "modal": "can"}]}]},
                    {"clauses": [{"intent": "instruction", "clauses": [INTRO]}]}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                MAKE_SENTENCE.validate(bad)

    def test_actor_changes_and_no_mutation(self):
        plan = [{"intent": "permission", "verb": "send", "recipient": "you",
                 "object": "my photos", "object_id": "p"},
                {"intent": "request", "verb": "review", "object_ref": "p"}]
        before = deepcopy(plan)
        result = make_sentence(clauses=plan)
        self.assertEqual(result["output"], "Can I send you my photos? Could you review them?")
        self.assertEqual([s["actor"] for s in result["plan"]], ["I", "you"])
        self.assertEqual(result["plan"][1]["reference_form"], "pronoun")
        self.assertEqual(plan, before)
        self.assertEqual(result, make_sentence(clauses=plan))

    def test_unsafe_references(self):
        for clauses in [[FOLLOW], [INTRO, INTRO], [INTRO, dict(FOLLOW, object="it")],
                        [dict(INTRO, negative=True), FOLLOW],
                        [dict(INTRO, condition="the editor agrees", relation="only_if"), FOLLOW],
                        [INTRO, {"intent": "instruction", "verb": "open", "object": "a second draft"}, FOLLOW]]:
            with self.subTest(clauses=clauses):
                result = make_sentence(clauses=clauses)
                self.assertEqual(result["status"], "reject")
                self.assertIsNone(result["output"])

    def test_scope_and_nonadjacent_nouns(self):
        pair = [dict(c, relation="only_if", condition="the editor agrees") for c in [INTRO, FOLLOW]]
        self.assertEqual(make_sentence(clauses=pair)["output"],
                         "Open a draft only if the editor agrees. Review the draft only if the editor agrees.")
        separate = [INTRO, {"intent": "instruction", "verb": "wait"}, FOLLOW]
        self.assertEqual(make_sentence(clauses=separate)["output"], "Open a draft. Wait. Review the draft.")

    def test_grouping(self):
        args = dict(intent="statement", subject="she", tense="past", actions=STEPS)
        self.assertEqual(make_sentence(**args)["output"], "She read the card and opened the box.")
        for options in [{"layout": "separate"}, {"max_words": 5}]:
            self.assertEqual(make_sentence(**args, **options)["output"], "She read the card. She opened the box.")
        self.assertEqual(make_sentence(intent="instruction", actions=STEPS, deadline="noon")["output"],
                         "Read the card by noon. Open the box by noon.")
        self.assertEqual(make_sentence(intent="instruction", actions=STEPS, negative=True)["output"],
                         "Do not read the card. Do not open the box.")
        self.assertEqual(make_sentence(intent="statement", subject="we", actions=STEPS, modal="may")["output"],
                         "We may read the card. We may open the box.")

    def test_abbreviation_and_local_deadline(self):
        steps = [dict(STEPS[0], object="the card by 5 p.m."), STEPS[1]]
        result = make_sentence(intent="statement", subject="she", tense="past", actions=steps)
        self.assertEqual(result["output"], "She read the card by 5 p.m. She opened the box.")
        self.assertEqual(result["plan"][0]["sentences"], [1, 2])

    def test_non_distributive_or_malformed_inputs(self):
        for row in [dict(intent="instruction", actions=STEPS, verb="read"),
                    dict(intent="statement", subject="she", actions=STEPS),
                    dict(intent="instruction", layout="auto", verb="wait"),
                    dict(intent="request", verb="sign", how=[dict(subject="we", verb="work", tense="present")]),
                    dict(intent="instruction", actions=[dict(verb="we send", object="a letter"), STEPS[0]]),
                    dict(intent="instruction", actions=[dict(verb="not send", object="a letter"), STEPS[0]]),
                    dict(intent="request", polite=True, verb="to leave"),
                    dict(intent="request", verb="send", recipient="he", object="the card"),
                    dict(intent="statement", subject="me", verb="send", tense="past", object="the card")]:
            with self.subTest(row=row):
                self.assertEqual(make_sentence(**row)["status"], "reject")

    def test_how_has_two_subjects(self):
        result = make_sentence(intent="invitation", verb="show", recipient="them",
                               previous_text="The reviewers are ready.", how=[
            dict(subject="the student", number="singular", verb="write", tense="present", object="a story"),
            dict(subject="we", verb="read", tense="present", object="it")])
        self.assertEqual(result["output"], "Let’s show them how the student writes a story and how we read it.")

    def test_no_partial_release(self):
        invalid = make_sentence(clauses=[INTRO, dict(intent="instruction", actions=[STEPS[0], dict(verb="send")])])
        self.assertEqual(invalid["missing"], ["clauses[1].actions[1].object"])
        self.assertIsNone(invalid["output"])
        self.assertEqual(make_sentence(clauses=[INTRO], style_checks=False)["status"], "reject")
        for options in [dict(keep=["card"]), dict(main_point="payment"), dict(known_terms=["cake"]),
                        dict(expected_action="bake"), dict(original="Open a draft by Friday."), dict(max_words=2)]:
            with self.subTest(options=options):
                result = make_sentence(clauses=[INTRO, FOLLOW], **options)
                self.assertIsNone(result["output"])
                self.assertIsNone(result["text"])

    def test_purpose_and_qualification(self):
        message = [dict(intent="instruction", qualification="if you can", verb="send", polite=True,
                        recipient="me", object="the map"),
                   dict(intent="purpose", subject="the map", verb="help", recipient="us",
                        modal="will", action="find the lake"), dict(intent="appreciation")]
        self.assertEqual(make_sentence(clauses=message)["output"],
                         "If you can, please send me the map. The map will help us find the lake. Thanks!")
        del message[1]["modal"]
        self.assertEqual(make_sentence(clauses=message)["status"], "reject")
        self.assertEqual(make_sentence(intent="instruction", verb="stop", purpose="rest")["output"], "Stop to rest.")

    def test_necessity_is_distinct_from_prohibition(self):
        shared = dict(intent="statement", subject="she", verb="pay", object="the fee", necessity=True)
        self.assertEqual(make_sentence(**shared, tense="present", adverb="often")["output"],
                         "She often has to pay the fee.")
        self.assertEqual(make_sentence(**shared, tense="past", negative=True)["output"],
                         "She did not have to pay the fee.")
        self.assertEqual(make_sentence(**shared, modal="can")["status"], "reject")

    def test_passage_size(self):
        large = dict(intent="instruction", actions=STEPS * 3)
        self.assertEqual(make_sentence(clauses=[large] * 9)["status"], "reject")
