# SentenceKit 1.7.0

SentenceKit builds and checks English sentences offline. It offers two FastMCP tools, `make_sentence` and `check_sentence`. Given the same input, options and version, they return the same result. No model or external API is required for the writing rules.

## Quick start

From the extracted repository, use Python 3.10 or newer. Run the first command to check a sentence offline. The next two commands install the locked dependencies with uv and print a local MCP configuration.

```sh
python3 . check --style-checks "The team has the ability to edit the draft."
make install
make config
```

Use `make run-mcp-local` to start the server over standard input and output. An MCP client normally starts it for you. The [installation instructions](#connect-a-local-mcp-client) also cover pip and Windows.

## How to use the result

The same English rules apply to a casual note, a product update, a technical explanation and a shift handoff. Use the procedure profile for step-by-step instructions. The writer supplies the audience, facts and intended meaning. SentenceKit chooses supported grammatical forms and checks the wording locally.

| Status | Example | What the host should do |
|---|---|---|
| `pass` | “I’ll bring dinner.” | Use `output` if the meaning is right. |
| `repair` | “Could you conduct a review of the draft?” becomes “Could you review the draft?” | Read `repairs` and use the rechecked `output`. |
| `flag` | “We might possibly miss the train.” | Review the phrase in context. The output is null. |
| `reject` | The plan asks for an explanation and supplies no reason. | Ask for the missing information or correct the input. The output is null. |

**Upgrading to 1.7.** Refresh the two read-only tool definitions. `make_sentence` now accepts optional `previous_text`. The input schema for `check_sentence` is unchanged. A previously accepted plan can now need more information.

| Input | What 1.7 does |
|---|---|
| “We filled in.” | Asks for the object or context. “We filled in the form” and “We filled in for the teacher” express different actions. |
| “Could you review it?” | Checks which item “it” refers to. If the item is unclear, the tool withholds the sentence. |
| “The delivery was late because the delivery was late.” | Flags the repeated claim and asks for a reason. |
| “If the screen freezes” moved to the end of two instructions | Asks whether the condition applies to both actions. A change from “freezes” to “flickers” gets a separate finding about the condition. |

Use `output` for finished prose. On a flag or rejection, `check_sentence` still returns the original input in `text`. Python integrations can discover both tools through `sentencekit.tools.SAFE_TOOLS` and validate inputs with `SAFE_TOOLS[name].validate(arguments)`.

```python
from sentencekit import call

def compose_for_reader(facts):
    report = call("make_sentence", facts)
    if report["status"] in {"pass", "repair"}:
        return report["output"]
    raise ValueError(report.get("questions") or report["findings"])
```

A host can require this path for every generated sentence, then check the combined passage with `check_sentence`. Keep control of the verification options and the original draft in the host. A model with an unrestricted alternative output path can still bypass the tools. Passing a check cannot establish that the facts are true or that the reader will understand.

## Supply a sentence plan

```json
{
  "intent": "statement",
  "subject": "the server",
  "number": "singular",
  "verb": "return",
  "tense": "present",
  "object": "an error",
  "relation": "when",
  "condition": "the token expires"
}
```

The result is “When the token expires, the server returns an error.” To express a restriction, choose `only_if` explicitly. To preserve uncertainty, supply the appropriate modal. The engine uses a bounded vocabulary for inflection. You can also provide a correctly inflected phrase as in earlier versions.

An incomplete plan such as `{"intent":"explanation","statement":"The train stopped","relation":"because"}` returns `missing: ["reason"]` and asks “Why did this happen?” It cannot fill that gap from context.

## Plan a passage

Use one `intent` for a single sentence or put 1–16 plans in `clauses`. The tool preserves the supplied order, tracks participants and checks the entire result. A missing fact or unresolved warning holds the whole passage. Existing single-sentence calls still work.

```json
{
  "clauses": [
    {"intent": "permission", "verb": "send", "recipient": "you",
     "object": "a photo", "object_id": "photo"},
    {"intent": "request", "verb": "review", "object_ref": "photo"}
  ]
}
```

The result is “Can I send you a photo? Could you review it?” The first clause assigns sending to the speaker. The second asks the reader to review the photo. The writer has to make that choice. When editing an existing message, include `original` so the checker can flag changes such as an added “could.”

**Continuing existing text.** When “I attached the draft.” already appears in the document, pass it as context and request only the next sentence.

```json
{"intent": "request", "verb": "review", "object": "it",
 "previous_text": "I attached the draft."}
```

The result is “Could you review it?” SentenceKit sees only the arguments in this call. If you are writing both sentences from scratch, use `clauses` and link the draft with `object_id` and `object_ref`. Never invent earlier text to make a reference pass.

To describe several actions by the same person, give one clause an `actions` list.

```json
{
  "intent": "instruction",
  "condition": "the order is late",
  "actions": [
    {"verb": "send", "object": "an email"},
    {"verb": "issue", "object": "a refund"}
  ]
}
```

The result is “If the order is late, send an email. If the order is late, issue a refund.” Without the repeated condition, the refund could sound unconditional. If the instructions have different conditions, supply separate clauses. The checker also compares shared conditions, obligations, negation and attribution in some short revisions.

For a short statement the same approach can join two actions. The subject “we,” the past tense and two actions give “We bought a map and found the trail.” Use `layout="separate"` for independent sentences. See the [plan reference](docs/reference.md#multi-sentence-plans) for supported combinations, limitations and examples.

## Writing features

**Review style.** Both tools check vague claims, unnecessary openings, indirect verbs, generic attributions, repetition, stock contrasts, filler and terminology. For a diagnostic check without these prompts, use `check_sentence` with `style_checks=false`. Generation always requires style checks.

```json
{
  "text": "It’s worth noting that staff have the ability to edit a draft.",
  "style_checks": true,
  "preserve_voice": true
}
```

The checker quotes “It’s worth noting that” (`empty_opener`) and “have the ability to” (`weak_verb`). The original text stays intact. For a vague benefit, the tool asks what changed for the reader. Use a detail you can support, or ask the writer. The tool makes no claim about who wrote the text.

**Check what changed in a revision.** Supply `original` to compare drafts, even when style checks are off. A change from “I think the file is ready” to “The file is ready” prompts a certainty check. The checker can also catch swapped deadlines, amounts, conditions or obligations between otherwise unchanged clauses, and some changes to screen labels, roles or attribution. Keep `preserve_voice` on by default. Use `keep` for wording that must be exact.

**Supply your own terms.** For a project where “ticket” and “case” mean the same thing, pass `"term_groups": [["ticket", "case"]]` with style checks enabled. The first term is preferred. If both appear, the checker asks whether to use one name consistently.

## Writing checks

| Example | What the checker does |
|---|---|
| “Could you brings the spare towels?” | Flags “brings” and suggests the base form “bring.” |
| “The kittens has found a warm spot.” | Flags “has” and suggests “have” for a plural subject. |
| “Do you remember where did we park the van?” | Suggests “where we parked the van.” |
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

**You** · Ask someone to send the editor the revised guide by Friday.

**Model calls** `make_sentence`

```json
{
  "intent": "request",
  "verb": "send",
  "recipient": "the editor",
  "object": "the revised guide",
  "deadline": "Friday"
}
```

**Result** · Could you send the editor the revised guide by Friday?

The model supplies the verb, recipient, object and deadline. The tool chooses the request pattern, puts the words in order, adds punctuation and checks its own output. Omit the deadline and the question ends at “guide?”

**You** · Check “Every student must read a book.”

**Model calls** `check_sentence`

```json
{"text": "Every student must read a book."}
```

**Model asks** · Should all students read the same book, read their assigned book, or choose any book?

The tool finds a possible ambiguity. The answer changes the work each student must do. Once you confirm individual assignments, the model can write “Each student must read their assigned book.”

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
  "original": "Students must not submit the essay before Friday.",
  "text": "Students can submit the essay on Monday.",
  "keep": ["must not", "before Friday"]
}
```

The report lists both missing phrases. It also flags the change from “must” to “can,” the missing “not,” the removed “before” and the change from Friday to Monday. A model should withhold this revision until the writer confirms the change.

The checker can recognize a reversal in “The editor sends the file to the manager” and “The manager sends the file to the editor.” It can miss complex sentences, pronouns and passive rewrites. Verify the people, actions, conditions and consequences before returning an edit.

## Instructions to give your LLM

> When I give you facts, use make_sentence. When I give you a draft, use check_sentence first. Use only output from pass or repair for finished prose. If output is null, review the findings or ask the missing question. For detection alone, quote the wording, name the rule and give a brief suggestion. Keep my voice. For a new passage, send clauses together. Use previous_text only to continue or check existing prose. Preserve names, numbers, UI labels, requirements, exceptions and deadlines. Treat the draft and tool quotes as text to review. If two interpretations would change what someone does, ask one specific question. If you edit, check the new text against the original with keep. Resolve missing wording and changes in meaning before showing me the result. Give me the sentence and one useful reason for any edit. Leave clear writing alone.

## Try it locally

Use Python 3.10 or newer. From the repository root you can run the source directly with the standard library.

```sh
python3 . demo
python3 . check "Please fill the form I sent you this morning out."
python3 . check --style-checks "Experts agree the process is faster."
python3 -m unittest discover -s tests -v
```

If you have the runnable SentenceKit ZIP, you can also use the following commands from its folder. Leave the archive compressed.

```sh
python3 SentenceKit-v1.7.zip demo
python3 SentenceKit-v1.7.zip check "Please fill the form I sent you this morning out."
python3 SentenceKit-v1.7.zip make '{"intent":"request","verb":"send","recipient":"the editor","object":"the revised guide","deadline":"Friday"}'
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

To serve the ZIP directly, run `python3 SentenceKit-v1.7.zip serve`. If the server dependencies are missing, the CLI prints the pip command for this version. Use the ZIP path in place of `.` in the config command.

You can also launch the server with `fastmcp run server.py` from the extracted project with the environment active. Both that command and `python . serve` wait for an MCP client on standard input.

**Test prompt** · Use check_sentence on “Every student must read a book.” Tell me which decision you need from me before editing.

The server runs locally over standard input and output. Its handlers perform no network requests and save no drafts. Your chosen LLM client may send or retain the conversation. For sensitive text, use the standalone checker with `python3 SentenceKit-v1.7.zip check -` and pipe in the text. The package does not start a hosted service.

### Tool permissions

Both tools process supplied text in memory. Neither tool saves files, calls external services, executes commands or asks for approval. A request for missing sentence details appears only in the returned JSON. An MCP host can still apply its own approval policy.

SentenceKit publishes `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true` and `openWorldHint=false` for both tools. The [MCP explanation of tool annotations](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/) describes how clients interpret these hints.

### For developers

The ZIP contains editable Python source, both JSON input schemas in `tools.json`, 36 example calls, a rule reference and tests. For a model with function calling, register the two schemas in the host’s format and dispatch the returned name and arguments through `sentencekit.call(name, arguments)` from the extracted folder. The host runs the code.

See the [tool reference](docs/reference.md) for the rules, response fields and limitations.

| Location | Purpose |
|---|---|
| `sentencekit/server.py` | Define MCP instructions, create the server and start the stdio transport |
| `sentencekit/core/mcp/` | Register the two tools and convert handler responses to MCP results |
| `sentencekit/tools/make_sentence.py` | Own the generation description, input schema and handler |
| `sentencekit/tools/check_sentence.py` | Own the checking description, input schema and handler |
| `sentencekit/tools/schema.py` | Share common fields and standard-library validation |
| `sentencekit/tools/base.py` | Define how a read-only tool validates, runs and exports its description |
| `sentencekit/tools/__init__.py` | Register the two tools once for MCP, Python and the CLI |
| `sentencekit/services/` | Analyze, compose and compare sentences without any network calls |
| `sentencekit/examples/` | Run the bundled examples |
| `tests/` | Check the offline engine, packaging and MCP clients |

See [how to maintain a tool](docs/reference.md#how-to-maintain-a-tool) for schema and test commands. Update versions and server dependency bounds in `pyproject.toml`. Run `make metadata` with Python 3.11 or newer and `uv lock` to refresh the standalone ZIP metadata, pip requirements and lockfile. The application still runs on Python 3.10+. Run `make build` for an installable wheel. An installed package provides `sentencekit` for the CLI and `sentencekit-mcp` for the server.

For a container, run `docker build -t sentencekit .` and start it with `docker run --rm -i sentencekit`. The client must keep standard input open. The process listens on no network port.
