"""Launch a real stdio subprocess and exercise discovery, calls, and errors."""
import asyncio
import json
import os
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import AsyncMock

from sentencekit import __version__, call
from sentencekit.examples.replay import load_examples
from sentencekit.tools import SAFE_TOOLS


@unittest.skipUnless(find_spec("fastmcp") and find_spec("mcp"),
                     "Install requirements.txt for FastMCP integration tests")
class MCPTests(unittest.TestCase):
    def test_native_fastmcp_client(self):
        from fastmcp import Client, FastMCP

        from sentencekit.server import mcp

        self.assertIsInstance(mcp, FastMCP)

        async def check_examples():
            async with Client(mcp) as client:
                for example in load_examples():
                    result = await client.call_tool(example["name"], example["arguments"])
                    self.assertEqual(result.structured_content, call(**example))
                error = await client.call_tool("check_sentence", {"text": "   "}, raise_on_error=False)
                self.assertTrue(error.is_error)

        asyncio.run(asyncio.wait_for(check_examples(), timeout=25))

    def test_round_trip(self):
        asyncio.run(asyncio.wait_for(self.exercise_server(), timeout=25))

    async def exercise_server(self):
        from mcp import ClientSession, StdioServerParameters, types
        from mcp.client.stdio import stdio_client

        from sentencekit.server import INSTRUCTIONS

        root = Path(__file__).resolve().parents[1]
        target = os.environ.get("SENTENCEKIT_TEST_TARGET", str(root))
        params = StdioServerParameters(command=sys.executable, args=[target, "serve"])
        # Advertise elicitation support so an unexpected prompt cannot go unnoticed.
        prompt = AsyncMock(return_value=types.ElicitResult(action="decline"))
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer, elicitation_callback=prompt) as client:
                init = await client.initialize()
                self.assertEqual(init.serverInfo.name, "sentencekit")
                self.assertEqual(init.serverInfo.version, __version__)
                self.assertEqual(init.instructions, INSTRUCTIONS)
                tools = (await client.list_tools()).tools
                self.assertCountEqual([tool.name for tool in tools], SAFE_TOOLS.keys())
                for tool in tools:
                    registered = SAFE_TOOLS[tool.name]
                    self.assertEqual(tool.inputSchema, registered.input_schema)
                    self.assertEqual(tool.description, registered.description)
                    self.assertIs(tool.annotations.readOnlyHint, True)
                    self.assertIs(tool.annotations.idempotentHint, True)
                    self.assertIs(tool.annotations.destructiveHint, False)
                    self.assertIs(tool.annotations.openWorldHint, False)
                for name, args in [
                    ("check_sentence", {"text": "The garden needs water. The bus leaves at noon.", "check_flow": True}),
                    ("make_sentence", {"clauses": [
                        {"intent": "statement", "subject": "we", "verb": "bought", "object": "a map"},
                        {"intent": "statement", "subject": "the bell", "verb": "rang"}], "check_flow": True}),
                    ("check_sentence", {"text": "Every student must read a book."}),
                    ("make_sentence", {"clauses": [
                        {"intent": "statement", "subject": "I", "verb": "read", "object": "a book",
                         "tense": "present", "aspect": "progressive"},
                        {"intent": "invitation", "verb": "meet", "complement": "tomorrow"}]}),
                    ("make_sentence", {"intent": "instruction", "condition": "the room is empty",
                                       "actions": [{"verb": "close", "object": "the window"},
                                                   {"verb": "lock", "object": "the door"}]}),
                    ("make_sentence", {"intent": "request", "verb": "send", "recipient": "the editor",
                                       "object": "the guide", "deadline": "Friday"}),
                    ("make_sentence", {"intent": "statement", "subject": "we", "verb": "sent",
                                       "object": "it", "recipient": "the editor", "negative": False}),
                    ("make_sentence", {"intent": "instruction", "verb": "please send"}),
                    ("make_sentence", {"intent": "request", "verb": "review", "object": "it",
                                       "previous_text": "I attached the draft."}),
                    ("make_sentence", {"intent": "statement", "subject": "we", "verb": "fill",
                                       "tense": "past", "complement": "in"}),
                    ("make_sentence", {"intent": "explanation", "statement": "the train stopped",
                                       "reason": "the train stopped"}),
                    ("check_sentence", {"text": "We reviewed the form.", "heads": [2, 0, 4, 2]}),
                    ("check_sentence", {"text": "It’s worth noting that the ticket is open. Close the case.",
                                        "style_checks": True, "preserve_voice": True,
                                        "term_groups": [["ticket", "case"]]}),
                    ("check_sentence", {"text": "The manager approves the plan. Select “Confirm”.",
                                        "original": "The editor approves the plan. Select “OK”."}),
                    ("make_sentence", {"intent": "statement", "subject": "The author",
                                       "verb": "has the ability to edit", "style_checks": True}),
                ]:
                    result = await client.call_tool(name, args)
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent, call(name, args))
                    self.assertEqual(json.loads(result.content[0].text), result.structuredContent)
                for args, status in [
                    ({"intent": "statement", "verb": "decided"}, "reject"),
                    ({"intent": "explanation", "statement": "The train stopped", "relation": "because"}, "reject"),
                    ({"intent": "instruction", "verb": "conduct a review of", "object": "the draft"}, "repair"),
                    ({"intent": "request", "verb": "utilize", "object": "the draft"}, "flag"),
                    ({"intent": "statement", "subject": "we", "verb": "write",
                      "tense": "past", "object": "the guide"}, "pass"),
                ]:
                    result = await client.call_tool("make_sentence", args)
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent["status"], status)
                    self.assertEqual(result.structuredContent, call("make_sentence", args))
                    self.assertEqual(result.structuredContent["output"] is None, status in {"flag", "reject"})
                for arg, expected in [
                    ({"text": "I’ll take a look."}, []),
                    ({"text": "Can I forward the report to you and take a look?"}, ["response"]),
                    ({"text": "She arrives and have to wait."}, ["subject_verb_agreement"]),
                    ({"text": "Do you know where is the meeting?"}, ["indirect_question"]),
                    ({"text": "Do you remember where did we park the van?"}, ["indirect_question"]),
                    ({"text": "Could you brings the bags?"}, ["modal_verb_form"]),
                    ({"text": "The lamps weren’t working."}, []),
                    ({"text": "Both lamps wasn’t working."}, ["subject_verb_agreement"]),
                    ({"text": "It should work.", "previous_text": "I shared a short guide."}, []),
                    ({"text": "It should work."}, ["reference"]),
                ]:
                    result = await client.call_tool("check_sentence", arg)
                    self.assertFalse(result.isError)
                    self.assertEqual([i["rule"] for i in result.structuredContent["findings"]], expected)
                    self.assertEqual(result.structuredContent, call("check_sentence", arg))
                for name, args in [
                    ("check_sentence", {}),
                    ("check_sentence", {"text": "Hi", "max_gap": "2"}),
                    ("check_sentence", {"text": "Hi", "include_tokens": 1}),
                    ("check_sentence", {"text": "Hi", "max_gap": -1}),
                    ("check_sentence", {"text": "Hi", "extra": True}),
                    ("check_sentence", {"text": "Hi", "style_checks": 1}),
                    ("check_sentence", {"text": "Hi", "style_checks": True, "term_groups": [["one"]]}),
                    ("check_sentence", {"text": "Hi", "style_checks": False, "term_groups": [["one", "two"]]}),
                    ("check_sentence", {"text": "We agree.", "heads": [0, 0]}),
                    ("make_sentence", {"intent": "statement", "verb": "decided", "negative": 1}),
                    ("make_sentence", {"intent": "instruction", "verb": "wait", "previous_text": 5}),
                    ("make_sentence", {"clauses": [{"verb": "wait"}]}),
                    ("make_sentence", {"intent": "appreciation", "clauses": [{"intent": "appreciation"}]}),
                    ("make_sentence", {"clauses": [{"intent": "instruction", "actions": [
                        {"verb": "stop", "actor": "she"}, {"verb": "wait"}]}]}),
                ]:
                    result = await client.call_tool(name, args)
                    self.assertTrue(result.isError, (name, args))
                clean = await client.call_tool("check_sentence", {"text": "I agree."})
                self.assertEqual(clean.structuredContent["findings"], [])
        prompt.assert_not_called()
