import unittest
from copy import deepcopy

from sentencekit import make_sentence


class ClauseInputs(unittest.TestCase):
    def test_qualification_matches_condition_for_single_and_grouped_actions(self):
        single = dict(intent="instruction", verb="open", object="the gate")
        group = dict(intent="instruction", actions=[
            dict(verb="open", object="the gate"), dict(verb="close", object="the door")])
        for fields in (single, group):
            with self.subTest(fields=fields):
                expected = make_sentence(**fields, condition="the bell rings")
                self.assertEqual(expected["status"], "pass")
                self.assertEqual(make_sentence(**fields, qualification="If the bell rings"), expected)

    def test_conditions_have_the_same_scope_in_object_references(self):
        first = dict(intent="instruction", verb="open", object="the map", object_id="map",
                     qualification="if it rains")
        follow = dict(intent="instruction", verb="close", object_ref="map", condition="it rains")
        clauses = [first, follow]
        original = deepcopy(clauses)
        report = make_sentence(clauses=clauses)
        self.assertEqual(report["output"], "If it rains, open the map. If it rains, close the map.")
        self.assertEqual(clauses, original)
        for change in (dict(condition="the sun sets"), dict(relation="unless")):
            with self.subTest(change=change):
                self.assertEqual(make_sentence(clauses=[first, {**follow, **change}])["status"], "reject")

    def test_invalid_qualification_identifies_the_clause_and_holds_all_text(self):
        for fields in (dict(qualification="unless it rains"),
                       dict(qualification="if it rains", condition="it rains"),
                       dict(qualification="if it rains", relation="only_if")):
            with self.subTest(fields=fields):
                report = make_sentence(clauses=[dict(intent="appreciation"),
                                                dict(intent="instruction", verb="wait", **fields)])
                self.assertEqual(report["status"], "reject")
                self.assertIsNone(report["output"])
                self.assertIn("clauses[1]", report["questions"][0])

    def test_disabled_switches_never_force_separate_actions(self):
        fields = dict(intent="statement", subject="we", tense="past", actions=[
            dict(verb="wash", object="the plate"), dict(verb="clean", object="the stove")])
        expected = make_sentence(**fields)
        self.assertEqual(expected["output"], "We washed the plate and cleaned the stove.")
        self.assertEqual(make_sentence(**fields, negative=False, necessity=False, polite=False,
                                       contract=False), expected)
        self.assertEqual(make_sentence(**fields, style_checks=False)["status"], "reject")
        self.assertEqual(make_sentence(**fields, layout="separate")["plan"][0]["layout"], "separate")
