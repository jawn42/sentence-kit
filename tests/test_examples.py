import json
import unittest
from pathlib import Path

from sentencekit import call
from sentencekit.examples.replay import load_examples
from sentencekit.tools import SAFE_TOOLS
from tests.cli import cli

ROOT = Path(__file__).resolve().parents[1]


class PublishedExamples(unittest.TestCase):
    def test_schema_export_matches(self):
        result = cli("schema")
        self.assertEqual(result.returncode, 0, result.stderr)
        schemas = json.loads(result.stdout)
        self.assertEqual(schemas, [tool.describe() for tool in SAFE_TOOLS.values()])
        export = ROOT / "tools.json"
        if export.exists():
            self.assertEqual(json.loads(export.read_text(encoding="utf-8")), schemas)

    def test_example_calls(self):
        rows = [call(**example) for example in load_examples()]
        self.assertEqual(rows[0]["text"], "Could you send the editor the revised guide by Friday?")
        self.assertEqual(rows[1]["text"], "If the total matches the invoice, click Submit.")
        self.assertEqual(rows[3]["findings"][0]["candidate"], rows[4]["text"])
        self.assertEqual(rows[5]["findings"][0]["rule"], "assignment_scope")
        self.assertEqual(rows[6]["missing_required"], ["must not", "before Friday"])
        self.assertEqual(rows[7]["findings"], [])
        self.assertEqual([r["rule"] for row in rows[9:15] for r in row["findings"]],
                         ["response", "subject_verb_agreement", "indirect_question", "reference"])
        self.assertEqual(rows[14]["likely_references"][0]["likely_antecedent"], "a short guide")
        self.assertEqual([[i["rule"] for i in r["findings"]] for r in rows[15:19]], [
            ["empty_opener", "weak_verb"], ["terminology_drift"],
            ["uncertainty_change", "ui_label_change", "role_change"], ["weak_verb"]])
        self.assertEqual([r["status"] for r in rows[19:28]], ["reject"] + ["pass"]*5 + ["repair", "flag", "flag"])
        self.assertEqual(rows[19]["missing"], ["reason"])
        self.assertEqual(rows[25]["output"], "Could you review the draft?")
        self.assertIn("assignments", rows[27]["changed_markers"])
        self.assertEqual(rows[28]["sentences"][0]["supplied_tree"]["total_distance"], 4)
        self.assertEqual([r["status"] for r in rows[29:]], ["pass"]*3 + ["flag", "pass", "flag", "repair"])
        self.assertEqual(rows[32]["findings"][0]["rule"], "reference")
        self.assertEqual(rows[32]["findings"][0]["quote"], "them")
        self.assertIsNone(rows[32]["output"])
        self.assertEqual(rows[29]["output"], "Can I send you a photo? Could you review it?")
        self.assertEqual(rows[31]["output"], "We bought a map and found the trail.")
        self.assertEqual(rows[34]["findings"][0]["rule"], "scope_change")
        self.assertEqual(rows[35]["output"], "We inspected the roof.")
