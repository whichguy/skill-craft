# Release CI journal

## 2026-12-22: does the release CI need changing? (interim)

**Question.** Make release CI more efficient and more effective. Data: the last 100 `ci` runs (2026-11-28 to 2026-12-22) from the GitHub API, and the suite receipts of green full run 51072146461. The repository is public, so runner minutes are not the cost; time to a result is.

**Findings.**

- Publication does not wait for CI. `release-push.py` pushes `main`, creates the GitHub releases and refreshes hosts at once; its `--check` list runs no test suite. 6.3.3 was installed on hosts before its release run failed (51062587242, a `test-harness` timing barrier). 6.4.0 was published and installed while run 51076206106 was still running, although AGENTS.md makes passing CI the condition for publishing. That run later passed all four groups.
- Full runs on `main` pushes: 21 red of 54. Longest streak 8 consecutive red full runs (2026-12-11 to 2026-12-20). Repeat offenders across all red runs: `shiploop-e2e-learning-records` 14 runs, `shiploop-head-order` 9. They take about 10 s and 56 s in run 51076206106 (an earlier note said both take under 30 s, read from the stale table), but a red is read at the end of a matrix whose longest job has a 23-minute median.
- Full tier: 202 suites, 249 suite-minutes, four groups at four workers. `test/suite_durations.json` is stale (`shiploop-keepalive` 346 s recorded, 1132 s observed; `shiploop-test-loop` 431 s, 916 s). Longest-first packing of the observed times gives 18.9 minutes on four runners, floored by `shiploop-keepalive`; more runners do not lower it without splitting suites. This is a calculation, not a measured run.
- Job setup is about 18 s. Quick runs finish in about 2 minutes (longest job, median). Neither is worth changing.

**Proposed.** Superseded 2026-12-22: the owner approved all three; see the next section.

1. Qualify the release commit before `main` moves: push it to a candidate branch, dispatch the full tier there, publish only on success. Cost: about 20 minutes per release, and a re-cut if `main` moves meanwhile.
2. Run the short suites in their own job so their failures show in about 2 minutes.
3. Refresh the duration table from a current receipt.

## 2026-12-22: all three changes made

- **Gate.** `release-push.py --ci auto|require|never`. It reuses a green or running full dispatch of the commit, otherwise pushes `release-candidate/<sha12>`, dispatches the full tier and stops at the first red job. Six new cases in `test/release-push.test.py` use a fake `gh` and a local bare remote.
- **Fast job.** New `fast` group: suites recorded at 15 s or less, plus `shiploop-head-order`. It repeats suites the four full groups already run, so coverage ownership is unchanged. Chosen over moving those suites out of their groups, which would have changed what the local `core` and `shiploop-N` groups mean. 110 suites, estimated 2.4 minutes.
- **Timings.** `test/suite_durations.json` from run 51076206106 (997d4a02d, all four groups green, 202 suites). Two suites now over 120 s (`shiploop-step-edges`, `shiploop-e2e-review-attribution`) are listed so quick keeps them.

**Independent review** (Opus, 2026-12-22, of ffb6e3959): "fix first". Fixed: a release commit below the head could be published without its own run (reproduced by the reviewer with the test fixture); a timeout in candidate-branch deletion could stop publication after `main` moved (reproduced by injection); the wait did not notice a moved `main`; one failed `gh` read ended it. Not fixed, and older than this change: a failure after the `main` push cannot be resumed by the script. The reviewer counted, over the last 200 `main` push runs, 31 of 86 release pushes followed by another push within 20 minutes, a proxy for how often a gated release will need a re-cut.

**Live runs of the gate, 2026-12-22.** Run 51084807642 (ffb6e3959): `fast` passed in 2 minutes, `core` in 11, `shiploop-3` in 13; `shiploop-1` and `shiploop-2` were still running when it was cancelled as superseded. Run 51087999631 (7ff6e0d3a): the gate stopped without pushing because nine commits reached `main` during the run. Both match the design and show its cost: with several sessions landing work, a release can be blocked within 15 minutes of starting.

## 2026-12-22: does the long CI earn its time?

Status: **exploratory**; nothing about coverage is decided. Proof of the changes above first: run 51090379893 (59813aaae) passed all jobs; `fast` 3 minutes, `core` 11, `shiploop-3` 11, `shiploop-1` 16, `shiploop-2` 17. The new timing table did not shorten the run against the last green one (about 17.5 minutes).

**Time.** 209 suite-minutes in 202 suites; ShipLoop is 173; the 10 slowest take 45% and the 26 over two minutes take 68%.

**What red runs caught** (independent Opus reading of the logs and fixing commits of the last 100 runs: 29 failures): no product defect. 27 runs were red for four stale tests, mostly a test expecting the old prompt delivery (14 runs, fixed in b7287b516, test files only) and a hard-coded host name (9 runs, 456b73ddf, test files only). Flaky timing or environment accounts for the rest, plus four first attempts that passed on rerun. The suites over two minutes were never the only one to report a defect in CI. Limit: it could not see what they catch on an author's machine before a push; 23814d2fe credits `shiploop-keepalive` with one such catch. Six quick runs passed while `main` was broken.

**Proposed, not decided.** (1) A release gates on the other 176 suites (67 suite-minutes, an estimated 5 minutes) plus any slow suite whose sources changed, and everything runs nightly; `plan-dispatcher-mutants` (679 s), which tests the tests, goes nightly first. (2) `fast` runs on every push. (3) Fix the flaky 1 s barrier cases in `test-harness`.

## 2026-12-22: replaying the slimmer release gate before building it

Status: **interim** (a timing model, not CI runs). The owner approved "skip the 26 suites over two minutes unless the release changes their code; run everything nightly", on an estimate of about 5 minutes a release. **That estimate is wrong for the rule as stated.** Replayed over the 74 releases of the four weeks to `origin/main`, each against its previous release, `plugins/` excluded, four runners of four jobs, costs from `suite_durations.json`:

| Which slow suites a release runs | median min | releases at 7 min or less |
|---|---|---|
| today's changed-file rule (`suite_catalog.targeted`) | 14.1 | 12 of 74 |
| the same without hub expansion | 13.2 | 12 |
| only those whose own test file changed, or same name | 8.6 | 34 |
| none (nightly only) | 5.2 | 74 |

`shiploop-keepalive` (12 min) and `shiploop-actual-improve-cli` (9 min) are selected by 55 releases each, and one of them alone sets the wall time.

**Alternative that keeps every suite.** The same model for the full catalog: 4 runners 13.1 min, 8 runners 12.7; with the 11 files over six minutes split by test class, 8 runners give 6.5 and 12 give 5.7. Untested: that class costs split evenly, and that real runs match (the model says 13 where the last full run took 17, with fixed, uneven groups). Free-plan public repositories run at most 20 jobs at once.

## 2026-12-22: long suites run nightly, not at release

Status: **firm** for the decision; timing not yet measured. The owner chose "slow tests nightly only" over splitting the long files across more machines. A release now waits for the `release` tier: 176 suites, four shards of 16.8 suite-minutes each, so about 5 minutes at four jobs a runner (estimated). The 26 long suites run in the full tier, now daily instead of weekly. Accepted risk, as put to the owner: a release can ship a break only those suites would catch, seen the next day. History behind it: main stayed red for up to 8 runs in a row, so the daily run has to be watched. The split-and-more-runners option stays open if the risk bites.

**First real release-tier run** (51101531514, e7c614a5a): all four shards green, 5.5 minutes end to end. **Independent review** (Opus) then found: a release pushed together with source edits could run fewer suites on push than the edits alone would (7 of 109 past release pushes); the gate ignored a failed full run of the same commit; and the daily run starts hours late with nothing reporting red (4 of the last 8 scheduled runs failed). Fixed: such a push runs full; the gate refuses a commit whose newest finished full run failed; `release-push.py` prints the latest scheduled run, without blocking.

## 2026-12-22: short suites on every push

Status: **firm**; owner: "this would be valuable". A quick run now adds the `fast` group (suites recorded at 15 s or less, plus `shiploop-head-order`) as its own job. Of the 29 red runs reviewed above, 24 failed in a suite this group holds (reviewer's replay of the logs, not rerun). Quick pushes had a 1.8 minute median longest job; `fast` takes about 3 minutes, so a push's answer may arrive a minute or so later. The summary step passes that job no change base, because the group takes none.

## 2026-12-22: the testing rule

Status: **firm** (owner: "write the rule"). Recorded in `AGENTS.md`, Testing. Two limits known at writing: nothing alerts on a red daily run, and the local `quick` gate still takes 6 to 8 minutes on this Mac when its selection includes `shiploop-keepalive` (measured in this round's four local runs, 381 to 465 s).

## 2026-12-22: alert on a red daily run

Status: **built, never fired**. Owner: "add the alert". A scheduled run now ends with a job that opens one public issue, "Daily full run is red", adds to it while runs stay red, and closes it on a green one. It holds the run link, the commit and the two job results. Unit tested against a fake `gh`; the job runs only on the schedule, so its permission to write issues is untested until a scheduled run.

**Fired for real, 2026-12-22** (owner: "fire a test"), from a temporary branch with the test jobs switched off and the title marked `[test]`. A red dispatch (51111726998) opened skill-craft issue 37 as the Actions bot and a green one (51112015991) closed it, so the job's token may write issues. That first issue named nobody, and whether the owner watches the repository could not be read, so the alert now mentions the repository owner; a second round (51112360985, 51112702539) opened issue 38 with the mention and closed it. Temporary branch deleted. Status: **firm** for open and close; whether the notification arrives is the owner's to confirm. This supersedes "built, never fired" above.

**Delivery confirmed, 2026-12-22.** The owner's GitHub inbox, filtered to this repository, lists issue 38 with reason "mention". Issue 37, the same alert without the mention, is not listed, so the mention is what made it arrive. Status: **firm** for the GitHub inbox; email delivery was not checked.

## 2026-12-28 — A focused check for a single prompt-only card

The owner approved a narrow exception to the December 22 every-push decision.
For one existing prompt-only card and optional change notes for that skill, run
frontmatter, marketplace packaging, installed invocation and all directly affected
checks. Keep broader checks on other edits and preserve release and daily coverage.
A failure outside the targeted set can surface later. Revisit these mappings if a
later release or daily run catches a missed reader.

We dispatched quick on identical Shape and Ship edits from the same source
baseline. Each edit appended a comment and added a change note. Manual dispatch
exercises the last-commit selector and matrix. A real push also verifies the
release boundary in the planning job.

| Hosted run | Elapsed | Sum of job seconds | Executions | Result |
| --- | ---: | ---: | ---: | --- |
| [Fast beside quick](https://github.com/whichguy/skill-craft/actions/runs/52198366245) | 180 s | 214 | 124 | Passed, 115 distinct suites |
| [Four disjoint groups](https://github.com/whichguy/skill-craft/actions/runs/52198917811) | 131 s | 367 | 115 | Passed, rejected for runner cost |
| [Focused card](https://github.com/whichguy/skill-craft/actions/runs/52199852653) | 75 s | 51 | 3 | Passed, adopted |

Elapsed uses the Actions run list timestamps, including queue time. The focused
attempt detail updated one second later. Job seconds sum parallel job durations,
excluding skipped jobs. The focused job itself took 31 seconds, including setup.
These are individual observations. A card with a slow direct reader can take
longer. Sail deliberately retains its navigator contract, even though that
suite normally runs nightly.

## 2026-12-28 — Release qualification and duplicate push work

The [baseline release](https://github.com/whichguy/skill-craft/actions/runs/52196439819)
used 1,213 job seconds and elapsed 373 seconds. Its
[main push](https://github.com/whichguy/skill-craft/actions/runs/52197233934)
repeated all 178 suites in 420 seconds and 1,188 job seconds. Those two sets of
receipts supply mean scheduling costs in `suite_durations.json`. Keep coverage
thresholds separate. Preserve FIFO submission within each group because the
prior longest-first experiment caused contention.

The [first eight-group run](https://github.com/whichguy/skill-craft/actions/runs/52198910768)
failed after 234 seconds. The selection tests caught missing timing rows and
spurious reader matches through the suite catalog. Exclude the catalog from
helper text expansion, keep its explicit infrastructure escalation and register
the release reuse suite as a release consumer.

The [corrected eight-group run](https://github.com/whichguy/skill-craft/actions/runs/52199845853)
passed in 223 seconds using 1,292 job seconds. All 178 original suites passed
once, plus the two new checks. Wall time fell 40% and job time rose 6.5%.
Release flow took 97 seconds versus 137 in the dispatch control. Plugin sync
took 137 versus 158. Batching the pre-write link scan keeps per-copy checks.
These observations combine runner variation, grouping and script changes.
They do not isolate the effect of batching.

A local replay against GitHub verified the baseline dispatch with its four
expected groups in 1.58 seconds. Asking for eight groups correctly refused it.
A real post-release push with the new matrix remains to be measured. The
planner still checks the pushed boundary and runs full wherever required.
