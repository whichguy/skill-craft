# Environment

## Targets and runtimes

- Binding from package.json and README.md: dependency-free CommonJS on Node.js >=20. Baseline observed on Node v26.12.1 and npm 12.2.1.
- Local execution and verification through the Node HTTP runtime. No Express dependency. See the Node platform guidance for runtime conventions.

## Commands

- `npm start` invokes `node src/server.js`. Set `PORT` to set the listener port, which defaults to 3000.
- `npm test` runs `node --test` across the repository. package.json declares no lint, format or build command.

Focused (<1 second, ephemeral loopback, TC-1 through TC-5):
```sh
node --test test/users-list.test.js
```

Existing HTTP smoke (baseline available, <1 second, ephemeral loopback, existing detail case):
```sh
node --test test/server.test.js
```

Full suite (<1 second, native Node and ephemeral loopback, all existing and new cases):
```sh
npm test
```

JavaScript syntax check for the listing path and helper:
```sh
node --check src/server.js && node --check src/paginate.js
```

## Harnesses and suites

- `test/server.test.js` starts an ephemeral localhost server and uses fetch. Helpers have separate unit tests under test/.

- Planned listing cases (TC-1 through TC-5) reuse node:test, a fresh createServer instance and the shipped fixed fixture. Each HTTP case closes its server; tests needing no HTTP use the helper directly. The base control runs these tests with unchanged source.

## ID convention

- Users have numeric IDs. Existing tests have descriptive names. New test titles:
  - TC-1 GET /users filters the ordered list
  - TC-2 GET /users paginates matching users
  - TC-3 GET /users rejects invalid pagination
  - TC-4 GET /users/:id ignores listing parameters
  - TC-5 paginate keeps the last partial page

## Skills

- README.md and tracked files define no product-local skills.

## Access and accounts

- Tests bind to loopback and require no accounts.

## Platform facts

- Observability in place: listening message in src/server.js. No other logging, metrics or health endpoint found in src/ and package.json.
- Source and tests use two-space indents, single quotes, CommonJS and built-in Node modules.

## Release and promotion

- Deliver through the local source checkout running npm start. The tracked baseline has no CI or deployment configuration and Git has no remotes. User data is process-local and has no migration.


- For local delivery, review the exact return paths and current tests, then fast-forward the original branch through ShipLoop's guarded return when the starting checkout is clean. Verify the returned tree with `npm test` and a PORT startup smoke.
- Rollback of this clean return, with master checked out and no later commits, is `git reset --keep b0deb5d04b18491569aa145f2f0cf4bd98989701` from the source repository. It refuses conflicting local changes. If later work is present, inspect and reverse only the listing delta.
