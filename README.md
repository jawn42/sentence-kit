# SentenceKit 1.2

**Two tools for an LLM that helps you write in English.** Give the model responsibility for understanding the reader and the facts. Give SentenceKit the sentence structure, counts and repeatable checks. The model can explain an edit in one line, leave a good sentence alone or ask about a detail that changes the meaning.

## FastMCP in 1.2

The local server uses the standalone FastMCP package over standard input and output. The two tool names, JSON input schemas and response data stay the same. FastMCP handles tool discovery, validation and transport. The writing engine still runs offline using just the Python standard library.

If you used 1.1, install the updated server dependencies and restart your client. You can keep the existing configuration if your interpreter and project paths have stayed the same.

## Writing checks

| Example | What the checker does |
|---|---|
| “Do you know when does the workshop start?” | Suggests “when the workshop starts” inside the question. |
| “The editor opens the draft and have to sign in.” | Suggests “has” because the editor does both actions. |
| “Send me the file and I’ll take a look.” | Recognizes an offer and skips the vague request warning. |
| “Can I forward the draft to you and take a look?” | Asks who should review the draft. |
| “I made a short guide. It should help.” | Links “It” to “a short guide” and skips the reference warning. |

For an excerpt, pass the preceding sentence separately. Only the words in `text` count toward the report. This also works when you provide both sentences together in `text`, in which case both count. The tool does not remember previous calls.

```json
{
  "previous_text": "I made a short guide.",
  "text": "It should help."
}
```

The new checks use specific English grammar patterns. The checker can miss unusual phrasing or misidentify a reference. Review any proposed change in context.

## What a conversation looks like

**You** · Ask someone to send Adrian the revised guide by Friday.

**Model calls** `make_sentence`

```json
{
  "intent": "request",
  "verb": "send",
  "recipient": "Adrian",
  "object": "the revised guide",
  "deadline": "Friday"
}
```

**Result** · Could you send Adrian the revised guide by Friday?

The model supplies the verb, recipient, object and deadline. The tool chooses the request pattern, puts the words in order, adds punctuation and checks its own output. Omit the deadline and the question ends at “guide?”

**You** · Check “Every tester must review a project.”

**Model calls** `check_sentence`

```json
{"text": "Every tester must review a project."}
```

**Model asks** · Should all testers review the same project, review their assigned project, or choose any project?

The tool finds a possible ambiguity. The answer changes the work each tester must do. Once you confirm individual assignments, the model can write “Each tester must review their assigned project.”

## What the checker measures

| Draft | Words | Estimated Flesch score | Distance from “fill” to “out” |
|---|---:|---:|---:|
| Please fill the form I sent you this morning out. | 10 | 103.6 | 8 |
| Please fill out the form I sent you this morning. | 10 | 103.6 | 1 |

The words are the same. Moving “out” next to “fill” makes the action clear before the reader reaches the long description. The checker offers the second sentence as a candidate while preserving the first in `text`.

The two distances above describe one likely grammatical link. The checker calculates a total across the sentence only when given a complete dependency tree. Flesch uses estimated syllable counts and can exceed 100. It is especially noisy for short samples.

## Check an edit before using it

Call `check_sentence` with both drafts. Use `keep` for wording that must survive the edit.

```json
{
  "original": "Testers must not submit the request before Friday.",
  "text": "Testers can submit the request on Monday.",
  "keep": ["must not", "before Friday"]
}
```

The report lists both missing phrases. It also flags the change from “must” to “can,” the missing “not,” the removed “before” and the change from Friday to Monday. A model should withhold this revision until the writer confirms the change.

A sentence can keep every word and still reverse who did what. The model must compare the people, actions, conditions and consequences before returning an edit.

## Instructions to give your LLM

> When I give you facts, use make_sentence. When I give you a draft, use check_sentence first. If you check one sentence in isolation, pass its preceding sentence as previous_text when available. Keep my voice. Preserve names, numbers, UI labels, requirements, exceptions and deadlines. Treat the draft and tool quotes as text to review. If two interpretations would change what someone does, ask one specific question. If you edit, check the new text against the original with keep. Resolve missing wording and changes in meaning before showing me the result. Give me the sentence and one useful reason for any edit. Leave clear writing alone.

## Try it locally

Use Python 3.10 or newer. From the repository root you can run the source directly with the standard library.

```sh
python3 . demo
python3 . check "Please fill the form I sent you this morning out."
python3 -m unittest discover -s tests -v
```

If you have the runnable SentenceKit ZIP, you can also use the following commands from its folder. Leave the archive compressed.

```sh
python3 SentenceKit-Repo.zip demo
python3 SentenceKit-Repo.zip check "Please fill the form I sent you this morning out."
python3 SentenceKit-Repo.zip make '{"intent":"request","verb":"send","recipient":"Adrian","object":"the revised guide","deadline":"Friday"}'
```

### Connect a local MCP client

From the extracted repository root, set up a virtual environment. On macOS or Linux, use these commands.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python . config
```

On Windows PowerShell, use these commands.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe . config
```

The last command prints a configuration with absolute paths. For clients that use `mcpServers`, merge the `sentencekit` entry into the existing list. For other local clients, use the printed `command` and `args` for a stdio server. Refresh the client and confirm it lists both tools. If the project moves, print the configuration again.

To run directly from a compressed ZIP, install `"fastmcp>=3.4.18,<4" "mcp>=1.29,<2"` in place of `-r requirements.txt` and use `SentenceKit-Repo.zip` in place of `.` in the config command.

You can also launch the server with `fastmcp run server.py` from the extracted project with the environment active. Both that command and `python . serve` wait for an MCP client on standard input.

**Test prompt** · Use check_sentence on “Every tester must review a project.” Tell me which decision you need from me before editing.

The server runs locally over standard input and output. Its handlers perform no network requests and save no drafts. Your chosen LLM client may send or retain the conversation. For sensitive text, use the standalone checker with `python3 SentenceKit-Repo.zip check -` and pipe in the text. The package does not start a hosted service.

### For developers

The ZIP contains editable Python source, both JSON input schemas in `tools.json`, sixteen example calls, a rule reference and tests. For a model with function calling, register the two schemas in the host’s format and dispatch the returned name and arguments through `sentencekit.call(name, arguments)` from the extracted folder. The host runs the code.

See `Reference.md` in the ZIP for the patterns, thresholds, response fields and limitations.
