# Plan-stage check of the message-design candidate (2026-12-07)

Four ShipLoop sessions, built from this worktree's files (`--source checkout`), each stopped once ShipLoop's `plan`
stage is accepted, so the spec and architecture each wrote can be read. Why, what is read and what each outcome
changes: `registration.md`.

## Launch (each as its own background task; any current directory)

```sh
D=/Users/dadleet/src/skill-craft/.claude/worktrees/message-design-3fc967/docs/experiments/message-design-20261207/check
"$D/launch-one.sh" a-sonnet claude claude-sonnet-5-5 medium "$D/request-a-roundtable.txt"
"$D/launch-one.sh" a-sol    codex  gpt-6.2-sol       medium "$D/request-a-roundtable.txt"
"$D/launch-one.sh" b-sonnet claude claude-sonnet-5-5 medium "$D/request-b-corner-shop.txt"
"$D/launch-one.sh" b-sol    codex  gpt-6.2-sol       medium "$D/request-b-corner-shop.txt"
```

Flags given to `run.py`: `--source checkout --prompt <request text> --host --model --effort --output`, plus two that change
nothing ShipLoop does: `--baseline <output>.baseline.jsonl` (keeps the harness's summary row out of the tracked
`test/shiploop_e2e/baselines.jsonl`) and `--timeout 7200` (`PROBE_TIMEOUT` at the top of `launch-one.sh`: the harness's
wall-clock bound for a plan-stage probe, since run.py otherwise has no deadline and resumes Codex without limit). Planning
review, delegation and seeding stay at their defaults.

Each writes `~/e2e-runs/d20261207-msgdesign/<label>/` (the run), `<label>.launch-log.txt` (the harness's output) and,
only if ShipLoop ends by itself without being active, `<label>.baseline.jsonl` beside it. The last line it prints says
whether the run was stopped after plan, ended on the deadline (read from run.py's `stopped` report line), or ended
before plan otherwise. A stopped run is not resumed.

## Files

- `registration.md`: the check's registration (decision, requests, sessions, what is read), written before any session.
- `request-a-roundtable.txt`, `request-b-corner-shop.txt`: the two requests, passed verbatim as `--prompt`.
- `launch-one.sh <label> <host> <model> <effort> <request-file>`: starts this worktree's `run.py` and the watcher, waits,
  runs `lifecycle.py cleanup` on the output, prints the outcome. Signals only its own children.
- `stop-watcher.py <output> after|inside <stage> <run.py pid>`: the README's S-6 watcher; writes `<output>/stop` once the
  stage is in ShipLoop's history (exit 0), exits 3 if run.py ended first, 4 if the stage was reached but run.py had
  already ended (no stop file either way).

## Where the readings are, in a stopped run `<out>`

- ShipLoop's run: `<out>/.shiploop-runs/<id>/run/`; its `state.md` history row with `"stage": "plan"` names the action,
  and the accepted plan result is `run/results/<that action>.md`.
- The built project's `docs/shiploop/spec.md`, `architecture.md`, `environment.md`: `<out>/.shiploop-runs/<id>/worktree/docs/shiploop/`.
- Codex sessions, what the model was given: `<out>/home/.codex/sessions/<yyyy>/<mm>/<dd>/rollout-*.jsonl`.
