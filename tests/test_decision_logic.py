"""Review explicit reversals without treating reordering as a policy change."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.decision_logic import decision_changes


class DecisionLogicTests(unittest.TestCase):
    def assert_reversal(self, marker, original, draft):
        for before, after in [(original, draft), (draft, original)]:
            with self.subTest(before=before, after=after):
                self.assertEqual(decision_changes(before, after), {
                    marker: {"removed": [before.rstrip(".")], "added": [after.rstrip(".")]},
                })

    def test_revision_reports_the_specific_rule_and_withholds_output(self):
        handoff = "Block handoff if a decision is missing or a conflict remains."
        for rule, source, old, new in (
            ("logic_change", handoff, " or ", " and "),
            ("action_change", "The reviewer must approve the draft.", "approve", "reject"),
            ("state_change", "ROS blocks handoff if a conflict is unresolved.", "unresolved", "resolved"),
            ("role_change", "The reviewer must approve the request.", "reviewer", "applicant"),
        ):
            report = check_sentence(source.replace(old, new), original=source)
            self.assertEqual(report["status"], "flag")
            self.assertIsNone(report["output"])
            self.assertEqual([item["rule"] for item in report["findings"]], [rule])

    def test_matched_conditions(self):
        source = "Block handoff if a decision is missing or a conflict remains."
        self.assert_reversal("logic", source, source.replace(" or ", " and "))
        fronted = "If a conflict remains and a decision is missing, block handoff."
        self.assert_reversal("logic", source, fronted)
        for rule in (
            "Unresolved conflicts or unconfirmed required decisions block a confirmed handoff.",
            "Only customers who are approved or verified can submit the form.",
            "Pay only if funds are available or the plan is approved.",
            "When the pump stops or the motor fails, call the operator.",
            "Hold delivery if the street floods or if the bridge closes.",
        ):
            self.assert_reversal("logic", rule, rule.replace(" or ", " and "))
        self.assert_reversal("logic", "Release if either A or B.", "Release if both B and A.")

    def test_opposite_decisions(self):
        for pattern, first, second in (
            ("The reviewer must {} the draft.", "approve", "reject"),
            ("The reviewer {} the grant request.", "approves", "rejects"),
            ("The agency {} the permit.", "granted", "denied"),
            ("ROS {} handoff if a conflict is unresolved.", "blocks", "allows"),
            ("The grantor {} access.", "granted", "denied"),
            ("The team {} the request.", "accepts", "declines"),
            ("The portal {} changes.", "permitted", "blocked"),
            ("{} the account.", "Lock", "Unlock"),
            ("We must {} automatic updates.", "enable", "disable"),
        ):
            self.assert_reversal("actions", pattern.format(first), pattern.format(second))

    def test_condition_states(self):
        rule = "ROS blocks handoff if a conflict is unresolved."
        self.assert_reversal("states", rule, rule.replace("unresolved", "resolved"))
        for source, target in (
            ("Approve if complete.", "If incomplete, approve."),
            ("Allow payment after approval.", "Allow payment after rejection."),
            ("If the form is late or unsigned, wait.", "Wait if the form is late or signed."),
            ("Unconfirmed decisions block payment.", "Confirmed decisions block payment."),
        ):
            self.assert_reversal("states", source, target)

    def test_reorder_and_equivalent_edits(self):
        for original, text in (
            ("Block handoff if a decision is missing or a conflict remains.",
             "Block handoff if a conflict remains or a decision is missing."),
            ("If complete, approve. If incomplete, reject.", "Reject if incomplete. Approve if complete."),
            ("The reviewer must approve the draft.", "The reviewer must approve the revised draft."),
            ("The reviewer must approve the request.", "The applicant must approve the request."),
            ("The agency approved the plan.", "The agency accepted the plan."),
            ("Approve or reject the plan.", "Reject or approve the plan."),
            ("A or B blocks payment.", "B or A blocks payment."),
        ):
            self.assertEqual(decision_changes(original, text), {}, (original, text))

    def test_context_and_uncertain_matches(self):
        for before, after in (
            ("The reviewer approves the bill.", "The manager rejects the bill."),
            ("The agency denies the permit.", "The agency grants the extension."),
            ("Block handoff if the form is missing.", "Block handoff if the plan is present."),
            ("Call if A or B.", "Wait if A and B."),
            ("I bought milk or tea.", "I bought milk and tea."),
            ("Select “Approve”.", "Select “Reject”."),
            ("He said “Reject the draft.”", "He said “Approve the draft.”"),
            ("Should we approve the report?", "Should we reject the report?"),
            ("Approve the plan. Reject the plan.", "Approve the plan."),
        ):
            self.assertEqual(decision_changes(before, after), {}, (before, after))

    def test_match_actor_and_object_across_sentences(self):
        first = "Sam approved the plan. Jo rejected the invoice."
        second = "Jo approved the invoice. Sam approved the plan."
        self.assertEqual(decision_changes(first, second), {
            "actions": {"removed": ["Jo rejected the invoice"], "added": ["Jo approved the invoice"]},
        })

    def test_imperatives_alternatives_and_controls(self):
        for rule, before, after in (
            ("logic", "Submit an ID and proof of address.", "Submit an ID or proof of address."),
            ("actions", "Start on green and stop on red.", "Stop on green and start on red."),
            ("states", "Keep the door open while unloading.", "Keep the door closed while unloading."),
            ("states", "Switch on the lamp when dark.", "Switch off the lamp when dark."),
            ("states", "Refill only when the bin is empty.", "Refill only when the bin is full."),
        ):
            self.assert_reversal(rule, before, after)

    def test_exact_prerequisite_only(self):
        source = "Enter the building only if you have an entry pass."
        target = "You must have an entry pass to enter the building."
        for original, text in ((source, target), (target, source)):
            self.assertEqual(check_sentence(text, original=original)["status"], "pass")
        for alternative in (target.replace("must", "may"), target.replace("pass", "card"),
                            target.replace("building", "garage")):
            self.assertEqual(check_sentence(alternative, original=source)["status"], "flag")
        self.assertEqual(check_sentence(target, original=source.replace("only if", "if"))["status"], "flag")

    def test_coordinated_outcomes_and_other_verbs(self):
        for before, after in (
            ("The panel upheld the verdict.", "The panel rejected the verdict."),
            ("We will keep the sign in place.", "We will remove the sign."),
            ("The team approved the tour but canceled the meeting.",
             "The team canceled the tour but approved the meeting."),
        ):
            self.assert_reversal("actions", before, after)
        self.assertEqual(decision_changes("The team approved the tour but canceled the meeting.",
                                          "The team canceled the meeting but approved the tour."), {})
