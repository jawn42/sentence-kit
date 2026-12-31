"""Only compare explicit participants with matching active actions."""

import unittest

from sentencekit.services.roles import role_changes


class RoleChanges(unittest.TestCase):
    def test_actor(self):
        for item in ("", " the application"):
            self.assertEqual(role_changes(f"The reviewer approves{item}.",
                                          f"The applicant approves{item}."),
                             {"roles": {"removed": ["reviewer → approves"],
                                        "added": ["applicant → approves"]}})

    def test_reverse_transfer(self):
        change = role_changes("The editor sends the file to the reviewer.",
                              "The reviewer sends the file to the editor.")
        self.assertEqual(change, {"roles": {"removed": ["editor → sends → reviewer"],
                                           "added": ["reviewer → sends → editor"]}})

    def test_recipient_and_deadline(self):
        change = role_changes("The manager must send the form to the reviewer by Friday.",
                              "The manager must send the applicant the form by Friday.")
        self.assertEqual(change["roles"], {"removed": ["manager → send → reviewer"],
                                           "added": ["manager → send → applicant"]})

    def test_names_and_direct_recipient(self):
        change = role_changes("Jane Smith notified John Doe.", "John Doe notified Jane Smith.")
        self.assertEqual(change["roles"], {"removed": ["jane smith → notified → john doe"],
                                           "added": ["john doe → notified → jane smith"]})

    def test_direct_role_swap(self):
        change = role_changes("The reviewer approves the applicant.",
                              "The applicant approves the reviewer.")
        self.assertEqual(change["roles"], {"removed": ["reviewer → approves → applicant"],
                                           "added": ["applicant → approves → reviewer"]})
        self.assertEqual(role_changes("The reviewer approves Budget.",
                                      "The reviewer approves Plan."), {})

    def test_repeated_action_is_tied_to_each_item(self):
        change = role_changes("The reviewer approves the form. The manager approves the plan.",
                              "The reviewer approves the plan. The manager approves the form.")
        self.assertEqual(change["roles"]["removed"], ["reviewer → approves (form)",
                                                      "manager → approves (plan)"])
        self.assertEqual(change["roles"]["added"], ["manager → approves (form)",
                                                    "reviewer → approves (plan)"])

    def test_order_tense_case_and_articles(self):
        self.assertEqual(role_changes(
            "The editor sends the form to the reviewer. The applicant signs the plan.",
            "APPLICANT SIGNED THE PLAN. The EDITOR sent the reviewer a form."), {})
        self.assertEqual(role_changes(
            "The reviewer checks the report. The admin checks the report.",
            "The admin checks the report. The reviewer checks the report."), {})

    def test_uncertain_or_unrelated(self):
        original = "The reviewer approves the form."
        for draft in (
            "The form was approved by the reviewer.", "The form is approved.",
            "The form must be approved by the applicant.", "Please approve the form.",
            "They approve the form.", "The applicant approves the form?",
            "The applicant approves the file.", "The applicant signs the form.",
            "The reviewer and the applicant approve the form.",
            "If a signature is missing, the manager approves the form.",
            "The reviewer approves the form. The manager approves the form.",
            "“The manager approves the form.”", "The “Manager” approves the form.",
            'Select "The manager approves the form".', "The manager approves “the form”.",
            "", "…",
        ):
            with self.subTest(draft=draft):
                self.assertEqual(role_changes(original, draft), {})
                self.assertEqual(role_changes(draft, original), {})

    def test_recipient_omitted_or_unclear(self):
        original = "The reviewer sends the file to the applicant."
        for draft in ("The reviewer sends the file.", "The reviewer sends the file to them.",
                      "The file is sent to the applicant by the reviewer.",
                      "The reviewer sends the file to the manager and the applicant."):
            with self.subTest(draft=draft):
                self.assertEqual(role_changes(original, draft), {})


if __name__ == "__main__":
    unittest.main()
