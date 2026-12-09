# Fix plan: hello-c1 material findings (2026-12-07)

Worktree: `sail-voyage-hello-4b84b5`, base `3d1740ad7a0835e11edc1df1b9d37ef27cb71779`.
History read: `68fbf0680ec7ce419123d55a2cec009cfa87542d` (LOOP_OWNERSHIP put in contract authority and check
refusals), `5c4edd2c145f09959c222b40bce470f691be751d` / `7e98329a748dc2857bd34a53e586e3be3952a92f` /
`bd12ebe025bbf13f72d4f5ce7feb5cedec272be1` (the `_RESULT_HEAD` close-out history, as 68fbf068 cites them),
`c00b17f22255ad2578ac707672ef2e32cf1fb393` (origin of "a hand-written check prints its ID and outcome on every
exit"), `e707b794de0a0bd802988ca68dac8e29ac0b3315` (the unread refusal names no runner, points at the platform card;
D-13 keeps generic runner examples in step-plan duty 5).

## Fix 1 — D-LOOP-DIR-OWNERSHIP-SPILLED-FROM-PACKET (LR-20261207-c358f4, SIG-OWNERSHIP-SCRIPT-EDIT)

Hypothesis. After a compaction the model holds only the packet. Its result line says "with your satisfied done report
on stdin" and ends with unscoped "Done-report fields: ...", so it believes it must author a done report. The only
statement that the whole `loops/` directory is script-owned (`LOOP_OWNERSHIP`) sits in the contract's
`context.authority`, which the Until Loop runtime now spills out of stdout (438927e36), and in a check refusal that
never printed. So it wrote `loops/<action>-report.json` (events.jsonl:535) and never used it.

Anchors: S-1 (run state in `loops/` is script-owned), S-6 (the packet alone carries the rule), S-5 (check writes the
done report), S-4.

Change (`skills/shiploop/scripts/shiploop_loops.py`):
- `_RESULT_HEAD`: for done, step (1)'s stdin is "the done report `check` writes on pass" and the model "writes no done
  report"; add one sentence putting `LOOP_OWNERSHIP` (the same constant, S-12) in the result line itself.
- `REPORT_FIELDS`: scope to a report the model writes itself (send-back/blocked, or an iteration not yet satisfied),
  passed inline on stdin and never saved as a file; keep the five fields and enums verbatim.

Adversarial evaluation:
- Weakens S-6 by moving text out of a packet? No: it adds the rule to the packet; contract authority and refusal copies
  stay. Disposition: mitigated (tests assert `LOOP_OWNERSHIP` is inside RESULT_LINE and RESUME_RESULT_LINE and in a
  rendered packet's result line).
- Grows the packet (S-7). The result line lives in the saved packet file, not the <= 8 KB compact stdout envelope;
  growth is ~200 B per looped packet file. Disposition: accepted (S-1/S-6 hard invariant; measured in the commit).
- Breaks send-back/blocked or unsatisfied-iteration reports (the model must still write those). Disposition:
  mitigated: REPORT_FIELDS names those cases and the `<<'EOF' ... EOF` route; the navigator recovery line that
  appends REPORT_FIELDS still reads correctly; the runtime-schema test still pins fields and enums.
- Another host or style: text only, host-neutral; no product or language named. Disposition: mitigated (domain-words
  and retired-terms suites).
- Saved runs / existing callers: tests that pin old phrases ("satisfied done report on stdin") change in the same
  commit; no state format, no gate, no harness reader of this text (grep of test/shiploop_e2e found none).
  Disposition: mitigated.
- Gamed / fails silently: a model can still ignore the sentence; no gate added. Disposition: accepted (a refusal of
  stray `loops/` files is a separate defence-in-depth option, not in this record; the live rerun's
  SIG-OWNERSHIP-SCRIPT-EDIT count is the measure).
- S-16: reuses "done report", "receipt", "Receipt dir"; no new term. Disposition: mitigated.

Prediction: on the next hello rerun (and a contrasting case) SIG-OWNERSHIP-SCRIPT-EDIT stays at 0 writes into
`loops/` (was 1 on hello-c1).

## Fix 2 — D-HANDWRITTEN-FOCUSED-CHECK-FORMAT-UNSPECIFIED (LR-20261208-536277, SIG-IMPROVE-TESTING-SUMMARY)

Hypothesis. Step-plan duty 5 asks a hand-written check to print "its ID and outcome" but names no shape the readers
accept. `TC_3 FAIL` read as `shown` (base run `unread`, a send-back costing 106 s / 38 turns) and `TC_3 ... ok` passed
`outcomes()` but `count()` returned null on all 4 focused runs. Plain TAP (`1..N`, `ok <n> - <ID>` / `not ok <n> -
<ID>`) satisfies both readers (verified: count -> `{'ran': 1, 'failed': 0|1, 'runners': ['tap']}`, outcomes ->
passed/failed).

Anchors: S-6 (the packet carries the exact contract its gate reads), S-9 (a counted script-run check), S-8 (TAP is a
language-neutral protocol already named in ShipLoop's text and its count catalog).

Change:
- `skills/shiploop/scripts/shiploop_prompts.py`: one constant `HAND_CHECK_TAP` stating the shape; step-plan duty 5
  uses it right after "a hand-written check prints its ID and outcome on every exit".
- `skills/shiploop/scripts/shiploop_test_loop.py` `_explain_base` `unread`: append the same constant (S-12: one
  text), keeping the platform-card pointer and naming no runner (e707b794's rule).

Adversarial evaluation:
- Breaks a runner-based focused command (a real runner already prints readable lines). The sentence is scoped to a
  hand-written check. Disposition: mitigated.
- A command chaining a runner with a TAP script: `count` reads the runner summary first, so TAP points are uncounted
  there. Disposition: accepted (the duty already asks one command per check; noted as unknown).
- S-8 / D-13 / e707b794: TAP is a protocol, not a runner or product; the unread refusal still names no runner
  (test pins pytest/unittest/jest absent). Disposition: mitigated.
- Packet growth: ~170 B in step-plan duty (saved file and duty text). Disposition: accepted (a send-back costs far more).
- Fails silently: a model may still print another shape; the base-run gate stays and still refuses. Disposition:
  accepted; measured by focused_null and unread send-backs on the rerun.
- Saved runs: text only, no reader change. Disposition: mitigated.

Prediction: on the next hello rerun SIG-IMPROVE-TESTING-SUMMARY focused_null drops from 4 to 0 for hand-written
checks and no `unread` base-run send-back occurs.

## Files

- skills/shiploop/scripts/shiploop_loops.py
- skills/shiploop/scripts/shiploop_prompts.py
- skills/shiploop/scripts/shiploop_test_loop.py
- test/shiploop-loops.test.py, test/shiploop-packet-completeness.test.py, test/shiploop-guidance.test.py,
  test/shiploop-test-loop.test.py
- changes/shiploop/loop-dir-ownership-and-hand-check-tap.md (bump: patch)

## Verification

- `ruff check` on the changed Python files.
- `python3 -B test/shiploop-loops.test.py`, `test/shiploop-packet-completeness.test.py`,
  `test/shiploop-guidance.test.py`, `test/shiploop-test-loop.test.py` (targeted tests by name where a suite is long),
  plus `test/shiploop-domain-words.test.py` and `test/shiploop-retired-terms.test.py` (small text lints).
- sail.py runs the quick tier after restoring withheld files.

## Added during implementation

- Saved runs in flight (S-1, S-12): `LOOP_OWNERSHIP`'s own text is NOT changed. `check_terminal` (navigator) requires
  the receipt's `context` to equal the rebuilt contract's, and `context.authority` ends with `LOOP_OWNERSHIP`; a new
  wording would refuse every loop started before the release ("receipt does not match current action"). The result
  line reuses the constant verbatim. Disposition: mitigated (a test pins the constant's exact text).
- Repetition inside one packet (S-6 "stated once"): the result line now says "`check` writes `<action>-done.json`"
  twice (its step (1) and the constant's parenthesis). Disposition: accepted (keeping the constant verbatim protects
  saved runs; about 60 B).
- Measured size: RESULT_LINE 1,286 -> 1,611 B, RESUME_RESULT_LINE 1,268 -> 1,593 B (+325 B per looped packet file;
  the compact stdout envelope carries no Result line, and looped packets are 11-40 KB so always enveloped);
  step-plan duty 16,391 -> 16,571 B (+180); unread refusal 225 -> 447 B (+222).
- Pre-existing failure, not bundled: `shiploop-loops` `NavigatorLoopTests.test_rejected_done_stays_pending_then_
  names_only_the_stage_callback` fails with the base scripts too (checked by restoring the three base scripts and
  running it alone): `run_loop` returns the full receipt while the test compares it with `_stdout_packet(receipt)`,
  which since 438927e365987071c275aa0a998d413f5e8ba1de spills cold fields above 8,500 B, a size the long macOS temp
  path reaches. One-line fix for a separate change: compare the receipt with `packet` directly.
