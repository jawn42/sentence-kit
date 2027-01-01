import unittest

from sentencekit.services.inflection import SEPARABLE
from sentencekit.services.syntax import analyze, particle_lemma


def links(example, **options):
    return analyze(example.split(), **options)["links"]


class EnglishPatterns(unittest.TestCase):
    def test_particle_example(self):
        before, = links("Please fill the form I sent you this morning out")
        after, = links("Please fill out the form I sent you this morning")
        self.assertEqual(before["kind"], "verb_particle")
        self.assertEqual((before["left"], before["right"]), (1, 9))
        self.assertEqual((before["distance"], before["intervening"]), (8, 7))
        self.assertTrue(before["flag"])
        self.assertIn("out", before["advice"])
        self.assertEqual((after["distance"], after["intervening"]), (1, 0))
        self.assertFalse(after["flag"])

    def test_subject_example(self):
        before, = links("The changes that we discussed during our meeting last Wednesday "
                        "with the customer have been implemented")
        self.assertEqual(before["kind"], "subject_verb")
        self.assertEqual((before["left"], before["right"]), (1, 13))
        self.assertEqual(before["intervening"], 11)
        self.assertTrue(before["flag"])
        self.assertEqual(links("We implemented the changes we discussed with the customer "
                               "last Wednesday"), [])

    def test_pronoun_position(self):
        self.assertFalse(links("Please fill it out")[0]["flag"])
        self.assertFalse(links("We sent them back")[0]["flag"])
        self.assertIn("fill it out", links("Please fill out it")[0]["advice"])

    def test_separation_threshold(self):
        self.assertFalse(links("I filled the new project form out")[0]["flag"])
        self.assertTrue(links("I filled the new project application form out by Friday")[0]["flag"])
        text = "The reports from the regional planning team are ready"
        self.assertEqual(links(text, gap_limit=5), [])
        self.assertTrue(links(text, gap_limit=4)[0]["flag"])

    def test_relative_clause_auxiliary(self):
        text = "The plans that were sent to the team last Thursday are ready"
        link, = links(text)
        self.assertEqual(text.split()[link["right"]], "are")

    def test_prefer_nearby_particle(self):
        link, = links("Fill the new form that I sent out today")
        self.assertEqual((link["left"], link["right"]), (6, 7))
        self.assertFalse(link["flag"])

    def test_unrelated_terms(self):
        for text in ("We fill an order out of the queue",
                     "Fill the form in your browser",
                     "I sent the report to the office and walked out",
                     "The reviewer said that the policy for each new team is ready",
                     "The review for publication was completed on Monday and is available"):
            with self.subTest(text=text):
                self.assertEqual(links(text), [])

    def test_composer_vocabulary(self):
        for form, base in (("FILLED", "fill"), ("carried", "carry"), ("writing", "write"),
                           ("sets", "set"), ("taken", "take"), ("reviewed", "reviewed")):
            self.assertEqual(particle_lemma(form), base)
        self.assertIn("send back", SEPARABLE)


class DependencyTree(unittest.TestCase):
    def test_whole_tree_differs_from_one_link(self):
        # Hand-labeled examples. Moving “out” shortens its link by seven,
        # but “form” is now one position farther from “fill”.
        a = analyze("Please fill the form I sent you this morning out".split(),
                    heads=[2, 0, 4, 2, 6, 4, 6, 9, 6, 2])
        b = analyze("Please fill out the form I sent you this morning".split(),
                    heads=[2, 0, 2, 5, 2, 7, 5, 7, 10, 7])
        self.assertEqual((a["tree"]["total_distance"], b["tree"]["total_distance"]), (20, 14))

    def test_measured_only_with_heads(self):
        words = "We reviewed the form".split()
        self.assertIsNone(analyze(words)["tree"])
        self.assertEqual(analyze(words, heads=[2, 0, 4, 2])["tree"],
                         {"total_distance": 4, "mean_distance": 4 / 3, "edges": 3, "root": 2})
        self.assertEqual(analyze(["Go"], heads=[0])["tree"],
                         {"total_distance": 0, "mean_distance": 0.0, "edges": 0, "root": 1})

    def test_bad_trees(self):
        for heads in ([2, 0], [0, 0, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3],
                      [0, 3, 4], [0, 1, -1], [0, True, 1], [0, "1", 1], [0, 1.0, 1]):
            with self.subTest(heads=heads), self.assertRaises(ValueError):
                analyze(["We", "reviewed", "it"], heads=heads)

    def test_deep_chain(self):
        result = analyze(["go"] * 2000, heads=[*range(2, 2001), 0])
        self.assertEqual(result["tree"]["total_distance"], 1999)


if __name__ == "__main__":
    unittest.main()
