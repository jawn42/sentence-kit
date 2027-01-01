"""Registration is explicit. Describing a tool must never change how it runs."""

import unittest

from sentencekit import call
from sentencekit.tools import SAFE_TOOLS, build_registry, get_tool
from sentencekit.tools.base import SafeTool
from sentencekit.tools.check_sentence import CHECK_SENTENCE
from sentencekit.tools.make_sentence import MAKE_SENTENCE


class RegistryTests(unittest.TestCase):
    def test_only_declared_read_only_tools_are_registered(self):
        self.assertEqual(dict(SAFE_TOOLS), {"make_sentence": MAKE_SENTENCE, "check_sentence": CHECK_SENTENCE})
        for name, tool in SAFE_TOOLS.items():
            self.assertIsInstance(tool, SafeTool)
            self.assertEqual(name, tool.name)
            self.assertIs(get_tool(name), tool)
        with self.assertRaises(TypeError):
            SAFE_TOOLS["extra"] = CHECK_SENTENCE

    def test_unknown_unsafe_and_duplicate_tools_fail_closed(self):
        with self.assertRaises(TypeError):
            build_registry(object())
        with self.assertRaises(ValueError):
            build_registry(MAKE_SENTENCE, MAKE_SENTENCE)
        with self.assertRaises(ValueError):
            get_tool("other_tool")
        with self.assertRaises(ValueError):
            call("other_tool", {})

    def test_descriptions_are_detached_from_runtime_validation(self):
        original = MAKE_SENTENCE.describe()
        exported = MAKE_SENTENCE.describe()
        exported["inputSchema"]["properties"]["clauses"]["items"]["properties"]["intent"]["enum"].append("fake")
        self.assertEqual(MAKE_SENTENCE.describe(), original)
        invalid = {"clauses": [{"intent": "fake"}]}
        with self.assertRaises(ValueError):
            MAKE_SENTENCE.validate(invalid)
        with self.assertRaises(ValueError):
            call(MAKE_SENTENCE.name, invalid)

    def test_dispatch_and_validation_agree_on_constraints(self):
        for name, arguments in [
            ("make_sentence", {"clauses": [{"intent": "appreciation"}], "subject": "we"}),
            ("make_sentence", {"clauses": [{"intent": "appreciation"}], "intent": "statement"}),
            ("check_sentence", {"text": "Wait.", "term_groups": [["desk", "Desk"]]}),
            ("check_sentence", {}),
        ]:
            with self.subTest(name=name, arguments=arguments):
                with self.assertRaises(ValueError) as check:
                    SAFE_TOOLS[name].validate(arguments)
                with self.assertRaises(ValueError) as dispatch:
                    call(name, arguments)
                self.assertEqual(str(check.exception), str(dispatch.exception))
