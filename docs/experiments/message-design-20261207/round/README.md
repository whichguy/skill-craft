# The E2E round of 2026-12-08 for the message-design candidate

Registered in `docs/message-design-journal.md`, section 12; results in the section after it and in
`test/shiploop_e2e/LEARNINGS.md`.

- `launch-round.sh <label> <checkout-root> <host> <model> <effort> <case>`: one whole delivery of a registered
  case through `test/shiploop_e2e/run.py --source checkout --case <case>`, built from `<checkout-root>`. It is
  `../whole/launch-whole.sh` with a case name in place of a request file. Output:
  `~/e2e-runs/d20261208-msgdesign-round/<label>`, the harness log beside it.

The four runs, each from the top of the candidate checkout:

```sh
D="$(git rev-parse --show-toplevel)"
L="$D/docs/experiments/message-design-20261207/round/launch-round.sh"
bash "$L" csv-sol    "$D" codex  gpt-6.2-sol       medium csv-report
bash "$L" csv-sonnet "$D" claude claude-sonnet-5-5 medium csv-report
bash "$L" ul-sol     "$D" codex  gpt-6.2-sol       medium user-listing
bash "$L" ul-sonnet  "$D" claude claude-sonnet-5-5 medium user-listing   # after ul-sol: the case leases port 3000
```

Evidence of each run is copied under `runs/<label>/` after it ends (documents, plan result, refused commands, file
list, `session.json`); no rollout, transcript or product code is kept here.
