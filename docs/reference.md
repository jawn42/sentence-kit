# SentenceKit 2.0.0 · Tool reference

## Choose a tool

| Input | Tool | What comes back |
|---|---|---|
| Facts and an intent or ordered clauses | `make_sentence` | A checked sentence or passage or an explanation of what is missing or flagged |
| Existing wording | `check_sentence` | The original text plus its check report |
| A proposed edit and an earlier draft | `check_sentence` with `original` and optionally `keep` | A report with changed markers and any missing required wording |

The same inputs give the same results. Both tools return a JSON object. Use `tools.json` or the `schema` command for the complete input contracts. Calls with invalid arguments fail with an explanation. A writing suggestion is a successful call.

## Release decisions

Both tools return `status` and `output`. A host that requires checked writing should accept only a non-null output with status `pass` or `repair`. A completed MCP call can still return a held result. Apply the same rule after combining sentences into a paragraph.

| Status | Rule | Result |
|---|---|---|
| `pass` | No findings under the supplied options | The checked wording |
| `repair` | Every eligible edit can be made, tracked markers stay unchanged and a fresh check has no blocking findings | The revised wording, the local `repairs` and `output_metrics` |
| `flag` | A finding remains, including a changed marker, possible ambiguity or exceeded length target | Null output and evidence for review |
| `reject` | An incomplete or incompatible plan, or a missing literal required by `keep` | Null output. Read `missing` and `questions` for plan problems or `missing_required` for required wording. |

The checker preserves its input in `text`. The generator uses `text` as a compatibility alias for `output`, including null. On a generation repair the original assembled sentence is in `draft`. Findings, original metrics and edit spans describe the version examined before repair. Every repair records a rule, span, original wording and replacement. For rejected plans, there may be no sentence to measure. Schema errors such as unknown keys, invalid types and unsupported enum values remain tool errors.

Automatic edits use a short list. They remove certain repeated articles, shorten “in order to” in selected positions and replace forms of “conduct a review of,” “perform an evaluation of,” “perform a check of” and “perform an inspection of” with matching verb forms. The engine skips protected text and refuses to publish a partial fix. It makes one proposal and checks it again with the same settings. Parser heads disable automatic changes because word indices might move. A separate `candidate` for particle placement is advisory. Phrase matching can miss a specialized usage. Use `keep` for any defined wording.

## Multi-sentence plans

Use exactly one of `intent` and `clauses` at the top level. A passage contains 1–16 clauses with an intent per clause. The passage may contain at most 50 sentences and 5,000 characters. Shared checking options belong at the top level. No call reads or retains an earlier conversation.

| Field | Meaning |
|---|---|
| `actions` | Two to six objects with a supported base `verb` and optional `object`, `recipient` or `complement`. Give the actor, tense or modal, polarity, conditions and deadline once on the parent. Each applies independently to every action. |
| `layout` | With actions, `auto` joins only short affirmative statements with a shared subject, simple tense and no detected scope conflict. The ceiling is the lower of 20 and the word limit. Commands, requests and qualified actions stay separate. `separate` always splits. |
| `how` | One to three ordered clauses in place of a direct object, after a verb such as “show,” “explain” or “learn.” Give each a subject, base verb and either tense or modal. Supply number when needed. |
| `object_id` | A unique local key for a named nonhuman direct object. Available inside `clauses` only. |
| `object_ref` | A prior key in place of a new object. For a single familiar item in an adjacent sentence the tool may use “it” or “them.” Otherwise it repeats the noun phrase, usually with a definite article. For two objects with the same head noun, give each a distinct description. The tool can repeat “the blue folder” or “the green folder” according to the key. Reuse can fail if the descriptions overlap, a key is unknown or a prerequisite is missing. |
| `main_point`, `expected_action`, `known_terms`, `check_flow` | Optional checks on the assembled text, as in the checker. A word overlap check may miss synonyms. The tool keeps the supplied fact order. |

```json
{
  "intent": "invitation",
  "verb": "show",
  "previous_text": "The reviewers are ready.",
  "recipient": "them",
  "how": [
    {"subject": "the pump", "number": "singular", "verb": "work", "tense": "present"},
    {"subject": "we", "verb": "test", "tense": "present", "object": "it"}
  ]
}
```

This produces “Let’s show them how the pump works and how we test it.” Without the preceding sentence, the tool asks who “them” refers to. You can also name the reviewers directly in `recipient`.

The `plan` array maps clauses to one-based sentence numbers. It records the actor when available, the group layout and whether a reference became a noun or pronoun. Missing fields use zero-based JSON paths such as `clauses[1].actions[0].object`. Schema violations are argument errors. Incompatible grammatical choices produce a rejection. The tool does not infer that a requested or conditional action happened.

Only group actions if every modifier applies to each one. A prohibition on doing two things together differs from separate prohibitions. Express a joint restriction explicitly. The tool never automatically splits free text on “and.” If a fragment contains extra information, review how it attaches. The engine checks for some familiar pitfalls and cannot prove that all references, clauses or facts are sound.

## Compose one sentence

Use plain fragments without final punctuation. Supply articles and choose the intended verb form. Omit unused keys. A verb may include auxiliaries or a particle. The composer supports a small list of separable verbs, so “fill out” plus “it” gives “fill it out.”

| Intent | Subject | Verb form | Example output |
|---|---|---|---|
| `statement` | Required | Inflected or base with tense or modal | We reviewed the form. |
| `request` | Omit | Base | Could you review the form? |
| `instruction` | Omit | Base | Review the form. |
| `recommendation` | Required | Base | I recommend that we review the form. |
| `uncertainty` | Required | Inflected or base with tense or modal | I think we reviewed the form. |
| `explanation` | Inside the supplied clauses | Supply a statement and a reason | The train stopped because the signal was red. |
| `permission` | Omit | Base | Can I share the photos? |
| `invitation` | Omit | Base | Let’s take a walk. |
| `appreciation` | Omit | Omit all other fields | Thanks! |
| `purpose` | Required | Use “help” with tense or modal, recipient and base action | The map will help us find the lake. |

### Plan fields

- For a statement or uncertainty, use a base verb with **one** of `tense` (present or past) or `modal` (can, could, may, might, must, should, will or would). A noun subject needs `number` (singular or plural) for present tense and the past of “be.” Common pronouns supply agreement. Use the base verb for requests, instructions and recommendations.
- The `aspect` of a base verb defaults to `simple`. Choose `progressive`, `perfect` or `perfect_progressive` for forms such as “is writing,” “has written” and “has been writing.” The first auxiliary carries agreement. The past progressive with a noun subject needs number.
- Set `necessity=true` with simple present or past for “has to,” “have to” or “had to.” Negated necessity means the action is optional. Use a negated “must” to prohibit it.
- Use `intro` for a short opening such as “Right now.” Use `adverb` for an affirmative frequency or focus word such as “often” or “still.” Set `polite=true` to add “please” to requests and instructions.
- Prefer a bare `condition`. The equivalent `qualification="if it rains"` becomes `condition="it rains"` before grouping actions or checking references. Do not combine `qualification` with `condition` or `relation`.
- The optional `purpose` field adds “to” plus a base action to the end of a sentence. The distinct `purpose` intent builds a new sentence about what something helps someone do.
- Setting `negative`, `necessity`, `polite` or `contract` to false has the same effect as omitting it. This applies only to clause switches. Generation still requires style checks.
- Set `negative` for negation. Optionally set `contract` to request a supported negative contraction such as “didn't.” Explicit negative “may” needs clarification. A negative action combined with a deadline needs a clearer scope. The tool withholds these plans.
- With no inflection features, use the earlier verb phrase format. The tools check selected patterns, including familiar direct objects, subject agreement and incomplete connectors. There is no general English parser. A supplied phrase can contain errors that the checks miss.
- Set `relation` to `because`, `but` or `so` to require a `reason`, `contrast` or `consequence`. With `intent="explanation"`, supply a `statement` and a `reason` as bare clauses. The connector is always “because.”
- For conditions, set `relation` to `if`, `only_if`, `unless`, `when`, `once`, `before` or `after`. Supply a bare `condition`. A condition without a relation uses “if.” A necessary condition follows the action with “only if.” For clarity the tool declines to combine this form with negation, a deadline or a second relation. Other condition clauses precede the main clause.
- Keep a noun phrase in `object` and a bare indirect object in `recipient`. For supported transfers such as “send” and “give,” the generator can place a pronoun object before a recipient, as in “Send it to the editor.”

```sh
python3 . make '{"intent":"explanation","statement":"The train stopped","relation":"because"}'
python3 . make '{"intent":"statement","subject":"we","verb":"ship","object":"the update","modal":"may","condition":"the tests pass","relation":"only_if"}'
```

| Pattern | Values for a statement | Result |
|---|---|---|
| Subject + verb | I / agree | I agree. |
| Subject + verb + object | I / reviewed / the document | I reviewed the document. |
| Subject + verb + complement | The instructions / are / confusing | The instructions are confusing. |
| Subject + verb + recipient + object | I / sent / the editor / the document | I sent the editor the document. |
| Subject + verb + object + complement | We / found / the instructions / confusing | We found the instructions confusing. |

For a transfer verb, a `recipient` goes with an `object` or a supported `how` clause and excludes a `complement`. With a pronoun object, the engine uses the supported verb to choose “to” or “for.” With the draft named in the previous sentence, `verb="sent"`, `object="it"` and `recipient="the editor"` place “it” before “to the editor.” For a phrase outside the supported patterns, you can supply `complement="to the editor"` yourself and omit `recipient`.

The planner checks what a familiar verb needs, including a particle supplied separately. For “fill in,” specify `object="the form"` or a phrase such as `complement="for the teacher"`. For “move on” and “carry on,” a complement such as “to the next item” or “with the rehearsal” supplies context. A short phrase may be natural in conversation even when the planner asks for detail. The planner also checks selected locations, prepositions and recipient roles. It does not infer missing facts.

A `deadline` follows the predicate. A bare date gets “by.” Use “before Friday” or “within two days” to preserve the actual restriction. The planner validates supported dates, times and durations. It asks for a clearer deadline for “soon” or an impossible date such as February 30. Choose at most one final relationship.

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
| Start with familiar information | `known_terms` checks the first five words for the start of a familiar term. Optional `check_flow` compares the full text of adjacent sentences. | Flow observations are advisory. Vocabulary alone cannot establish how ideas relate. |
| Remove ambiguous references | `reference` and `assignment_scope` prompt a question. | A reader may have context the tool lacks. |
| Remove extra words | `wordiness` suggests shorter phrases. | Preserve intentional politeness, emphasis and precise terms. |
| Clarify the next action | `expected_action` checks for a phrase anywhere. `response` identifies some open-ended requests. | A conversation may deliberately invite open-ended replies. |

`main_point`, `known_terms` and `expected_action` compare consecutive words ignoring case and punctuation between words. The default check skips these context tests unless you supply the relevant inputs. Both tools accept these fields, `previous_text` and `check_flow`. Only the checker accepts `include_tokens` and `heads`.

### Optional flow observations

With `check_flow=true`, either tool can report a possible topic shift in `observations`. The default is off. Missing `observations` means there are no notes. Turning the option on leaves `findings`, `status`, repairs and `output` unchanged.

For example, “The bakery sells bread. The museum sells postcards.” passes with a flow observation. A shared verb alone gives little evidence of a shared topic. “I sent a form and a letter. It needs a signature.” still gets a blocking `reference` finding. The same ambiguity gets no additional flow note.

The check first looks for signs of a new noun subject, such as an article followed by a noun or a noun followed by a familiar verb. It then compares possible topic words across the full sentences, including common regular plurals and terms grouped in `term_groups`. A glossary can link two sentences while a separate terminology check still asks for consistent wording. Recognized references, explicit object links and steps in a shared action group already provide context. The check skips line breaks, single-word sentences, some commands and requests, and some sentences that use pronouns. A possible pronoun link can silence a flow note without resolving a reference. It compares sentences inside the supplied passage only.

Related words such as “guitar” and “strings” can trigger an unnecessary note. Two different senses of the same word can hide a topic change. Review a note in context before changing the text.

## Style review

Both profiles include style review by default. For a limited diagnostic, use `check --no-style-checks` or pass `style_checks=false` to the checker. A pass then covers only the enabled checks. Generation rejects disabled style checks. The original writing checks run first. Style findings have `kind="review"` and include a sentence number, exact quote, span and suggestion. Most require a judgment call. The repair list above specifies the limited exceptions. Each sentence gets at most one phrase prompt per style rule.

| Rule | Evidence | What to check |
|---|---|---|
| `empty_opener` | “It’s worth noting that” | Does a reader need the setup? |
| `weak_verb` | “perform an evaluation of” | Can “evaluate” express the same action? Preserve tense and obligations. |
| `inflated_language` | “robust solution” | What can the reader do now? Look for a specific example in the supplied text. |
| `vague_attribution` | “Experts agree” | Can you identify the source? A nearby URL, bracketed citation or author and year can suppress this prompt. The checker cannot validate evidence. |
| `empty_analysis` | “underscoring our commitment to” | Does this add a practical consequence? |
| `terminology_drift` | Multiple names for one concept | Confirm they mean the same thing before standardizing. |
| `indirect_request` | A vague handoff or a request inside an extended expression of gratitude | Name the task when context is missing. Keep appropriate politeness. |
| `canned_transition` | “Without further ado,” | Does the phrase serve the reader? |
| `rhetorical_contrast` | A repeated subject with an emphatic “not just” comparison | Do both halves add information? |
| `stacked_filler` | “basically just” | Is some wording redundant? |
| `stacked_hedges` | “might possibly” | Keep the intended level of uncertainty. |
| `repeated_opening` | Three consecutive short sentences with a matching opening | Is the rhythm useful? Lists and technical patterns have exclusions. |

The style checks skip quoted phrases, inline code, URLs, block quotes and `keep` matches. They leave everyday modifiers like “just” alone. `preserve_voice` defaults to true. Setting it to false includes some personal introductions such as “I wanted to let you know that” in the style review and turns off the separate uncertainty comparison. It never disables checks on requirements, UI labels or roles.

Use `term_groups` with `style_checks=true` to provide up to 20 groups of 2–8 terms each. A term can have up to 100 characters. Put the preferred name first. Do not repeat a term across groups. Matching ignores case and repeated whitespace. A group triggers a review only when the passage uses two or more of its names. Without a glossary, the everyday profile checks one narrow pattern. Three adjacent sentences use the same recognized verb with three different software nouns as subjects. The procedure profile skips this fallback so parallel steps can repeat freely.

```json
{
  "text": "Open the support ticket. Check the case number.",
  "style_checks": true,
  "term_groups": [["support ticket", "case"]],
  "profile": "procedure"
}
```

## Check a proposed revision

Supply `original` to compare an earlier draft with `text` or with the output of `make_sentence`. Revision prompts are independent of `style_checks`. `changed_markers` records what was added and removed. `keep` still enforces explicit wording separately.

| Finding | Marker | Scope |
|---|---|---|
| `revision` | `numbers`, `time_words`, `modals`, `negation`, `limits` | Compare the frequency of selected expressions in each draft. |
| `uncertainty_change` | `uncertainty` | With `preserve_voice=true`, compare phrases such as “I think,” “probably” and “we believe.” A change may be deliberate. |
| `ui_label_change` | `ui_labels` | Recognize quoted labels after UI actions such as “selects,” “enabling,” and “turned off,” or near control names like “button.” Ignore negation and numbers inside a recognized label when comparing the surrounding sentence. Compare case, ignoring surrounding quotation marks and trailing commas or periods. Use `keep` for unquoted labels and exact punctuation. |
| `role_change` | `roles` | Match short active statements by action and item. Check for a one-to-one substitution of a known role or short name, including a reversed sender and recipient. |
| `condition_change` | `conditions` | Compare connectors such as “if” and “unless” and the wording of conditions on supported pairs of actions. |
| `attribution_change` | `attribution` | Compare short source credits and exact URLs. |
| `assignment_change` | `assignments` | Look for swapped conditions, deadlines, obligations, negations, counts, amounts or percentages in matching clauses. |
| `sequence_change` | `sequence` | Check whether two explicit UI actions changed order or traded targets. |
| `dimension_change` | `dimensions` | Check the axis of a measurement. For example, a width may have become a depth while keeping the same value and unit. |
| `unit_change` | `units` | Compare values with their units and qualifiers. “5 business days” and “5 days” differ. |
| `comparator_change` | `comparators` | Check the direction and inclusiveness of a limit. “Below 12” excludes 12. “At or below 12” includes it. A compound comparison can include equality in either order. |
| `basis_change` | `bases` | Check what a measurement applies to, such as 20% of the invoice versus 20% of the deposit. |
| `event_change` | `events` | Compare when an amount applies, including a leading time phrase or an explicit total. |
| `logic_change` | `logic` | Compare “and” with “or” between matched conditions or explicitly requested items. |
| `action_change` | `actions` | Check known opposites such as “retain” and “refund” in matched instructions. For transfers, compare the actor, item and other party before warning about a reversal. |
| `state_change` | `states` | Check known opposite states such as “resolved” and “unresolved” in a matched condition or instruction. In a schedule, keep each state with its event even when two clauses share a subject. |
| `scope_change` | `scope` | Check for a lost condition, obligation, actor, negation or source after two linked predicates are split. |
| `scope_ambiguity` | `scope_ambiguity` | The same condition moved from before two actions to after them, or vice versa. Check whether both actions depend on it. |

For example, try this call to `check_sentence`.

```json
{
  "original": "Pay 20% before delivery. Pay 80% after inspection.",
  "text": "Pay 80% before delivery. Pay 20% after inspection.",
  "keep": ["20%", "80%", "before delivery", "after inspection"]
}
```

All four phrases remain. The payment amounts have exchanged places, so the tool returns `flag`, withholds `output` and shows both pairs of excerpts in `changed_markers`. Reversing the order of both complete sentences keeps the original payment schedule and passes.

For two explicit UI steps with quoted labels or short recognizable targets, the checker compares the order in which the reader performs them. “Before selecting ‘Send’, open ‘Preview’” has the same order as “Open ‘Preview’ and then select ‘Send’.” In that case the revision check skips the generic suggestion to split the steps. Checking a standalone instruction still uses the normal writing rules. An added condition, deadline, negation or third step prevents this exemption. For unquoted names or unusual controls, include exact strings in the required phrases. A change to a required phrase still fails the literal `keep` check.

These rules compare explicit phrases. They recognize some equivalent wordings, such as “at least $60” and “$60 or more,” and normalize isolated numeric ranges such as 20-40 and 20–40. They do not convert units or resolve every paraphrase. A comparison can miss a changed condition when the action and its object also change, or when a sentence mixes “and” with “or.” A clean result means only that the enabled checks found no issue. Review policy changes against the source.

The scope comparison recognizes short, matched predicates with familiar verbs. It can accept repeated conditions that preserve the actions they govern. It avoids inferring the scope of a trailing condition, quoted language, positive alternatives and some nested or repeated actions. Other checks can still flag these. When a subject and action cannot be aligned, “have to” becoming “has to” can produce a warning even after an agreement correction.

Number checks include simple English cardinals through 99. Unqualified “one” is often a pronoun and usually skipped. A narrowly matched active and passive pair can distinguish the agent in “by the driver” from a deadline. The checker also flags some sender and recipient reversals with the same transfer verb and item.

The general assignment comparison needs two or more uniquely matched clauses up to 180 characters each. A separate measurement check also compares the bound, basis and event when two rules share the same amount. It can use quoted UI labels to distinguish actions. Repeated or heavily rewritten clauses, complex conditions and reported speech can defeat alignment. An added modal such as “could” may reflect a polite request. Treat a changed marker as a review prompt.

The role check skips many pronouns, passive constructions, long or complex sentences, and rewrites that change the verb or object. It can miss omitted participants. Always check the facts and whether a condition still applies to the same action.

## Grammar, requests and context

The tool checks short, recognizable patterns. `circular_reason` catches a reason that restates a claim. `vague_reason`, `vague_task` and `vague_benefit` prompt for missing detail. `negation_scope` asks whether a negative applies to the action or to the reason that follows “because.” This can flag a sentence that the reader already understands. No rule verifies intent or truth.

The `repeated_opening_word` check asks about repeated opening words such as “please please.” It leaves emphasis to the writer. The `comma_splice` check covers a short complete statement joined to a likely command by a comma. Agreement checks include simple plural subjects separated from the verb by a short prepositional phrase.

| Rule | When it prompts review | When it stays quiet |
|---|---|---|
| `indirect_question` | A short embedded question uses direct question order after a cue such as “do you know” or “tell me.” The checker can use a known past or present form after removing “did” or “does.” | Direct questions, subject questions and many ambiguous boundaries between subjects and verbs. |
| `modal_verb_form` | A question starts with a modal, a pronoun and a known verb in the wrong form, such as “Can she tries again?” | Base forms, unfamiliar verbs and some ambiguous nouns. |
| `subject_verb_agreement` | An opening pronoun conflicts with its verb, a plural noun takes a singular auxiliary, the verb disagrees with “one of,” “each of” or “both of,” or a later verb disagrees with a shared subject. | Many ambiguous nouns such as “news” and “series,” names and unfamiliar constructions. |
| `verb_complement` | A recognizable action after “let” or “make” plus a pronoun needs a base verb. “Ask” and “allow” can require “to” before that verb. “Avoid” can require an -ing form. | Unknown actions, many noun objects, passives, or ambiguous readings such as “made them drinks.” |
| `response` | A reader gets an open-ended request or a handoff leaves the reviewer unclear. | Writer offers, third-party statements and many requests that specify an output. |
| `reference` | A selected pronoun lacks an identifiable topic or several items could fit. | A recognized singular or plural item in the preceding sentence fits “it,” “they” or “them.” |

The `unfinished_clause` prompt catches some trailing connectors. The `duplicate_word` prompt looks for repeated articles. The grammar checks use a limited vocabulary and local sentence structures. They preserve the case of words in suggested clauses. They do not check capitalization, infer an entire dependency tree or establish what the writer meant.

These checks prompt review and leave the grammar decision to the writer. The checker masks quoted text, code, URLs and required wording once per draft. It keeps the original character offsets for evidence. After a repair, it checks the new text separately.

### How grammar checks work

Both tools build a shared view of each sentence from the original word offsets. Short noun phrases, likely number, clause boundaries and coordinated actions provide evidence for the checks. In “One of the cameras needs a tripod,” the singular “one” governs “needs.” In “The clerk counts the bills and closes the drawer,” both verbs share “the clerk.” A new subject, a relative clause or a modal can break this pattern.

The same verb tables support generation and review. Some words have several grammatical readings. The checker can leave an unknown form alone or give nonblocking advice when the wording suggests an action. For example, “We asked the driver wait outside” can produce a suggestion to use “to wait.” These observations are independent of the optional flow check. Neither tool applies these suggestions automatically.

### When two phrases could fit

“I put the red bowl beside the green bowl. It had a chip.” gets a `reference` finding on “It.” The `candidates` array lists the two descriptions. In “I compared the small bowl with the large one,” the checker can expand “the large one” to “the large bowl” for the question. It never chooses a bowl for the writer.

An opening “he” or “she” can refer to either participant in the preceding sentence. Two recognized roles such as “the editor” and “the manager” can trigger a finding. If a short interaction suggests two participants but one noun is unfamiliar, the checker gives a nonblocking `reference` observation. This advice is independent of `check_flow`. Places and organizations can prompt an unnecessary observation. The checker does not infer gender.

These checks consider the current sentence and its immediate predecessor. They can ask which item “it” describes in “We compared the large box with the small one and packed it.” A different noun, multiple clauses, or a meaning that relies on context can still lead to a miss or an unnecessary question. A matching rule can prompt review even when the wider context is clear. Both tools apply the same checks. Grammar suggestions and competing references require judgment and never trigger an automatic rewrite.

### Supply context for excerpts

For a new passage, send one ordered `clauses` array and link repeated items with `object_id` and `object_ref`. To continue or check existing writing, either tool accepts optional `previous_text` at the top level (up to 5,000 characters). Supply only real preceding text. The last sentence can resolve a reference in the first target sentence. Inside the passage, each sentence supplies context for the next. No context persists across calls.

`previous_text` stays outside the output, counts, offsets, required phrases and revision checks. Use `original` to compare versions of the same wording.

```sh
python3 SentenceKit-v2.0.zip check "It is ready." --previous-text "I uploaded the file."
```

A likely match appears in `likely_references` with the pronoun, likely antecedent, 1-based target sentence, source field and 1-based source sentence. When the checker recognizes a link, it skips the related reference and flow prompts. It prefers the direct object in phrases such as “I made a guide for the form.” A coordinated list of separate items keeps the reference warning. The inferred link may be wrong, so check the writer’s intent.

## Read a report

- `text` holds the released sentence for generation, or the exact submitted draft for checking. Use the release decisions above to read held and repaired results.
- `metrics` contains word and sentence counts, estimated syllables and estimated Flesch Reading Ease. The formula is `206.835 − 1.015 × words/sentences − 84.6 × syllables/words`. A vowel-group heuristic estimates syllables. Names, numbers and acronyms can distort the value.
- `sentences` uses 1-based sentence numbers. A likely link gives the actual pair of words, their 1-based positions, the absolute distance and the number of intervening words. The identified relationship is a heuristic. Positions are measured.
- `findings` has three kinds. A `constraint` means an explicit required phrase is missing. A `measurement` reports a threshold crossing. A `review` invites judgment. For a local finding, `span` is a zero-based, end-exclusive pair of Unicode code point offsets into the original text under analysis. For a repaired generation, use `draft`. The corresponding `quote` is the exact excerpt. A `candidate` offers a possible particle move for a simple span. Review and recheck it before use.
- Each item in `observations` has a rule, suggestion, 1-based `sentence` number, quote and span. For a reference within the same sentence, `source_sentence` equals `sentence`. For advice based on the preceding sentence, `previous_sentence` identifies that sentence. Reference advice also identifies the field in `source`. For a repair these offsets index the rechecked `output`. For other results they refer to the analyzed text. Observations do not count against the findings limit.
- `missing_required` appears when you supply `keep`. Phrases are case-sensitive and matched at word boundaries. Include the complete phrase, including “not” or an exception, if its exact wording matters.
- `changed_markers` appears when you supply `original`. Each changed category lists `removed` and `added` values. See “Check a proposed revision” for the categories. It can flag harmless changes such as a new use of “by.” An empty difference does not demonstrate equivalent meaning.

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
python3 -m sentencekit.examples.replay
python3 -m unittest discover -s tests -v
python3 . check-json '{"text":"Click Submit if the totals match.","profile":"procedure"}'
```

Follow the [local setup](../README.md#connect-a-local-mcp-client) to include the server tests. The native FastMCP client exercises the example calls in memory. The MCP Python SDK client starts a stdio subprocess, negotiates the protocol, discovers the tools, checks both return formats, rejects invalid inputs and verifies that the next valid call succeeds.

The standalone FastMCP instance lives at `sentencekit.server.mcp`. The root `server.py` exposes it for the FastMCP CLI. The `SentenceTool` adapter uses the same explicit schemas as `tools.json`. It returns `ToolResult` with structured data and a text representation. The CLI loads the adapter only when you run `serve`.

For another function-calling host, the adapter can be as small as this.

```python
import json
from sentencekit import call
from sentencekit.tools import SAFE_TOOLS

functions = []
for tool in SAFE_TOOLS.values():
    spec = tool.describe()
    functions.append({"name": spec["name"], "description": spec["description"],
                      "parameters": spec["inputSchema"]})

def handle_tool(name, arguments_json):
    return call(name, json.loads(arguments_json))
```

### How to maintain a tool

The registered instances in `sentencekit.tools.SAFE_TOOLS` supply descriptions, schemas and execution for all three interfaces. The Python convenience functions use those same instances. The MCP adapter adds protocol annotations, and the CLI reads its profile choices and defaults from the checker schema.

1. Edit `sentencekit/tools/check_sentence.py` or `sentencekit/tools/make_sentence.py` to change a tool’s description, arguments or handler. Put fields that both tools need in `sentencekit/tools/schema.py`. The offline validator supports a subset of JSON Schema. Extend it and its tests when introducing a new schema feature.
2. Put language logic under `sentencekit/services/`. For example, change inflection in `inflection.py`, passage planning in `passage.py` and revision checks in `revision.py`.
3. Run `make schema` to refresh the generated `tools.json`. Use `SAFE_TOOLS[name].describe()` for a copy of one definition and `SAFE_TOOLS[name].validate(arguments)` to check inputs without executing the tool. Edit MCP instructions in `sentencekit/server.py`. The offline entry points work without importing that module.
4. Run `make lint` and `make test`. Use `make test-offline` for the standard-library suite. The tests compare discovery, schemas, example outputs and validation across clients.

### Read-only registration

`SafeTool.invoke()` validates the arguments before calling the implementation. A subclass can extend validation for relationships between fields. The registry accepts only explicit `SafeTool` instances and refuses duplicate names. The MCP adapter marks each registered tool as read-only, non-destructive, idempotent and closed-world. Neither tool sends an MCP request for user input.

The base class describes an implementation contract. It cannot prevent arbitrary Python code from causing side effects. Review any new implementation for file writes, network calls, subprocesses, prompts and changes to caller data before registration. Keep actions with side effects outside this registry. The host decides whether to request confirmation.
