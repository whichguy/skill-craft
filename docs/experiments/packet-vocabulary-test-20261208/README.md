# Packet vocabulary test, 2026-12-08: evidence

Evidence for `test/shiploop-packet-vocabulary.test.py` and `docs/packet-vocabulary-test-journal.md`. The measurements
were taken in worktree `optimistic-shtern-fe7c3d` at commit 87e3c430afc4821ea36883949f323d76f29629e1. The probe
material comes from commit ab669aa72aeced8ff0ee8285fe6ec937a574a316, under
`docs/experiments/script-driver-probe-20261208/vocabulary/` (`vocab.py`, `../probe.py`, `evidence/map.json`). That
commit is on branch `test/navigator-contract-flake-fa3c73`, not this one. Local paths in the saved outputs are replaced
by `<checkout>/` and `<case worktree>/`.

| File | What it is |
|---|---|
| `source-compare-walk.txt` | The CLI walk compared with the in-process walk, stage by stage, with paths normalised. It gives line counts, differing lines and member verdict changes: 176 lines and 0 changes. |
| `source-compare-graph-dry-run.txt` | The CLI walk compared with `shiploop graph-dry-run --scenario delivery --format json`, taking the first event per stage: 776 lines and 63 verdict changes, listed. |
| `probe-cli-walk-head.log.txt` | The probe's own CLI walk at HEAD: per-stage counts under the probe's rule M (unreviewed, no exclusions), and its time (1:49.30). The repeated "Not committed" lines from the fixture are removed. |
| `key-form-count.txt` | For each of the table's 23 key-set rows: whether the Result template shows the object whole, in part or not at all, and which members a JSON-key check would flag. 13 rows whole (0 members), 6 part (13), 4 none (12). |
| `runs/summary.txt` | The final test file run alone at HEAD and in the six case worktrees: exit code, wall time, pass count. |
| `runs/<case>.txt` | Each of those runs' full output. |
| `scripts/walk.py` | The in-process walk used for the measurement. The test's `render_packets` is the same walk. |
| `scripts/compare.py` | The comparison. It imports the probe's `vocab.py` and needs the probe files beside it, as `probe/vocabulary/vocab.py` and `probe/probe.py`. |
| `scripts/key_form_count.py` | The key-form count, reading this checkout's test table and a folder of walk packets. |

To regenerate, run from the checkout root. `S` is a scratch folder holding the probe files (`probe/probe.py`,
`probe/vocabulary/vocab.py`, `probe/map.json`) and the scripts:

```sh
# CLI walk (probe), about 110 s
env SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off SHIPLOOP_KEEPALIVE=off XDG_STATE_HOME=$S/state TMPDIR=$S/tmp \
  python3 -B $S/probe/vocabulary/vocab.py check "$PWD" $S/probe/map.json head $S/out/head-cli
# in-process walk, about 8 s
env SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off SHIPLOOP_KEEPALIVE=off XDG_STATE_HOME=$S/state TMPDIR=$S/tmp \
  python3 -B $S/walk.py "$PWD" $S/out/walk walk core
# graph dry run, about 0.5 s
python3 -B skills/shiploop/scripts/shiploop graph-dry-run --scenario delivery --format json > $S/out/dry-delivery.json
# comparisons and key-form count
(cd $S && python3 compare.py "$OLDPWD" probe/map.json out/head-cli head out/walk walk)
(cd $S && python3 compare.py "$OLDPWD" probe/map.json out/head-cli head out/dry-delivery.json dry)
python3 -B docs/experiments/packet-vocabulary-test-20261208/scripts/key_form_count.py $S/out/walk
```

To repeat the case runs:

1. Add a detached worktree at each commit:
   - #39: parent 7923e66a7c4054197f37fb4abe12c807b5571802, fix 658b5b237e5c37904f5cdc01b898dc1e3e13ac87;
   - #32: parent 2cf6cf7b0fe38ea5dcebd2ccc0fff2ca290b20ce, fix ec2288f8f78569854a4764c135267087dd4f7492;
   - #6: parent 438927e365987071c275aa0a998d413f5e8ba1de, fix d72cb2128e84f1bc3a7d7027758c634cea9362e6.
2. Copy the test file into each.
3. Run `python3 test/shiploop-packet-vocabulary.test.py` there.
4. Remove the worktrees.
