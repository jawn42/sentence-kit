# SentenceKit 1.2 · Tool reference

## Choose a tool

| Input | Tool | What comes back |
|---|---|---|
| Facts and an intent | `make_sentence` | One assembled sentence plus its check report |
| Existing wording | `check_sentence` | The original text plus its check report |
| A proposed edit and an earlier draft | `check_sentence` with `original` and optionally `keep` | A report with changed markers and any missing required wording |

The same inputs give the same results. Both tools return a JSON object. Use `tools.json` or the `schema` command for the complete input contracts. Calls with invalid arguments fail with an explanation. A writing suggestion is a successful call.

## Compose one sentence

Use plain fragments without final punctuation. Supply the articles, correct tense and agreement. Omit unused keys. A verb may include auxiliaries or a particle. The composer supports a small list of separable verbs, so “fill out” plus “it” gives “fill it out.”

| Intent | Subject | Verb form | Example output |
|---|---|---|---|
| `statement` | Required | Inflected | We reviewed the form. |
| `request` | Omit | Base | Could you review the form? |
| `instruction` | Omit | Base | Review the form. |
| `recommendation` | Required | Base | I recommend that we review the form. |
| `uncertainty` | Required | Inflected | I think we reviewed the form. |

| Pattern | Values for a statement | Result |
|---|---|---|
| Subject + verb | I / agree | I agree. |
| Subject + verb + object | I / reviewed / the document | I reviewed the document. |
| Subject + verb + complement | The instructions / are / confusing | The instructions are confusing. |
| Subject + verb + recipient + object | I / sent / Adrian / the document | I sent Adrian the document. |
| Subject + verb + object + complement | We / found / the instructions / confusing | We found the instructions confusing. |

A `recipient` requires an `object` and excludes a `complement`. For “Send it to Adrian,” use `object="it"` and `complement="to Adrian"`. Verbs must accept the pattern you choose. The engine does not know every verb's grammatical requirements.

An optional `condition` precedes the main clause. A `deadline` follows the predicate. A bare date gets “by.” You can supply “before Friday” or “within two days” to preserve the actual restriction. Choose at most one final relationship.

| Field | Supplied fragment | Output with the main clause |
|---|---|---|
| `condition` | the form is complete | If the form is complete, click Submit. |
| `reason` | the total changed | We reopened the form because the total changed. |
| `contrast` | the total stayed the same | We reopened the form, but the total stayed the same. |
| `consequence` | you can edit the total | We reopened the form, so you can edit the total. |

## Check writing

All thresholds are editing preferences. A short sentence such as “I agree.” gets no length warning. The procedure profile is an aid to writing steps. It does not certify compliance with a controlled language standard.

| Writing habit | How to use the checker | What still needs judgment |
|---|---|---|
| Put the point first | Supply `main_point` to look for a phrase in the first sentence. | Another phrase can express the same purpose. |
| Keep to one idea | Look for `multiple_actions` and `several_clauses`. | Two actions may need to happen together. |
| Keep related words close | Review `likely_links`. A subject separated from its finite verb by more than `max_gap` words can trigger a prompt. The default is 5. A recognized verb and particle separated by 5 or more words can also trigger a prompt. | Grammar and emphasis can justify the gap. |
| Use action verbs | Review `action_verb` for phrases such as “conduct a review of.” | Pick the correct tense and preserve defined terms. |
| Manage length | `everyday` flags over 25 words. `procedure` flags over 20 and checks some conditions and commands. Set `max_words` to override either. | A necessary qualifier may belong in the same sentence. |
| Connect ideas | Use a named connector in `make_sentence`. | The writer decides whether the relationship is cause, contrast, consequence or condition. |
| Start with familiar information | `known_terms` checks the first five words for the start of a familiar term. `check_flow=true` compares up to five content words on each side of a sentence break. | Repetition is a weak signal. Synonyms can be missed. “This,” “that,” “these” and “those” at the start count as possible links. |
| Remove ambiguous references | `reference` and `assignment_scope` prompt a question. | A reader may have context the tool lacks. |
| Remove extra words | `wordiness` suggests shorter phrases. | Preserve intentional politeness, emphasis and precise terms. |
| Clarify the next action | `expected_action` checks for a phrase anywhere. `response` identifies some open-ended requests. | A conversation may deliberately invite open-ended replies. |

`main_point`, `known_terms` and `expected_action` compare consecutive words ignoring case and punctuation between words. The default check skips these context tests unless you supply the relevant inputs. Only the checker accepts these three fields, `previous_text`, `check_flow`, `include_tokens` and `heads`.

## Grammar, requests and context in 1.1

| Rule | When it prompts review | When it stays quiet |
|---|---|---|
| `indirect_question` | A short embedded question uses direct question order after a cue such as “do you know” or “tell me.” The checker suggests the reordered clause. | Direct questions, subject questions and many quoted or ambiguous forms. |
| `subject_verb_agreement` | A likely singular subject has a singular first verb and a second predicate starting with “have,” “are” or “do.” | Plural subjects, modal verbs, explicit changes of subject and unfamiliar constructions. |
| `response` | A reader gets an open-ended request or a handoff leaves the reviewer unclear. | Writer offers, third-party statements and many requests that specify an output. |
| `reference` | A selected pronoun lacks an identifiable topic or several items could fit. | A recognized singular or plural item in the preceding sentence fits “it,” “they” or “them.” |

The grammar checks use a limited vocabulary and local sentence structures. They preserve the case of words in suggested clauses. They do not check capitalization, infer an entire dependency tree or establish what the writer meant.

### Supply context for excerpts

For `check_sentence`, pass `previous_text` with up to 5,000 characters. The checker uses only its last sentence to interpret a pronoun in the first sentence of `text`. Inside a passage, the preceding sentence in `text` takes over. No context persists across calls. `previous_text` never counts toward the target's word count, offsets, required phrases or revision checks.

```sh
python3 SentenceKit-Repo.zip check "It is ready." --previous-text "I uploaded the file."
```

A likely match appears in `likely_references` with the pronoun, likely antecedent, 1-based target sentence, source field and 1-based source sentence. When the checker recognizes a link, it skips the related reference and flow prompts. It prefers the direct object in phrases such as “I made a guide for the form.” A coordinated list of separate items keeps the reference warning. The inferred link may be wrong, so check the writer’s intent.

## Read a report

- `text` holds the assembled sentence or the exact submitted draft.
- `metrics` contains word and sentence counts, estimated syllables and estimated Flesch Reading Ease. The formula is `206.835 − 1.015 × words/sentences − 84.6 × syllables/words`. A vowel-group heuristic estimates syllables. Names, numbers and acronyms can distort the value.
- `sentences` uses 1-based sentence numbers. A likely link gives the actual pair of words, their 1-based positions, the absolute distance and the number of intervening words. The identified relationship is a heuristic. Positions are measured.
- `findings` has three kinds. A `constraint` means an explicit required phrase is missing. A `measurement` reports a threshold crossing. A `review` invites judgment. For a local finding, `span` is a zero-based, end-exclusive pair of Unicode code point offsets into `text`. The corresponding `quote` is the exact excerpt. A `candidate` offers a possible particle move for a simple span. Review and recheck it before use.
- `missing_required` appears when you supply `keep`. Phrases are case-sensitive and matched at word boundaries. Include the complete phrase, including “not” or an exception, if its exact wording matters.
- `changed_markers` appears when you supply `original`. It compares counts of selected numeric strings, time words, modals, negatives and limiting words. It can miss paraphrases, names and changes in order or scope. It can also flag harmless changes such as a new use of “by.” An empty difference does not demonstrate equivalent meaning.

The checker handles short English passages up to 5,000 characters and 50 sentences. Line breaks separate steps. Contractions, hyphenated terms and common version numbers generally count as one word. The report includes at most 40 findings and reports any extra count in `omitted_findings`. With long passages, check individual paragraphs to see the rest.

## Dependency distance

For a single sentence, request `include_tokens=true` to see the word sequence. Only supply `heads` if a parser or a human has assigned each of those exact words a head. Align tokenization first. Do not copy indices from a parser that counts punctuation or splits words differently.

```json
{"text": "We reviewed the form.", "heads": [2, 0, 4, 2]}
```

The head of “We” is word 2, “reviewed.” Word 2 is the root. “The” depends on word 4, “form,” which depends on word 2. The three distances are 1, 1 and 2. The total is 4 and the mean is 4/3. For each non-root word at position i the tool adds `abs(i − heads[i−1])`. It rejects invalid indices, cycles and multiple roots. This validates the shape of the tree. The caller is responsible for linguistic accuracy.

Without supplied heads, no whole-tree total is reported. Selected English patterns run locally with a limited verb list. They cannot fully parse English, infer intention, verify facts, assess tone or certify clarity.

## Run or extend the code

Extract the ZIP into a folder and run from that folder. These commands work with only the standard library. The MCP tests skip when FastMCP or the MCP Python SDK is absent.

```sh
python3 -m examples.replay
python3 -m unittest discover -s tests -v
python3 . check-json '{"text":"Click Submit if the totals match.","profile":"procedure"}'
```

Install `requirements.txt` and rerun the tests with that interpreter to include the server. The native FastMCP client exercises the example calls in memory. The MCP Python SDK client starts a stdio subprocess, negotiates the protocol, discovers the tools, checks both return formats, rejects invalid inputs and verifies that the next valid call succeeds.

The standalone FastMCP instance lives at `sentencekit.server.mcp`. The root `server.py` exposes it for the FastMCP CLI. The `SentenceTool` adapter uses the same explicit schemas as `tools.json`. It returns `ToolResult` with structured data and a text representation. The CLI loads the adapter only when you run `serve`.

For another function-calling host, the adapter can be as small as this.

```python
import json
from sentencekit import call
from sentencekit.contracts import TOOLS, INSTRUCTIONS

# Provide INSTRUCTIONS as guidance and format these definitions for your host.
functions = [
    {"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}
    for t in TOOLS.values()
]

def handle_tool(name, arguments_json):
    return call(name, json.loads(arguments_json))
```

The registry accepts only the two tool names. The host should report input errors to the model for correction. Code lives in `sentencekit/`. Change wording and distance checks in `rules.py` or `syntax.py`, grammar in `grammar.py` and `agreement.py`, request and pronoun checks in `requests.py` and `references.py`, templates in `compose.py`, and interfaces in `contracts.py`. After changing a contract, refresh the export with `python3 . schema > tools.json` and run the tests.
