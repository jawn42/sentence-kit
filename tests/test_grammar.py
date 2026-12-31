import unittest

from sentencekit.services.grammar import indirect_hints
from sentencekit.services.readability import tokenize


def hints(text):
    return [hint for words in tokenize(text) for hint in indirect_hints(words)]


class IndirectQuestions(unittest.TestCase):
    def test_absolute_span_preserves_case(self):
        text = "Thanks! Do you know what are our Summer opening hours?"
        hint, = hints(text)
        self.assertEqual(hint["rule"], "indirect_question")
        self.assertEqual(hint["kind"], "review")
        start, end = hint["span"]
        self.assertEqual(text[start:end], "what are our Summer opening hours")
        self.assertIn("what our Summer opening hours are", hint["suggestion"])

    def test_embedded_word_order(self):
        cases = {
            "Could you tell me when does the workshop start?": "when the workshop starts",
            "I wonder where is the library.": "where the library is",
            "Can you explain how do I register?": "how I register",
            "Do you know where did she go?": "where she went",
            "Please confirm when will the gates open.": "when the gates will open",
            "I don't know why is it late.": "why it is late",
            "I wonder where is the play being held.": "where the play is being held",
            "Do you know what is our next due date?": "what our next due date is",
            "Do you know what is the manager doing?": "what the manager is doing",
            "I wonder when is the meeting scheduled.": "when the meeting is scheduled",
        }
        for text, clause in cases.items():
            with self.subTest(text=text):
                hint, = hints(text)
                self.assertIn(clause, hint["suggestion"])
                start, end = hint["span"]
                self.assertEqual(hints(text[:start] + clause + text[end:]), [])

    def test_skip_direct_and_subject_questions(self):
        for text in ("Where is the library?", "When does the workshop start?",
                     "Do you know who is responsible?", "Can you tell me what is required?",
                     "Do you know what is the same?", "Do you know what is the matter?",
                     "I wonder what is causing the delay.", "Do you know what went wrong?",
                     "Do you know where the library is?", "Who knows what happened?",
                     "Do you know where it is?", "Tell me when you are ready."):
            with self.subTest(text=text):
                self.assertEqual(hints(text), [])

    def test_skip_quoted_and_punctuated_questions(self):
        for text in ('She asked “Where is the library?”', 'I wonder, where is the library?',
                     'Do you know “where is the library”?', 'Do you know: where is the library?',
                     'She wrote, “Do you know where is the library?”', '"I wonder where is it."',
                     'Do you know? Where is the library?', "I wonder where, exactly, is it.",
                     "I wonder where is the library and when does it open."):
            with self.subTest(text=text):
                self.assertEqual(hints(text), [])

    def test_skip_unknown_inflection_and_incomplete_clause(self):
        for text in ("I wonder when did she swim.", "I wonder when did she.",
                     "I wonder what is the band playing.", "Do you know what is the band playing now?",
                     "Do you know where is?", "Do you know when does the bus?"):
            with self.subTest(text=text):
                self.assertEqual(hints(text), [])


if __name__ == "__main__":
    unittest.main()
