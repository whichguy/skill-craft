| task | pass v0 | pass base | turns v0 | turns base | calls v0 | calls base | errors v0 | errors base | writes v0 | writes base |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| R2 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| R3 | PASS | PASS | 2 | 2 | 1 | 2 | 0 | 1 | 0 | 0 |
| R4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| R5 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| R6 | PASS | PASS | 3 | 3 | 2 | 2 | 0 | 0 | 0 | 0 |
| R7 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| W1 | PASS | PASS | 3 | 4 | 3 | 7 | 0 | 0 | 1 | 4 |
| W2 | PASS | PASS | 3 | 3 | 2 | 6 | 0 | 0 | 1 | 5 |
| W3 | PASS | PASS | 4 | 4 | 4 | 5 | 0 | 0 | 1 | 2 |
| W4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| W5 | PASS | PASS | 3 | 4 | 2 | 10 | 0 | 0 | 1 | 8 |
| W6 | PASS | PASS | 3 | 5 | 3 | 8 | 0 | 0 | 1 | 1 |
| total | 13/13 | 13/13 | 33 | 37 | 23 | 46 | 0 | 1 | 5 | 20 |

## Stated limitations (both arms alike)

Claude Code (`claude -p`, OAuth login) adds these blocks to every run, in both arms, and no flag,
setting or environment variable on this machine removes them while keeping the login
(isolation probe, 2026-12-08):

- the identity line "You are a Claude agent, built on Anthropic's Claude Agent SDK."
- the tool-calling preamble and a "Some tools are deferred and not listed above..." note
- the instruction "If you intend to call multiple tools and there are no dependencies between the
  calls, make all of the independent calls in the same block...". A raw Messages API call (the
  product) would not carry this instruction; it may raise parallel tool use in both arms.
- a `# Environment` block (working directory, not a git repo, darwin, zsh, OS version, two safety bullets)
- the model and knowledge-cutoff line, "Today's date is ...", and a reasoning-effort tag
- a system-reminder with the user's Claude account email (`# userEmail`)

No CLAUDE.md, hook text, memory, skill or plugin listing reached the model; the only tools were the
arm's MCP tools (`mcp__sf__*`).

## Pre-run changes (made before any model task ran, decided by the coordinating session)

- R2, R3, R6, R7: pass = every expected name (or case number) is present. A name from outside the
  expected set no longer fails the run; it is recorded as `extra_names` (column above, result.json).
  tasks.md rows R2, R3, R6 still say "and no other ... name"; the check no longer enforces that.
- R7 rewritten (tasks.md row and message): the old filter (open, High, Texas) matched no case. New:
  open, Low priority, Account.Industry = 'Energy' (2 cases in this org). Every open case in the org
  is Low, so the priority filter does not narrow the set here; industry and IsClosed do.
- v0 sf_search: runs SOSL twice, the words as typed (spelling correction applies) and with a
  trailing `*` (prefix), union without duplicates, typed-form hits first, capped per object.
  (A trailing `*` alone switches off spelling correction: "Gonzales*" finds nothing.)
- Baseline arm: tool failures are `ok:false` JSON with MCP isError NOT set, as in the product.
  v0 sets isError on failures. `error_results` counts failures by content in both arms.
