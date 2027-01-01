# Maintaining SentenceKit

Use this guide when changing the code, tests or packaging. The [README](README.md) covers setup. The [tool reference](docs/reference.md) explains the public behavior.

## What you can change

Improve the existing implementation and tests without asking first. **Ask the user before adding a runtime dependency or changing an MCP tool.** This includes changing a tool’s name, arguments, defaults, output contract, registration or MCP instructions. Explain the proposed change, the evidence for it and its impact on existing users. Wait for approval before making that change. Continue independent work in the meantime.

## Start with a reproducible failure

1. Run the smallest call that shows the problem. Record the input, expected behavior, actual status, rule and evidence.
2. Identify the error. A missed change, a false positive and a warning about the wrong issue need different fixes. A style warning alone does not count as detecting a change in meaning.
3. If the expected result depends on the author’s intent, show the two wordings side by side and ask about the precise difference before encoding a test expectation.

| Original | Proposed revision |
|---|---|
| Flag an invoice if the total exceeds $900. | Flag an invoice if the total reaches or exceeds $900. |

The original excludes exactly $900. The revision includes it. SentenceKit should report that difference either way. If the task also requires choosing the correct wording, ask the user, “Should the billing system flag an invoice for exactly $900?” Ask in the development conversation. Keep prompts out of the MCP handlers.

## When to consider another approach

Start with the smallest general rule that could solve the problem. When the rule needs information SentenceKit cannot reliably infer, compare it with a suitable local alternative. Keep experiments isolated from the project’s dependencies and runtime. Keep the writing on the local machine.

| Recurring problem | Alternative to evaluate |
|---|---|
| Equivalent units or limits produce false positives | Normalize the values and compare the boundaries. Retain the original wording for evidence. |
| The same words describe different actors or actions | Try a local spaCy parser. Use its subject and object links to compare who does what in each draft. |
| A grammar error recurs across unrelated constructions | Try local LanguageTool on the same sentences and check whether it identifies the intended error. |

### Show the tradeoffs

Label the expected outcomes before running the comparison. Use the same examples, hardware and timing method for every option. Include both real failures and safe edits. Compare the complete check, including any code needed to interpret a parser’s output.

| Approach | Misses / changed cases | False positives / safe cases | Startup time | Median time per check | Installation effort |
|---|---|---|---|---|---|
| Current SentenceKit | | | | | |
| Revised rule | | | | | |
| Local alternative and version | | | | | |

Include any extra runtime, model download, disk space and setup steps. Mark unavailable measurements as untested. Show the original and proposed text for disagreements, then recommend an approach and explain the tradeoff. If the evidence is inconclusive, say which example or measurement would settle it.

## Change the shared implementation

- Keep `check_sentence` and `make_sentence` consistent across Python, CLI and MCP. Preserve their read-only behavior, input schemas and output contracts.
- Put language rules in `sentencekit/services/`. Start with `analysis.py` for shared checks, `revision.py` for comparisons and `compose.py` for generation. Keep the MCP adapter in `sentencekit/server.py` thin.
- Fix the underlying pattern. Never branch on a test ID, customer name, particular amount or complete example. Preserve exact evidence from both drafts. Keep `output` null for `flag` and `reject`.
- After approval for a schema change, edit `sentencekit/tools/` and regenerate `tools.json` with `make schema`. For version or dependency changes, edit `pyproject.toml`, update `uv.lock` and run `make metadata` with Python 3.11 or later.

## Verify the change

- Add a regression test, a different example of the same problem and a safe control. For a swapped deadline, test both exchanging deadlines and reordering intact instructions.
- Run the affected tests first. For example, run `python3 -m unittest discover -s tests -p 'test_revision_bindings.py'` for numeric bindings.
- For code changes, run `make lint` and `make test`. Use `make test-offline` to verify that the core still runs without server dependencies. Report skipped MCP tests separately.
- Keep development examples separate from blind evaluation. Once a case informs a fix, count its next run as a regression check. Report changed meanings caught, misses and safe edits flagged with their denominators.
- For a release, verify the packaged ZIP with `python3 -S path/to/archive.zip demo` and run `SENTENCEKIT_TEST_TARGET=/absolute/path/to/archive.zip make test`. Confirm that both tools are discoverable and match the Python results. Keep private examples and evaluation output separate from distributable source.
