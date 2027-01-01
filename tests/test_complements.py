"""Local verb complements use the same review rule in checking and generation."""

import unittest

from sentencekit import check_sentence, make_sentence


def hints(text, **options):
    return [f for f in check_sentence(text, **options)["findings"] if f["rule"] == "verb_complement"]


class VerbComplements(unittest.TestCase):
    def test_advice_on_short_noun_objects_and_prefixed_actions(self):
        for sentence, quote, replacement in (
            ("The park allows visitors bring bicycles.", "bring", "to bring"),
            ("We asked the new guide explain the map.", "explain", "to explain"),
            ("The host made the guests to wait outside.", "to wait", "wait"),
            ("Please let the students to take the books.", "to take", "take"),
            ("They let us to unload the truck.", "to unload", "unload"),
        ):
            with self.subTest(text=sentence):
                text = "It rained. " + sentence
                result = check_sentence(text)
                self.assertEqual(result["output"], text)
                note, = result["observations"]
                self.assertEqual(note["rule"], "verb_complement")
                self.assertEqual(note["sentence"], 2)
                self.assertEqual(note["quote"], quote)
                self.assertIn(f"“{replacement}”", note["suggestion"])
                start, end = note["span"]
                self.assertEqual(text[start:end], quote)
                corrected = check_sentence(text[:start] + replacement + text[end:])
                self.assertEqual(corrected["findings"], [])
                self.assertNotIn("observations", corrected)

    def test_noun_objects_do_not_force_a_verb_reading(self):
        for text in (
            "They made signs to guide visitors.", "I asked the students practice questions.",
            "They allow visitors access to the hall.", "The guide allowed students paid leave.",
            "I let the apartment to a friend.", "They asked the local guide to show the route.",
            "Let the dough rest.", "We made the guides to help our readers.",
            "The school allows camping near the river.", "We asked the guide, then left.",
            "The sign reads “We allow visitors bring bicycles.”",
        ):
            with self.subTest(text=text):
                result = check_sentence(text)
                signals = result["findings"] + result.get("observations", [])
                self.assertNotIn("verb_complement", [item["rule"] for item in signals])

    def test_advice_on_generated_noun_object(self):
        result = make_sentence(intent="statement", subject="we", tense="past", verb="ask",
                               object="the guide explain the map")
        self.assertEqual(result["output"], "We asked the guide explain the map.")
        note, = result["observations"]
        self.assertEqual(note["quote"], "explain")
        self.assertIn("“to explain”", note["suggestion"])

    def test_action_span_and_replacement(self):
        for sentence, quote, replacement in (
            ("The guide finally let us went inside.", "went", "go"),
            ("The library lets me takes a book home.", "takes", "take"),
            ("Please ask him to let us to see the plans.", "to see", "see"),
            ("The coach made them ran faster.", "ran", "run"),
            ("It makes me to think twice.", "to think", "think"),
            ("She makes him goes home.", "goes", "go"),
            ("We allowed him take the bus.", "take", "to take"),
            ("They ask us wait outside.", "wait", "to wait"),
            ("The guard asked me to   shows my pass.", "to   shows", "to show"),
            ("Avoid to drop the glass.", "to drop", "dropping"),
            ("I think that he made me to wait.", "to wait", "wait"),
            ("I know that they avoid to travel.", "to travel", "traveling"),
            ("I avoid to drive.", "to drive", "driving"),
            ("They avoided leave the door open.", "leave", "leaving"),
        ):
            with self.subTest(sentence=sentence):
                text = "Thanks. " + sentence
                finding, = hints(text)
                self.assertEqual(finding["sentence"], 2)
                self.assertEqual(finding["kind"], "review")
                start, end = finding["span"]
                self.assertEqual(text[start:end], quote)
                self.assertIn(f"“{replacement}”", finding["suggestion"])
                self.assertFalse(hints(text[:start] + replacement + text[end:]))
                self.assertIsNone(check_sentence(text)["output"])

    def test_intervening_words_and_other_uses(self):
        for text in (
            "Let them in.", "They let her plants dry.",
            "He let us know the bus went home.", "Let him have the sink repaired.",
            "They made her plans the focus of the meeting.",
            "They made us a pie.", "I made them drinks.", "It made me worried.",
            "The masks made him hard to recognize.", "They made it to work.",
            "They made them to last.", "We were made to wait.",
            "This is a road I avoid to save time.", "What do you avoid to stay healthy?",
            "I asked her to go.", "The tailor made it to measure.",
            "She asked him what went wrong.", "Please allow me access to the hall.",
            "We allowed them paid leave.", "I avoid work after dinner.",
            "Avoid exercise the day before surgery.", "I made them drinks the night before.",
            "We allowed them access the next day.",
            "Avoid using the heater.", "We avoid long lines.",
            "The poster read “Let him went.”", "They let us, after a pause, go home.",
            "They let us re-enter.", "They asked us to review the draft.",
        ):
            with self.subTest(text=text):
                self.assertFalse(hints(text))
        self.assertFalse(hints("We let him went home.", keep=["went"]))

    def test_generation_keeps_uncertain_changes_for_review(self):
        for verb, obj in (("let", "them went home"), ("ask", "him carry the bags"),
                          ("avoid", "to bring the plates")):
            with self.subTest(verb=verb):
                report = make_sentence(intent="statement", subject="we", verb=verb,
                                       tense="past", object=obj)
                self.assertIn("verb_complement", [f["rule"] for f in report["findings"]])
                self.assertEqual(report["status"], "flag")
                self.assertIsNone(report["output"])
                self.assertIsNone(report["text"])
