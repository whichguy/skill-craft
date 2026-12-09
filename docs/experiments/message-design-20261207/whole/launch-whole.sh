#!/bin/bash
# launch-whole.sh <label> <checkout-root> <host> <model> <effort> <request-file>
#
# One whole ShipLoop delivery of the message-design whole-run check: run <checkout-root>'s E2E harness on the request with
# --source checkout (so it tests THAT checkout's ShipLoop: the candidate worktree, or a control checkout) and let the run go
# to its own end (no watcher, no stop file). Then stop what the run left (that checkout's lifecycle.py cleanup, which
# deletes no file), print run.py's exit code and outcome lines, and say where the delivered product is.
#
# Output folder: $HOME/e2e-runs/d20261207-msgdesign-whole/<label>; harness log beside it: <output>.launch-log.txt.
# Stops nothing by pattern: on SIGINT/SIGTERM it signals only its own child (run.py).
set -u

# The harness's wall-clock bound (seconds) for this experiment's session, passed as run.py --timeout; not a ShipLoop setting.
# run.py otherwise has no deadline and resumes Codex without limit.
WHOLE_TIMEOUT=14400

if [ "$#" -ne 6 ]; then
    echo "usage: $0 <label> <checkout-root> <host> <model> <effort> <request-file>" >&2
    exit 2
fi
LABEL="$1"
CHECKOUT="$2"
HOST="$3"
MODEL="$4"
EFFORT="$5"
REQUEST="$6"

case "$LABEL" in
    ''|*/*|.*) echo "launch-whole: the label must be a plain folder name: '$LABEL'" >&2; exit 2 ;;
esac
case "$CHECKOUT" in
    /*) ;;
    *) echo "launch-whole: <checkout-root> must be an absolute path: $CHECKOUT" >&2; exit 2 ;;
esac
[ -d "$CHECKOUT" ] || { echo "launch-whole: no such directory: $CHECKOUT" >&2; exit 2; }
ROOT="$(git -C "$CHECKOUT" rev-parse --show-toplevel 2>/dev/null)" \
    || { echo "launch-whole: $CHECKOUT is not inside a git checkout" >&2; exit 2; }
if [ "$(cd "$CHECKOUT" && pwd -P)" != "$(cd "$ROOT" && pwd -P)" ]; then
    echo "launch-whole: $CHECKOUT is not the top of its checkout (that is $ROOT)" >&2
    exit 2
fi
RUNPY="$ROOT/test/shiploop_e2e/run.py"
LIFECYCLE="$ROOT/test/shiploop_e2e/lifecycle.py"
for needed in "$RUNPY" "$LIFECYCLE"; do
    [ -f "$needed" ] || { echo "launch-whole: missing $needed (not a skill-craft checkout?)" >&2; exit 2; }
done
case "$REQUEST" in /*) ;; *) REQUEST="$PWD/$REQUEST" ;; esac
[ -s "$REQUEST" ] || { echo "launch-whole: request file missing or empty: $REQUEST" >&2; exit 2; }
PROMPT="$(cat "$REQUEST")"

OUT="$HOME/e2e-runs/d20261207-msgdesign-whole/$LABEL"
LOG="$OUT.launch-log.txt"
if [ -e "$OUT" ] || [ -e "$LOG" ]; then
    echo "launch-whole: $OUT or $LOG already exists; refusing to start (the harness wants a new folder)" >&2
    exit 2
fi
mkdir -p "$(dirname "$OUT")" || exit 2

BRANCH="$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
[ "$BRANCH" = "HEAD" ] && BRANCH="detached"
echo "launch-whole: label $LABEL, host $HOST, model $MODEL, effort $EFFORT"
echo "launch-whole: harness wall-clock bound --timeout $WHOLE_TIMEOUT s"
echo "launch-whole: request $REQUEST ($(wc -c <"$REQUEST" | tr -d ' ') bytes)"
echo "launch-whole: checkout root $ROOT"
echo "launch-whole: HEAD $(git -C "$ROOT" rev-parse HEAD) on $BRANCH"
echo "launch-whole: uncommitted source the build will include (skills/ agents/ catalog/ scripts/):"
git -C "$ROOT" status --short -- skills agents catalog scripts | sed 's/^/  /'
echo "launch-whole: output $OUT"
echo "launch-whole: harness log $LOG"

cd "$ROOT" || exit 2
# --baseline keeps the harness from appending a row to the checkout's tracked test/shiploop_e2e/baselines.jsonl (it does so
# for a run that ends by itself with ShipLoop not active); it changes nothing ShipLoop does.
python3 -B "$RUNPY" --source checkout --prompt "$PROMPT" --host "$HOST" --model "$MODEL" \
    --effort "$EFFORT" --output "$OUT" --baseline "$OUT.baseline.jsonl" --timeout "$WHOLE_TIMEOUT" >"$LOG" 2>&1 &
RUN_PID=$!
echo "launch-whole: run.py pid $RUN_PID started $(date '+%Y-%m-%d %H:%M:%S')"

forward() {  # only this script's own child
    echo "launch-whole: $1 received: sending SIGTERM to run.py pid $RUN_PID" >&2
    kill -TERM "$RUN_PID" 2>/dev/null
}
trap 'forward SIGTERM' TERM
trap 'forward SIGINT' INT

while kill -0 "$RUN_PID" 2>/dev/null; do
    sleep 2
done
wait "$RUN_PID"
RUN_RC=$?
echo "launch-whole: run.py ended $(date '+%Y-%m-%d %H:%M:%S') with exit code $RUN_RC"
echo "launch-whole: the harness's outcome lines:"
grep -E '^  (invoked|shiploop|stopped|outcome|committed|knowledge|failed|checks?|baseline|resume|quality) ' "$LOG" | sed 's/^/  /'

python3 -B "$LIFECYCLE" cleanup "$OUT"
CLEAN_RC=$?
echo "launch-whole: lifecycle cleanup status $CLEAN_RC"

# The delivered product: a finished run returns ShipLoop's candidate to <output>/work (the harness's `committed` verdict and
# its delivered-quality copy, quality.export_delivery, both read work/). A run that did not finish leaves its product
# unreturned in ShipLoop's worktree, which result.json names as shiploop.worktree.
python3 -B - "$OUT" <<'EOF'
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
try:
    result = json.loads((out / "result.json").read_text())
except (OSError, ValueError) as error:
    print(f"launch-whole: no readable result.json ({error}); the delivered tree, if any, is {out / 'work'}")
    sys.exit(0)
shiploop = result.get("shiploop") or {}
committed = result.get("committed") or {}
if shiploop.get("pass") and committed.get("pass"):
    print(f"launch-whole: delivered product (ShipLoop done, committed): {out / 'work'} at HEAD {committed.get('head')}")
else:
    print(f"launch-whole: NOT a finished delivery (shiploop {shiploop.get('status') or shiploop.get('reason')}, "
          f"committed {committed.get('pass')}); returned tree {out / 'work'}; ShipLoop's unreturned worktree "
          f"{shiploop.get('worktree') or 'none recorded'}")
EOF
