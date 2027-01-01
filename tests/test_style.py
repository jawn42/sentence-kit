import unittest

from sentencekit.services.readability import tokenize
from sentencekit.services.style import mask_protected, style_hints


def hints(text, *, keep=(), **options):
    return list(style_hints(tokenize(text), mask_protected(text, keep), **options))


class StyleTests(unittest.TestCase):
    def test_phrases_have_exact_offsets_and_practical_prompts(self):
        for sentence, rule, quote, cue in [
            ("It’s worth noting that refunds take a week.", "empty_opener", "It’s worth noting that", "point"),
            ("She performs an evaluation of each entry.", "weak_verb", "performs an evaluation of", "evaluate"),
            ("Provide an explanation of the result.", "weak_verb", "Provide an explanation of", "explain"),
            ("We utilize a local tool.", "inflated_language", "utilize", "use"),
            ("Try our robust solution.", "inflated_language", "robust solution", "observed"),
            ("Experts say the fee will rise.", "vague_attribution", "Experts say", "source"),
            ("This underscores the need for testing.", "empty_analysis", "underscores the need for", "consequence"),
        ]:
            with self.subTest(sentence):
                text = "📝 Done.\n2. " + sentence
                item, = hints(text)
                self.assertEqual(item["rule"], rule)
                self.assertEqual(item["sentence"], 2)
                self.assertEqual(text[slice(*item["span"])], quote)
                self.assertIn(cue, item["suggestion"])

    def test_testing_as_action_or_modifier(self):
        for text in ["We do testing.", "She does some testing on the form.",
                     "We did the testing before launch.", "I’m doing testing today."]:
            with self.subTest(text):
                item, = hints(text)
                self.assertEqual(item["rule"], "weak_verb")
                self.assertIn("“test”", item["suggestion"])
                self.assertIn("tense", item["suggestion"])
        self.assertEqual(hints("Do testing procedures apply? Does the testing team know?"), [])
        self.assertEqual(hints("Does testing in staging require a VPN?"), [])

    def test_voice_and_existing_wordiness_checks(self):
        text = "I think we should just wait. Could you just take a look?"
        self.assertEqual(hints(text), [])
        self.assertEqual(hints(text, preserve_voice=False), [])
        note = "I’m writing to let you know that your copy is ready."
        self.assertEqual(hints(note), [])
        self.assertEqual(hints(note, preserve_voice=False)[0]["rule"], "empty_opener")
        self.assertEqual(hints("Conduct a review of the page in order to make a decision about the cost."), [])

    def test_protected_regions_and_unquoted_context(self):
        text = ('“Experts say it works. This highlights the importance of testing.” '
                'Choose "Robust solution". Read ‘Utilize’. Select `World-class`. '
                'See https://example.org/utilize and www.example.org/portal. '
                'We leverage our reports. We utilize our own data.')
        item, = hints(text, keep=["leverage our reports"])
        self.assertEqual(text[slice(*item["span"])], "utilize")
        self.assertEqual(item["span"][0], text.rindex("utilize"))
        self.assertEqual(hints("> Experts say it works.\nCall the desk."), [])

    def test_named_or_specific_statements(self):
        self.assertEqual(hints("The review board reported three failures. Two studies show a decline. "
                               "The comparison uses robust standard errors. We have to check the data."), [])
        self.assertEqual(hints("Who is responsible for the file? We were able to reproduce the bug."), [])
        self.assertEqual(hints("Experts agree on rates (Jane Smith et al., 2024)."), [])
        self.assertEqual(hints("Choose Robust Solution from the menu. Select Utilize."), [])
        self.assertEqual(hints("Studies show a drop, according to the March report."), [])

    def test_caller_terms_preferred_first_longest_phrase_and_boundaries(self):
        choices = [["payment request", "request", "claim"]]
        text = "A claim is open. The claim has a number. Update the payment request. Recheck the request."
        found = hints(text, term_groups=choices)
        self.assertEqual([h["sentence"] for h in found], [1, 4])
        self.assertEqual([text[slice(*h["span"])] for h in found], ["claim", "request"])
        for h in found:
            self.assertIn("payment request", h["suggestion"])
            self.assertIn("If", h["suggestion"])
        self.assertEqual(hints("Payment request. Payment  request. Reclaim. Requests.", term_groups=choices), [])
        self.assertEqual(hints("One claim. Two claim forms.", term_groups=choices), [])
        self.assertEqual(hints('The payment request. “Claim.” Open the request.', keep=["request"],
                               term_groups=choices), [])

    def test_alternatives_without_canonical_and_protected_terms(self):
        choices = [["filing", "claim", "application"]]
        text = "Open the claim. Send the application."
        self.assertEqual(len(hints(text, term_groups=choices)), 2)
        self.assertEqual(hints(text, keep=["claim"], term_groups=choices), [])
        self.assertEqual(hints("Check the claim. See https://example.net/application.", term_groups=choices), [])

    def test_high_confidence_subject_repetition(self):
        for verb in ["shows", "displays", "stores"]:
            text = f"The portal {verb} a file. The system {verb} a file. The application {verb} a file."
            item, = hints(text)
            self.assertEqual(item["rule"], "terminology_drift")
            self.assertEqual(item["sentence"], 3)
            self.assertEqual(text[slice(*item["span"])], "application")
            self.assertIn("same thing?", item["suggestion"])
            self.assertEqual(hints(text, keep=["system"]), [])
            self.assertEqual(hints(text, profile="procedure"), [])
            self.assertEqual(hints(text.replace(". ", ".\n\n")), [])

    def test_distinct_systems_and_parallel_procedures(self):
        for text in ["The portal shows a file. The system shows a file.",
                     "The portal shows a balance. The system saves a copy. The application opens a file.",
                     "The portal shows uploads. The system shows errors. The portal shows dates.",
                     "Open the portal. Open the system. Open the application."]:
            self.assertEqual(hints(text), [])
        steps = "1. The portal shows uploads.\n2. The system shows errors.\n3. The application shows dates."
        self.assertEqual(hints(steps), [])


if __name__ == "__main__":
    unittest.main()
