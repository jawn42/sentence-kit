"""Run from extracted source with python -m sentencekit.examples.replay."""
import json
from importlib.resources import files

from sentencekit import call


def main():
    examples = json.loads(files("sentencekit.examples").joinpath("calls.json").read_text(encoding="utf-8"))
    for index, example in enumerate(examples, 1):
        result = call(**example)
        print(f"{index}. {example['name']}  [{result['status']}]  {result.get('draft') or result['text'] or 'Output withheld'}")
        if result["status"] == "repair":
            print("    Rechecked output  ", result["output"])
        if "previous_text" in example["arguments"]:
            print("    Previous sentence  ", example["arguments"]["previous_text"])
        for ref in result.get("likely_references", []):
            print(f"    “{ref['pronoun']}” likely refers to “{ref['likely_antecedent']}”.")
        if not result["findings"]:
            print("    No flags.")
        for row in result.get("sentences", []):
            for link in row.get("likely_links", []):
                print("   ", " / ".join(link["pair"]), "distance", link["distance"])
            if "supplied_tree" in row:
                print("    Full distance", row["supplied_tree"]["total_distance"])
        for finding in result["findings"]:
            print(f"    [{finding['rule']}] {finding['suggestion']}")
            if "candidate" in finding:
                print("    ", finding["candidate"])
        if result.get("changed_markers"):
            print("   ", result["changed_markers"])
        print()


if __name__ == "__main__":
    main()
