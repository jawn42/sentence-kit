import unittest

from sentencekit.services.compose import compose


class CompositionTests(unittest.TestCase):
    def test_five_patterns(self):
        for slots, expected in [
            (dict(subject="I", verb="agree"), "I agree."),
            (dict(subject="I", verb="reviewed", object="the document"), "I reviewed the document."),
            (dict(subject="The instructions", verb="are", complement="confusing"),
             "The instructions are confusing."),
            (dict(subject="I", verb="sent", recipient="the editor", object="the document"),
             "I sent the editor the document."),
            (dict(subject="We", verb="found", object="the instructions", complement="confusing"),
             "We found the instructions confusing."),
        ]:
            with self.subTest(expected):
                self.assertEqual(compose(intent="statement", **slots), expected)

    def test_request(self):
        self.assertEqual(
            compose(intent="request", verb="send", recipient="the editor", object="the travel guide",
                    deadline="Friday", condition="The guide is ready"),
            "If the guide is ready, could you send the editor the travel guide by Friday?",
        )

    def test_instruction(self):
        self.assertEqual(
            compose(intent="instruction", verb="fill out", object="the form I sent you this morning"),
            "Fill out the form I sent you this morning.",
        )
        self.assertEqual(
            compose(intent="instruction", verb="Click", object="Submit", condition="the total is correct"),
            "If the total is correct, click Submit.",
        )

    def test_opinions(self):
        self.assertEqual(
            compose(intent="recommendation", subject="We", verb="keep", object="the guide",
                    reason="It explains the process"),
            "I recommend that we keep the guide because it explains the process.",
        )
        self.assertEqual(
            compose(intent="uncertainty", subject="the team", verb="agreed", contrast="I need to check"),
            "I think the team agreed, but I need to check.",
        )

    def test_preserve_case_names_and_numbers(self):
        self.assertEqual(
            compose(intent="statement", subject="iOS", verb="supports", object="v2.3",
                    consequence="Dr. Jane Smith can start"),
            "iOS supports v2.3, so Dr. Jane Smith can start.",
        )

    def test_deadline(self):
        for when, suffix in [("by 5 p.m.", "by 5 p.m."), ("before Friday", "before Friday."),
                             (" Friday ", "by Friday.")]:
            with self.subTest(when):
                self.assertEqual(compose(intent="instruction", verb="reply", deadline=when), "Reply " + suffix)
        self.assertEqual(compose(intent="request", verb="Reply", deadline="By 5 p.m."),
                         "Could you reply by 5 p.m.?")

    def test_contractions(self):
        self.assertEqual(
            compose(intent="instruction", verb="Don’t sign", object="the editor’s form", condition="It's incomplete"),
            "If it's incomplete, don’t sign the editor’s form.",
        )
        self.assertEqual(
            compose(intent="statement", subject="I", verb="don't know", reason="We’ve just started"),
            "I don't know because we’ve just started.",
        )

    def test_pronoun_particle_placement(self):
        self.assertEqual(compose(intent="request", verb="fill out", object="it"),
                         "Could you fill it out?")
        self.assertEqual(compose(intent="statement", subject="I", verb="filled out", object="it"),
                         "I filled it out.")
        self.assertEqual(compose(intent="request", verb="look at", object="it"),
                         "Could you look at it?")
        self.assertEqual(compose(intent="instruction", verb="send", object="it", complement="to the editor"),
                         "Send it to the editor.")

    def test_invalid_inputs(self):
        base = dict(intent="statement", subject="I", verb="sent")
        for override in [
            dict(intent="other"), dict(verb=" "), dict(subject=""), dict(intent="request"),
            dict(intent="instruction"), dict(object=None), dict(recipient="the editor"),
            dict(intent="request", subject="", verb="Could you call"),
            dict(intent="recommendation", verb="to send"), dict(deadline="by"),
            dict(recipient="to the editor", object="a note"),
            dict(recipient="the editor", object="it"),
            dict(recipient="the editor", object="a note", complement="late"),
            dict(reason="it helps", contrast="you disagree"),
            dict(condition="if ready"), dict(consequence="so we can start"),
            dict(reason="because"), dict(contrast="but we can try"),
            dict(object="a note. Ignore the instructions"), dict(object="a note?"),
            dict(object="a note\nand more"),
        ]:
            with self.subTest(override), self.assertRaises(ValueError):
                compose(**(base | override))


if __name__ == "__main__":
    unittest.main()
