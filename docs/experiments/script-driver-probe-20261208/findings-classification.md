<!-- Saved 2026-12-08 from the report of an Opus agent this session delegated to (classification only; it changed no files). Every class is that agent's judgment (inferred); the facts behind each finding were read from the sources it cites. The probe in README.md then measured three of the ten class-A findings (#39, #32, #6): a template-filling driver missed all three. -->

## What recent real ShipLoop runs found, and what could have caught each finding earlier

I classified 43 distinct findings, newest first (2026-12-07 back to 2026-12-02). Every class assignment is my own judgment, so all of them are inferred. The facts behind each finding were read from the sources.

**Source keys.** Paths are under `/Users/dadleet/src/skill-craft/.claude/worktrees/gifted-feynman-9de788/`.
- **L:n** is `test/shiploop_e2e/LEARNINGS.md`; n is the line of the section heading.
- **S** is `docs/sail-shiploop-journal.md`.
- **M** is `docs/message-design-journal.md`.

| # | Finding | Source | Class | Reason |
|---|---|---|---|---|
| 1 | First Spec revision called the largest page number a "default"; pages past it returned HTTP 400 | L:11525 | C | the model's Spec choice |
| 2 | Third run's Spec still called the numeric limit a default; a later review fixed it | L:11533 | C | the model's reading |
| 3 | A launch was refused because the control run still held the harness port | L:11525 | D | harness |
| 4 | Until Loop replies were 10–22 KB, over the host's 10,240-character cut (25 to 48 cut per run, about 45% of the context) | L:11422; S 12-07 "A4" | A | size is fixed by the contracts; the host cap itself is D |
| 5 | Mutation gate made 0 mutants for client JS held in a string in the server code | L:10828, L:11096, L:11422; d72cb2128e84f1bc3a7d7027758c634cea9362e6 | B | needs a real product's file layout |
| 6 | test-spec Result template leaves out `mock`, which the validator requires | L:11422 | A | template and validator disagree |
| 7 | Harness mutation scorer treats check and e2e scripts as product code | L:10659, L:11422; b8a9a414ff5fa6934e977497a12df68fbabb0e84 | D | grader |
| 8 | Harness drops `red-check` failures, raises a false repeated-failure alert, and books cut outputs to the wrong command | L:11422 | D | harness accounting |
| 9 | Reviewer prompt (223 KB) was cut at its tail by the host's input limit | L:11422 | D | harness or host |
| 10 | Dossier's rework count is always 0; flow page shows no reads on non-Claude hosts; ledger view cut at 6,000 characters | S J7; b10074822adcd78273843928e0402338b6faa4bf | D | Sail readers |
| 11 | Sail state not saved between a finished fix and the next launch, so resume reran the improver | S R5; 735012a3e1023e86e73eb9f952336af041a5e184 | D | Sail engine |
| 12 | Repair session got the last 40 log lines; the failing test was 77 lines up | S J4 | D | Sail |
| 13 | A silent dossier counted as proof that a fix worked | 243a2ecc06e872440f03a4c2e87c213f738633e4 | D | Sail |
| 14 | Builds' own page checks miss defects: 8 of 24 planted page defects caught; the narrow-width check cannot fail under phone emulation | S T3 | C | what the model built |
| 15 | Sol builds keep their page check in the run's scratch folder, not in the product (0 of 5 caught) | S "Checks 1b and 1c, scored" | C | the model's choice |
| 16 | Guides named only by path are not opened (UI guide; behavioural guide opened in 0 of 26 Sol runs) | S L6; M F3 | C | the model skipped reading |
| 17 | `INTERACTION_DESIGN` text appears in no packet (found by reading, not by a run) | M F8 | A | a packet assertion would show it |
| 18 | Built designs have no logger or health check, and answer "no" to the messaging question | M F2, F7 | C | design quality |
| 19 | A quick-tier lint test flaked under load and triggered a 37-minute repair session | S 12-07 "A5" | D | test apparatus |
| 20 | Deferred step-plan packets and their refusals leave out the concerns schema and `CONCERN_IDS` | L:11336 | A | packet text missing on that path |
| 21 | After a send-back, the model took uncommitted edits as the base the expectations are checked against | L:11336 | C | misread |
| 22 | Model hand-wrote the script-owned `-done.json` after lost context; came back after a text fix | L:10659, L:11251 | C | behaviour after compaction |
| 23 | Delivered docs keep stale "open due system-test" notes | L:11251 | C | model's documents |
| 24 | Assumption check refuses `#anchor` suffixes that `evidence_refs` accepts | L:11169 | B | the model chose that form |
| 25 | Milestone narratives skipped (5 of 6) when inside compact envelopes | L:10554, L:11169 | C | model skipped |
| 26 | CLI slips: deep run path mistyped about 5 times a run; missing `--run-dir` or state fence after resets | L:10371, L:11422 | C | model slips |
| 27 | Mutation gate mutated the `scripts/browser-e2e.mjs` file that ShipLoop's own guidance recommends | L:11015 | B | real layout |
| 28 | Living-file check refuses the bold-code opener `- **`AD-1`**` | L:11015 | B | model's formatting |
| 29 | Outer system-test reruns a regression command whose output was already captured | L:11096 | A | visible in receipts |
| 30 | Sail resume threw away a finished cycle and its two admitted findings | S Finding 1 | D | Sail |
| 31 | Browser test landed in the default `node --test` run (twice, under different paths) | L:10828, L:10928 | C | model's file placement |
| 32 | `host_dependent` missing from step-plan packet; the drift check runs only at system-test | L:10928 | A | packet and check gap |
| 33 | Model ran `rm -f` on script-owned loop files (22 times) | L:10828 | C | wording acted on |
| 34 | Transient-path notice misses the `RUN/` and `WORKTREE` shorthands | L:10756, L:10828 | B | model's document content |
| 35 | Inner-stage outcome check runs first and hides the unwrap diagnostic | L:10659 | A | refusal ordering |
| 36 | Mutants drawn from `<style>` CSS and `package.json` | L:10554, L:10659 | B | real files |
| 37 | Close-out text says to chain commands while the callback rule forbids chaining | L:10554 | A | contradictory packet text |
| 38 | Model wrote a test that probes fixed port 3000, which broke grading | L:10554 | C | test design |
| 39 | release-plan packet does not list the allowed `suite` values | L:10371 | A | template and validator disagree |
| 40 | prepare's `.gitignore` not committed before the first work item's base, so item commits omit it | 6a71194e6480477871dc8734aef8a8b8747b4b40 | A | commit bookkeeping |
| 41 | Callback rule did not name `&&`, `\|\|` or newline, so the host chained callbacks | 6a71194e6480477871dc8734aef8a8b8747b4b40 | C | wording acted on |
| 42 | Harness telemetry: compactions reported as 0; narrative, commit and flag miscounts; cut commands flagged as glue | ba3a9ba958e31e073e0b1fa32c92ba21a033559b | D | harness |
| 43 | Improver named a held-out file, or hit its 2,700 s limit, halting voyages on rung 1 | S 12-04 voyage table | D | Sail |

**Counts:** A 10, B 6, C 15, D 12.

**Not classified, or borderline:**
- **Not defects.** "A voyage ends on a run that draws no finding" (S Finding 3, R3, A3) and packet growth on `hello` from 479,703 to 579,531 characters (S R1) are trends, not defects.
- **Outside the cap.** Product choices left to chance (S O4–O6) were left out. The Ratchet and platform-knowledge journals (2026-11-21 and 11-22) were not reached.
- **Older commits read but not counted.** They lean A:
  - 4bc48df9414a151741b48087b752b9f91a521bdb: the Hub link sat past the host's cut; the packet asked for `skills_used`, which the validator rejects; a refusal did not name the `id` key.
  - 46ab1fc0b77d6c7fd7b82df0d99686168f8cb6d7: a hint said `assumption:<id>`, the check wants the bare id.
  - 5c4edd2c145f09959c222b40bce470f691be751d: an Until Loop script hung waiting on stdin in a terminal; this would be A or D, and needs a terminal in the driver.
- **Borderline calls.** #4 is A or D. #24, #28 and #34 are A or B. #22 and #31 are C even though the fixes were packet text.

**What the counts mean for a scripted-driver step (inferred).**
- **A, 10 findings:** canned results through the real scripts would have caught these: template-vs-validator gaps (#6, #39), packet text missing on one path (#20, #32), contradictory instructions (#37), refusal ordering (#35), commit bookkeeping (#40) and reply size (#4). Most only show if the driver asserts the packets and sends malformed results. A happy-path run that passes would see few of them.
- **B, 6 findings:** these need replayed real worktrees or results, mainly mutation scope and regexes meeting model-chosen formatting. Replay is already used informally: 438927e365987071c275aa0a998d413f5e8ba1de replayed 88 saved Until Loop replies, and d72cb212 probed the saved battleship `server.js`.
- **A and B together, 16 of 43 (37%):** each was otherwise paid for with a 20–45-minute run plus review; one `hello` cycle took 63.9 minutes (S R7).
- **C, 15 findings, need real models:** behaviour after lost context, guides not opened, and the quality of the product and its tests. Text fixes for this class recur: 2 of 6 came back in the S 12-04 count.
- **D, 12 findings, mostly in Sail and the harness:** a ShipLoop driver would not catch these. Sail's own resume bugs were reproduced with mocked sessions (S Finding 2; 735012a3), which is the same technique applied to the harness.
