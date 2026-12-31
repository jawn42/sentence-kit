"""Acceptance tests for the public tool contracts."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from sentencekit import call, check_sentence, make_sentence


ROOT = Path(__file__).resolve().parents[1]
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
        report = check_sentence("Every tester must review a project.")
        self.assertEqual(report["findings"][0]["rule"], "assignment_scope")
        self.assertNotIn("candidate", report["findings"][0])
        for item in ["their assigned project", "the same project", "a different project",
                     "one of the projects", "an assigned project"]:
            self.assertNotIn("assignment_scope", rules(f"Every tester must review {item}."))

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
        text = "The portal shows the budget. The reviewer approves each payment."
        self.assertEqual(rules(text), [])
        self.assertIn("flow", rules(text, check_flow=True))
        connected = ("ROS helps us understand what a customer needs. "
                     "Those requirements determine how we configure BOSS. "
                     "That configuration determines what the customer sees in the portal. "
                     "The portal experience is what we ask the customer to test before launch.")
        self.assertNotIn("flow", rules(connected, check_flow=True))

    def test_preservation(self):
        result = check_sentence("Review v1.60 with John on Monday. The limit is 1,200 or 2.50.",
                                keep=["John", "v1.6", "john", "Friday", "200", "50", "1,200"])
        self.assertEqual(result["missing_required"], ["v1.6", "john", "Friday", "200", "50"])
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
        made = make_sentence(intent="request", verb="check out", object="it", deadline="5 p.m. Friday")
        self.assertEqual(made["text"], "Could you check it out by 5 p.m. Friday?")
        self.assertEqual(made, check_sentence(made["text"]))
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


class CommandLine(unittest.TestCase):
    def run_cli(self, *args, stdin=""):
        return subprocess.run([sys.executable, "-S", str(ROOT), *args], input=stdin,
                              capture_output=True, text=True, check=False)

    def test_no_external_packages(self):
        self.assertEqual(json.loads(self.run_cli("check", "-", stdin=A).stdout), check_sentence(A))
        made = self.run_cli("make", "-", stdin='{"intent":"request","verb":"reply"}')
        self.assertEqual(json.loads(made.stdout)["text"], "Could you reply?")
        self.assertEqual(len(json.loads(self.run_cli("schema").stdout)), 2)
        self.assertIn("mcpServers", json.loads(self.run_cli("config").stdout))

    def test_serve_dependency_message(self):
        missing = self.run_cli("serve")
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertIn("fastmcp", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)

    def test_actionable_input_error(self):
        bad = self.run_cli("check-json", '{"text":"Hi","heads":[1]}')
        self.assertEqual(bad.returncode, 2)
        self.assertIn("root", json.loads(bad.stderr)["error"])
        self.assertEqual(bad.stdout, "")


if __name__ == "__main__":
    unittest.main()
