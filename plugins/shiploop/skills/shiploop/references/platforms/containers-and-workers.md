# Containers, queues, and background workers development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when the container base, queue broker, or process supervision model changes. Treat every worker process and container replica as disposable at any line of execution: crashes, restarts, scale-downs, and duplicate queue deliveries are normal operating events rather than rare edge cases.

Enforce closed producer-consumer lifecycles and safe lifecycle boundaries:
- **Producer-to-scheduler wakeup:** every stage or action that enqueues deferred work, retries, or scheduled timers must arm or verify the active worker/scheduler wakeup in the same verified design; do not insert `Queued` jobs with no live dispatcher, while honoring zero-idle / scale-to-zero rules when idle queues exist.
- **Idempotency & stale-check guards:** treat queue and webhook deliveries as at-least-once; key handlers by idempotency key / monotonic generation and inspect current durable state before side effects (returning cleanly on already-processed events).
- **Lease, heartbeat & terminal recovery:** bind `Pending`/`Running` jobs with a worker lease and timeout/finalizer sweep so a killed process never leaves tasks permanently wedged in `Running`; transition exhausted retries explicitly to `Failed` or a dead-letter store with failure diagnostics rather than spinning infinitely.
- **Container & graceful `SIGTERM` hygiene:** use multi-stage builds and non-root runtime users; run as PID 1 or with signal forwarding (`tini`/exec form `ENTRYPOINT`); stop accepting new work on `SIGTERM`, drain in-flight jobs within the stop grace period, close pools/locks, and flush telemetry before exiting.

## Testing

Use countable test reporters (`pytest -v`, `python -m unittest -v`, `node --test`, Jest `--verbose`) and isolate queue/container fixtures cleanly per case.

Cover:
1. Producer-to-worker end-to-end execution (enqueue -> scheduler/consumer wakeup -> terminal state transition and authoritative readback);
2. Duplicate delivery idempotency (replaying the same message/job ID performs side effects once) and retry/dead-letter handling on poisoned payloads;
3. Simulated worker crash / expired lease recovery (wedged `Running` item reclaims cleanly or transitions terminal) plus real `SIGTERM` graceful-drain tests on built worker/server images or processes.

## Tool state

Container builds and local worker emulators write scratch state inside the workspace: `.docker/` buildx outputs and disposable local bind-mount or queue data directories belong in `.gitignore` so local container/worker smoke runs do not read as product changes.
