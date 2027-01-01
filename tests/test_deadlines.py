"""A supplied deadline must be grammatical and possible, even offline."""

import unittest

from sentencekit import make_sentence
from sentencekit.services.deadlines import is_time_expression


class Deadlines(unittest.TestCase):
    def assert_deadline(self, supplied, expected):
        result = make_sentence(intent="request", verb="review", object="the proposal", deadline=supplied)
        if expected is None:
            self.assertEqual(result["status"], "reject")
            self.assertIsNone(result["output"])
            self.assertIsNone(result["text"])
            self.assertTrue(result["questions"])
        else:
            self.assertEqual(result["output"], f"Could you review the proposal {expected}?")

    def test_calendar_and_clock_forms_preserve_supplied_dates(self):
        for value in ("Friday", "next Tuesday", "tomorrow morning", "noon", "5 p.m. Friday",
                      "23:59 UTC on 2024-02-29", "February 29", "February 29th, 2000",
                      "29 February 2024", "March 21st at noon", "July 11th, 2025",
                      "02/29/24", "31/12/2025", "12/31/2025", "the end of the week"):
            with self.subTest(value=value):
                self.assertTrue(is_time_expression(value))
                self.assert_deadline(value, "by " + value)

    def test_explicit_prefix_is_preserved(self):
        for value in ("on Monday at noon", "by 5 p.m.", "at 9:00", "before midnight", "no later than Friday",
                      "within two business days", "within 1 day", "within an hour", "within a business hour"):
            with self.subTest(value=value):
                self.assertFalse(is_time_expression(value))
                self.assert_deadline(value, value)
        self.assertTrue(is_time_expression("two business days"))
        self.assert_deadline("two business days", None)

    def test_impossible_calendar_dates_and_clocks(self):
        for value in ("2023-02-29", "2026-13-01", "0000-05-10", "2100-02-29 at noon", "April 31",
                      "February 29th, 1900", "February 30", "31 June 2028", "May 11st", "June 23th",
                      "04/31/2026", "29/02/25", "0/2", "13/13", "5 p.m. on 2027-02-29", "24:00",
                      "00:20 pm", "15:30 a.m.", "Monday at 12:75", "13 p.m.", "4:90 UTC"):
            with self.subTest(value=value):
                self.assertFalse(is_time_expression(value))
                self.assert_deadline(value, None)

    def test_vague_malformed_or_conflicting_deadlines(self):
        for value in ("soon", "as soon as possible", "by soon", "before later", "by by Friday",
                      "by on Monday", "before by noon", "at at 5 p.m.", "on today", "after Tuesday",
                      "within 0 days", "within two day", "within 1 hours", "within an day",
                      "within a hour", "within one business days", "within 7 business day"):
            with self.subTest(value=value):
                self.assert_deadline(value, None)
