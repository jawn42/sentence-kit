"""A plan must supply compatible arguments before any sentence is released."""

import unittest

from sentencekit import make_sentence
from sentencekit.services.planning import plan


class PlanArgumentTests(unittest.TestCase):
    def test_invalid_prepositions_also_fail_as_complements(self):
        for base, tail in (("listen", "of the music"), ("arrive", "to the station"), ("depend", "of the train")):
            with self.subTest(base=base):
                result = make_sentence(intent="statement", subject="we", tense="past", verb=base, complement=tail)
                self.assertEqual(result["status"], "reject")
                self.assertIsNone(result["output"])
        self.assertEqual(make_sentence(intent="statement", subject="we", verb="arrived",
                                       complement="to help")["output"], "We arrived to help.")

    def test_split_and_joined_particles_ask_the_same_question(self):
        for base, past, particle in [("fill", "filled", "in"), ("move", "moved", "on"),
                                     ("carry", "carried", "on"), ("go", "went", "on")]:
            for verb, features in [(past, {}), (base, dict(tense="past")), (base, dict(modal="may")),
                                   ("will " + base, {}), (base, dict(tense="present", aspect="progressive"))]:
                args = dict(intent="statement", subject="we", **features)
                with self.subTest(verb=verb, features=features):
                    joined = make_sentence(**args, verb=f"{verb} {particle}")
                    self.assertEqual(joined["missing"], ["object"])
                    self.assertIsNone(joined["output"])
                    for field in ("complement", "object"):
                        self.assertEqual(make_sentence(**args, verb=verb, **{field: particle}), joined)

    def test_supplied_context_and_particles_are_preserved(self):
        for verb, fields, expected in [
            ("fill in", dict(complement="for the teacher"), "We filled in for the teacher."),
            ("fill in for", dict(object="the teacher"), "We filled in for the teacher."),
            ("fill", dict(object="the form", complement="in"), "We filled in the form."),
            ("move on", dict(complement="to the next item"), "We moved on to the next item."),
            ("carry on", dict(complement="with the rehearsal"), "We carried on with the rehearsal."),
            ("check in", {}, "We checked in."),
            ("turn", dict(object="the lamp", complement="off"), "We turned off the lamp."),
        ]:
            with self.subTest(verb=verb, fields=fields):
                result = make_sentence(intent="statement", subject="we", verb=verb, tense="past", **fields)
                self.assertEqual(result["output"], expected, result)
        # Check placement independently of the final reference check.
        self.assertEqual(plan(intent="instruction", verb="turn", object="it", complement="off")[0],
                         "Turn it off.")

    def test_location_required_for_placement(self):
        for verb in ("put", "will put", "have put", "are putting"):
            with self.subTest(verb=verb):
                args = dict(intent="statement", subject="we", verb=verb, object="the keys")
                held = make_sentence(**args)
                self.assertEqual(held["missing"], ["complement"])
                self.assertIn("Where", held["questions"][0])
                self.assertIsNone(make_sentence(**args, complement="on")["output"])
                self.assertEqual(make_sentence(**args, complement="in the drawer")["output"],
                                 f"We {verb} the keys in the drawer.")
        self.assertEqual(make_sentence(intent="instruction", verb="put off", object="the meeting")["output"],
                         "Put off the meeting.")
        self.assertEqual(make_sentence(intent="instruction", verb="put away", object="the keys")["output"],
                         "Put away the keys.")

    def test_inline_destination_requires_an_explicit_place(self):
        for noun in ("a bowl under the tap", "the red bag beside the front door", "the receipt in my wallet"):
            with self.subTest(noun=noun):
                self.assertEqual(make_sentence(intent="instruction", verb="put", object=noun)["output"], f"Put {noun}.")
        for noun in ("the bowl", "the bowl under", "the receipt on Friday", "the red bag at noon"):
            with self.subTest(noun=noun):
                self.assertEqual(make_sentence(intent="instruction", verb="put", object=noun)["missing"], ["complement"])

    def test_location_or_transaction(self):
        fields = dict(intent="statement", subject="we", verb="place", tense="past")
        for obj in ["an order", "a phone call", "the winning bid", "a hold on the package",
                    "a dinner reservation", "an order for more paper", "the cup on the saucer"]:
            with self.subTest(obj=obj):
                result = make_sentence(**fields, object=obj)
                self.assertEqual(result["output"], f"We placed {obj}.", result)
        for obj in ["the tray", "an order form", "the markers"]:
            with self.subTest(obj=obj):
                self.assertEqual(make_sentence(**fields, object=obj)["missing"], ["complement"])
                result = make_sentence(**fields, object=obj, complement="on the counter")
                self.assertEqual(result["output"], f"We placed {obj} on the counter.")

    def test_transitive_tasks_require_an_item(self):
        for base, past, item in [("reschedule", "rescheduled", "the workshop"), ("assign", "assigned", "the work"),
                                 ("reassign", "reassigned", "the case"), ("attach", "attached", "the photo"),
                                 ("postpone", "postponed", "the game"), ("forward", "forwarded", "the message")]:
            for verb, features in [(past, {}), (base, dict(tense="past")), (base, dict(modal="will"))]:
                with self.subTest(verb=verb, features=features):
                    args = dict(intent="statement", subject="we", verb=verb, **features)
                    self.assertEqual(make_sentence(**args)["missing"], ["object"])
                    self.assertIsNotNone(make_sentence(**args, object=item)["output"])
        self.assertEqual(make_sentence(intent="request", verb="assign", object="the task", recipient="me")["output"],
                         "Could you assign me the task?")

    def test_time_alone_cannot_satisfy_placement(self):
        for verb in ("put", "place"):
            for when in ("on Tuesday", "at noon", "at 5 p.m.", "in two hours", "by Friday",
                         "in the morning", "on Thursday night", "at night", "on the following day"):
                with self.subTest(verb=verb, when=when):
                    report = make_sentence(intent="instruction", verb=verb, object="the cup", complement=when)
                    self.assertIsNone(report["output"])
            result = make_sentence(intent="instruction", verb=verb, object="the cup", complement="near the sink",
                                   deadline="Tuesday")
            self.assertEqual(result["output"], f"{verb.title()} the cup near the sink by Tuesday.")

    def test_required_prepositions_are_never_invented(self):
        for base, prep, obj in [("listen", "to", "the recording"), ("arrive", "at", "the office"),
                                ("arrive", "in", "the city"), ("depend", "on", "the forecasts"),
                                ("participate", "in", "the race")]:
            with self.subTest(base=base, prep=prep):
                args = dict(intent="statement", subject="they", tense="present")
                held = make_sentence(**args, verb=base, object=obj)
                self.assertEqual(held["status"], "reject")
                self.assertIn(base + " " + prep, held["questions"][0])
                expected = f"They {base} {prep} {obj}."
                self.assertEqual(make_sentence(**args, verb=base + " " + prep, object=obj)["output"], expected)
                self.assertEqual(make_sentence(**args, verb=base, complement=prep + " " + obj)["output"], expected)
        self.assertEqual(make_sentence(intent="statement", subject="we", verb="arrived")["output"], "We arrived.")

    def test_actor_recipient_and_reflexive(self):
        for args in [dict(intent="request", recipient="you"), dict(intent="permission", recipient="me"),
                     dict(intent="request", complement="to you"),
                     dict(intent="statement", subject="we", recipient="us"),
                     dict(intent="statement", subject="the editors", recipient="the editors")]:
            with self.subTest(args=args):
                self.assertIsNone(make_sentence(**args, verb="send", object="a copy")["output"])
        self.assertEqual(make_sentence(intent="request", verb="send", recipient="yourself", object="a copy")["output"],
                         "Could you send yourself a copy?")

    def test_extra_actions_belong_in_their_own_fields(self):
        for row in [dict(verb="open the lid and remove the seal"), dict(verb="send it to them"),
                    dict(verb="put files"), dict(verb="listen the recording"),
                    dict(verb="listen to", object="to the recording"),
                    dict(verb="close", object="the app and restart the phone if the screen freezes"),
                    dict(verb="wash", object="the pan and then dry it")]:
            with self.subTest(row=row):
                result = make_sentence(intent="instruction", **row)
                self.assertIsNone(result["output"])
        for obj in ["the attachment and review status", "the invoice and the receipt",
                    "the form I sent you this morning"]:
            with self.subTest(obj=obj):
                self.assertEqual(make_sentence(intent="instruction", verb="check", object=obj)["status"], "pass")

    def test_missing_verb_and_auxiliary_frames(self):
        self.assertEqual(make_sentence(intent="instruction", object="Submit")["missing"], ["verb"])
        for phrase in ["have sent", "haven't attached", "have been filling in", "were moving on"]:
            with self.subTest(phrase=phrase):
                self.assertEqual(make_sentence(intent="statement", subject="we", verb=phrase)["missing"], ["object"])

    def test_nested_omissions_hold_the_whole_plan(self):
        report = make_sentence(clauses=[dict(intent="appreciation"), dict(intent="instruction", actions=[
            dict(verb="open", object="the bag"), dict(verb="put", object="the map")])])
        self.assertIsNone(report["output"])
        self.assertEqual(report["missing"], ["clauses[1].actions[1].complement"])
