# SentenceKit

SentenceKit is a MCP server that builds English sentences from facts and checks drafts for wordiness, ambiguity, and grammar errors.

## How to connect

Connect the server at `https://sentence-kit.fastmcp.app/mcp`.
You can add this via "connector" menu in Claude or plugins menu in ChatGPT.

## Why use deterministic rules?

A writing skill can ask a language model to “cut filler.” Depending on the context and how well the model follows instructions, it might shorten a polite request or turn it into a command.

SentenceKit chooses a sentence pattern from your intent, checks for missing details, and arranges the words. It checks the result just as it checks a draft. The same input, settings, and rules produce the same result.

## Research that inspired SentenceKit

**Word order.** A [study of 37 languages](https://doi.org/10.1073/pnas.1502134112) found that grammatically related words tended to appear closer together than chance would predict. An [English study](https://web.stanford.edu/~wasow/Lohse.pdf#page=6) found that verbs and particles stayed together in 97% of cases where the object had at least five words. SentenceKit flags pairs like “fill” and “out” when five or more words separate them.

**Given and new information.** In [comprehension experiments](https://www.sciencedirect.com/science/article/abs/pii/S0022537174800034), readers understood references faster when the preceding sentence supplied a clear match. SentenceKit looks back one sentence to help resolve “it” or “them.” The optional `check_flow` rule looks for shared words and can miss synonyms.

**Instructions.** [Simplified Technical English](https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf#page=87) inspired the `procedure` profile. SentenceKit flags sentences over 20 words in procedures and over 25 in everyday writing. These are adjustable editing targets.

## How scoring works

SentenceKit calculates [Flesch Reading Ease](https://doi.org/10.1037/h0057532) using estimated syllable counts.

`Reading ease = 206.835 − 1.015 × (words / sentences) − 84.6 × (syllables / words)`

Higher scores suggest easier reading. The formula can exceed 100 and ignores word order. Both sentences below have 10 words and 11 estimated syllables.

| Sentence | Reading ease | Words between “fill” and “out” | Result |
|---|---:|---:|---|
| Please fill the form I sent you this morning out. | 103.6 | 7 | `flag` |
| Please fill out the form I sent you this morning. | 103.6 | 0 | `pass` |

Dependency distance is the absolute difference between word positions. “Fill” is word 2. Moving “out” from word 10 to word 3 reduces the distance from 8 to 1. Only the first sentence triggers `verb_particle`. SentenceKit checks selected pairs by default. A total for the whole sentence requires a dependency tree supplied through `heads`.

There is no overall quality score. The rules determine which status the tool returns.

| Status | What happens |
|---|---|
| `pass` | The sentence passes the enabled checks. |
| `repair` | SentenceKit applies a supported edit and checks the result again. |
| `flag` | A finding needs review, such as an unclear reference. |
| `reject` | The plan is incomplete or incompatible, or required wording is missing. |

Only `pass` and `repair` return wording in `output`. The writer still needs to check the facts and intended meaning.

## Test locally

With Make and uv installed, run these commands from the repository root.

```sh
make install
make run-mcp-local
```

The server waits for a client over standard input and output (stdio). A quiet terminal is normal. Press Ctrl+C to stop it.

## Connecting (locally)

For automatic startup, run `make install` once, then print the client configuration.

```sh
make config
```

Add the `sentencekit` entry to your client’s `mcpServers` configuration and restart the client. It starts SentenceKit for you. Check that both tools below appear.

## Examples

### `check_sentence` tool

```json
{"text": "Could you conduct a review of the draft by Friday?"}
```

**Output** “Could you review the draft by Friday?”

The `action_verb` rule shortens “conduct a review of” to “review” and preserves the polite request and deadline. The report shows `repair`. Reading ease rises from 86.7 in `metrics` to 91.0 in `output_metrics`.

### Build an instruction with `make_sentence`

```json
{
  "intent": "instruction",
  "condition": "the screen freezes",
  "verb": "restart",
  "object": "the app"
}
```

**Output** “If the screen freezes, restart the app.”
