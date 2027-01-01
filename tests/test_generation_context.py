"""A new passage supplies its own context. Existing prose stays outside the output."""

import unittest

from sentencekit import make_sentence


class GenerationContext(unittest.TestCase):
    def test_generate_passage_or_only_continue_existing_text(self):
        first = dict(intent="statement", subject="I", verb="attach", tense="past",
                     object="the draft", object_id="draft")
        follow = dict(intent="request", verb="review")
        passage = make_sentence(clauses=[first, dict(follow, object_ref="draft")])
        self.assertEqual(passage["output"], "I attached the draft. Could you review it?")
        self.assertEqual(passage["likely_references"][0]["source"], "text")
        continuation = make_sentence(**follow, object="it", previous_text="I attached the draft.")
        self.assertEqual(continuation["output"], "Could you review it?")
        self.assertEqual(continuation["metrics"]["words"], 4)
        self.assertEqual(continuation["likely_references"][0]["source"], "previous_text")
        self.assertIsNone(make_sentence(**follow, object="it")["output"])

    def test_recipient_deadline_and_particles_cannot_hide_unresolved_objects(self):
        for fields in [
            dict(verb="send", object="it", recipient="them"),
            dict(verb="fix", object="this", deadline="Friday"),
            dict(verb="approve", object="it", deadline="noon"),
            dict(verb="hand", object="them", recipient="me"),
            dict(verb="turn off", object="it"),
            dict(verb="proofread", object="it"),
            dict(verb="give", recipient="her", object="the final draft"),
        ]:
            with self.subTest(fields=fields):
                result = make_sentence(intent="request", **fields)
                self.assertEqual(result["status"], "flag", result)
                self.assertIsNone(result["output"])
                self.assertIsNone(result["text"])
                self.assertIn("reference", [hint["rule"] for hint in result["findings"]])
                self.assertTrue(result["questions"])

    def test_ambiguous_stale_or_mismatched_context_does_not_clear(self):
        fields = dict(intent="request", verb="send", object="it", recipient="the editor")
        for context in ("The file and the draft are ready.", "The reports are ready.",
                        "I attached the report. The train left.", "I saw the manager."):
            with self.subTest(context=context):
                self.assertIsNone(make_sentence(**fields, previous_text=context)["output"])
        self.assertIsNone(make_sentence(**fields, keep=["it"])["output"])
        self.assertIsNone(make_sentence(**{**fields, "recipient": "them"},
                                        previous_text="The report is ready.")["output"])
        for bad in ("", 52, " " * 8, "a" * 5001):
            with self.assertRaises(ValueError):
                make_sentence(**fields, previous_text=bad)

    def test_matching_object_or_audience_is_used_only_once(self):
        fields = dict(intent="request", verb="show", object="the results", recipient="them")
        self.assertEqual(make_sentence(**fields, previous_text="The visitors are here.")["output"],
                         "Could you show them the results?")
        self.assertIsNone(make_sentence(**fields)["output"])
        result = make_sentence(intent="request", verb="proofread", object="it",
                               previous_text="I attached the catalog.")
        self.assertEqual(result["output"], "Could you proofread it?")
        self.assertEqual(result["likely_references"][0]["likely_antecedent"], "the catalog")

    def test_only_the_first_sentence_can_see_external_context(self):
        result = make_sentence(previous_text="I attached the file.", clauses=[
            dict(intent="statement", subject="we", verb="agree"),
            dict(intent="request", verb="send", object="it", recipient="me")])
        self.assertIsNone(result["output"])
        self.assertEqual(result["findings"][0]["sentence"], 2)

    def test_plural_objects_and_people_in_adjacent_clauses(self):
        result = make_sentence(clauses=[
            dict(intent="statement", subject="she", verb="write", tense="present",
                 aspect="perfect", object="three poems"),
            dict(intent="statement", subject="she", verb="read", modal="will", object="one of them")])
        self.assertEqual(result["output"], "She has written three poems. She will read one of them.")
        for original in ("The blankets are dry.", "The uniforms are clean."):
            result = make_sentence(intent="instruction", verb="fold", object="them", previous_text=original)
            self.assertEqual(result["output"], "Fold them.")

    def test_unrelated_pronoun_uses_and_named_objects(self):
        for args in [
            dict(intent="instruction", verb="close", object="the window", condition="it rains"),
            dict(intent="instruction", verb="check", object="this report"),
            dict(intent="request", verb="send", object="her draft", recipient="the editor"),
            dict(intent="statement", subject="I", verb="hope", object="it works"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(make_sentence(**args)["status"], "pass")
