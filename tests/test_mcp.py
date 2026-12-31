"""Launch a real stdio subprocess and exercise discovery, calls, and errors."""
import asyncio
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
import unittest

from sentencekit import __version__, call
from sentencekit.contracts import INSTRUCTIONS, TOOLS


@unittest.skipUnless(find_spec("fastmcp") and find_spec("mcp"),
                     "Install requirements.txt for FastMCP integration tests")
class MCPTests(unittest.TestCase):
    def test_native_fastmcp_client(self):
        from fastmcp import Client, FastMCP
        from sentencekit.server import mcp

        self.assertIsInstance(mcp, FastMCP)
        cases = Path(__file__).resolve().parents[1] / "examples" / "calls.json"

        async def check_examples():
            async with Client(mcp) as client:
                for example in json.loads(cases.read_text(encoding="utf-8")):
                    result = await client.call_tool(example["name"], example["arguments"])
                    self.assertEqual(result.structured_content, call(**example))
                error = await client.call_tool("check_sentence", {"text": "   "}, raise_on_error=False)
                self.assertTrue(error.is_error)

        asyncio.run(asyncio.wait_for(check_examples(), timeout=25))

    def test_round_trip(self):
        asyncio.run(asyncio.wait_for(self.exercise_server(), timeout=25))

    async def exercise_server(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        root = Path(__file__).resolve().parents[1]
        target = os.environ.get("SENTENCEKIT_TEST_TARGET", str(root))
        params = StdioServerParameters(command=sys.executable, args=[target, "serve"])
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as client:
                init = await client.initialize()
                self.assertEqual(init.serverInfo.name, "sentencekit")
                self.assertEqual(init.serverInfo.version, __version__)
                self.assertEqual(init.instructions, INSTRUCTIONS)
                tools = (await client.list_tools()).tools
                self.assertEqual({tool.name for tool in tools}, set(TOOLS))
                for tool in tools:
                    self.assertEqual(tool.inputSchema, TOOLS[tool.name]["inputSchema"])
                    self.assertEqual(tool.description, TOOLS[tool.name]["description"])
                    self.assertTrue(tool.annotations.readOnlyHint)
                    self.assertTrue(tool.annotations.idempotentHint)
                    self.assertFalse(tool.annotations.destructiveHint)
                    self.assertFalse(tool.annotations.openWorldHint)
                for name, args in [
                    ("check_sentence", {"text": "Every tester must review a project."}),
                    ("make_sentence", {"intent": "request", "verb": "send", "recipient": "Adrian",
                                       "object": "the guide", "deadline": "Friday"}),
                    ("check_sentence", {"text": "We reviewed the form.", "heads": [2, 0, 4, 2]}),
                ]:
                    result = await client.call_tool(name, args)
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent, call(name, args))
                    self.assertEqual(json.loads(result.content[0].text), result.structuredContent)
                for arg, expected in [
                    ({"text": "I’ll take a look."}, []),
                    ({"text": "Can I forward the report to you and take a look?"}, ["response"]),
                    ({"text": "She arrives and have to wait."}, ["subject_verb_agreement"]),
                    ({"text": "Do you know where is the meeting?"}, ["indirect_question"]),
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
                    ("check_sentence", {"text": "We agree.", "heads": [0, 0]}),
                    ("make_sentence", {"intent": "statement", "verb": "decided"}),
                ]:
                    result = await client.call_tool(name, args)
                    self.assertTrue(result.isError)
                clean = await client.call_tool("check_sentence", {"text": "I agree."})
                self.assertEqual(clean.structuredContent["findings"], [])
