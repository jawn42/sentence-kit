"""Agreement across a partitive phrase or a shared subject."""

import unittest

from sentencekit import check_sentence, make_sentence


class AgreementBoundaryTests(unittest.TestCase):
    def assert_review(self, sentence, verb, replacement):
        text = "We waited. 🕰️ " + sentence
        result = check_sentence(text)
        self.assertEqual(result["status"], "flag")
        self.assertIsNone(result["output"])
        issue, = result["findings"]
        self.assertEqual(issue["rule"], "subject_verb_agreement")
        self.assertEqual(issue["sentence"], 2)
        self.assertEqual(issue["quote"], verb)
        self.assertEqual(text[slice(*issue["span"])], verb)
        self.assertIn(f"“{replacement}”", issue["suggestion"])

    def test_singular_head_controls_the_auxiliary(self):
        for text, verb, right in (
            ("One of the boards have already split.", "have", "has"),
            ("Each of our kitchen lights are on.", "are", "is"),
            ("Every one of those children were awake.", "were", "was"),
            ("One of us still haven’t eaten.", "haven’t", "hasn’t"),
            ("Each of you don't need a copy.", "don't", "doesn't"),
            ("One of them do the dishes.", "do", "does"),
        ):
            with self.subTest(text=text):
                self.assert_review(text, verb, right)

    def test_second_verb_with_an_object(self):
        for text, verb, right in (
            ("They brought them home and puts them in a jar.", "puts", "put"),
            ("We check the tickets and then opens the doors.", "opens", "open"),
            ("The children pick up the plates and washes them.", "washes", "wash"),
            ("I cook dinner but leaves the dishes for later.", "leaves", "leave"),
            ("You bring lunch and shares it with us.", "shares", "share"),
            ("Our neighbors feed the birds and fills the feeder.", "fills", "fill"),
        ):
            with self.subTest(text=text):
                self.assert_review(text, verb, right)

    def test_avoid_other_subjects_and_noun_lists(self):
        for text in (
            "One of us has the keys.",
            "One of the letters I have saved is missing.",
            "One of the games children have invented is popular here.",
            "One of the people who have called is here.",
            "Each of the books and both shelves are dusty.",
            "If one of the students were late, we would wait.",
            "They checked the doors and locks.",
            "They bought food and drinks the day before.",
            "Each of you do your best!",
            "One of you do the dishes!",
            "They discussed budgets and plans the committee approved.",
            "They packed the van yesterday and leave tonight.",
            "They arrived and she puts on her coat.",
            "We saw a child who opens the door and greets us.",
            "They ask her to sing and play the piano.",
            "They wash the plates and dry them.",
            "The series starts and ends the same way.",
            "“One of the boards have split.”",
            "`They walk and carries the bags.`",
        ):
            with self.subTest(text=text):
                rules = [hint["rule"] for hint in check_sentence(text)["findings"]]
                self.assertNotIn("subject_verb_agreement", rules)

    def test_keep_protects_review_but_cannot_override_generation(self):
        for text, verb, fields in (
            ("One of our umbrellas have a hole.", "have",
             dict(subject="One of our umbrellas", verb="have", tense="present", number="plural",
                  object="a hole")),
            ("They wash the apples and puts them away.", "puts",
             dict(subject="they", verb="wash", object="the apples and puts them away")),
        ):
            with self.subTest(text=text):
                self.assertEqual(check_sentence(text, keep=[verb])["findings"], [])
                report = make_sentence(intent="statement", keep=[verb], **fields)
                self.assertEqual(report["status"], "flag")
                self.assertEqual(report["findings"][0]["quote"], verb)
                self.assertIsNone(report["output"])
