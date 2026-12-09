| task | pass v0 | pass base | turns v0 | turns base | calls v0 | calls base | errors v0 | errors base | writes v0 | writes base |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | PASS | PASS | 2 | 3 | 1 | 3 | 0 | 1 | 0 | 0 |
| R2 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| R3 | PASS | PASS | 2 | 2 | 1 | 2 | 0 | 1 | 0 | 0 |
| R4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| R5 | PASS | PASS | 2 | 3 | 2 | 3 | 0 | 0 | 0 | 0 |
| R6 | PASS | PASS | 3 | 3 | 2 | 2 | 0 | 0 | 0 | 0 |
| R7 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| W1 | PASS | PASS | 3 | 4 | 3 | 6 | 0 | 0 | 1 | 4 |
| W2 | PASS | PASS | 3 | 4 | 2 | 7 | 0 | 0 | 1 | 5 |
| W3 | PASS | PASS | 3 | 4 | 2 | 6 | 0 | 0 | 1 | 2 |
| W4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| W5 | PASS | PASS | 4 | 4 | 3 | 10 | 0 | 0 | 1 | 8 |
| W6 | PASS | PASS | 3 | 4 | 4 | 4 | 0 | 0 | 1 | 1 |
| total | 13/13 | 13/13 | 33 | 39 | 24 | 47 | 0 | 2 | 5 | 20 |

## Route: raw Messages API (run_api.py)

- Request, identical in both arms apart from `system` and `tools`: model `claude-sonnet-5-5`,
  `max_tokens` 16000, `output_config: {"effort": "medium"}`, non-streaming; no `thinking`, no sampling
  fields, no `tool_choice`, no `fallbacks`. Anthropic Python SDK 2.18.0, `max_retries` 2.
- Tools: v0 = tools.v0.json verbatim (no name prefix); baseline = the nine definitions rendered by the
  ported product Apex, in the product's order and key order.
- System: v0 = two text blocks: the prompt without `<environment>` (with `cache_control` ephemeral), then
  the `<environment>` block. This moves the environment block from near the top of the prompt to the
  end. The block is rendered once per run (as in the headless route), not per model call.
  Baseline = one plain string as the product sends it, no cache_control (so no prompt caching).
- Loop: assistant content appended back unchanged (thinking blocks included); every tool_use of a turn
  executed in order and all tool_result blocks returned in one user message; v0 sets `is_error: true`
  on failed results, baseline never does; stops on end_turn, refusal or max_tokens (recorded); cap 40
  model calls; 600 s wall clock checked between calls.
- `model_turns` = model calls (one assistant message per call). Cost is computed, not billed figures:
  input $2.00, output $10.00, cache read $0.10, 5-minute cache write $2.50 per million tokens
  (claude-api skill: shared/models.md, shared/prompt-caching.md).
- None of Claude Code's added blocks (identity line, parallel-calls instruction, environment block,
  date, effort tag, account email) are present on this route.
- The task checks, seeds and cleanup are run.py's, unchanged; pre-run check changes as listed for the
  headless route (R2/R3/R6/R7 all-expected-present with extra_names; R7 rewritten; v0 sf_search union;
  baseline failures without isError).
