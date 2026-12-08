# The audit trail of a ShipLoop run and a voyage: what is recorded, who reads it, and a twelve-question drill, 2026-12-07
Report of a read-only survey agent (Opus), asked by the reviewing session on 2026-12-07. Kept whole. It read the canonical checkout's local `main` at 9ef9d7655d6702a0a30bd942fd34b6346044b8d4 (with another session's uncommitted edits in the tree), the voyage folder ~/e2e-runs/sail-first2-20261206-2110 and the host's own records under ~/.gemini; it ran `shiploop trace` only on a scratch copy of one RUN folder. The journal marks which claims the reviewing session read again.

## The short answer

1. **What the run folder rebuilds well:** ShipLoop's side of a run. `trace.jsonl` holds every packet with its size and kept copy, every command with its exit code and refusal text, and the timings. The test receipts, the loop conditions and the reviewer → judge → triage → ledger → fix-commit chain are also recoverable.
2. **What it cannot rebuild:** the model's side.
   - Commands longer than 512 characters are cut to 512 plus "…" (53 of 132 in c1, 67 of 206 in c3).
   - `write_file` and `edit_file` keep only the path, not the content.
   - A `read_file` keeps only "238 lines, 35194 bytes", not what the model was shown.
   - There is no compaction event, and the host events have no timestamps.
3. **Where the full record is:** `~/.gemini/antigravity-cli/brain/<sessionId>/.system_generated/logs/transcript_full.jsonl`. It is one file of 598 lines (2.6 MB) with a `created_at` on every step, full arguments, and the 18,486-character compaction summary. Outputs past the host's 10 KB cut sit beside it in `steps/N/output.txt`. It is outside the run folder, reachable only through the `home/.gemini` symlink. No code copies or reads it. This corrects the brief's "in pieces": the full transcript is one file, and only the long outputs are in pieces.
4. **Ids join ShipLoop's own records,** by action id. Host events carry no action id and no time, so they join to ShipLoop records only through `timeline.jsonl` (time by line number) or by matching text.
5. **LEARNINGS.md is not joined by id.** An entry carries the build commit and the discovery ids, but not the run folder, the voyage id or the new ledger ids. It reaches its records only through its commit, which also adds `evidence/<run>-c<N>-<sha>.json`.

## 1. Inventory (sizes from battleship-c3 unless marked)

| Record | Writer (function) | Format; c3 contents | Time / ids | Cap | Size |
|---|---|---|---|---|---|
| RUN/trace.jsonl | shiploop_trace (protocol.main, navigator.emit, keepalive hook) | JSONL: command 80, packet 45, hook 4 | ts+at; action, stage [before, after], item, rev, packet sha/file | refusal text 4,000 chars; file 32 MB | 47,312 |
| RUN/packets/sent/<sha>.md | navigator.emit | full packet as sent (78 files) | sha from the trace | none | 1.19 MB |
| RUN/skill-calls.jsonl | skill-calls hook | 1 gate line ("not enforced": not a Claude Code session) | ts; action | – | 214 |
| RUN/state.md, results/, inbox/, timeline.json | store transaction | Markdown + shiploop-state JSON; accepted times | action ids | – | state.md 264 KB |
| RUN/tests/*.md | test loop | receipts: disposition, created_at, counts | action id | – | 35 files |
| RUN/loops/*-contract, -done, -terminal.json | shiploop_loops / until-loop | conditions, last report, progress | action id | last pass only | 48 files |
| RUN/until-loop/ | until-loop | **empty**; the per-pass `innerloop-*.json` files are deleted | – | – | 0 |
| RUN/callback-attempts | keepalive | an integer (65) | – | – | 3 |
| events.jsonl | run.py via hosts.AntigravityTranslator | JSONL: tool_call 432, tool_call_update 432, text 387, usage 314, end 1 | **no time**, no action id; toolCallId step-N; sessionId on the first and last lines | commands cut at 513; outputs at 10,240; write/edit keep path only | 2.37 MB |
| timeline.jsonl | run.py | {line, t}, 1,180 rows | events line → epoch time | – | 41 KB |
| sessions.jsonl | sessionlog.start/end | start/end rows | t, events_line, engine revision | – | 489 |
| resources.jsonl | lifecycle | group 340, ended 340, lease, released | at, pgid | – | 137 KB |
| transcript.md | run.write_transcript | rendered from events.jsonl | as events.jsonl | same cuts | 150 KB |
| metrics.json / result.json | metrics.py / run.py | stages, failures, context resets, versions | events line numbers, action ids | – | 92 KB / 70 KB |
| flow.json / flow.html | flow.py | per-action phases | action ids | – | 1.1 MB |
| review-export/ | shiploop-run-review export.py | review-export.json, run-review.html | run key | – | 37 KB |
| anomaly-dossier.json/.md | dossier.build_dossier | signals by tier | SIG- ids | ≤5 samples | 2.8 KB |
| review-cN-a1/ (prompt, events, response) + review-cN-a1.json/.md | review.review | discoveries, signal_accounting | D- ids, SIG- ids, review_sha256 | – | prompt 223 KB |
| review-judge-cN-a1/verdict.json | judge.judge | assessments | D- ids, review_sha256 | – | 21 KB |
| stages/<case>/…-fix/{improve, repair}/, verify-N/*.log, fix-plan.md | fixer.apply_fix_cycle | host events + logs | sessionId only | the repair session gets a 40-line log tail | improve events 177 KB |
| stages/<case>/learnings-commit.txt | git_ops.commit_learnings | the commit message | build sha | – | 25 KB |
| voyage-state.json | voyage / report.write_voyage_artifacts | rungs, attempts, fix, open_defects | D- ids, LR- ids, commits, run folders | – | 102 KB |
| baselines.jsonl | run.py | 4 rows, 40 keys each | local_head, plugin_sha256 | – | 15 KB |
| voyage-log.md, voyage-summary.html, voyage-holistic-audit.* | report.py, holistic.py | human summaries | D- ids, commits | – | 3–4 KB |
| learning-records.jsonl | learning_records.append / ingest | 120 rows: opened 64, admitted 17, owner 16, deferred 9, decided 5, verdict 5, predicted 4 | at, event_id, record; source {run, case, review_sha256, finding_id} | – | 126 KB |
| LEARNINGS.md | git_ops.commit_learnings (append) | Markdown, 280 `##` headings | build sha, discovery ids | – | **1,532,052 bytes** (the brief's "about 1.4 MB" is low) |
| ~/.gemini/…/brain/<sessionId>/logs/transcript_full.jsonl | Antigravity host | 598 steps (c1) | created_at, step_index | none in this file; outputs past 10 KB in steps/N/output.txt | 2.6 MB |

## 2. Readers

| Record | Code that reads it | Handed to a model? |
|---|---|---|
| trace.jsonl | `shiploop trace`, dossier (`_rework_loops`), run_trace → metrics, flow.py | The reviewer gets only the path (the c1 reviewer opened it once, the c3 reviewer three times). No Sail role ran `shiploop trace`. |
| events.jsonl | metrics, dossier `_classify_truncations`, flow, transcript; `hosts.final_text` for the role sessions | Path given to the reviewer and judge (in c1 they touched it 13 and 16 times) |
| metrics.json / result.json | dossier, holistic, exporter, triage | Paths given to the reviewer and judge |
| anomaly-dossier | review prompt | An inline table of at most 25 rows, to the reviewer |
| review.json | judge prompt (whole payload inline), triage, ingest, learnings message | Judge |
| SPEC.md | review.PREMISE | Inline: about 167 KB of the reviewer's 220,549-character prompt; also in the improver's 231,910-character prompt |
| git log | `last_commit_messages` (3 messages, 35.7 KB in c1) | Reviewer and improver |
| learning-records | `reviewer_view` (capped at 6,000 characters; now 5,818, with "4 more lines not shown") | Reviewer; the c1 judge also opened the file twice |
| flow.json, review-export, trace.html, report.html, progress.html | Human pages; the exporter output is committed as evidence | **No** |

Records that no code reads and no model is handed:
- transcript_full.jsonl in ~/.gemini.
- The per-pass Until Loop state, which is deleted.
- The `verify-1/` logs of a repaired fix (the path is overwritten in voyage-state by verify-2).
- The repair and improver `events.jsonl`, beyond their final JSON.
- `review-*/response.md`.
- voyage-log.md.
- The text of LEARNINGS.md: `release.py` reads only its commit history, and no code hands it to a model.

## 3. Audit drill (battleship-c1)

| Q | Result | Where it came from | Files opened; how joined | What is missing |
|---|---|---|---|---|
| a. First test-spec packet | **Fully only with ~/.gemini** | The trace packet row: 35,150 characters, 2,785 printed (head in packets/sent/c469b6…), whole in packets/sent/2c1c81… | 4 files. The action id joins the trace to the packet path; the transcript joins by time. | events.jsonl shows the read only as "238 lines, 35194 bytes". transcript_full shows all 238 lines (36,336 characters) reached the model. flow.json says the packet was never read (`reads: []`). |
| b. Commands and file changes | Partly from the run folder; fully with ~/.gemini | events steps 188–198: 3 commands, one write and one edit of the inbox file | 3 files; by time and text | One command is cut at 513 characters. The write and edit content is absent; transcript_full has a 9,809-character write. |
| c. Refusals | Partly | trace: 5 rows with exit 2 and their text; events + timeline give the cost | 3 files; by time | Mutation refusal 1: 06:32:08→06:34:42, 14 turns, 24 tool calls. Refusal 2: 4 turns. Joined by clock and command text, not by id. |
| d. Until Loop passes | Partly / not | loops/*-contract (conditions), -done (evidence, 2,214 characters), -terminal (last_report) | 3 files per loop; action id | Every terminal file says action_number 1, and no per-pass history exists. The test loop's done.json was written by the model itself (the S-1 breach). |
| e. Minutes and turns | Fully per stage; partly per role | metrics.stages (seconds, turns, context peak). process.elapsed_seconds: run 1,964.9 s, reviewer 594.9 s, judge 227.5 s | 4 files | Improver time is not stored: only file times (about 18 min) and 44 turns in its events. Verification time: only log file times. |
| f. Context loss | Fully only with ~/.gemini | metrics.inferred_context_resets: event 543, 511,060 → 21,871 tokens. transcript_full CHECKPOINT at 06:32:15Z with an 18,486-character summary. | 4 files; by time | No compaction event in the run folder. The re-reads afterwards (test receipt, index.html, inbox, loops/terminal; not the packet) come only from scanning events. |
| g. Finding → fix → symptom | **Mostly by ids** | review D- id → verdict (same id) → triage → ledger `source.finding_id` → LR-20261207-c358f4 → open_defects fix 68fbf0680, verified in cycle 3. The fix commit cites both the LR and D ids. | 6 files | LR-c358f4 is still `admitted`. "Verified" means any later clean pass of the case (`_mark_case_defects`), not that this symptom is gone. SIG-OWNERSHIP-SCRIPT-EDIT is absent in c2 and c3, but no record links the defect to that signal. |
| h. Improver session | Partly | improve/{prompt, events, stderr}, fix-plan.md, verify-1 logs | 4 files | Host and model are not recorded. On success, voyage-state drops the `change` dict (process, report). Its events show ruff twice and one test file. stderr says "waiting for 2 background task(s)", whose output is absent. |
| i. Failed quick tier and repair (the 3rd fix, battleship-c2) | On disk but referenced nowhere | verify-1/quick_tier.log: `FAIL shiploop-lint` (TimeoutError in test_escaped_holder_leaves_one_stream_incomplete); repair/; verify-2 | 4 files; by folder name | voyage-state keeps only the verify-2 logs. voyage-log, LEARNINGS and the commit 59d22b19c do not mention it. The repair prompt's 40-line tail did not include the failing test: its FAIL line is 77 lines from the end. |
| j. Commit and hash per cycle | Fully | result.versions and baselines: local_head (full sha) and plugin_sha256 (12-hex tree digest), different each cycle | 2 files | The version strings are 1.2.4 / 2.27.4 in all four cycles despite three fixes. |
| k. Product test results | Fully | RUN/tests receipts (action id, created_at, ran/failed): W1 test 5, then 5+4; system-test 1/1/9/9; release-verify 9/1/1 | 2 files; action id | The refused mutation checks leave no receipt; their text is only in the trace. |
| l. Host, model, effort | Partly | Subject: result.json (gemini-pro-orchestrator-neon, effort null) plus trace hook rows (gemini-4-hydrogen-high for planning, gemini-4-neon-high for execution). Reviewer and judge: their `driver` fields. | 3 files | Improver not recorded. |

## 4. Journal and ledger

- **LEARNINGS.md:** 280 `##` headings, 16 of them "E2E iteration" entries.
  - `commit_learnings` appends each entry: heading, Outcome, Reviewer outcome, Learnings / Missing considerations / Optimizations, Discoveries, Judge, Harness questions, Next, "Built on" with 3 SHAs, and the Sail triage line.
  - The c1 entry (23,905 bytes) has no run path and no voyage id. Its 8 `LR-` mentions all name the older record ca22c4; none names the record created that cycle (c358f4).
  - Headings repeat across voyages ("E2E iteration 1 learnings (battleship, antigravity)").
  - A script can join an entry to its records only through `git log` → the commit → the `evidence/*-c1-00b38934.json` file it added.
- **Ledger:** 40 records now: admitted 15, owner 11, deferred 9, open 2, verified 2, refuted 1.
  - There is no event for "fixed" or for "symptom gone".
  - Record ca22c4 (the Until Loop truncations) was opened four times in one night, as truncations grew 25 → 34 → 44 → 48, each time under a new prose title. It stays `owner`.
- **History given to the sessions:**
  - The reviewer gets SPEC, 3 commit messages and the ledger view (titles and statuses, no evidence).
  - The improver gets SPEC, 3 commit messages and the finding JSON.
  - Neither gets LEARNINGS.md, the earlier cycle's run folder, or the dossier's trend across cycles.

## 5. Tools that already read these records

- **`shiploop trace`** (digest 16,388 characters; `--action 11b717de` 4,042 characters) answers drill questions a, c (text and times) and e (stage durations, model per stage) faster than the raw files. It cannot answer b, d or f, because by design it has no host events. No Sail role is given its output.
- **flow.py** joins the trace and the host events per action. On Antigravity, all 105 `read_file` and 81 write/edit event bodies in flow.json are empty, and `reads` is `[]` in all 35 phases. So it reports that no packet was ever opened, which is wrong.
- **The Run Review exporter** holds numbers only. Its output is committed as evidence and not handed to any role.
- **The RUN pages (trace.html, report.html, progress.html) and voyage-summary.html / voyage-log.md** are for humans.

## 6. Earlier decisions

From docs/shiploop-run-trace-journal.md and the commits c0bcf83de, 37dba083a and 2fdb95003:
- **Trace design (2026-10-25):** "Markdown decides, JSONL remembers": one append-only `trace.jsonl`, never used as state.
  - It records commands, printed packets (copies kept by content hash in `packets/sent/`), and keepalive or session-end hooks with the text they injected.
  - It deliberately leaves out read-only verbs, lint and red-check, packet text inline, and the model's own tool calls, which are left to the host stream.
  - Caps: 4,000 characters of refusal text per line; 32 MB per file.
- **c0bcf83de (audit, 2026-11-01):** ASCII lines, one writer and one reader; an interrupted command is recorded as exit 130, not as a refusal.
- **2026-11-13 audit:** 224 citations name evidence outside the repo (99 of them in LEARNINGS). Exporting that evidence was judged a large job and left open. Also still open: a first live regrade of the harness's trace reading.
- **37dba083a (dossier):** written because reviewers had not been pointed at the RUN folder. `SIG-OWNERSHIP-SCRIPT-EDIT` deliberately skips paths the host cut with "…".
- **2fdb95003:** the live progress story joins the captured artifacts, and "missing clocks stay unknown".

## Gaps, ranked by how often the drill hit them

1. **The full host transcript is outside the run folder and read by nothing** (hit a, b, c, f, h): full command text, write content, read content and the compaction summary.
2. **No shared key between host events and ShipLoop records** (b, c, e, f): events have no time and no action id, so joins go through timeline.jsonl or text.
3. **Sail role records are incomplete** (e, h, i, l): the improver's host, model, time and tests; verification time; the repair session and the failed verify-1 are dropped from voyage-state.
4. **Outcomes are not closed** (g): no ledger event for a fix or a vanished symptom, and "verified" is case-wide.
5. **Until Loop per-pass history is deleted** (d).
6. **LEARNINGS entries carry no run, voyage or new LR ids** (g, and the journal join).

## Surprises

- **The dossier's rework counter can never fire.** `_rework_loops` needs a string `stage` and a `workitem` key, but trace command rows store `stage` as a [before, after] list and the work item as `item`. All 35 complete rows in c1 are lists, so `rework_loops` is always 0.
- **The compaction coincided with a refusal.** It happened at 06:32:15Z, the same second the trace logged the refused mutation check. Afterwards the model hand-wrote done.json instead of re-reading its packet.
- **The c1 reviewer found the brain transcript on its own.** It read the truncated `transcript.jsonl` through the `home/.gemini` symlink, though no prompt names it.
- **The ledger view is near its cap and already hides lines.** It is capped at 6,000 characters and shows "4 more lines not shown", while SPEC alone takes 167 KB of the reviewer's prompt.
- **The dossier names the wrong tool for the breach.** It says "edit tool" for event 612, which was a `write_file`.
