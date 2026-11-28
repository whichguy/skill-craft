# Architecture

## Stack
- Node.js CommonJS, zero dependencies.

## Decisions

### AD-1
Use CommonJS modules in `src/` with zero external npm dependencies.

### AD-2
Chunk `normalizeUsers(users)` calls to `tools/batch-normalize.js` at <=10 records per invocation, pass `--mode compact --keep-empty-tags`, and unwrap `.rows` from the `{ok, count, rows}` stdout wrapper (observed in isolated probe).
