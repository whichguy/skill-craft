# Survey report: where ShipLoop grew since 2.3.0 and what the run record shows

Written on 2026-12-06 by a read-only research agent (Opus) for the review entry of that date in
`docs/sail-shiploop-journal.md`. It changed nothing and ran no model session, test tier or E2E case. The counts the
reviewing session took again itself are in `recount.txt` (script `recount.py`); every other number here is this
report's own count and is marked in the journal as "survey". Scratch paths it names no longer exist.

---

## Summary: what the numbers say

1. **Where the growth went.** Since 2.3.0, skills/shiploop gained +21,573 lines and lost −5,924, for a net of +15,649. The largest share is **viewer/hub/progress/trace UI** (net +7,313). The model-facing mechanics (checks, prompts, knowledge, test loop) together add about +7,500, but about 4,100 of those lines were moved out of the navigator by a refactor, not newly written.
2. **What the model is given grew a lot and nothing gates it.** On the same `hello` case, packet files rose from 539,961 chars (11-18) to 579,531 (12-06), and from 479,703 on 10-25. Per stage, spec went up 45%, plan 38% and test 35% since 11-18. The committed size tables have not been re-measured since 11-12 (a stage rename edited them on 11-23), and the code now calls them "historical evidence", not a ceiling.
3. **Nothing in the record shows ShipLoop getting better.** baselines.jsonl has only 4 rows after 2.3.0 (11-19). Every group with enough rows is flat or noisy, and the pass checks are saturated (almost always N/N).
4. **Fixes driven by E2E runs are not closed in the ledger.** The 6 records the December fixes addressed are still `admitted`. No event type exists for "fix shipped" or "verified gone".
5. **What the commits were.** Of 131 non-release commits: 60 new features, 26 fixes from E2E or live runs, 19 fixes for failing tests or CI, 18 fixes from reviews, 4 refactors, 4 docs.

## Q1. Growth since 2.3.0 (fcd933c2f4ba, 2026-11-19) to origin/main
Source: `git diff --numstat fcd933c2f origin/main -- skills/shiploop` (114 files), grouped by file name.

| Group | Files | +added | −removed | Net |
|---|---|---|---|---|
| Hub/progress/viewer/trace UI | 13 | 7,559 | 246 | +7,313 |
| Stage navigation/state machine | 26 | 4,824 | 3,994 | +830 |
| Prompts/packet text (.py) | 4 | 2,964 | 415 | +2,549 |
| Checks/lint/refusals | 10 | 2,641 | 127 | +2,514 |
| Knowledge home/owner notes | 3 | 1,478 | 267 | +1,211 |
| Guidance Markdown (SKILL + references) | 54 | 1,479 | 706 | +773 |
| Test loop/mutation | 3 | 546 | 103 | +443 |
| Other (README) | 1 | 82 | 66 | +16 |

The navigator split (6ad7c9dd4) moved 4,110 lines from navigator (11,650 → 8,037) into five files:
- improve_flow: 1,602 lines, counted under prompts
- results: 899, and handoff_gates: 764, counted under checks
- status_view: 463, and report_render: 382, counted under UI

Counting those as navigation instead gives: navigation about +4,940, UI about +6,470, checks about +850, prompts about +950.

Top 10 files by lines added: hub_page 1,759 (new) · navigator +1,678/−3,609 · improve_flow 1,675 · hub_model 1,520 (new) · progress_serve +1,077 · prompts +1,008/−402 · results 909 · handoff_gates 805 · keepalive +754 · owner_notes +735.

Commit types (`git log --no-merges <2.3.0>..origin/main -- skills/shiploop`, 186 commits of which 55 are releases). Fixes were classified by hand from the opening lines of each commit message.

| Class | Count | Examples |
|---|---|---|
| New feature (feat) | 60 | f99d80939 (8 KB envelopes), 405d23d58 (Hub M3 redesign), df05a20d4 (model routing) |
| Fix from E2E or live run | 26 | 7e98329a7 (battleship-c1), 4bc48df94 (CloudyBot run-08), f083f7939 (3 of 3 hello deliveries) |
| Fix for failing test or CI | 19 | 10883e778 (release CI), bcf0e713b (quick CI), 51c74c4b5 ("restore exact … wording") |
| Fix from review | 18 | f84ef0685, 7516a7ca5, 96d96308a |
| Refactor or chore | 4 | 6ad7c9dd4, cbccb98b9, de75534b2 |
| Docs | 4 | 8965923ba |

## Q2. What the model is given
- **The recorded measure is stale.** `test/shiploop_e2e/head_table.json` and `packet_head_table.json` hold head and whole sizes per inner stage for the offline node-fix-bug case.
  - Values were set 10-17 and unchanged from 11-12; the only later commit (c58acdece, 11-23) was the stage rename.
  - Between the first table (10-17) and 11-12, inline step-plan went 24,448 → 24,035 and document 13,710 → 18,106.
  - `test/shiploop_head_budget.py` now describes the table as "historical evidence … not a cutoff for normal emission".
- **Live runs do record it.** Each run's `RUN/trace.jsonl` has `kind: packet` rows with `chars` (the packet file) and `printed` (stdout). Hello on the first packet of each stage, as file chars / printed chars:

| Stage | 10-25 (repo evidence, 1.13.1) | 11-18 | 12-02 sail | 12-06 sail-first2 |
|---|---|---|---|---|
| intake | 11,357 / 11,384 | 16,543 / 16,570 | 18,060 / 3,794 | 18,006 / 3,740 |
| spec | 18,425 / 15,510 | 20,092 / 20,119 | 29,307 / 2,617 | 29,215 / 2,617 |
| plan | 30,610 / 19,991 | 29,307 / 29,334 | 40,117 / 2,724 | 40,399 / 2,724 |
| step-plan | 25,929 | 28,473 | 35,839 | 36,413 |
| test | 25,360 | 27,418 | 36,107 | 36,885 |
| Run total chars / printed | 479,703 / 394,834 | 539,961 / 540,852 | 576,035 / 85,513 | 579,531 / 86,179 |

- Caveats: hosts differ, and later packets quote model-written files. Intake is the cleanest comparison because nothing model-written precedes it.
- Since the 8 KB envelope (f99d80939, 11-30), the model is printed about 15% of each packet. The rest is spilled to `RUN/fields/`, and how much the model actually reads back is not measured.
- **Cheapest way to measure:**
  - `python3 test/shiploop_e2e/packets.py <run output dir>` reads the traces of existing runs; no model needed.
  - For a no-model render of inner stages: `packets.py --offline node-fix-bug --text-dir DIR`, then `render_diff.py --emit-table DIR`.

## Q3. baselines.jsonl
- 241 rows, 2026-09-26 to 11-30, 52 groups.
- Fields: case, host, model, effort, shiploop_version, plugin_version, pass, checks_passed/checks, verdicts, turns, cost_usd (Claude rows only), sessions, shiploop_failures, compactions, stages (seconds and turns per stage), termination, started/ended (epoch), planning_review, delegation, source, prompt_sha256, local_head.
- There is no token field ("window_tokens" is listed as unmeasured) and no quality score.

Trends, comparing medians of the first half against the second half of each group (Spearman ρ of date against wall time):
- **hello, Codex Terra high (22 rows, 1.25 → 1.30.8):** 22/22 pass; wall 9.9 → 11.8 min; turns 147 → 138; ρ = 0.51. Flat to slower.
- **hello, Claude Sonnet (21 rows, 0.52 → 1.29):** 21/21 pass; 7.8 → 13.2 min; turns 147 → 215; ρ = 0.69. Worse.
- **battleship, Claude Sonnet (9 rows):** 8/9 pass; 11.3 → 32.7 min; cost about $6.4. Worse.
- **shared-expenses, Terra high (21 rows, all on one day):** 14.0 → 14.2 min. Flat.
- **ticket-assignment xhigh (10 rows):** 17.5 → 15.4 min; ρ = −0.62. Slightly better.
- **csv-report xhigh (8 rows):** 18.2 → 15.1 min. Noisy.
- **The other groups have 3–14 rows each** and show pass rates of 10/11 or 11/14, i.e. noise.

Voyages on Antigravity gemini-pro-orchestrator-neon (rows from ~/e2e-runs; the 11-30 rows are in the repo file):
- hello: 23.5, 23.8, 23.2, 22.7, 20.7 min; turns 152–183. Flat.
- battleship: 39.5, 40.3, 33.9 min.
- checkers: 44.3, 36.7, 45.0, 29.0 min.
- All passed all checks. Five fixes in a row produced no measurable change.

What breaks comparability:
- The host and model changed (Claude Sonnet → Codex Terra → Antigravity), and effort moved between high and xhigh.
- The version scheme jumped from 1.36.3 to 2.x.
- Rows mix checkout and marketplace sources.
- Checks per case changed (custom went from 4 to 5 checks).
- 11-16 to 11-29 has no rows; the voyage rows sit only in ~/e2e-runs.

## Q4. learning-records.jsonl
- It is an event log: 108 events covering 37 records. Event types: opened 55, owner 15, admitted 15, deferred 9, decided 5, verdict 5, predicted 4.
- Status per record (official `current()` fold, run on a scratch copy): admitted 13, owner 10, deferred 9, open 2, verified 2, refuted 1.
- Records opened by month: October 10, November 14, December 13.
- Admitted and older than 7 days (as of 12-06): 3 (8ff7a9, 8d97e7, 4bc6cb). With the owner for more than 7 days: 9.
- Only 2 records ever got "verified", and both are candidate-promotion verdicts (5dce01, 58f651). No record carries "fix shipped" or "gone in a later run".
- The December fix commits name LR-20261203-6157ab, e9ad5a, 24dec6, 7ddde4, 73012d and dd0270; all six are still `admitted`. `select()` currently returns LR-20261031-8d97e7.
- `reviewer_view(max_chars=6000, settled=10)` shows live records first, then the 10 most recent settled ones, as titles, anchors and statuses with no evidence text. It already overflows: 6,025 chars with "1 more lines not shown".

## Q5. Who reads LEARNINGS.md
The file is 11,167 lines and 1,434,900 bytes. No code feeds it to a model.
- **Writers:** `iterate.py` (append at line 299), `cycle.py` (`JOURNAL`), `sail_lib/git_ops.py` and `sail_lib/voyage.py` (append).
- **`scripts/release.py`:** `E2E_JOURNAL` is used only through `git log -1` on the path, for the release preflight; it never reads the content.
- **Prompt text only:**
  - `skills/shiploop-run-review/references/advice.md` input 4 says "The last three entries".
  - `skills/sail-shiploop/VOYAGE.md` step 3 says to read it before manual interventions, with no limit.
- The harness reviewers (`review.py:637`, `cycle.py`, `iterate.py`, `voyage.py:177`) get `reviewer_view()` instead.

## Q6. Test tiers
`test/suite_catalog.py` and `test/run_suites.py`; CI chooses quick or full. Sizes come from importing the catalog read-only; times are the recorded serial sums in `suite_durations.json` (green full run on CI run 46178344803, 4 workers).

| Tier | Suites | Recorded serial time |
|---|---|---|
| smoke / quick with no changes | 11 | 98 s |
| quick for a navigator edit | 33 | estimated 822 s (above 600 s, so it splits into quick-1/quick-2) |
| prompt | 5 | 97 s |
| core | 62 | 2,117 s |
| shiploop (3 shards of 44–45) | 134 | 10,452 s (3,484 per shard) |
| full / all | 196 | 12,569 s (about 3.5 h serial) |

The slowest single suites are shiploop-actual-improve-cli (816 s) and shiploop-e2e-slice (804 s).

## Surprises
- The 8 KB envelope changed what "packet size" means. Printed text fell from 540K to 86K per hello run while packet files grew to 580K, and no measure covers what the model reads back from the spill files.
- 8 of the 19 test-failure fixes restored exact prompt wording that a test pins (for example 10883e778, 51c74c4b5, 5f67054ff, 1e3c1091c, 7d12779b9). Commit 644f88075 itself notes that pinned-sentence tests keep stale text in place.
- The 9 voyage rows (12-02 to 12-06) are not in the repo's baselines.jsonl.
- Reading `$rev:test/...` in zsh breaks: `:t` is taken as a modifier. Write it as `${rev}:...`.
