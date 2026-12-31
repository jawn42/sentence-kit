import unittest

from sentencekit.services.compose import compose
from sentencekit.services.inflection import realize
from sentencekit.services.syntax import SEPARABLE


def statement(verb, subject="she", **features):
    return realize(intent="statement", subject=subject, verb=verb, **features)


class InflectionTests(unittest.TestCase):
    def test_present_and_past_forms(self):
        for base, third, past in [
            ("approve", "approves", "approved"), ("send", "sends", "sent"),
            ("have", "has", "had"), ("do", "does", "did"), ("go", "goes", "went"),
            ("write", "writes", "wrote"), ("read", "reads", "read"),
            ("publish", "publishes", "published"), ("process", "processes", "processed"),
            ("fix", "fixes", "fixed"), ("carry", "carries", "carried"), ("play", "plays", "played"),
            ("submit", "submits", "submitted"), ("transfer", "transfers", "transferred"),
            ("deploy", "deploys", "deployed"), ("ship", "ships", "shipped"),
            ("fill out", "fills out", "filled out"), ("set up", "sets up", "set up"),
            ("log in", "logs in", "logged in"), ("follow up on", "follows up on", "followed up on"),
            ("take down", "takes down", "took down"), ("get back to", "gets back to", "got back to"),
        ]:
            with self.subTest(base):
                self.assertEqual(statement(base, tense="present"), third)
                self.assertEqual(statement(base, subject="I", tense="present"), base)
                self.assertEqual(statement(base, subject="they", tense="present"), base)
                self.assertEqual(statement(base, subject="the office", tense="past"), past)

    def test_be_and_person(self):
        for subject, present, past in [
            ("I", "am", "was"), ("you", "are", "were"), ("he", "is", "was"),
            ("She", "is", "was"), ("it", "is", "was"), ("we", "are", "were"),
            ("They", "are", "were"), ("this", "is", "was"), ("those", "are", "were"),
        ]:
            for tense, expected in [("present", present), ("past", past)]:
                with self.subTest(subject, tense=tense):
                    self.assertEqual(statement("be", subject, tense=tense), expected)
                    self.assertEqual(statement("be", subject, tense=tense, negative=True), expected + " not")
        for subject in ("you", "they"):
            self.assertEqual(statement("be", subject, number="singular", tense="present"), "are")

    def test_number_is_never_guessed_from_a_noun(self):
        for subject in ("the news", "the staff", "the number of users", "Jane Smith"):
            for base, tense in [("work", "present"), ("be", "present"), ("be", "past")]:
                with self.subTest((subject, base, tense)), self.assertRaisesRegex(ValueError, "number"):
                    statement(base, subject, tense=tense)
        self.assertEqual(statement("be", "the staff", number="plural", tense="past"), "were")
        self.assertEqual(statement("review", "the team", number="singular", tense="present"), "reviews")
        self.assertEqual(statement("review", "the team", number="plural", tense="present"), "review")
        self.assertEqual(statement("review", "the team", tense="past", negative=True), "did not review")

    def test_do_support(self):
        for subject, tense, verb, expected in [
            ("she", "present", "have", "does not have"),
            ("I", "present", "do", "do not do"),
            ("they", "present", "send", "do not send"),
            ("we", "past", "write", "did not write"),
            ("he", "past", "set up", "did not set up"),
        ]:
            with self.subTest(expected):
                self.assertEqual(statement(verb, subject, tense=tense, negative=True), expected)

    def test_modals(self):
        for modal in ("must", "can", "may", "will", "should", "could", "might", "would"):
            with self.subTest(modal):
                self.assertEqual(statement("send", "the editor", modal=modal), modal + " send")
                if modal == "may":
                    with self.assertRaisesRegex(ValueError, "may not"):
                        statement("send", modal=modal, negative=True)
                else:
                    expected = "cannot be" if modal == "can" else modal + " not be"
                    self.assertEqual(statement("be", modal=modal, negative=True), expected)

    def test_intents_and_particle_placement(self):
        for intent, subject, features, expected in [
            ("request", "", {}, "Could you fill it out?"),
            ("request", "", {"negative": True}, "Could you not fill it out?"),
            ("instruction", "", {"negative": True}, "Do not fill it out."),
            ("recommendation", "she", {}, "I recommend that she fill it out."),
            ("recommendation", "she", {"negative": True}, "I recommend that she not fill it out."),
            ("uncertainty", "he", {"tense": "past"}, "I think he filled it out."),
            ("statement", "she", {"modal": "must", "negative": True}, "She must not fill it out."),
        ]:
            with self.subTest(expected):
                phrase = realize(intent=intent, subject=subject, verb="fill out", **features)
                self.assertEqual(compose(intent=intent, subject=subject, verb=phrase, object="it"), expected)
        self.assertEqual(realize(intent="instruction", verb="be", negative=True), "do not be")
        for phrase in sorted(SEPARABLE):
            with self.subTest(phrase):
                verb = statement(phrase, tense="past")
                self.assertTrue(compose(intent="statement", subject="I", verb=verb, object="it")
                                .endswith(f" it {phrase.split()[-1]}."))

    def test_rejects_unsupported_or_inflected_input(self):
        for verb in ("", "florp", "submitted", "has", "does", "wrote", "must send", "sent out",
                     "approve now", "send back tomorrow", "review and sign", "go\nhome", None):
            with self.subTest(verb), self.assertRaises(ValueError):
                statement(verb, tense="past")
        with self.assertRaises(ValueError):
            statement("sends", modal="can")

    def test_rejects_incomplete_or_contradictory_features(self):
        base = dict(intent="statement", subject="we", verb="send")
        for features in [
            {}, {"negative": True}, {"number": "plural"}, {"tense": "past", "modal": "will"},
            {"tense": "future"}, {"modal": "might not"}, {"tense": "past", "negative": "false"},
            {"tense": "present", "number": "singular"}, {"tense": "past", "number": "unknown"},
            {"subject": "", "modal": "must"}, {"intent": "other", "modal": "can"},
            {"intent": "recommendation", "modal": "can"}, {"intent": "recommendation", "subject": ""},
            {"intent": "instruction"}, {"intent": "request", "subject": "", "tense": "past"},
            {"intent": "request", "subject": "", "number": "plural"},
        ]:
            with self.subTest(features), self.assertRaises(ValueError):
                realize(**(base | features))


if __name__ == "__main__":
    unittest.main()
