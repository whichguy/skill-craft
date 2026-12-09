# Port brief: main moved under the CloudyBot edit

While you worked, another editor committed to local main:

`8fcafad3c test(shiploop_e2e): add immediate/sticky auto-scroll and collapsed-by-default grouped tool calls for breezybot & cloudybot` (20:52), on top of `d7de216ab` (a journal-only commit), on top of your base `c23c9738d`.

It changes three things your edit also touches. The request is one JSON line, so Git cannot merge the two; the
port is done by hand, on the text.

## What 8fcafad3c changed (compute the exact delta yourself; this list is for orientation)
`cloudybot` prompt, 105,028 → 106,007 characters, three markdown lines, six spans:
1. Old section 8, first bullet (the long sentence you split per 2.E), in the composer part: after
   `that clears immediately on send` comes `, **immediately renders the committed prompt optimistically and
   force-scrolls (`auto-scroll`) straight to the executing prompt on commit while staying scrolled to the bottom as
   incoming tool calls and assistant messages arrive** (pausing when the user scrolls up manually and surfacing a
   one-click **`Jump to latest`** button until clicked or another prompt commits),`
2. Same bullet, in the tool-trace part: `while pairing every tool invocation` became `while grouping contiguous tool
   invocations inside a turn into one **collapsed-by-default** container (`N tool calls · <tool summary> · <status>
   · <elapsed>`, auto-expanded only on tool errors while lifting Approval Cards and assistant prose visibly outside
   the fold) that expands to **`Expand All Details`** / **`Collapse All Details`** and pairs every individual tool
   call`
3. Old 9.1 (now 8.1), the UI test tier line: after `DOM `.value` clear after send` comes ` -> immediate optimistic
   prompt **auto-scroll** + sticky incoming stream scroll + **`Jump to latest`**`
4. A scenario line (old line 228): after `Xs · N steps`, plus ` comes `**collapsed-by-default** grouped tool
   containers (`Expand All Details`, `; `(`Request`/`Response`` became `with `Request`/`Response``; and
   `Artifact`).` became `Artifact`) and immediate prompt-commit + sticky incoming-message **auto-scroll** with
   **`Jump to latest`**.`
`breezybot` prompt: changed too (57,980 → 58,944). Not yours to touch; it must end up exactly as main has it.
`test/shiploop-e2e-cloudybot.test.py`: four pins (`"auto-scroll"`, `"Jump to latest"`, `"collapsed-by-default"`,
`"Expand All Details"`) added to two clause lists (the CloudyBot one and the BreezyBot one).

## What to do
1. Save your finished work outside the worktree first: the final transformed prompt text, and
   `git -C <worktree> diff -- test/shiploop-e2e-cloudybot.test.py test/shiploop_e2e/README.md` as patch files, under
   `/private/tmp/claude-501/s/945974794774/scratchpad/cloudybot-apply/`.
2. Compute the exact delta: the `cloudybot` prompt at `c23c9738d` against the one at `8fcafad3c`
   (`git -C /Users/dadleet/src/skill-craft show <commit>:test/shiploop_e2e/cases.json`), as changed spans with
   context. Confirm it is the six spans above and nothing else; report any difference.
3. Apply each span to your transformed prompt, at the place where that text now lives (the composer sub-bullet and
   the tool-trace sub-bullet of new section 7, new 8.1, the renumbered scenario). Each is an exact-anchor
   replacement asserting one occurrence. After the port, re-check that no sentence in section 7 exceeds 1,000
   characters; if span 1 or 2 pushes one over, split at a natural boundary without dropping words, and say so.
4. Move the worktree's base to main. The branch has no commits, so: restore the three tracked files in the worktree
   to their committed state (`git -C <worktree> checkout -- test/shiploop_e2e/cases.json
   test/shiploop-e2e-cloudybot.test.py test/shiploop_e2e/README.md`, only after step 1's copies are verified
   readable and non-empty), then `git -C <worktree> merge --ff-only 8fcafad3c` (if main has moved again, use
   `git -C /Users/dadleet/src/skill-craft rev-parse main` and tell me; if the request changed again, repeat steps
   2 and 3 for the new delta).
5. Write the ported prompt and the platform source into the worktree's `cases.json` (same byte-exact JSON writing as
   before; the diff must show only the `cloudybot` prompt and source lines, and `breezybot` must equal main's).
   Re-apply your test edits on top of main's test file (`git apply --3way` of your patch, or by hand): the result
   must hold main's four new pins in both lists plus all your brief-section-3 changes. Re-apply the README change
   if you made one.
6. Rerun every check of the edit brief's section 5 on the result, with the lost-line proof (check 6) run against the
   prompt at main's HEAD this time. Report as in section 6, plus: the delta you computed, where each span landed, and
   `git -C <worktree> log -1 --format=%h` with `git status --short`.

Same rules as before: nothing committed, nothing pushed, no edits in the main checkout.
