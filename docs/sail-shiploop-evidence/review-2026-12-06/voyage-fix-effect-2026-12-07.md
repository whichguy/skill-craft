# Survey report: did the fixes of the voyage of 2026-12-06 remove their symptoms

Written on 2026-12-07 by a read-only research agent (Opus) for the addendum of that date in
`docs/sail-shiploop-journal.md`. It changed nothing and ran no model session, test tier or E2E case. The per-run
minutes, turns and cut outputs and the final state were taken again by the reviewing session
(`recount-after-voyage.txt`); every other number here is this report's own count and is marked "survey" in the
journal. Scratch paths it names no longer exist.

---

**Census: sail-first2-20261206-2110, Dec 7 2026 (local time is PST). Read-only: nothing was changed. Scratch files are in /private/tmp/claude-501/s/574173668006/scratchpad/agentD/**

The helper scripts did not work unchanged on this voyage. No run folder has a `transcript_full.jsonl`. Each run's `home/.gemini` is a symlink to the owner's real `/Users/dadleet/.gemini`, and the full transcript is stored there as 100 KB byte-split chunks under `antigravity-cli/brain/<id>/.system_generated/logs/chunks/transcript_full/`. I joined the chunks per run (`<run>.full.jsonl`; 0 lines failed to parse) and counted from those. `events.jsonl` cuts commands at 513 characters in all 4 runs.

## Summary

| Fix | Symptom (countable) | Count before | Later runs | Verdict |
|---|---|---|---|---|
| F1 `00b3893` | `plan` `shiploop check` exit 2: "assumption A1 evidence …spec.md#r-1-cli-greeting-script-hellopy does not exist". Counted as refusals in `trace.jsonl` (`grep -c 'evidence .* does not exist'`), and as `#`/`:line`/`::` suffixes on `assumptions[].evidence` in any inbox draft (full transcript `write_file`) | hello-c1: 1 refusal; the draft had 5 suffixed locators out of 7 | c1, c2, c3: 0 refusals, 0 suffixed locators (out of 6, 3 and 6 evidence refs) | **not reached**: no later draft used a suffix |
| F2 `68fbf06` | The model wrote a file under `run/loops/`. Counted from `metrics.json .fidelity.edits.script_owned` and from full-transcript `write_file`/`edit_file` on `/run/loops/` | battleship-c1: 1 (`write_file …-done.json` at step 343, after the reset in the test stage) | c2: 0; c3: 0 | **gone**, 1 → 0, 0; one run each, and an earlier voyage saw it come back |
| F3 `59d22b1` | step-plan `check` exit 2 on concern rows ("each step-plan concern row is {…}", "unknown concern '…'") in `trace.jsonl` | battleship-c2: 2 | c3: 0, and W2 recorded `ui` and `accessibility` rows on the first try | **gone**, 2 → 0; reached through the post-plan branch, not the deferred branch |

**Was the situation present in the later runs?**
- **F1:** never. No later draft gave assumption evidence with a suffix.
- **F2:**
  - c3 had a silent reset in the middle of a looped `test` stage at 01:43, the same situation as c1. After it the model opened no `loops/` file at all (0 reads, against 2 reads and 1 write in c1), so I can't tell whether the new text is the reason.
  - c2's reset came inside a looped `document` stage just as the result was being written.
  - The new ownership sentence is in 16/16 loop contracts in c2 and in c3. The "Lost context? Run …" footer reached the model 4 times in c2 and 2 times in c3.
- **F3:** c3's W2 was added later by `system-test-author` (add-work). Its packet took the post-plan branch, which carries the same new row shape and ID list. The new refusal wording was never triggered (0 refusals).

**What each fix changed** (`git show --numstat`):
- **F1:** a change to a check only. It shares the suffix stripping with `check_files()`. No change to the text the model is sent. +24/−5 lines in 3 scripts.
- **F2:** text only. An ownership sentence in the loop contract authority, a reworded `_RESULT_HEAD`, and a footer on check refusals. No new check. +25/−6 in 2 scripts.
- **F3:** text only. Packet lines and two refusal messages. The check logic is unchanged. +12/−6 in 1 script.
- Each fix also adds a 4-line change note and tests.

## 2. What "verified" means in the engine

`_mark_case_defects(state, case, new_status="verified", from_statuses=("open","fixed","resolved_by_sync"))` marks every such ledger entry of the case as verified, whatever its id. It is called when `triage_run` returns `PASS_ADVANCE`, which means `result.pass` is true and the judge admitted no finding to implement. `_apply_pending_fix` also calls it right after a trivial fix, in the same cycle and before any re-run.

No count from the later run enters this decision: no symptom count, no signal, no dossier.

## 3. Recurring signals

Signals per run (`anomaly-dossier.json .signals`), as count (tier):

| Signal | hello-c1 | b-c1 | b-c2 | b-c3 |
|---|---|---|---|---|
| SIG-TRUNC-SEVERE (high) | 25 | 34 | 44 | 48 |
| SIG-CONTEXT-SILENT-RESET (medium) | 1 | 1 | 1 | 2 |
| SIG-OWNERSHIP-SCRIPT-EDIT (hard_invariant) | – | 1 | – | – |
| SIG-QUALITY-EMBEDDED-SCRIPT-UNMUTATED (medium) | – | 1 | 1 | 1 |
| SIG-EFFICIENCY-COSTLY-STAGES (info) | 1 | 1 | 1 | 1 |
| SIG-CLI-CAUGHT-FAILURES (info) | 1 | 5 | 5 | – |
| SIG-IMPROVE-TESTING-SUMMARY (medium) | – | – | 3 | – |
| SIG-CLI-REPEATED-FAILURE (high) | – | – | – | 1 |

**(a) Cut outputs** (my `truncfam.py` over the full transcripts; sizes are bytes of `steps/<n>/output.txt`):

| Run | until_loop | shiploop_check | other | Size range (bytes) |
|---|---|---|---|---|
| hello-c1 | 25 (7 start, 8 next of which 7 chained `&& git log`, 7 done, 3 `check && done`) | 0 | 0 | 10,579–20,117 |
| b-c1 | 34 (10 start, 9 next / 4 chained, 11 done, 4 check&&done) | 0 | 0 | 10,311–20,897 |
| b-c2 | 44 (16 start, 10 next, 11 done, 7 check&&done) | 0 | 0 | 10,453–20,914 |
| b-c3 | 48 (16 start, 12 next / 4 chained, 14 done, 6 check&&done) | 0 | 0 | 10,481–21,828 |

- The dossier's `shiploop_check` counts (3, 4, 7, 6) are exactly the chained `check && done` commands. `dossier._classify_truncations` reads commands from `events.jsonl`, where the cut at 513 characters drops the `until_loop` part.
- The script that printed them, as it appears in the commands: `<run>/home/.antigravity-e2e/.agents/plugins/shiploop/skills/improve/runtime/until-loop/scripts/until_loop_ephemeral.py` (sometimes run with `/opt/homebrew/opt/python@3.15/bin/python3.15`).

**(b) SIG-CONTEXT-SILENT-RESET** (`metrics.py`, `inferred_resets`): a `usage` event whose context (input plus cache-read tokens) is at most 50% of the previous one, when the previous one was at least 50,000 and no host compaction came between. Numbers from `metrics.json .inferred_context_resets`:
- hello-c1: event 487, 503,465 → 20,573
- b-c1: event 543, 511,060 → 21,871
- b-c2: event 569, 510,169 → 21,811
- b-c3: event 521, 510,928 → 23,029; and event 1131, 505,355 → 20,731

**(c) The two recurring mutation records:**
- **LR-20261203-7e4d11** (harness): the harness mutation scorer treats test or check scripts as product source, which lowers the ratio. Here it was `scripts/browser-check.js` and `scripts/live-http-check.js`.
- **LR-20261203-4ec86e** (ShipLoop): the test-stage mutation gate skips client JS written inside a JS template literal.
- `ba3a9ba` (its item 6, the `js-2` bump) was meant to address 7e4d11, but only for `e2e/` and `e2e`/`smoke` names. `quality.py JS_TEST_FILE` on main still has no `check` or `verify` stem.
- `a788ff7` excludes `e2e`/`smoke` scripts from ShipLoop's own mutation check, which is a different finding.
- Neither commit message mentions either record or template literals (grep: 0). Neither was meant to fix 4ec86e.

## 4. Timeline (local time, from file birth/modification times)

| Cycle | Run | Review | Judge | Improver | Verification (quick tier + stage_suite verify/render) | Next start |
|---|---|---|---|---|---|---|
| b-c1 | 22:14:26–22:47:11 | 22:48:24–22:58:19 (0 invalid) | –23:02:06 | 23:02:07–23:20:14 (commit 23:19:51) | –23:25:46: 32 suites OK, 30 pass + 3 skipped, 33/33 | 23:25:51 |
| b-c2 | 23:25:51–00:04:18 | 00:09:06–00:21:02 (0 invalid) | –00:25:49 | 00:25:50–00:38:14 (commit 00:38:01) | v1 –00:41:50 FAILED (`shiploop-lint` TimeoutError); repair session 00:41:50–01:19:12 returned `"repaired": false` and made no commit; v2 –01:24:42 passed | 01:24:49 |
| b-c3 | 01:24:49–02:08:24 | 02:10:46–02:19:12 (0 invalid) | –02:22:51 | – | – | end 02:22:52 |

hello-c1 had the only invalid review: attempt 1 ran 10.3 min and returned no JSON.

Of the voyage's 312.5 min:
- case runs: 135.6
- assessment: 70.4, including 10.3 invalid
- fixing: 38.2, plus 37.4 for the repair session that made no commit
- verification: 22.0
- other (grading gaps between runs and reviews, builds): about 9

## 5. Owner challenges

| Id | Cycle | Title | Judge status / disposition |
|---|---|---|---|
| D-UNTIL-LOOP-CONTRACT-BLOAT-AND-CHAINING | hello-c1 | 25/25 truncations on hello | disputed / owner_review (logged as "investigate") |
| D-UNTIL-LOOP-TRUNCATIONS-BATTLESHIP | b-c1 | 34/34 are Until Loop replies | supported / owner_review |
| D-UNTIL-LOOP-TRUNCATIONS-BATTLESHIP-C2 | b-c2 | 44/44 | supported / owner_review |
| D-UNTIL-LOOP-TRUNCATIONS-BATTLESHIP-C3 | b-c3 | 48/48, two resets | supported / owner_review |
| D-EMBEDDED-SCRIPT-UNMUTATED-SERVER-JS | b-c3 | template literal skipped in server.js | supported / owner_review |

They are 2 distinct problems: Until Loop output size (LR-20261207-ca22c4, four entries) and the template-literal mutation blind spot (LR-20261203-4ec86e). The 2 harness notes are one more problem, 7e4d11.

## 6. Did the state file end right?

- `total_fixes` is 3.
- Each attempt's `fix.status` / `commit`:
  - hello-c1: applied / 00b389348
  - b-c1: applied / 68fbf0680
  - b-c2: applied / 59d22b19c
  - b-c3: none
- These match the commits on the branch. `sail/sail-first2-20261206-2110` and `main` both point to 9ef9d7655.

Where the outputs disagree or mislead:
- **Health row uses the last cycle only.** The battleship row in the log, summary and audit says "cycles=3" but takes every count from c3 alone (`holistic.py` uses `attempts[-1]`). So `script_edits=0` hides c1's hard-invariant edit.
- **Verification failure and repair are missing.** The state's F3 fix record shows only the passing verify-2 logs. It does not record the failed verify-1 or the 37-minute repair session.
- **Hello routing.** The hello owner challenge is shown as "investigate" (the reviewer's routing field), but the judge's disposition is owner_review.

## Not asked, but surprising

1. Test runs write their brains into the owner's real `~/.gemini`, through the `home/.gemini` symlink. The run folders keep no transcript of their own, and the earlier `tcmds.py`/`trunc.py` path no longer exists.
2. F1's finding had judge disposition `defer`. `admitted_trivial` still applies minor findings marked `defer` as trivial fixes, by design (a code comment says so).
3. All 5 silent resets come at 503K–511K tokens of context, which looks like a fixed host limit rather than chance.
4. The ledger never records trivial fixes, so F1 has no "verified" entry.
5. In c3, one `shiploop check` ran as a background task, so its refusal and the new footer went to a task log the model didn't fully read.
6. b-c1 also had a concern refusal at `plan` ("unknown concern None"), on a different code path from F3's.
