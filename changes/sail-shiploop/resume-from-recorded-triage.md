---
bump: minor
---
`--resume` no longer re-runs a cycle that was already run and judged: when its material fix never started (for example after `HALT_MAX_CYCLES`), it applies the recorded findings directly.
A fix interrupted mid-way is rolled back on `--resume` before the merge from repo `HEAD`: the improver's partial work is kept at `refs/shiploop-sail/<campaign>/<case>-interrupted-c<n>`, a material fix is applied again, and an unfinished trivial fix is dropped. A signal during review or judgment now halts before a fix starts.
`VOYAGE.md` has a new "When a voyage halts" table: what each halt status means and what `--resume` does next.
