"""Review prompts use literal spans, preserve context and never edit the draft."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.readability import tokenize
from sentencekit.services.rules import local_hints
from sentencekit.services.style import mask_protected, style_hints


def style(text, **options):
    return list(style_hints(tokenize(text), **options))


def actions(text):
    return [text[slice(*item["span"])] for group in tokenize(text)
            for item in local_hints(group, "procedure") if item["rule"] == "multiple_actions"]


class ReviewPrompts(unittest.TestCase):
    def test_exact_global_offsets(self):
        for sentence, rule, quote in [
            ("Without further ado, the concert begins.", "canned_transition", "Without further ado"),
            ("We’re basically just waiting.", "stacked_filler", "basically just"),
            ("The birds might possibly return.", "stacked_hedges", "might possibly"),
            ("It’s not just a meal. It’s an adventure.", "rhetorical_contrast", "not just a meal"),
            ("It isn't merely a change, it's a transformation.", "rhetorical_contrast", "isn't merely a change"),
            ("You get peace. You get quiet. You get room to grow.", "repeated_opening", "You get"),
            ("Could you please see this one through?", "indirect_request", "Could you please see this one through"),
        ]:
            with self.subTest(rule=rule, sentence=sentence):
                text = "📌 All set. " + sentence
                result = check_sentence(text, style_checks=True)
                self.assertEqual(result["text"], text)
                finding, = result["findings"]
                self.assertEqual(finding["kind"], "review")
                self.assertEqual(finding["rule"], rule)
                self.assertEqual(finding["quote"], quote)
                self.assertEqual(finding["span"], [text.rindex(quote), text.rindex(quote) + len(quote)])
                self.assertNotIn("candidate", finding)
                self.assertNotIn(rule, [i["rule"] for i in check_sentence(text, style_checks=False)["findings"]])

    def test_meaningful_contrast_and_qualifications(self):
        for text in (
            "It isn’t red. It’s orange.",
            "It's not just a seat. It's also a storage box.",
            "It's not just a song, it's a poem too.",
            "We support not just adults but also children.",
            "I’m not sure, but I think we could help.",
            "She could not possibly have known.",
            "Could we possibly reschedule?",
            "I'd be grateful if you could possibly help.",
            "We might possibly never know.",
            "However, we still need permission.",
            "See the summary in conclusion three.",
        ):
            with self.subTest(text=text):
                self.assertEqual(style(text), [])

    def test_repetition_within_one_prose_run(self):
        sample = "It’s fast. It's easy. It's fun. It's free."
        item, = style(sample)
        self.assertEqual((item["rule"], item["sentence"]), ("repeated_opening", 3))
        self.assertEqual(style(sample, profile="procedure"), [])
        for text in (
            "You get a key. You get a room.",
            "We can export files. We can merge files. We can delete files.",
            "Open the map. Open the key. Open the legend.",
            "You get a desk. You get a lamp.\nYou get a key.",
            "1. You get a desk.\n2. You get a lamp.\n3. You get a key.",
            "- You get a desk.\n- You get a lamp.\n- You get a key.",
            "- You get a desk. You get a lamp. You get a key.",
        ):
            with self.subTest(text=text):
                self.assertEqual(style(text), [])

    def test_reader_request_vs_offer_and_explicit_goal(self):
        for text, quote in [
            ("The store closes soon, so could you please see this one through?",
             "could you please see this one through"),
            ("We need help that would be much appreciated if you could send the list.",
             "would be much appreciated if you could"),
            ("Help will be much appreciated if you can arrive early.",
             "will be much appreciated if you can"),
        ]:
            with self.subTest(text=text):
                item, = style(text)
                self.assertEqual(item["rule"], "indirect_request")
                self.assertEqual(text[slice(*item["span"])], quote)
        for text in (
            "I can see this one through.",
            "Can I take care of this?",
            "Could you see this through to publication?",
            "Could you take care of the invitations?",
            "Please take a look.",
            "I’d appreciate it if you could send the list.",
        ):
            with self.subTest(text=text):
                self.assertEqual(style(text), [])

    def test_protected_regions_and_nonoverlap(self):
        text = ("“We could potentially win.” ‘In conclusion, we agree.’\n"
                "> We might possibly wait.\n"
                "~~~text\nWe could potentially lose.\n~~~\n"
                "```\nIn conclusion, the sample is small.\n```\n"
                "Open `Make a decision on the draft`. Try [the link](./utilize).\n"
                "We might possibly improve. We could potentially improve.")
        keep = ["might possibly"]
        self.assertEqual(len(mask_protected(text, keep)), len(text))
        result = check_sentence(text, style_checks=True, keep=keep)
        self.assertEqual([i["quote"] for i in result["findings"]], ["could potentially"])
        self.assertEqual(result["findings"][0]["span"][0], text.rindex("could potentially"))
        self.assertEqual(list(local_hints(tokenize("In order to win.")[0], "everyday",
                                          keep=["In order to"])), [])


class CoordinatedNouns(unittest.TestCase):
    def test_a_single_action_with_two_objects(self):
        for text in (
            "Verify the attachment and review status change together.",
            "Check the account and review status.",
            "Confirm the test date and review date.",
            "Select the filename and upload time.",
            "If you read and review the terms, click Continue.",
            "Click ‘Save and Close’.",
        ):
            with self.subTest(text=text):
                self.assertEqual(actions(text), [])

    def test_real_second_action(self):
        for text, expected in [
            ("Open the page and review the status.", "and review"),
            ("Open the log and update details.", "and update"),
            ("Open the page and then review status.", "and then review"),
            ("Check the date and review status, then click Save.", "then click"),
            ("Click “Save and Close” and open a new page.", "and open"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(actions(text), [expected])
