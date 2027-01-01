# SentenceKit v2.2.0 test results

Commit `a59b2a1` · Parent `583ae4c` · Both MCP tools retained · 346 automated tests passed

**All six missed changes now get specific warnings. The safe two-step rewrite passes.** The other 185 earlier cases kept their previous verdicts. On 56 new examples held out until the final code freeze, v2.2 caught 23 of 28 meaning changes and flagged 2 of 28 safe edits.

## Seven requested fixes

| Change under review | v2.1 | v2.2 |
|---|---|---|
| Exchange the 80-guest and 120-guest triggers for opening and closing | Generic advice to split the actions | `assignment_change` identifies both swapped triggers |
| “Exceeds $900” becomes “reaches or exceeds $900” | Pass | `comparator_change` shows both clauses. Exactly $900 now qualifies. |
| Exchange the axes of the 7 m and 4 m measurements | Pass | `dimension_change` shows the four measurement phrases |
| The seller returns a deposit previously kept on cancellation | Pass | `action_change` identifies the opposite outcome |
| Exchange the alarm states for deliveries and inspections | Pass | `state_change` shows the revised schedule |
| “Auto-Sync” loses its hyphen after “enable” | Pass | `ui_label_change` shows the exact names |
| Change “After you click ‘New Folder’, select ‘Shared’” to “Click ‘New Folder’ and then select ‘Shared’” | Flags a removed “after” and two actions | Pass. The controls and execution order are unchanged. |

The rules compare grammatical patterns, verb families, paired quantities, dimensions and explicit step order. They use no case IDs, example-specific values or sentence lookup table. The new tests vary amounts, units, controls, actors, verbs and clause order. They include safe reorders and edits that change the outcome. A supported reversal produces `sequence_change`. Literal `keep` requirements still apply.

## All 192 earlier cases

| Set | Cases | v2.1 met expectation | v2.2 met expectation |
|---|---:|---:|---:|
| Original ROS review | 48 | 40/43 | 40/43 |
| First v2.1 test set | 48 | 48/48 | 48/48 |
| Second v2.1 test set | 48 | 43/48 | 43/48 |
| v2.1 release set | 48 | 41/48 | 48/48 |
| **Total** | **192** | **172/187** | **179/187** |

The original review included five requests for optional editorial advice. They were replayed and remain open. They have no pass, flag, reject or repair target, so the scored denominator is 187. A generic style warning alone does not count as catching a changed requirement.

The eight remaining scored errors are unchanged. Two missed grammar problems involve “most default” and “FormEngine nor ROS replaces each other.” Six false positives involve a present-tense passive, a bid threshold paraphrase, a duration conversion, a membership requirement, an “unless” paraphrase and a moved quotation attribution. The Rhode Island threshold swap still triggers `event_change`, while both safe versions pass.

## New examples

Two independently drafted synthetic sets each contain four changes and four safe edits per area. Their expected outcomes were fixed before execution. The first round informed further changes. The second set stayed sealed until the release code was frozen. Use the final blind results to judge generalization.

| Set and build | Meaning changes caught | Misses | Safe edits flagged |
|---|---:|---:|---:|
| First set · v2.1 | 9/28 | 19 | 8/28 |
| First set · initial v2.2 build before refinement | 20/28 | 8 | 8/28 |
| First set · final v2.2 regression run | 27/28 | 1 | 5/28 |
| Final blind set · v2.1 | 8/28 | 20 | 5/28 |
| **Final blind set · v2.2** | **23/28** | **5** | **2/28** |

These small, balanced test sets measure specific patterns. They do not estimate how often errors occur in everyday writing.

### Final blind results by area

| Area | Changes caught | False positives |
|---|---:|---:|
| Bounds | 3/4 | 1/4 |
| Counts and triggers | 4/4 | 0/4 |
| Dimensions | 4/4 | 0/4 |
| Actions | 3/4 | 0/4 |
| States and events | 2/4 | 0/4 |
| Setting labels | 4/4 | 0/4 |
| Ordered steps | 3/4 | 1/4 |

### Five misses on the final blind set

| Original | Revision | What changed |
|---|---|---|
| The studio admits children aged 8 and up. | The studio admits children over 8. | Eight-year-olds no longer qualify. |
| Kit handed back the visitor badge. | Kit held on to the visitor badge. | Kit keeps the badge. |
| At breakfast the kettle was full. At lunch it was empty. | At lunch the kettle was full. At breakfast it was empty. | The two states traded times across sentences. |
| The guest room was available in April and booked in July. | The guest room was booked in April and available in July. | The booked month changed. |
| After clearing the search box, refresh the page. | Clear the search box after refreshing the page. | Refreshing now comes first. |

### Two false positives on the final blind set

| Original | Revision | Why it should pass |
|---|---|---|
| The printer takes paper no wider than 32 cm. | The printer takes paper up to 32 cm wide. | Both include 32 cm. |
| Before closing the window, save the draft. | Save the draft, then close the window. | Both ask the reader to save first. |

The first set still has one missed change involving a sold-out screening. Its five false positives cover a maximum deposit, a whole-number threshold, a minimum score, a metric conversion and the order of two unquoted steps. All examples, expectations and actual findings are in the ZIP.

## Verification

- The native FastMCP server exposed exactly `make_sentence` and `check_sentence`. Their input schemas and the exported tool definitions match v2.1.
- Both versions ran the 192 earlier cases, 112 new cases and 36 published examples. For every call, MCP structured output and text output matched the local Python handler.
- All 346 automated tests passed. Lint, Git checks and the offline dependency lock check passed. The included standalone README is unchanged.
- The Git bundle preserves v2.0.0, v2.1.0 and v2.2.0. The private validation folder contains ROS excerpts and sits outside the source commit. Use the Git bundle for a source-only checkout.
- See `validation/README.md` for replay commands and `validation/verdicts.json` for individual scores. The first build can be reconstructed using the included patch.

A clean result means the enabled checks found no issue. Verify consequential requirements against their source.
