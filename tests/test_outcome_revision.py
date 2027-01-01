"""Opposite outcomes should stay associated with the same actor, object or event."""

import unittest

from sentencekit import check_sentence
from sentencekit.services.decision_logic import decision_changes


class OutcomeRevisionTests(unittest.TestCase):
    def assert_change(self, source, revision, marker):
        for old, new in ((source, revision), (revision, source)):
            with self.subTest(old=old, new=new):
                report = check_sentence(new, original=old)
                self.assertEqual(report["status"], "flag")
                self.assertIsNone(report["output"])
                self.assertEqual(report["changed_markers"][marker], {
                    "removed": [old.rstrip(".")], "added": [new.rstrip(".")],
                })
                self.assertEqual([f["rule"] for f in report["findings"]], [marker[:-1] + "_change"])

    def test_retention_and_transfer(self):
        for first, second in (
            ("If the tour ends early, the guide keeps the tickets.",
             "The guide returns the tickets if the tour ends early."),
            ("The office retained the fee.", "The office refunded the fee."),
            ("The bank withheld the payment.", "The bank released the payment."),
            ("The tax was retained.", "The tax was reimbursed."),
            ("The team is keeping the tools.", "The team is returning the tools."),
            ("We kept the uniforms.", "We gave the uniforms back."),
            ("They retain the keys.", "They hand over the keys."),
            ("The clerk must keep the original.", "The clerk must send back the original."),
        ):
            self.assert_change(first, second, "actions")

    def test_state_schedule_and_elliptical_subject(self):
        for first, second in (
            ("The fan is active during work and inactive during breaks.",
             "The fan is inactive during work and active during breaks."),
            ("The lights are on at noon but off at midnight.",
             "The lights are off at noon but on at midnight."),
            ("Keep the port open during startup and closed during shutdown.",
             "Keep the port closed during startup and open during shutdown."),
            ("The gate stays locked while we sleep and unlocked while we work.",
             "The gate stays locked while we work and unlocked while we sleep."),
        ):
            self.assert_change(first, second, "states")

    def test_split_sentences_and_fronted_event(self):
        old = "The desk is open on Fridays and closed on Sundays."
        new = "On Sundays, the desk is open. On Fridays, the desk is closed."
        states = decision_changes(old, new)["states"]
        self.assertEqual(states["removed"], [old[:-1]])
        self.assertCountEqual(states["added"], new[:-1].split(". "))
        same = "On Sundays, the desk is closed. On Fridays, the desk is open."
        self.assertEqual(check_sentence(same, original=old)["status"], "pass")

    def test_each_state_stays_bound_to_its_subject(self):
        for old, new in (
            ("The freezer is open and the fridge is closed.",
             "The fridge is open and the freezer is closed."),
            ("The cabinet is visible but the dial is hidden.",
             "The cabinet is hidden but the dial is visible."),
            ("Some seats are available and the rest are unavailable.",
             "Some seats are unavailable and the rest are available."),
            ("The doors are locked while the window is unlocked.",
             "The doors are unlocked while the window is locked."),
            ("The gym is under repair and the lobby is ready for use.",
             "The lobby is under repair and the gym is ready for use."),
            ("The north room requires a key but the south room requires a code.",
             "The north room requires a code but the south room requires a key."),
        ):
            self.assert_change(old, new, "states")

    def test_direction_changes_require_the_same_participants(self):
        for old, new in (
            ("Leo lent the truck to Uma.", "Leo borrowed the truck from Uma."),
            ("We sell the parts to you.", "We buy the parts from you."),
            ("The hose is connected to the tank.", "The hose is disconnected from the tank."),
            ("Attach the cable to the post.", "Detach the cable from the post."),
            ("If approved, we send the files to the office.",
             "We receive the files from the office if approved."),
        ):
            self.assert_change(old, new, "actions")

    def test_reordering_and_same_side(self):
        for old, new in (
            ("The fan is active during work and inactive during breaks.",
             "The fan is inactive during breaks and active during work."),
            ("The owner keeps the keys.", "The owner retains the keys."),
            ("We gave back the tools.", "We returned the tools."),
            ("They refunded the fare.", "They paid the fare back."),
            ("The east gate is locked and the west gate is unlocked.",
             "The west gate is unlocked and the east gate is locked."),
            ("Leo lent the truck to Uma.", "Uma borrowed the truck from Leo."),
            ("The shop buys flour from the mill.", "The mill sells flour to the shop."),
            ("The lab is under repair and the hall is ready for use.",
             "The hall is ready for use and the lab is under repair."),
        ):
            with self.subTest(old=old):
                self.assertEqual(check_sentence(new, original=old)["status"], "pass")

    def test_ambiguous_or_mismatched_context(self):
        for old, new in (
            ("The manager keeps the key.", "The customer returns the key."),
            ("The cashier kept the card.", "The cashier returned the receipt."),
            ("Leo lent the van to Uma.", "Leo borrowed the truck from Uma."),
            ("We attach the box to the door.", "We detach the box from the wall."),
            ("The lab is under repair and the hall is ready for use.",
             "The lab is ready for use and the lobby is under repair."),
            ("If the train is late, keep the fare.", "If the train is full, refund the fare."),
            ("The pump is active during setup.", "The pump is inactive during teardown."),
            ("They said “Keep the tools.”", "They said “Return the tools.”"),
            ("Should we keep the notes?", "Should we return the notes?"),
            ("The fan is active during setup. The fan is inactive during setup.",
             "The fan is inactive during setup."),
        ):
            with self.subTest(old=old):
                self.assertEqual(decision_changes(old, new), {})
