"""Check the public interfaces without importing FastMCP or its dependencies."""

import json
import unittest
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

from sentencekit import call, check_sentence, make_sentence
from sentencekit.tools import SAFE_TOOLS
from tests.cli import cli


class SurfaceParity(unittest.TestCase):
    def test_offline_schema(self):
        result = cli("schema")
        self.assertEqual(result.returncode, 0, result.stderr)
        schema = json.loads(result.stdout)
        self.assertEqual(schema, [tool.describe() for tool in SAFE_TOOLS.values()])
        self.assertEqual(len(schema), 2)

    def test_plain_check_options(self):
        result = cli("check", "--profile", "procedure", "--no-style-checks", "-", stdin="Open the door.")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), check_sentence("Open the door.", profile="procedure",
                                                                   style_checks=False))

    def test_json_calls_and_input_preservation(self):
        steps = [{"verb": "open", "object": "the jar"}, {"verb": "wash", "object": "the lid"}]
        for command, name, handler, args in [
            ("check-json", "check_sentence", check_sentence,
             {"text": "The garden needs water. The bus leaves at noon.", "check_flow": True}),
            ("make", "make_sentence", make_sentence, {"clauses": [
                {"intent": "statement", "subject": "we", "verb": "bought", "object": "a map"},
                {"intent": "statement", "subject": "the bell", "verb": "rang"}], "check_flow": True}),
            ("make", "make_sentence", make_sentence,
             {"intent": "request", "verb": "review", "object": "it", "previous_text": "I attached the report."}),
            ("make", "make_sentence", make_sentence,
             {"clauses": [{"intent": "instruction", "condition": "the jar is cool", "actions": steps}]}),
            ("check-json", "check_sentence", check_sentence,
             {"text": "Open the box. Close the crate.", "term_groups": [["box", "crate"]]}),
        ]:
            with self.subTest(command=command):
                original = deepcopy(args)
                # Only guard the handler calls. The CLI uses standard I/O and loads source files.
                with ExitStack() as stack:
                    for target in ("builtins.input", "builtins.open", "io.open", "os.open", "os.system",
                                   "subprocess.Popen", "socket.socket", "socket.getaddrinfo"):
                        stack.enter_context(patch(target, side_effect=AssertionError(target)))
                    expected = handler(**args)
                    self.assertEqual(args, original)
                    self.assertEqual(call(name, args), expected)
                    self.assertEqual(args, original)
                result = cli(command, "-", stdin=json.dumps(args))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), expected)

    def test_invalid_input_errors_agree(self):
        for command, name, handler, args in [
            ("make", "make_sentence", make_sentence, {"clauses": [{"intent": "request", "verb": 42}]}),
            ("check-json", "check_sentence", check_sentence, {"text": "Wait.", "max_words": True}),
        ]:
            with self.subTest(command=command):
                with self.assertRaises(ValueError) as direct:
                    handler(**args)
                with self.assertRaises(ValueError) as dispatched:
                    call(name, args)
                result = cli(command, "-", stdin=json.dumps(args))
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertEqual(json.loads(result.stderr)["error"], str(direct.exception))
                self.assertEqual(str(dispatched.exception), str(direct.exception))
