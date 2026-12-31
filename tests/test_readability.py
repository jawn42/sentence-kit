import unittest

from sentencekit.services.readability import metrics, tokenize


def words(text):
    return [[word.group() for word in sentence] for sentence in tokenize(text)]


class ReadabilityTests(unittest.TestCase):
    def test_particle_movement_is_invisible_to_flesch(self):
        a = metrics(tokenize("Please fill the form I sent you this morning out."))
        b = metrics(tokenize("Please fill out the form I sent you this morning."))
        self.assertEqual(a, b)
        self.assertEqual(a, {
            "words": 10,
            "sentences": 1,
            "estimated_syllables": 11,
            "estimated_flesch_reading_ease": 103.6,
        })

    def test_no_words(self):
        self.assertEqual(tokenize("  …?!\n"), [])
        self.assertEqual(metrics([]), {
            "words": 0, "sentences": 0, "estimated_syllables": 0,
            "estimated_flesch_reading_ease": None,
        })

    def test_quotes_punctuation_and_offsets(self):
        text = '  “Does the café use v2.1?”  Yes!\n\n📌 Check your draft'
        self.assertEqual(words(text), [
            ["Does", "the", "café", "use", "v2.1"], ["Yes"], ["Check", "your", "draft"],
        ])
        for sentence in tokenize(text):
            for word in sentence:
                self.assertEqual(word.group(), text[word.start():word.end()])
        self.assertEqual(tokenize(text)[2][0].start(), text.index("Check"))

    def test_abbreviations(self):
        text = "Dr. Jane Smith tested the U.S. portal, e.g., the form. Try it."
        self.assertEqual(words(text), [
            ["Dr", "Jane", "Smith", "tested", "the", "U.S", "portal", "e.g", "the", "form"],
            ["Try", "it"],
        ])

    def test_word_boundaries(self):
        text = "Don't re-open PDF v2.3.4. It’s read‑only—check $1,250.30."
        self.assertEqual(words(text), [
            ["Don't", "re-open", "PDF", "v2.3.4"], ["It’s", "read‑only", "check", "1,250.30"],
        ])

    def test_separate_steps(self):
        self.assertEqual(words("Check it\r\n\nSend it"), [["Check", "it"], ["Send", "it"]])
        self.assertEqual(words("1. Check it.\n  2) Send it."), [["Check", "it"], ["Send", "it"]])

    def test_sentence_boundaries_around_periods(self):
        self.assertEqual(words("No. Use form No. 7."), [["No"], ["Use", "form", "No", "7"]])
        self.assertEqual(len(tokenize("See the U.S. Department page at example.org.")), 1)

    def test_multisentence_formula(self):
        report = metrics(tokenize("I agree. We tested it."))
        self.assertEqual(report["estimated_syllables"], 7)
        self.assertEqual(report["estimated_flesch_reading_ease"], 85.9)
