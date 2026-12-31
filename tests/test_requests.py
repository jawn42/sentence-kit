import unittest

from sentencekit.services.readability import tokenize
from sentencekit.services.requests import response_hints


def hints(text):
    return [hint for group in tokenize(text) for hint in response_hints(group)]


class ResponseTests(unittest.TestCase):
    def test_open_requests(self):
        for text in [
            "Any thoughts?", "Your thoughts?", "Do you have any thoughts?",
            "Please advise.", "Can you please advise?", "Let me know what you think.",
            "Could you let me know your thoughts?", "Can you share your thoughts?",
            "Could you take a look?", "Please take a look at this.",
            "Any thoughts on this?", "Take a look at the sample and let me know what you think.",
            "Can I send you a sample and have you take a look?",
            "Can I show you the data and could you take a look for me?",
            "If time permits, would you take a quick look at the draft by Friday?",
            "Could you handle this?", "Please look into it.", "Team, please advise.",
        ]:
            with self.subTest(text):
                found = hints(text)
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["rule"], "response")
                self.assertEqual(found[0]["kind"], "review")
                self.assertNotIn("sender", found[0]["suggestion"])

    def test_unclear_actor(self):
        for text in [
            "Can I send you a sample and take a look?",
            "Could I forward the draft to you, and then take a look at it?",
            "May we share the report with you and take a look?",
        ]:
            with self.subTest(text):
                found = hints(text)
                self.assertEqual(len(found), 1)
                self.assertIn("sender does both", found[0]["suggestion"])
                self.assertIn("reader", found[0]["suggestion"])

    def test_writers_own_actions(self):
        for text in [
            "I'll take a look.", "If you send me the file, I can take a look.",
            "Send me the draft and I’ll take a look.", "Could I take a look?",
            "Could you send a copy and I'll take a look?", "We can handle this.",
            "I will look into it.", "I can advise.", "I appreciate your thoughts.",
            "Can I send you a copy once I take a look?",
            "Could I send you the draft and have the editor take a look?",
        ]:
            with self.subTest(text):
                self.assertEqual(hints(text), [])

    def test_specific_outputs_and_decisions(self):
        for text in [
            "Please advise whether we should proceed.", "Any thoughts on which date to choose?",
            "Please take a look at the draft and approve it.",
            "Can you take a look at the file for errors?",
            "Can you take a look and list the missing items?",
            "Can you confirm the date and let me know what you think?",
            "Let me know what you think we should cut.",
            "Can I send you a sample and take a look at which labels are missing?",
        ]:
            with self.subTest(text):
                self.assertEqual(hints(text), [])

    def test_reported_or_quoted_requests(self):
        for text in [
            "The editor can take a look.", "They asked us to take a look.",
            "He asked, could you take a look?", "The team didn't have any thoughts.",
            "The editor repeated “Please advise.”", '"Could you take a look?" she asked.',
            "‘Any thoughts?’", "The note read 'Please advise.'", "She said “All done. Any thoughts?”",
            "The editor wrote: Please look into it.", "They can handle this.",
        ]:
            with self.subTest(text):
                self.assertEqual(hints(text), [])

    def test_global_unicode_offsets(self):
        text = "I’m ready. 📝\n2. Could you take  a look at this today?"
        found = hints(text)
        self.assertEqual(len(found), 1)
        start, end = found[0]["span"]
        self.assertEqual(text[start:end], "take  a look at this")


if __name__ == "__main__":
    unittest.main()
