"""Run from extracted source with python -m examples.replay."""
from importlib.resources import files
import json

from sentencekit import call


def main():
    examples = json.loads(files("examples").joinpath("calls.json").read_text(encoding="utf-8"))
    for index, example in enumerate(examples, 1):
        result = call(**example)
        print(f"{index}. {example['name']}  {result['text']}")
        if "previous_text" in example["arguments"]:
            print("    Previous sentence  ", example["arguments"]["previous_text"])
        for ref in result.get("likely_references", []):
            print(f"    “{ref['pronoun']}” likely refers to “{ref['likely_antecedent']}”.")
        if not result["findings"]:
            print("    No flags.")
        for row in result["sentences"]:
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
