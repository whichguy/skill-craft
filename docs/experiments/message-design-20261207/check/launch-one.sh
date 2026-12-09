#!/bin/bash
# launch-one.sh <label> <host> <model> <effort> <request-file>
#
# One session of the message-design plan-stage check (registration.md): run this worktree's E2E harness on the request
# with --source checkout, stop it once ShipLoop's plan stage is accepted (stop-watcher.py writes <output>/stop), then stop
# what the run left (lifecycle.py cleanup, which deletes no file). The run is never resumed.
#
# Output folder: $HOME/e2e-runs/d20261207-msgdesign/<label>; harness log beside it: <output>.launch-log.txt.
# Stops nothing by pattern: on SIGINT/SIGTERM it signals only its own two children (run.py, then the watcher).
set -u

# The harness's wall-clock bound (seconds) for a plan-stage probe, passed as run.py --timeout; not a ShipLoop setting.
PROBE_TIMEOUT=7200

if [ "$#" -ne 5 ]; then
    echo "usage: $0 <label> <host> <model> <effort> <request-file>" >&2
    exit 2
fi
LABEL="$1"
HOST="$2"
MODEL="$3"
EFFORT="$4"
REQUEST="$5"

HERE="$(cd "$(dirname "$0")" && pwd -P)"
ROOT="$(git -C "$HERE" rev-parse --show-toplevel)" || { echo "launch-one: $HERE is not inside a git checkout" >&2; exit 2; }
RUNPY="$ROOT/test/shiploop_e2e/run.py"
LIFECYCLE="$ROOT/test/shiploop_e2e/lifecycle.py"
WATCHER="$HERE/stop-watcher.py"
for needed in "$RUNPY" "$LIFECYCLE" "$WATCHER"; do
    [ -f "$needed" ] || { echo "launch-one: missing $needed" >&2; exit 2; }
done
case "$REQUEST" in /*) ;; *) REQUEST="$PWD/$REQUEST" ;; esac
[ -s "$REQUEST" ] || { echo "launch-one: request file missing or empty: $REQUEST" >&2; exit 2; }
PROMPT="$(cat "$REQUEST")"

OUT="$HOME/e2e-runs/d20261207-msgdesign/$LABEL"
LOG="$OUT.launch-log.txt"
if [ -e "$OUT" ] || [ -e "$LOG" ]; then
    echo "launch-one: $OUT or $LOG already exists; refusing to start (the harness wants a new folder)" >&2
    exit 2
fi
mkdir -p "$(dirname "$OUT")" || exit 2

echo "launch-one: label $LABEL, host $HOST, model $MODEL, effort $EFFORT"
echo "launch-one: harness wall-clock bound --timeout $PROBE_TIMEOUT s"
echo "launch-one: request $REQUEST ($(wc -c <"$REQUEST" | tr -d ' ') bytes)"
echo "launch-one: worktree root $ROOT"
echo "launch-one: HEAD $(git -C "$ROOT" rev-parse HEAD) on $(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
echo "launch-one: uncommitted source the build will include (skills/ agents/ catalog/ scripts/):"
git -C "$ROOT" status --short -- skills agents catalog scripts | sed 's/^/  /'
echo "launch-one: output $OUT"
echo "launch-one: harness log $LOG"

cd "$ROOT" || exit 2
# --baseline keeps the harness from appending a row to the worktree's tracked test/shiploop_e2e/baselines.jsonl (it does so
# for a run that ends by itself with ShipLoop not active, e.g. blocked before plan); it changes nothing ShipLoop does.
python3 -B test/shiploop_e2e/run.py --source checkout --prompt "$PROMPT" --host "$HOST" --model "$MODEL" \
    --effort "$EFFORT" --output "$OUT" --baseline "$OUT.baseline.jsonl" --timeout "$PROBE_TIMEOUT" >"$LOG" 2>&1 &
RUN_PID=$!
echo "launch-one: run.py pid $RUN_PID started $(date '+%Y-%m-%d %H:%M:%S')"
python3 -B "$WATCHER" "$OUT" after plan "$RUN_PID" &
WATCH_PID=$!
echo "launch-one: watcher pid $WATCH_PID"

forward() {  # only this script's own children
    echo "launch-one: $1 received: sending SIGTERM to run.py pid $RUN_PID and the watcher pid $WATCH_PID" >&2
    kill -TERM "$RUN_PID" 2>/dev/null
    kill -TERM "$WATCH_PID" 2>/dev/null
}
trap 'forward SIGTERM' TERM
trap 'forward SIGINT' INT

WATCH_RC=""
while kill -0 "$RUN_PID" 2>/dev/null; do
    if [ -z "$WATCH_RC" ] && ! kill -0 "$WATCH_PID" 2>/dev/null; then
        wait "$WATCH_PID"
        WATCH_RC=$?
        if [ "$WATCH_RC" -ne 0 ]; then
            echo "launch-one: WARNING the watcher exited with status $WATCH_RC while run.py still runs: no stop file will be" \
                 "written; create $OUT/stop by hand to stop the run" >&2
        fi
    fi
    sleep 2
done
wait "$RUN_PID"
RUN_RC=$?
if [ -z "$WATCH_RC" ]; then
    wait "$WATCH_PID"
    WATCH_RC=$?
fi
echo "launch-one: run.py ended $(date '+%Y-%m-%d %H:%M:%S') with status $RUN_RC; watcher status $WATCH_RC"
echo "launch-one: last lines of the harness log:"
tail -n 25 "$LOG" | sed 's/^/  /'

python3 -B "$LIFECYCLE" cleanup "$OUT"
CLEAN_RC=$?
echo "launch-one: lifecycle cleanup status $CLEAN_RC"

# run.py exits 1 on a deadline as on any other unfinished run, so the deadline is read from its report line
# (`_main` prints "  stopped   " + stopped_line): "host timeout rc=" when a session was killed at the deadline, or
# "no further resume: run deadline spent" when a resumable host had under 60 s left between sessions.
DEADLINE=""
if grep -Eq '^  stopped   (host timeout rc=|.*no further resume: run deadline spent)' "$LOG"; then
    DEADLINE="yes"
fi

if [ "$WATCH_RC" -eq 0 ]; then
    echo "$LABEL: stopped after plan (run.py rc $RUN_RC)"
elif [ "$WATCH_RC" -eq 4 ]; then
    echo "$LABEL: plan was accepted, but run.py ended by itself before a stop (run.py rc $RUN_RC, watcher rc $WATCH_RC)"
elif [ -n "$DEADLINE" ]; then
    echo "$LABEL: ended on the ${PROBE_TIMEOUT} s deadline before plan was accepted (run.py rc $RUN_RC, watcher rc $WATCH_RC)"
else
    echo "$LABEL: ended before plan was accepted (run.py rc $RUN_RC, watcher rc $WATCH_RC)"
fi
