# `shiploop-loops` fails on a long checkout path: the probe

Test: `NavigatorLoopTests.test_rejected_done_stays_pending_then_names_only_the_stage_callback` in
`test/shiploop-loops.test.py`, run alone (`python3 -B test/shiploop-loops.test.py -k <name>`) from a `git archive`
export of the named commit placed at a folder whose full path has the given length. macOS, Python 3.15.1,
2026-12-07 about 22:57 to 23:01 PST.

| tree | checkout path length | result |
|---|---|---|
| 3d1740ad7a0835e11edc1df1b9d37ef27cb71779 (the voyage's tree before its fix) | 54 | OK |
| 3d1740ad7a0835e11edc1df1b9d37ef27cb71779 | 137 | FAILED |
| d63f87f7a933fd93626bbb2f04ad9759754c9828 (main) | 66 | OK |
| d63f87f7a933fd93626bbb2f04ad9759754c9828 | 80 | FAILED |
| d63f87f7a933fd93626bbb2f04ad9759754c9828 | 90 | FAILED |
| d63f87f7a933fd93626bbb2f04ad9759754c9828 | 96 | FAILED |
| d63f87f7a933fd93626bbb2f04ad9759754c9828 | 103 | FAILED |
| d63f87f7a933fd93626bbb2f04ad9759754c9828 with the one-line repair | 103 | OK (the test alone; the whole suite: 74 tests OK, 125.5 s) |

The failure each time: the left side of the comparison holds `context.spilled_to` (a file path) where the right
side holds the full request text. The voyage's worktree path was 103 characters long
(`<checkout>/.claude/worktrees/voyage-base-268668/.worktrees/sail-voyage-hello-4b84b5`); the work branch's
worktree, where the quick tiers of this evening passed, is 66; the CI runner's checkout is 42.

Cause, from the repair commit on the voyage's branch (7a1b31c8f1949513cfefee5dfddcb84c0e44bcd6, not on main):
`run_loop` returns the full receipt read from disk; the test compared it with `_stdout_packet(receipt)`, which
since 438927e365987071c275aa0a998d413f5e8ba1de moves the large fields to a file once the JSON is above 8,500
bytes. The receipt holds the checkout path several times, so a longer path crosses that size.
