"""Offline conjugation checks without relying on any particular application."""

import unittest

from sentencekit.services.compose import compose
from sentencekit.services.inflection import (
    agreement_conflict,
    check_base,
    is_supported_base,
    needs_number,
    realize,
)
from sentencekit.services.syntax import SEPARABLE


def phrase(verb, aspect, subject="she", **features):
    return realize(intent="statement", verb=verb, aspect=aspect, subject=subject, **features)


class AspectTests(unittest.TestCase):
    def test_present_past_and_negation(self):
        for aspect, present, past, negative, past_negative in [
            ("simple", "writes", "wrote", "does not write", "did not write"),
            ("progressive", "is writing", "was writing", "is not writing", "was not writing"),
            ("perfect", "has written", "had written", "has not written", "had not written"),
            ("perfect_progressive", "has been writing", "had been writing",
             "has not been writing", "had not been writing"),
        ]:
            with self.subTest(aspect):
                self.assertEqual(phrase("write", aspect, tense="present"), present)
                self.assertEqual(phrase("write", aspect, tense="past"), past)
                self.assertEqual(phrase("write", aspect, tense="present", negative=True), negative)
                self.assertEqual(phrase("write", aspect, tense="past", negative=True), past_negative)

    def test_modal_precedes_the_whole_verb_phrase(self):
        for aspect, rest in [
            ("simple", "take down"), ("progressive", "be taking down"),
            ("perfect", "have taken down"), ("perfect_progressive", "have been taking down"),
        ]:
            for modal in ("can", "must", "may", "will", "might", "could", "would", "should"):
                with self.subTest(aspect=aspect, modal=modal):
                    args = dict(intent="uncertainty", subject="the children", verb="take down",
                                aspect=aspect, modal=modal)
                    self.assertEqual(realize(**args), modal + " " + rest)
                    if modal == "may":
                        with self.assertRaisesRegex(ValueError, "may not"):
                            realize(negative=True, **args)
                    else:
                        prefix = "cannot" if modal == "can" else modal + " not"
                        self.assertEqual(realize(negative=True, **args), prefix + " " + rest)

    def test_auxiliary_agreement(self):
        for subject, progressive, past, perfect in [
            ("I", "am", "was", "have"), ("he", "is", "was", "has"), ("you", "are", "were", "have"),
            ("we", "are", "were", "have"), ("they", "are", "were", "have"), ("it", "is", "was", "has"),
        ]:
            with self.subTest(subject):
                self.assertEqual(phrase("do", "progressive", subject, tense="present"), progressive + " doing")
                self.assertEqual(phrase("have", "progressive", subject, tense="past"), past + " having")
                self.assertEqual(phrase("be", "perfect", subject, tense="present"), perfect + " been")
                self.assertEqual(phrase("do", "perfect_progressive", subject, tense="present"),
                                 perfect + " been doing")
        self.assertEqual(phrase("be", "progressive", tense="present"), "is being")
        self.assertEqual(phrase("have", "perfect", tense="present"), "has had")

    def test_explicit_number_is_needed_only_for_agreement(self):
        for aspect in ("simple", "progressive", "perfect", "perfect_progressive"):
            for tense in ("present", "past", None):
                for verb in ("be", "train"):
                    with self.subTest((aspect, tense, verb)):
                        required = (tense == "present" or
                                    (tense == "past" and aspect == "progressive") or
                                    (tense == "past" and aspect == "simple" and verb == "be"))
                        self.assertEqual(needs_number("the dancers", verb, tense, aspect), required)
                        self.assertFalse(needs_number("they", verb, tense, aspect))
                        features = {"tense": tense} if tense else {"modal": "will"}
                        if required:
                            with self.assertRaisesRegex(ValueError, "number"):
                                phrase(verb, aspect, "the dancers", **features)
                            features["number"] = "plural"
                        self.assertEqual(phrase(verb, aspect, "the dancers", **features),
                                         phrase(verb, aspect, "they", **features))
        self.assertEqual(phrase("train", "progressive", "the runner", number="singular", tense="past"),
                         "was training")
        self.assertEqual(phrase("train", "perfect_progressive", "the runner", tense="past"),
                         "had been training")

    def test_participles_and_preserved_base_endings(self):
        for verb, ing, participle in [
            ("bring", "bringing", "brought"), ("sing", "singing", "sung"), ("ring", "ringing", "rung"),
            ("learn", "learning", "learned"), ("struggle", "struggling", "struggled"),
            ("hover", "hovering", "hovered"), ("train", "training", "trained"),
            ("rattle", "rattling", "rattled"), ("cover", "covering", "covered"),
            ("demonstrate", "demonstrating", "demonstrated"), ("tie", "tying", "tied"),
            ("eat", "eating", "eaten"), ("swim", "swimming", "swum"), ("sit", "sitting", "sat"),
            ("begin", "beginning", "begun"), ("run", "running", "run"), ("go", "going", "gone"),
            ("see", "seeing", "seen"), ("show", "showing", "shown"), ("agree", "agreeing", "agreed"),
            ("choose", "choosing", "chosen"), ("become", "becoming", "become"),
            ("stop", "stopping", "stopped"), ("study", "studying", "studied"), ("fly", "flying", "flown"),
            ("get back to", "getting back to", "gotten back to"), ("look at", "looking at", "looked at"),
        ]:
            with self.subTest(verb):
                self.assertTrue(is_supported_base(verb))
                check_base(verb)
                self.assertEqual(phrase(verb, "progressive", tense="present"), "is " + ing)
                self.assertEqual(phrase(verb, "perfect", tense="present"), "has " + participle)
                self.assertEqual(phrase(verb, "perfect_progressive", tense="past"), "had been " + ing)

    def test_particles_stay_after_pronouns(self):
        for verb in sorted(SEPARABLE):
            for aspect in ("progressive", "perfect", "perfect_progressive"):
                with self.subTest(verb=verb, aspect=aspect):
                    realized = phrase(verb, aspect, tense="present", negative=True)
                    sentence = compose(intent="statement", subject="she", verb=realized, object="it")
                    self.assertTrue(sentence.endswith(" it " + verb.split()[-1] + "."), sentence)

    def test_bare_participles_in_finite_position(self):
        for subject, verb in [("I", "bringing"), ("they", "singing"), ("she", "written"),
                              ("a child", "swum"), ("he", "gone"), ("I", "were")]:
            self.assertTrue(agreement_conflict(subject, verb), (subject, verb))
        for subject, verb in [("I", "bring"), ("we", "sing"), ("we", "run"), ("she", "read"),
                              ("she", "brought"), ("I", "came"), ("they", "were")]:
            self.assertFalse(agreement_conflict(subject, verb), (subject, verb))

    def test_reject_invalid_slots_and_unsupported_forms(self):
        for invalid in ("bringing", "brought", "running", "begun", "eaten", "written", "tying", "gone", ""):
            with self.subTest(invalid):
                self.assertFalse(is_supported_base(invalid))
                with self.assertRaises(ValueError):
                    check_base(invalid)
        for invalid in ("bring it", "you bring", "bring up the map", "known", "running", "florp"):
            self.assertFalse(is_supported_base(invalid))
            with self.assertRaises(ValueError):
                phrase(invalid, "perfect", tense="present")
        for aspect in ("continuous", "future", None, False):
            with self.assertRaisesRegex(ValueError, "aspect"):
                phrase("read", aspect, tense="present")
        for intent in ("request", "instruction", "recommendation"):
            subject = "she" if intent == "recommendation" else ""
            with self.assertRaisesRegex(ValueError, "aspect"):
                realize(intent=intent, verb="read", subject=subject, aspect="perfect")
        for aspect in ("progressive", "perfect_progressive"):
            with self.assertRaisesRegex(ValueError, "progressive"):
                phrase("know", aspect, tense="past")
        with self.assertRaises(ValueError):
            phrase("run", "progressive")
        with self.assertRaises(ValueError):
            phrase("run", "perfect", tense="past", modal="can")


if __name__ == "__main__":
    unittest.main()
