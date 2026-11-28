# SQL and migrations development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when the database engine, hosting boundary, or persistence model changes. Treat schema evolution as an ordered, forward-compatible contract across application and database deployments rather than assuming code and DDL swap instantaneously.

Apply expand-and-contract migrations for live or multi-version deployments: add nullable columns, new tables, or backfill paths first (`migrate-before`); deploy code that reads both or writes the new representation; enforce `NOT NULL`, drop legacy columns/tables, or tighten constraints only after active readers finish (`migrate-after`). Identify operations that cannot run inside a single DDL transaction on the chosen engine (e.g., PostgreSQL `CREATE INDEX CONCURRENTLY`) and isolate them outside transactional batch wrappers.

Match concurrency, pooling, and transaction isolation to the runtime:
- **Serverless vs. long-lived pools:** serverless functions must use external connection pooling / HTTP drivers or bounded pool limits rather than exhausting DB `max_connections` across concurrent invocations; long-lived servers dedicate one checked-out client per explicit transaction (`BEGIN` ... `COMMIT`/`ROLLBACK`) instead of interleaving statements across pool checkouts.
- **SQLite / single-writer engines:** enable WAL mode where concurrent readers matter, expect serialized writer locks under contention, keep transactions short, and never rely on atomic commits across `ATTACH`ed databases.
- **Optimistic concurrency & pagination:** guard stateful updates with monotonic `version`, updated timestamps, or `ETag` predicates (`WHERE id = ? AND version = ?`) rejecting `0`-row updates cleanly; use keyset/cursor pagination on growing tables and bound bulk queries against memory and runtime quotas.

## Testing

Run tests with countable reporters (`pytest -v`, `python -m unittest -v`, `node --test`, Jest/Vitest `--verbose`) against isolated temporary databases, schemas, or rolled-back per-test transactions rather than sharing mutable tables across suites.

Cover:
1. Fresh schema migration (`up`), repeat/idempotency check where applicable, and forward/backward compatibility with existing seed rows;
2. Concurrent write contention / stale-version conflict rejection, constraint/foreign-key violation diagnostics, and rollback integrity after mid-transaction failure;
3. Keyset pagination boundary cases (`0` rows, exact page size, tie-breaker ordering) and query-plan / index presence for hot lookups.

## Tool state

Local database engines and test harnesses create journal and scratch files inside the workspace: SQLite sidecars (`*.db-wal`, `*.db-shm`) and disposable local `.sqlite` / `.db` test fixtures belong in `.gitignore`, never in product commits.
