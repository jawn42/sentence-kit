import unittest

from sentencekit import check_sentence


class ReferenceContext(unittest.TestCase):
    def test_passage_uses_previous_main_object(self):
        report = check_sentence("We created a short guide for the budget form. It should help new readers.",
                                check_flow=True)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["likely_references"], [
            {"pronoun": "It", "likely_antecedent": "a short guide", "sentence": 2,
             "source": "text", "source_sentence": 1}])

    def test_external_context_does_not_change_counts_or_offsets(self):
        draft = "It needs a review in order to be ready."
        alone = check_sentence(draft)
        self.assertIn("reference", [i["rule"] for i in alone["findings"]])
        report = check_sentence(draft, previous_text="Please advise. I just shared the plan.",
                                include_tokens=True, keep=["plan"])
        self.assertEqual(report["metrics"], alone["metrics"])
        self.assertEqual(report["missing_required"], ["plan"])
        self.assertEqual([i["rule"] for i in report["findings"]], ["missing_required", "wordiness"])
        issue = report["findings"][1]
        self.assertEqual(draft[slice(*issue["span"])], "in order to")
        ref, = report["likely_references"]
        self.assertEqual(ref["source_sentence"], 2)
        self.assertEqual(ref["source"], "previous_text")
        self.assertEqual(ref["likely_antecedent"], "the plan")

    def test_number_and_status(self):
        for context, text in [
                ("I uploaded a PDF file.", "Please review it."),
                ("The forms are available.", "They are almost complete."),
                ("I’ve shared my notes.", "Could you please check them?"),
                ("Open the worksheet.", "Update it."),
                ("Here is the outline document.", "It needs work.")]:
            with self.subTest(context):
                result = check_sentence(text, previous_text=context)
                self.assertEqual(result["findings"], [])
                self.assertEqual(len(result["likely_references"]), 1)

    def test_unresolved_cases(self):
        for context, text in [
                ("I sent the guide and the invoice.", "It needs work."),
                ("The invoice and receipt are ready.", "Please review it."),
                ("I posted a memo with a link.", "It should help."),
                ("I shared the forms.", "It is ready."),
                ("We made the file.", "They need work."),
                ("We spoke to the manager.", "It should be available."),
                ("I attached a file. We also spoke.", "It should be available."),
                ("It is time to leave.", "Please do it."),
                ("I wrote the guide.", "The editor prepared a notice. It should be ready.")]:
            with self.subTest(context):
                report = check_sentence(text, previous_text=context)
                self.assertNotIn("likely_references", report)
                self.assertIn("reference", [x["rule"] for x in report["findings"]])

    def test_avoid_using_a_stale_topic(self):
        first = check_sentence("I prepared a list. It is ready.")
        self.assertTrue(first.get("likely_references"))
        second = check_sentence("It is ready.")
        self.assertEqual(second["findings"][0]["rule"], "reference")

    def test_context_and_validation(self):
        for value in ["  ", 42, True, "x" * 5001]:
            with self.assertRaises(ValueError):
                check_sentence("It needs to change.", previous_text=value)
