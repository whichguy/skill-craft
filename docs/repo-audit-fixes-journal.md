# Repo audit fixes

## Round 1, 2026-12-22

**Question.** Which instructions in this repository say something that is no longer true, and can they be fixed
without changing what any skill does?

**Method.** An audit of `origin/main` at `997d4a02d` listed candidates. An independent reviewer challenged the
plan before any edit, two workers implemented it on separate files, and a second independent reviewer checked
the finished commits. No model run, live host run or release was made.

## What changed

| Fix | Commit subject |
|---|---|
| ShipLoop's card said state version 7; the code is 11. A test now ties them | Name the state version ShipLoop supports in its card, and test it |
| Guides and Ask Agent still described ShipLoop's implementation chain, retired 2026-10-29 | Remove instructions for ShipLoop's retired implementation chain |
| "5 standalone skills" (there are 13); attributes for removed Backchain paths | Drop hand-written skill counts and attributes for removed Backchain paths |
| skill-interop gave two installer commands that exit 64 and predated Cursor and Antigravity | Make skill-interop's hosts and install routes match the installer |
| rubric-eval's ShipLoop review frame: the generator found 0 guide locators and exited 0 | build the review-packet frame from the Improve handoff, reproducibly |
| In Parallel defaulted to 5 workers on a host that runs 3 | default capacity to the detected host's worker limit |

The commit messages hold the evidence, the exact checks and the unknowns.

**Checks.** `test/run-all.sh --group quick --changed-from 997d4a02d`: 51 suites, PASS, 486 s. The two later text
commits reran the eight suites they touch. `check-release-boundary.py` and lint on changed Python passed.

## Findings

- **Interim.** Since the Improve handoff took over the plan review's guide locators, the saved rubric frame no
  longer matched what a review receives. Results on the new frame (source `f523af976dea`, 19 locators) are not
  comparable with rounds on the old one (`a99ba114577c`). No test notices a stale committed frame.
- **Unknown.** Whether the removed chain instructions had changed any ShipLoop plan. No live run was made.
- **Unknown.** Whether 3 workers are reached under In Parallel on Codex, where a coordinator also takes a slot.
  No live Codex run was made.

## Not done

- `acead742` (branch `claude/sharp-heyrovsky-a9da7a`), a Salesforce guide correction, is **not** on `main`. It
  applies cleanly to `997d4a02d` and `shiploop-guidance` passes with it (121 tests). Its author left it without a
  `No-E2E-Round` trailer on purpose, so landing it would make the next release that includes ShipLoop refuse
  until an E2E round or an owner waiver.
- No release or host refresh. The change notes are pending, so the next release will include them.
- Skill merges or retirements, dropping hosts, and moving evidence out of the repository are owner decisions.

## Round 2, 2026-12-22

- **Superseded:** Round 1's first "Not done" item. The owner waived the E2E round in chat ("Waive and land"), and
  the Salesforce guide correction from `acead742` is applied with that waiver recorded on its commit.
- Both of its Salesforce claims are supported by Salesforce's own documentation; neither was tried in an org.
