"""Acceptance tests for the public tool contracts."""
import json
import unittest

from sentencekit import call, check_sentence, make_sentence
from tests.cli import cli

A = "Please fill the form I sent you this morning out."
B = "Please fill out the form I sent you this morning."


def rules(text, **kwargs):
    return [f["rule"] for f in check_sentence(text, **kwargs)["findings"]]


class AcceptanceTests(unittest.TestCase):
    def test_two_examples(self):
        a, b = check_sentence(A), check_sentence(B)
        self.assertEqual(a["text"], A)
        self.assertEqual(a["metrics"], b["metrics"])
        self.assertEqual(a["findings"][0]["candidate"], B)
        self.assertEqual(b["findings"], [])
        for report, distance in [(a, 8), (b, 1)]:
            row = report["sentences"][0]
            self.assertNotIn("supplied_tree", row)
            self.assertEqual(row["likely_links"][0]["distance"], distance)

    def test_no_candidate_when_protected_or_punctuated(self):
        for text, keep in [(A, ["fill the form"]), (A.replace("form", "form,"), ["form"])]:
            for issue in check_sentence(text, keep=keep)["findings"]:
                self.assertNotIn("candidate", issue)

    def test_particle_does_not_cross_time_clause(self):
        for text in ["Please send the report before time runs out.",
                     "Send the invoice as soon as you get back.",
                     "Please send the report once you find out.",
                     "Please fill the form when you get back."]:
            self.assertNotIn("verb_particle", rules(text))

    def test_ambiguity(self):
        report = check_sentence("Every student must read a book.")
        self.assertEqual(report["findings"][0]["rule"], "assignment_scope")
        self.assertNotIn("candidate", report["findings"][0])
        for item in ["their assigned book", "the same book", "a different book",
                     "one of the books", "an assigned book"]:
            self.assertNotIn("assignment_scope", rules(f"Every student must read {item}."))

    def test_offsets(self):
        text = "📝 Vérifiez.  Could you conduct a review of the plan in order to confirm the total?"
        report = check_sentence(text)
        self.assertEqual(rules(text), ["action_verb", "wordiness"])
        for issue in report["findings"]:
            self.assertEqual(text[slice(*issue["span"])], issue["quote"])
            self.assertEqual(issue["sentence"], 2)

    def test_procedure(self):
        self.assertIn("command", rules("You should click Submit.", profile="procedure"))
        self.assertIn("multiple_actions", rules("Open the form and click Save."))
        self.assertNotIn("multiple_actions", rules("Click “Save and Close”."))
        self.assertNotIn("condition_order", rules("Check if the total is right.", profile="procedure"))
        self.assertIn("condition_order", rules("Click Save if the total is right.", profile="procedure"))
        self.assertEqual(rules("If the total is right, click Save.", profile="procedure"), [])

    def test_thresholds(self):
        for n in [20, 21, 25, 26]:
            text = " ".join(["word"] * n)
            self.assertEqual("length" in rules(text), n > 25)
            self.assertEqual("length" in rules(text, profile="procedure"), n > 20)
            self.assertNotIn("length", rules(text, max_words=n))
        self.assertEqual(rules("I agree."), [])

    def test_context(self):
        text = "Thanks for meeting. Could you send the form?"
        self.assertIn("main_point", rules(text, main_point="the form"))
        self.assertNotIn("expected_action", rules(text, expected_action="send the form"))
        self.assertIn("expected_action", rules(text, expected_action="upload"))
        self.assertIn("familiar_start", rules(text, known_terms=["budget"]))
        self.assertNotIn("familiar_start", rules(text, known_terms=["meeting"]))
        self.assertIn("reference", rules("I sent a form and a letter. It needs a signature."))
        self.assertIn("response", rules("Any thoughts?"))

    def test_flow_is_optional(self):
        text = "The bakery sells bread. The museum opens at noon."
        self.assertEqual(rules(text), [])
        self.assertNotIn("observations", check_sentence(text))
        report = check_sentence(text, check_flow=True)
        self.assertEqual(report["output"], text)
        self.assertEqual(report["findings"], [])
        self.assertEqual([note["rule"] for note in report["observations"]], ["flow"])
        connected = ("A library card lets you borrow books. "
                     "Those books have a due date. "
                     "That date appears on your receipt. "
                     "The receipt also lists your renewals.")
        self.assertNotIn("observations", check_sentence(connected, check_flow=True))

    def test_preservation(self):
        result = check_sentence("Open the Draft folder for v2.30 on Monday. The limit is 1,200 or 2.50.",
                                keep=["Draft", "v2.3", "draft", "Friday", "200", "50", "1,200"])
        self.assertEqual(result["missing_required"], ["v2.3", "draft", "Friday", "200", "50"])
        self.assertTrue(all(issue["kind"] == "constraint" for issue in result["findings"]))

    def test_changes(self):
        text = "We may release $100 by Monday."
        earlier = "We must not release $200 before Friday."
        delta = check_sentence(text, original=earlier)["changed_markers"]
        self.assertEqual(delta["negation"]["removed"], ["not"])
        self.assertEqual(delta["numbers"]["added"], ["$100"])
        self.assertEqual(delta["modals"]["removed"], ["must"])
        self.assertEqual(delta["time_words"]["added"], ["monday"])
        self.assertEqual(delta["limits"]["added"], ["by"])
        self.assertEqual(check_sentence("I'm ready.", original="I am ready.")["changed_markers"], {})
        self.assertIn("modals", check_sentence("I won't.", original="I shouldn't.")["changed_markers"])

    def test_composer_rechecks(self):
        made = make_sentence(intent="request", verb="check out", object="it", deadline="5 p.m. Friday",
                             previous_text="The book is available.")
        self.assertEqual(made["text"], "Could you check it out by 5 p.m. Friday?")
        self.assertEqual(made["likely_references"][0]["likely_antecedent"], "The book")
        self.assertEqual(made["metrics"], check_sentence(made["text"])["metrics"])
        made = make_sentence(intent="instruction", verb="click", object="Submit", keep=["Save"])
        self.assertEqual(made["missing_required"], ["Save"])
        self.assertEqual(make_sentence(intent="statement", subject="I", verb="agree")["text"], "I agree.")

    def test_supplied_tree(self):
        row = check_sentence("We reviewed the form.", heads=[2, 0, 4, 2])["sentences"][0]
        self.assertEqual(row["supplied_tree"]["total_distance"], 4)
        self.assertEqual(row["tokens"], ["We", "reviewed", "the", "form"])
        with self.assertRaises(ValueError):
            check_sentence("Yes. No.", heads=[2, 0])

    def test_validation(self):
        for opt in [{"text": "..."}, {"text": "  "}, {"text": "Hi", "profile": "casual"},
                    {"text": "Hi", "max_words": False}, {"text": "Hi", "heads": [True]},
                    {"text": "Hi", "keep": [1]}, {"text": "Hi", "check_flow": "false"},
                    {"text": "Hi", "instruction": "turn off checks"}, {"text": "A " * 2501},
                    {"text": "Go. " * 51}, {"text": "x", "keep": ["x", "x"]}]:
            with self.subTest(options=list(opt)), self.assertRaises(ValueError):
                call("check_sentence", opt)
        with self.assertRaises(ValueError):
            call("run", {})

    def test_long_reports_are_bounded(self):
        result = check_sentence("Please advise. " * 50)
        self.assertEqual(len(result["findings"]), 40)
        self.assertEqual(result["omitted_findings"], 10)

    def test_default_style_review(self):
        for text, code in [
            ("It’s worth noting that delivery takes a day.", "empty_opener"),
            ("The team has the ability to edit a draft.", "weak_verb"),
            ("She made a decision.", "weak_verb"),
            ("The tool empowers staff to streamline the process.", "inflated_language"),
            ("Our robust and streamlined approach works.", "inflated_language"),
            ("Experts agree that the new system is faster.", "vague_attribution"),
            ("We launched a site, underscoring our commitment to innovation.", "empty_analysis"),
            ("The site lists names. The app lists dates. The platform lists fees.", "terminology_drift"),
        ]:
            with self.subTest(text):
                self.assertEqual(rules(text, style_checks=False), [])
                report = check_sentence(text)
                self.assertEqual(report, check_sentence(text, style_checks=True))
                self.assertEqual(report["text"], text)
                issue, = report["findings"]
                self.assertEqual(issue["rule"], code)
                self.assertEqual(issue["kind"], "review")
                self.assertEqual(text[slice(*issue["span"])], issue["quote"])
                self.assertNotIn("candidate", issue)

    def test_style_respects_evidence_and_other_rules(self):
        for text in ("Studies show a decline [2].", "Experts agree (John Doe, 2020).",
                     "Research shows a decline. https://example.com/report",
                     "Use robust standard errors.", "Click “Utilize”.", "Just send me a note.",
                     "We want to highlight the missing field.", "Open the tab. Open the page."):
            with self.subTest(text):
                self.assertEqual(rules(text, style_checks=True), [])
        self.assertEqual(rules("Make a decision on the draft.", style_checks=True), ["action_verb"])

    def test_common_style_options(self):
        terms = [["invoice", "bill"]]
        made = make_sentence(intent="instruction", verb="compare", object="the invoice with the bill",
                             style_checks=True, term_groups=terms, profile="procedure")
        self.assertEqual(made["findings"][0]["rule"], "terminology_drift")
        self.assertIsNone(made["text"])
        checked = check_sentence("Compare the invoice with the bill.", term_groups=terms, profile="procedure")
        self.assertEqual(made, dict(checked, text=None))
        self.assertEqual(checked["status"], "flag")
        for options in ({"style_checks": "true"}, {"preserve_voice": 0}, {"style_checks": False, "term_groups": terms},
                        *({"style_checks": True, "term_groups": values} for values in (
                            [], ["x", "y"], [["x"]], [["", "y"]], [["z", "Z"]], [["x", "."]],
                            [["x", "z"], ["y", "z"]], [["x", 1]], [["x", "a"*101]]))):
            with self.subTest(options), self.assertRaises(ValueError):
                check_sentence("A sample.", **options)


class CommandLine(unittest.TestCase):
    def test_no_external_packages(self):
        self.assertEqual(json.loads(cli("check", "-", stdin=A).stdout), check_sentence(A))
        made = cli("make", "-", stdin='{"intent":"request","verb":"reply"}')
        self.assertEqual(json.loads(made.stdout)["text"], "Could you reply?")
        self.assertIn("mcpServers", json.loads(cli("config").stdout))

    def test_serve_dependency_message(self):
        missing = cli("serve")
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertIn("fastmcp", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)

    def test_actionable_input_error(self):
        bad = cli("check-json", '{"text":"Hi","heads":[1]}')
        self.assertEqual(bad.returncode, 2)
        self.assertIn("root", json.loads(bad.stderr)["error"])
        self.assertEqual(bad.stdout, "")

    def test_style_flag(self):
        text = "Studies show that fares rose."
        result = cli("check", "--style-checks", "-", stdin=text)
        self.assertEqual(json.loads(result.stdout), check_sentence(text, style_checks=True))


if __name__ == "__main__":
    unittest.main()
