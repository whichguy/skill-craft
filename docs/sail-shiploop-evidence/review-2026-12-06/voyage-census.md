# Survey report: timeline, findings and leftovers of the four voyages

Written on 2026-12-06 by a read-only research agent (Sonnet) for the review entry of that date in
`docs/sail-shiploop-journal.md`. It changed nothing and ran no model session, test tier or E2E case. The counts the
reviewing session took again itself are in `recount.txt` (script `recount.py`); every other number here is this
report's own count and is marked in the journal as "survey". Scratch paths it names no longer exist.

---

Finished reading at 2026-12-07T06:21Z (`date -u`). Read-only; nothing changed. Local clock is UTC-8, so 21:10 local = 05:10Z. Scratch dir was not needed.

## 1. Live voyage, hello-c1 timeline (UTC)
| Step | Start | End | Dur | Source |
|---|---|---|---|---|
| Case run | 05:10:27 | 05:31:15 | 20.8 min (1247.6 s, 178 turns, PASS) | live/hello-c1/sessions.jsonl `t`; result.json `process.elapsed_seconds` |
| Review a1 | 05:31:19 | 05:41:38 | 618.9 s, INVALID ("reviewer produced no JSON") | review-c1-a1/prompt.txt birth time; review-c1-a1.json `process` |
| Review a2 (retry) | 05:41:38 | 05:51:55 | 616.6 s, valid | review-c1-a2.json `process`; file times |
| Judge | 05:51:55 | 05:59:14 | 439.8 s | review-judge-c1-a2/verdict.json `process` |
| Triage | not separately timed | 05:59:16 | n/a | state `updated_at` = learnings commit time = 21:59:16 local |
| Improver | 05:59:16 | 06:06:55 | 7.6 min | stages/hello-c1/trivial-fix/improve/prompt.txt birth and events.jsonl mtime |
| Fix commit | n/a | 06:06:44 | n/a | git author date |
| Verify-1, quick tier | ~06:06:55 | 06:12:11 | ~5.3 min | quick_tier.log birth time; start is the folder birth time |
| Verify-1, stage verify | ~06:12:11 | 06:12:50 | ~0.6 min | stage_verify.log birth time |
| Verify-1, stage render | ~06:12:50 | 06:14:19 | ~1.5 min | stage_render.log birth time |
| Next rung (battleship) | 06:14:19 (build dir), run.py 06:14:23, agy 06:14:26 | still running | n/a | stages/battleship-c1; `ps` |

- Verify results:
  - Quick tier: 35 suites, 35 "OK" lines, no FAIL lines. The "Ran N tests" lines add up to about 1293 tests.
  - Stage verify: 33 scenarios, 30 passed, 0 failed, 3 skipped ("tier off").
  - Stage render: 33 of 33 passed.
- The log files are written in one go, so the verify start times are inferred from the previous end.
- The hello rung took 63.9 min from run start to the battleship build.

## 2. Dossier and triage
The full `dossier` and `triage` objects are in `/Users/dadleet/e2e-runs/sail-first2-20261206-2110/voyage-state.json` at `rungs[0].attempts[0]`. They are about 25 KB together, so I did not paste them here.

**Dossier**
- Schema `shiploop-sail-dossier/v1`, `pass` true, `hard_invariant_ids` empty, `required_accounting_ids` = [SIG-TRUNC-SEVERE].
- Signals:
  - SIG-TRUNC-SEVERE (high): "25 truncated terminal output(s) across run", until_loop 22, shiploop_check 3.
  - SIG-CONTEXT-SILENT-RESET (medium): drop from 503465 to 20573.
  - SIG-EFFICIENCY-COSTLY-STAGES (info).
  - SIG-CLI-CAUGHT-FAILURES (info): 1 refusal.

**Triage**
- Action `TRIVIAL_DIRECT_FIX`, `assessment_valid` true, `non_trivial` empty, `harness` empty.
- Contents: 1 trivial item, 1 deferred_minor, 1 owner_challenge, 1 disputed.

**Reviewer findings and judge verdicts** (from live/hello-c1/review-c1-a2.json and review-judge-c1-a2/verdict.json)
| Finding title | Judge status | Disposition |
|---|---|---|
| "ShipLoop Until Loop contracts and unguarded Improve next-command chaining trigger 25/25 terminal truncations on hello" (material) | disputed | owner_review |
| "shiploop_assumptions.check_files rejects #anchor suffixes that evidence_refs accepts" (minor) | supported | defer |
| "Model skipped 5/6 active milestone narratives emitted inside compact stdout envelopes" (minor) | supported | investigate |

- The judge's reason on the disputed finding: fixing it on the ShipLoop side alone "leav[es] at least 16/25 truncations", and the real fix means editing `until_loop_ephemeral.py`, which is outside `skills/shiploop/`. It calls this "an owner decision".

**Files that exist** (live/hello-c1 unless noted)
| File | Bytes |
|---|---|
| anomaly-dossier.json | 2407 |
| anomaly-dossier.md | 1809 |
| events.jsonl | 1157708 |
| metrics.json | 56430 |
| result.json | 22187 |
| review-c1-a1.json | 902 |
| review-c1-a1.md | 494 |
| review-c1-a2.json | 25359 |
| review-c1-a2.md | 18389 |
| review-judge-c1-a2/verdict.json | 16138 |
| .shiploop-runs/work-20261207-051202-64002a/run/trace.jsonl | 27648 |
| stages/hello-c1/learnings-commit.txt | 24384 |
| stages/hello-c1/trivial-fix/improve/prompt.txt | 210942 |
| stages/hello-c1/trivial-fix/improve/events.jsonl | 61357 |
| stages/hello-c1/trivial-fix/verify-1/quick_tier.log | 79359 |
| stages/hello-c1/trivial-fix/verify-1/stage_verify.log | 4721 |
| stages/hello-c1/trivial-fix/verify-1/stage_render.log | 3305 |

## 3. The fix
`git log 501efcdd8..sail/sail-first2-20261206-2110` shows one commit:
`00b38934879b1311f95ecd444e15d8f859ec76a9`, 2026-12-06 22:06:44 -0800, "fix(shiploop): share local evidence locator suffix parsing across assumptions and evidence_refs".
- It changes 5 files, +112/-5 lines:
  - changes/shiploop/assumptions-evidence-locator-suffixes.md
  - skills/shiploop/scripts/shiploop_assumptions.py
  - skills/shiploop/scripts/shiploop_handoff_gates.py
  - skills/shiploop/scripts/shiploop_navigator.py
  - test/shiploop-assumptions.test.py
- The full commit message is long. Its sections are:
  - Distinction (product vs. apparatus).
  - Anchors S-4 and S-12, with run evidence from `501efcdd891beec8efbeeaff442b2da9967e685b`.
  - Four earlier commits, cited by full hash: `95a4648d5c…`, `6ad7c9dd4f…`, `268aa91ebd…`, `501efcdd89…`.
  - Adversarial cases (root-path bypass, empty file with a suffix, relative or bare suffixes, a literal `#` in a path, re-export compatibility).
  - Verification: ruff clean; assumptions test 11 OK; handoff test 184 OK in 113.6 s; retired-terms test 6 OK; `git diff --check` clean.
  - Remaining unknown: the live drop in refusals will only be seen in the next E2E round after release.
  - It ends with "Co-Authored-By: ShipLoop E2E improver" and a whichguy co-author trailer.
- **The state file does not record this fix.** Read again at 06:18:57Z:
  - `fix` is null.
  - `total_fixes` is 0.
  - Rung hello is `pending` and battleship is `pending` with 0 attempts.
  - `updated_at` is 05:59:16Z (21:59:16 local) and the file mtime is also 21:59:16.
  - The commit is 7 min 28 s after that. The state was not touched when the fix was verified or when battleship started.
- The fix is an item the judge marked "defer" (supported, minor). The material truncation finding was not touched.

## 4. Roles
All four roles use Antigravity (`agy`) with model `gemini-pro-orchestrator-neon`. Effort is none.
- **Subject:** the `agy` command line of pid 44845 shows `--model gemini-pro-orchestrator-neon`. Also in live/hello-c1/invocation.json.
- **Reviewer:** review-c1-a2.json `driver` field.
- **Judge:** verdict.json `driver` field.
- **Improver:** no driver record is written. It is `ROLE_DEFAULTS["improver"]` in `test/shiploop_e2e/hosts.py`, because sail.py (pid 76352) was started with no role flags (`--cases hello,battleship --verify-auto-hub-gate --source checkout --worktree-only`). The improver's events.jsonl has the same agy format.

## 5. All four voyages
| Voyage / cycle | Pass | Triage action | Non-trivial / trivial findings | Fix | Run start to next run start |
|---|---|---|---|---|---|
| v1 hello-c1 | yes | NON_TRIVIAL_REITERATE | 2 / 0 | rejected: "improver's tool calls name a held-out file 1 time(s)" | run 28.2 min |
| v2 hello-c1 | yes | TRIVIAL_DIRECT_FIX | 0 / 1 | rejected: improver timed out at 2700 s (rc -9) and left 5 uncommitted files | run 26.3 min |
| v3 hello-c1 | yes | NON_TRIVIAL_REITERATE | 1 / 0 | applied `658b5b237` | 48.2 min |
| v3 hello-c2 | yes | PASS_ADVANCE | 0 / 0 | none | 34.3 min |
| v3 battleship-c1 | yes | NON_TRIVIAL_REITERATE | 2 / 0 | applied `7e98329a7` | 81.1 min |
| v3 battleship-c2 | yes | NON_TRIVIAL_REITERATE | 2 / 1 | applied `12da98278` | 112.3 min |
| v3 battleship-c3 | yes | PASS_ADVANCE | 0 / 0 | none | 57.5 min |
| v3 checkers-c1 | yes | NON_TRIVIAL_REITERATE | 2 / 0 | applied `bd12ebe02` | 96.2 min |
| v3 checkers-c2 | yes | NON_TRIVIAL_REITERATE | 2 / 0 | applied `ec2288f8f` | about 22 h gap, then c3 |
| v3 checkers-c3 (1st attempt) | yes | NON_TRIVIAL_REITERATE | 2 / 0 | none | run dir reused, times lost; learnings commit 12-03 07:51Z |
| v3 checkers-c3 (2nd attempt) | yes | PASS_ADVANCE | 0 / 0 | none | run 29.1 min; ended 12-04 04:59:34Z |
| v4 hello-c1 (live) | yes | TRIVIAL_DIRECT_FIX | 0 / 1 (plus 1 deferred, 1 owner challenge) | applied on branch, not recorded | 63.9 min |

Run durations come from sessions.jsonl. The "run start to next run start" figure includes review, judge, fix and verification.

| Voyage | Elapsed | Cycles | Fixes applied | Fixes rejected | Final status |
|---|---|---|---|---|---|
| v1 sail-pass-20261202-073713 | 83.6 min | 1 | 0 | 1 | HALT_VERIFICATION_RED |
| v2 sail-pass-20261202-115552 | 88.9 min | 1 | 0 | 1 | HALT_VERIFICATION_RED |
| v3 sail-pass-20261202-135838 | 31 h 0.9 min (22 h overnight gap, 12-03 06:15Z to 12-04 04:17Z) | 10 attempts | 5 (`total_fixes` 5) | 0 | PASS |
| v4 sail-first2-20261206-2110 | 70 min so far | 1 done, battleship running | 0 recorded, 1 applied unrecorded | 0 | RUNNING |

## 6. voyage-summary.html and voyage-log.md
These are the same data. A person opening them learns:
- the voyage is RUNNING;
- hello cycle 1 passed;
- triage was TRIVIAL_DIRECT_FIX;
- the learnings commit is `501efcdd8`;
- there is one owner challenge and one disputed item, both about the truncation finding;
- battleship is pending;
- the hub is at http://bigdog:53848/ (it is listening, pid 76390).

They match voyage-state.json, which is stale. They disagree with reality in these ways:
- No fix. Commit `00b3893` is on the branch, and the log shows "Fix: -".
- hello is "pending", but its fix is done.
- battleship is "pending" with no attempt, but it has been running since 06:14Z. The page says "Updated 05:59:16Z", which is more than 20 minutes old.
- The log says "Owner challenge (investigate)". The judge's disposition is `owner_review`, and `investigate` is the triage routing.

## 7. Leftover processes
The command lines contain the state-home path. Their parent is pid 1 (launchd).
| pid | ppid | Started (local) | What |
|---|---|---|---|
| 53979 | 1 | Dec 2 07:37:15 | `shiploop_progress.py --serve`, state-home sail-pass-20261202-073713 (v1) |
| 33942 | 1 | Dec 2 11:55:54 | same, state-home sail-pass-20261202-115552 (v2) |
| 39019 | 1 | Dec 2 13:58:40 | same, state-home sail-pass-20261202-135838 (v3) |

- 13 more parentless `shiploop_progress` servers sit in `skill-craft-suite-state-*`, `shiploop-consumer-cli`, `auth-readiness`, `cross-run` and `overlay` temp folders. They started Nov 30 (07:30 to 08:21) and Dec 2 (08:45 to 12:58), pids 1926, 42012, 44182, 47065, 65980, 67199, 67327, 68399, 86828, 86833, 87204, 95263, 97048.
- No `base-tests-` or `pristine-` folder processes were found.

## Odd or unexpected
- Review a1 burned 10.3 min and returned no JSON. The retry cost another 10.3 min.
- The judge said "defer" on the only fix applied. The triage action was TRIVIAL_DIRECT_FIX, and the fix commit says so. The finding the judge called material and disputed (25/25 truncations) was left alone.
- The state file is not updated after the fix or at the start of the next rung. The "Fix" column in the summary stays empty during the whole fix and verify phase.
- 7 parentless `node src/server.js` processes have been listening since Nov 30 07:31 (pids 83317, 83352, 83702, 83967, 84122, 84334, 84474). They run in `brownfield-tickets-pcsuehz5/ticket-assignment/*` temp folders.
- The viewer hub binds to 0.0.0.0 (`viewer.json` scope: "local /24 & Tailscale").
- v3 checkers-c3 reused its run folder, so the first attempt's raw times are gone.
- v2's improver ran to the 2700 s timeout and was killed with -9.
- The quick-tier summed test seconds (about 1339 s) far exceed its wall time (~316 s), so the suites run in parallel.
