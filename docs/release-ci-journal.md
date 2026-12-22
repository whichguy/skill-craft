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
