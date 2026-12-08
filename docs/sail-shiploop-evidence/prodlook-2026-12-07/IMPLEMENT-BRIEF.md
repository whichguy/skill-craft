# Brief: build the candidate wording into ShipLoop (worker: Opus, xhigh)

Worktree (yours alone): WT = /Users/dadleet/src/skill-craft/.claude/worktrees/sf3-wording-40e954 (branch sf3-wording-40e954).
Read first and obey: /private/tmp/claude-501/s/574173668006/scratchpad/sail-fixes-40e954-worker-rules.md (edit only inside your worktree; no git writes: no add, commit, stash, checkout, reset; a failing test first; no model sessions; safety). Also read /Users/dadleet/src/skill-craft/AGENTS.md ("Conventions" and "Decisions": edit only source, never release output; a skill change needs a change note).

## What to build
The exact old and new wording is in /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/CANDIDATE-TEXT.md. Build ONLY the pieces named on the line "INCLUDED:" at the end of this brief. All of them are edits to stage text in WT/skills/shiploop/scripts/shiploop_prompts.py; make each edit in place, change no other sentence, and keep the file's line-wrapping style.

If E3 or E4 is included, the stage result gains one OPTIONAL field, `break_checks`: a list of objects `{"id", "break", "failure"}`, all three non-empty strings.
- Find how the `test` and `system-test-author` stage results are validated and stored (start from how `mutant_dispositions`, `red_na` and `added_tests` are declared, shape-checked, refused and carried: `shiploop_test_loop.py`, `shiploop_prompts.py`, and whatever module holds the per-stage result field lists and the result template printed in the packet). Add `break_checks` the same way as the nearest optional evidence field: accepted when absent; when present its shape is checked with the same kind of refusal message the neighbours use; it is written into the stored result so later stages and a reader of the run folder can see it. It must appear wherever the packet prints the stage's result template or field list, for both stages, since a model fills fields it is shown.
- Add NO refusal for a missing `break_checks` and no new gate. If the code has an existing, cheap "notice" mechanism (a line printed with an accepted result, as the test-spec stage's coverage notice is), use it once: at `system-test-author`, when a `system_commands` row has `"host_dependent": true` and `break_checks` names none of that row's ids, print a notice that the row's cases were not shown to fail. If there is no such mechanism within reach, add none and say so in your report.
- Mirror the new duty in the reference guide the packet points to only if that guide already describes the neighbouring field (`mutant_dispositions`) or the system-test catalog in a way that would now contradict the packet; otherwise leave the guides alone. Say which you did.

## Tests
- Before editing, find every test that pins the sentences you will touch or counts packet sizes or result fields (grep the repo's test/ for distinctive words of the old sentences, for `mutant_dispositions`, and look at test/shiploop-handoff.test.py, test/shiploop-guidance.test.py, test/shiploop-packet-bounds.test.py, test/shiploop-stage-spec.test.py, test/shiploop-test-loop.test.py, test/shiploop-navigator-contract.test.py). Run them first and save the "Ran N tests ... OK" lines.
- Failing first: add tests that fail before your change and pass after: (1) each included new sentence is present in its stage's packet text; (2) for `break_checks`: a well-shaped value is accepted and stored for each of the two stages, a mis-shaped one (not a list; an item missing `failure`; an empty string) is refused with a message that names the field, and a result without the field is accepted as before; (3) the notice, if you built it. Save the failing output before the change.
- After: run every suite you touched or that pins the packets, plus `python3 -B test/test-groups.test.py`. If a packet-size bound fails, do not raise the bound silently: report the old and new sizes and the bound, and raise it only if the bound is a pinned measurement of the current size (say which).
- Lint as the other workers did: `ruff check --select E9,F,B023` on the files you changed (report new findings only), `python3 -m py_compile` (remove any .pyc you create, by literal path), `git -C "$WT" diff --check`.

## Change note
Create WT/changes/shiploop/break-proof-and-interface-lines.md in the format changes/README.md describes (read it and one existing example in git history, for instance the note the commit d72cb2128e84f1bc3a7d7027758c634cea9362e6 added). `bump: minor` if `break_checks` is built (a new result field), else `bump: patch`. Two or three plain sentences for a user of ShipLoop: what a run now does differently.

## Report (short)
1. Each included piece: file, the stage, and the final sentence as it now reads (quote it).
2. `break_checks`: where it is declared, checked, stored and shown; whether the notice was built.
3. Tests: failing-first output lines, then the "Ran N tests ... OK" line of every suite run after. Packet sizes before and after for the four stages touched.
4. Lint results.
5. `git -C "$WT" status --short`.
6. Anything in this brief that was wrong, decisions you had to take, and anything you saw and did not change.
Evidence files (before/after outputs) go to /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/implement/ .

INCLUDED: E1, E2, E3, E4, E5 (all five).
Notes learned since this brief was drafted:
- E5's constant `_PLAN_RECORD_INTERACTIONS` is used by the `step-plan` duty (its item 9), not by `plan`; CANDIDATE-TEXT.md's heading says "plan stage" loosely. Edit the constant where it is defined, and report every stage whose packet text changes because of it.
- This build is first used for an experiment (a real run from this branch with `--source checkout`), so the stage results MUST accept `break_checks` at `test` and `system-test-author` without refusing; that is the one part that cannot be left out.
- Mkdir the evidence folder yourself.
