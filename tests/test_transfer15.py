"""Compare unfamiliar sender and recipient labels only on an explicit swap."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.roles import role_changes


class TransferChanges(unittest.TestCase):
    def test_revision_flags_a_reversal(self):
        report = check_sentence(
            "The printer sent the proof to the editor.",
            original="The editor sent the proof to the printer.",
        )
        self.assertEqual(report["changed_markers"]["roles"], {
            "removed": ["editor → sent → printer"],
            "added": ["printer → sent → editor"],
        })
        self.assertIn("role_change", [issue["rule"] for issue in report["findings"]])

    def test_unknown_labels_and_different_forms(self):
        for before, after in (
            ("The baker gave a loaf to the courier.", "The courier gives the loaf to the baker."),
            ("Desk A forwards the notice to Desk B.", "Desk B forwards the notice to Desk A."),
            ("The review desk must deliver a note to the night porter by Friday.",
             "The night porter must deliver a note to the review desk by Friday."),
            ("The pilot shared the map with the co-pilot.", "The co-pilot shared the map with the pilot."),
        ):
            with self.subTest(before=before):
                self.assertIn("roles", role_changes(before, after))

    def test_only_exchange_on_same_item_and_action(self):
        before = "The tailor sent the coat to the courier."
        for after in (
            "The tailor sent the coat to the baker.",
            "The baker sent the coat to the courier.",
            "The courier sent the hat to the tailor.",
            "The courier gave the coat to the tailor.",
            "The coat was sent to the tailor by the courier.",
            "The courier sent the coat to the tailor?",
            "The courier sent the coat to them.",
            "“The courier sent the coat to the tailor.”",
        ):
            with self.subTest(after=after):
                self.assertEqual(role_changes(before, after), {})
        second = "The courier sent the coat to the tailor."
        self.assertEqual(role_changes(before + " " + second, second + " " + before), {})

    def test_reject_ambiguous_prepositions_or_missing_item(self):
        for middle in ("sent to", "sent a parcel from home to", "sent a message to forward to",
                       "sent a request for help to", "sent a map with"):
            with self.subTest(middle=middle):
                self.assertEqual(role_changes(f"The scout {middle} the ranger.",
                                              f"The ranger {middle} the scout."), {})


if __name__ == "__main__":
    unittest.main()
