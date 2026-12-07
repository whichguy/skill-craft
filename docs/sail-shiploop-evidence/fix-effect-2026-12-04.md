# Did each fix of the third voyage remove what it targeted?

Read-only measurement on the saved runs of `sail-pass-20261202-135838`, made on 2026-12-04 by one Opus agent
and spot-checked by the reviewing session (four claims recounted, four held: the suite refusal 1 then 0, the
hand-written `-done.json` in `battleship` cycles 1 and 2, the empty ShipLoop diff between the two `checkers`
cycle-3 builds, and the `rm` count per run). Summarized in `docs/sail-shiploop-journal.md`, Finding 3.

`L` below is `~/e2e-runs/sail-pass-20261202-135838/live` (outside the repository; it may be pruned). The helper
scripts named in the table are in `fix-effect-scripts/` beside this file.

**Read this before measuring anything on an Antigravity run.** `events.jsonl` cuts every command at about 512
characters (the longest command string in `checkers-c1/events.jsonl` is 513). A grep of `events.jsonl` for a
chained `&& ... shiploop complete` finds 0 in `battleship-c1`, where the real number is 11. Full commands and
full `write_file` contents are in the main session's own log,
`$L/<run>/home/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl`, where `<id>` is
the brain id cited most often in `events.jsonl`. `tcmds.py` finds that file and prints every tool call.

Each later run was built from its fix commit (`stages/*/learnings-commit.txt`). The two `checkers` cycle-3 runs
used the same ShipLoop code (`git diff ec2288f8f a1bcc4c98 -- skills/shiploop` is empty); only the Antigravity
host build differs (1.5.22, then 1.5.23).

## A. Each fixed finding: the cited symptom before the fix and in the next run of the same case

| Finding | Runs | Symptom and how measured | Before | After | Verdict | Kind of fix |
| --- | --- | --- | --- | --- | --- | --- |
| D-RELEASE-PLAN-SUITE-ENUM | hello c1, c2 | Refusal "suite must be focused, regression or check": `grep -c "suite must be" $L/hello-c{1,2}/.shiploop-runs/*/run/trace.jsonl`. Reached in both runs (release-plan ran just after a compaction; `drops.sh`). | 1 | 0 | gone (one occurrence; no base rate) | text (the refusing check already existed) |
| D-INNER-LOOP-CLOSEOUT, chaining | battleship c1, c2 | `shiploop complete` chained after other commands: `chain.py $L/<run>`; truncated outputs: `trunc.py`; packets whose header was cut: `jq '[.packets[]\|select(.head_bytes==null)]\|length' metrics.json`. | 11 commands over 10 actions; 10 truncated; 1 header cut | 0 of 37 completes chained; 0; 0 | gone | text |
| D-INNER-LOOP-CLOSEOUT, hand-written done file | battleship c1, c2 | Edit-tool write to `run/loops/*-done.json`: `jq '.fidelity.edits.script_owned' metrics.json` | 1, just after a compaction | 1, just after a compaction | came back | text ("never write or edit that file yourself") |
| D-TEST-ISOLATION-FIXED-PORT-PROBING | battleship c1, c2 (c3 shown) | Fixed-port listen in tests: `grep -rnE 'listen\(' work/test work/e2e`; harness: `jq -c '.quality\|{observed, m:.mutation.observed}' result.json` | 1 `probe.listen(3000)`; mutation not observed | c2: 0, but its spec has no requirement that triggers it. c3: the requirement is back and is tested with a listen spy | cannot tell in c2 (not reached); gone in c3 | text |
| D-INNER-STAGE-WRAPPER-SHADOWING | battleship c2, c3 | Refusals on a wrapped result in `trace.jsonl` | 1 | 0; c3 never sent a wrapped result | cannot tell (not reached) | code |
| D-MUTATION-INLINE-STYLE-AND-MANIFESTS | battleship c2, c3 | Sampled mutants on manifest or inline-style lines: `mutants.py $L/<run>` | 3 of 16; 35 of 121 candidates inside `<style>` on c3's file with the old code | 0 of 16; 0 of 86 | gone | code |
| D-UNTIL-LOOP-RM-STATE-FILE | checkers c1, c2 | `rm` on `innerloop-*.json`: `tcmds.py $L/<run> --tool run_command --regex '\brm\b[^\|;&]*innerloop-'` | 22 | 0 | gone, but 0 in the five earlier runs on code without the fix | text |
| D-NODE-TEST-E2E-DISCOVERY-TRAP | checkers c1, c2 | Does bare `node --test` run a browser E2E file; harness mutation time: `jq '.quality.mutation\|{seconds,ceiling_hit,not_run}' result.json` | `test/browser.e2e.js` ungated; 608.2 s, ceiling hit, 45 of 161 not run | During c2, `scripts/browser-e2e.test.js` was again picked up (21 tests); ShipLoop's existing system-test check refused it and the file was renamed. Delivered: 203.1 s, 0 not run | came back during the run under another path; the timeout is gone | text |
| D-NODE-TEST-REPO-WIDE-DISCOVERY | checkers c2, both c3 runs | Any file outside `test/` committed with a Node default test name (`git -C work log --all --name-only`) | 1 file, 1 refusal | 0 and 0 in both runs | gone | text |
| D-INNER-HOST-DEPENDENT-DRIFT-AND-STALE-SPEC | checkers c2, both c3 runs | Drift refusals in `trace.jsonl`; stale `.js` paths in docs against `git ls-files` | caught only at system-test (1); 1 stale path | 0 and 0; no leak arose, so the new inner check had nothing to catch | cannot tell (not reached) | text and code |

Totals over the ten symptoms: gone 5, came back 2, cannot tell 3. Of the nine fixes, six are guidance text
only, two change code, one both. Both that came back are text only.

## B. The two findings of the first `checkers` cycle 3, never fixed

- `D-MUTATION-MUTATES-E2E-SCRIPT`: the situation arose in the re-run but the file name avoided the defect. The
  re-run named its browser script `scripts/browser-verify.js`, which the existing `_TEST_SCRIPT_NAME` pattern
  excludes; the first run named it `scripts/browser-e2e.mjs`, which it does not, and 2 of 8 mutants came from it.
- `D-ENTRY-START-NESTED-MARKDOWN`: the situation did not arise. The re-run's `architecture.md` uses a single
  opener the parser accepts (0 stacked openers, 0 refusals); the first run had 5 such lines and 1 refusal.

So the second review was right to report nothing: neither defect was set off again. The defects are still there.

## C. What else showed up

1. Two text-only fixes moved the problem. The card text of `bd12ebe02` covered `test/` only, and the next run
   put its browser test under `scripts/` with a test name. The text of `ec2288f8f` names `scripts/browser-e2e.mjs`,
   the next run used that exact name, and that produced `D-MUTATION-MUTATES-E2E-SCRIPT`.
2. Chaining `complete` came back in another form: `checkers` cycle 1 was built with `7e98329a7` in place and
   chained 12 times as `rm -f ... && shiploop complete`; `bd12ebe02` then widened the wording.
3. Single runs vary enough to hide these effects. The `rm` behaviour appeared in one of six runs on code
   without its fix. `hello` cycles 1 and 2 had the old "chain these commands" wording and chained 0 of 7 closes
   each. Every row above rests on one run before and one after.
4. Mutation grading near its ceiling is not only a browser-test effect: `battleship` cycle 3 took 566.3 s with
   11 timeouts and no browser test in the default suite.
5. No new refusal was caused by a fix.
6. The reviewer's counts differed from the recount twice: 10 chained closes reported where there were 11
   commands over 10 actions; "all 6 AD lines" reported where the commit has 5.
