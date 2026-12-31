from pathlib import Path
import json
import unittest

from sentencekit import call
from sentencekit.contracts import TOOLS

ROOT = Path(__file__).resolve().parents[1]


class PublishedExamples(unittest.TestCase):
    def test_schema_export_matches(self):
        schemas = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
        self.assertEqual(schemas, list(TOOLS.values()))

    def test_example_calls(self):
        calls = json.loads((ROOT / "examples" / "calls.json").read_text(encoding="utf-8"))
        rows = [call(**example) for example in calls]
        self.assertEqual(rows[0]["text"], "Could you send Adrian the revised guide by Friday?")
        self.assertEqual(rows[1]["text"], "If the total matches the invoice, click Submit.")
        self.assertEqual(rows[3]["findings"][0]["candidate"], rows[4]["text"])
        self.assertEqual(rows[5]["findings"][0]["rule"], "assignment_scope")
        self.assertEqual(rows[6]["missing_required"], ["must not", "before Friday"])
        self.assertEqual(rows[7]["findings"], [])
        self.assertEqual([r["rule"] for row in rows[9:15] for r in row["findings"]],
                         ["response", "subject_verb_agreement", "indirect_question", "reference"])
        self.assertEqual(rows[14]["likely_references"][0]["likely_antecedent"], "a short guide")
        self.assertEqual(rows[-1]["sentences"][0]["supplied_tree"]["total_distance"], 4)
