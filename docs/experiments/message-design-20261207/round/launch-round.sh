#!/bin/bash
# launch-round.sh <label> <checkout-root> <host> <model> <effort> <case>
#
# One whole ShipLoop delivery of a REGISTERED case for the message-design round of 2026-12-08: <case> is the name of a case
# in <checkout-root>/test/shiploop_e2e/cases.json. Run <checkout-root>'s E2E harness on that case with --source checkout (so
# it tests THAT checkout's ShipLoop: the candidate worktree, or a control checkout) and let the run go to its own end (no
# watcher, no stop file). Then stop what the run left (that checkout's lifecycle.py cleanup, which deletes no file), print
# run.py's exit code and outcome lines, and say where the delivered product is. Otherwise the same as
# ../whole/launch-whole.sh, which takes a free-text request file instead of a case.
#
# Output folder: $HOME/e2e-runs/d20261208-msgdesign-round/<label>; harness log beside it: <output>.launch-log.txt.
# Stops nothing by pattern: on SIGINT/SIGTERM it signals only its own child (run.py).
set -u

# The harness's wall-clock bound (seconds) for this experiment's session, passed as run.py --timeout; not a ShipLoop setting.
# run.py otherwise has no deadline and resumes Codex without limit.
ROUND_TIMEOUT=7200

if [ "$#" -ne 6 ]; then
    echo "usage: $0 <label> <checkout-root> <host> <model> <effort> <case>" >&2
    exit 2
fi
LABEL="$1"
CHECKOUT="$2"
HOST="$3"
MODEL="$4"
EFFORT="$5"
CASE="$6"

case "$LABEL" in
    ''|*/*|.*) echo "launch-round: the label must be a plain folder name: '$LABEL'" >&2; exit 2 ;;
esac
if ! [[ "$CASE" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
    echo "launch-round: the case must be a registered case name (^[a-z0-9][a-z0-9-]*\$): '$CASE'" >&2
    exit 2
fi
case "$CHECKOUT" in
    /*) ;;
    *) echo "launch-round: <checkout-root> must be an absolute path: $CHECKOUT" >&2; exit 2 ;;
esac
[ -d "$CHECKOUT" ] || { echo "launch-round: no such directory: $CHECKOUT" >&2; exit 2; }
ROOT="$(git -C "$CHECKOUT" rev-parse --show-toplevel 2>/dev/null)" \
    || { echo "launch-round: $CHECKOUT is not inside a git checkout" >&2; exit 2; }
if [ "$(cd "$CHECKOUT" && pwd -P)" != "$(cd "$ROOT" && pwd -P)" ]; then
    echo "launch-round: $CHECKOUT is not the top of its checkout (that is $ROOT)" >&2
    exit 2
fi
RUNPY="$ROOT/test/shiploop_e2e/run.py"
LIFECYCLE="$ROOT/test/shiploop_e2e/lifecycle.py"
CASES="$ROOT/test/shiploop_e2e/cases.json"
for needed in "$RUNPY" "$LIFECYCLE" "$CASES"; do
    [ -f "$needed" ] || { echo "launch-round: missing $needed (not a skill-craft checkout?)" >&2; exit 2; }
done
# cases.json is one JSON object mapping each case name to its definition (run.py catalog() reads it the same way). Prints
# "<style>\t<base yes|no>\t<quality.acceptance yes|no>" for a registered case; exits 3 for an unknown one, 4 for an unreadable file.
CASE_INFO="$(python3 -I -B - "$CASES" "$CASE" <<'EOF'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        cases = json.load(handle)
except (OSError, ValueError):
    sys.exit(4)
case = cases.get(sys.argv[2]) if isinstance(cases, dict) else None
if not isinstance(case, dict):
    sys.exit(3)
quality = case.get("quality")
acceptance = isinstance(quality, dict) and quality.get("acceptance") is not None
print("\t".join([str(case.get("style") or "none"), "yes" if case.get("base") else "no", "yes" if acceptance else "no"]))
EOF
)"
LOOKUP_RC=$?
if [ "$LOOKUP_RC" -eq 3 ]; then
    echo "launch-round: no case '$CASE' is registered in $CASES" >&2
    exit 2
elif [ "$LOOKUP_RC" -ne 0 ]; then
    echo "launch-round: could not read $CASES as JSON (lookup status $LOOKUP_RC)" >&2
    exit 2
fi
IFS=$'\t' read -r CASE_STYLE CASE_BASE CASE_ACCEPTANCE <<<"$CASE_INFO"

OUT="$HOME/e2e-runs/d20261208-msgdesign-round/$LABEL"
LOG="$OUT.launch-log.txt"
if [ -e "$OUT" ] || [ -e "$LOG" ]; then
    echo "launch-round: $OUT or $LOG already exists; refusing to start (the harness wants a new folder)" >&2
    exit 2
fi
mkdir -p "$(dirname "$OUT")" || exit 2

BRANCH="$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
[ "$BRANCH" = "HEAD" ] && BRANCH="detached"
echo "launch-round: label $LABEL, host $HOST, model $MODEL, effort $EFFORT"
echo "launch-round: harness wall-clock bound --timeout $ROUND_TIMEOUT s"
echo "launch-round: case $CASE (style $CASE_STYLE; base: $CASE_BASE; quality.acceptance: $CASE_ACCEPTANCE)"
echo "launch-round: checkout root $ROOT"
echo "launch-round: HEAD $(git -C "$ROOT" rev-parse HEAD) on $BRANCH"
echo "launch-round: uncommitted source the build will include (skills/ agents/ catalog/ scripts/):"
git -C "$ROOT" status --short -- skills agents catalog scripts | sed 's/^/  /'
echo "launch-round: output $OUT"
echo "launch-round: harness log $LOG"

cd "$ROOT" || exit 2
# --baseline keeps the harness from appending a row to the checkout's tracked test/shiploop_e2e/baselines.jsonl (it does so
# for a run that ends by itself with ShipLoop not active); it changes nothing ShipLoop does.
python3 -B "$RUNPY" --source checkout --case "$CASE" --host "$HOST" --model "$MODEL" \
    --effort "$EFFORT" --output "$OUT" --baseline "$OUT.baseline.jsonl" --timeout "$ROUND_TIMEOUT" >"$LOG" 2>&1 &
RUN_PID=$!
echo "launch-round: run.py pid $RUN_PID started $(date '+%Y-%m-%d %H:%M:%S')"

forward() {  # only this script's own child
    echo "launch-round: $1 received: sending SIGTERM to run.py pid $RUN_PID" >&2
    kill -TERM "$RUN_PID" 2>/dev/null
}
trap 'forward SIGTERM' TERM
trap 'forward SIGINT' INT

while kill -0 "$RUN_PID" 2>/dev/null; do
    sleep 2
done
wait "$RUN_PID"
RUN_RC=$?
echo "launch-round: run.py ended $(date '+%Y-%m-%d %H:%M:%S') with exit code $RUN_RC"
echo "launch-round: the harness's outcome lines:"
grep -E '^  (invoked|shiploop|stopped|outcome|committed|knowledge|failed|checks?|baseline|resume|quality) ' "$LOG" | sed 's/^/  /'

python3 -B "$LIFECYCLE" cleanup "$OUT"
CLEAN_RC=$?
echo "launch-round: lifecycle cleanup status $CLEAN_RC"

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
    print(f"launch-round: no readable result.json ({error}); the delivered tree, if any, is {out / 'work'}")
    sys.exit(0)
shiploop = result.get("shiploop") or {}
committed = result.get("committed") or {}
if shiploop.get("pass") and committed.get("pass"):
    print(f"launch-round: delivered product (ShipLoop done, committed): {out / 'work'} at HEAD {committed.get('head')}")
else:
    print(f"launch-round: NOT a finished delivery (shiploop {shiploop.get('status') or shiploop.get('reason')}, "
          f"committed {committed.get('pass')}); returned tree {out / 'work'}; ShipLoop's unreturned worktree "
          f"{shiploop.get('worktree') or 'none recorded'}")
EOF
