import unittest
from unittest.mock import patch

from sentencekit import check_sentence
from sentencekit.services.style import mask_protected


class PassageAnalysis(unittest.TestCase):
    def test_mask_once_per_draft_and_again_for_repaired_text(self):
        with patch("sentencekit.services.analysis.mask_protected", wraps=mask_protected) as mask:
            text = " ".join(["We walked home."] * 50)
            self.assertEqual(check_sentence(text)["status"], "pass")
            mask.assert_called_once_with(text, ())
            mask.reset_mock()
            draft = "We perform a check of the latch."
            report = check_sentence(draft)
            self.assertEqual(report["status"], "repair")
            self.assertEqual([call.args[0] for call in mask.call_args_list], [draft, "We check the latch."])

    def test_review_after_protected_text_has_the_original_offset(self):
        text = "“Could you brings the bags? We might possibly stay.”\nDo you remember where did we park the van?"
        hint, = check_sentence(text)["findings"]
        self.assertEqual(hint["rule"], "indirect_question")
        self.assertEqual(hint["quote"], "where did we park the van")
        self.assertEqual(text[slice(*hint["span"])], hint["quote"])
        self.assertEqual(check_sentence(text, keep=["park the van"])["findings"], [])

    def test_context_phrase_search_stays_within_a_sentence(self):
        text = "We read. The map helps us."
        result = check_sentence(text, main_point="map", expected_action="read the map", known_terms=["map"])
        self.assertEqual([h["rule"] for h in result["findings"]], ["main_point", "expected_action", "familiar_start"])
        self.assertEqual(check_sentence(text, expected_action="MAP helps")["findings"], [])
