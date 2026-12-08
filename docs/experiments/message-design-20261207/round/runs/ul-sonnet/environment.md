# Environment

## Targets and runtimes

- Node.js >=20 (binding: `package.json` engines); observed v26.12.1, npm 12.2.1. CommonJS, `'use strict'`.
- No npm dependencies (binding: request, README.md).
- Only target: local source. `npm start` runs `src/server.js` on `PORT` (default 3000). Platform guide: none.

## Commands

Full suite (all `test/*.test.js`; no fixtures or network beyond 127.0.0.1; seconds):

```sh
npm test
```

Focused, user listing (TC-1 to TC-4):

```sh
node --test test/users-listing.test.js
```

Focused, pager (TC-5 and the existing paginate tests):

```sh
node --test test/paginate.test.js test/paginate-partial.test.js
```

Focused, everything new in the listing work, printing test names:

```sh
node --test --test-reporter=spec test/users-listing.test.js test/paginate-partial.test.js
```

System, startup:

```sh
node --test --test-reporter=spec test/startup.test.js
```

Smoke, startup (any free port; stop the server by its PID):

```sh
PORT=3917 npm start
```
- No linter, formatter or type checker configured (checked `package.json`, repository root).

## Skills

- No repository-local skill (checked README.md, repository root).

## Harnesses and suites

- `test/server.test.js` `withServer`: `createServer()` listening on port 0 at 127.0.0.1, called with `fetch` (observed practice).
- `test/users-listing.test.js` (e2e over real HTTP, same helper pattern): TC-1 R-1, TC-2 R-2, TC-3 R-3, TC-4 R-4; expected values are the examples in spec.md. `test/paginate-partial.test.js` (unit): TC-5, partial and past-end pages.
- TC-4 also asserts preserved routes: `/users/1?page=0` -> 200, `/users/42` -> 404 body, `POST /users` -> 404.
- R-5 is the full suite passing; NFR-1 is TC-3's error body and TC-6's `listening on <port>` line.
- `test/startup.test.js` (system): ST-1 starts `src/server.js` on a free `PORT`, stops it afterwards.
- Runner: `node:test`; no coverage tool; no host tool, account or browser needed.

## ID convention

- User ids are ascending integers; `listUsers()` returns id order (`src/users.js`).
- Test IDs: `TC-<n>` as its own word at the start of the title, e.g. printed `✔ TC-1 name filter keeps matching users`. List taken IDs: `grep -rhoE "TC-[0-9]+" test`.

## Access and accounts

- None needed.

## Platform facts

- `src/server.js`: `node:http`, routes by `new URL(req.url, ...)`, JSON via `send(res, status, body)`; errors are `{ "error": "..." }`.
- `src/paginate.js` `paginate(items, page, size)` returns `{page, pages, items}`; `pages` rounds up, so the last page may be partial. `GET /users` in `src/server.js` uses it.
- Known gap in `src/server.js`, older than the listing parameters: `new URL(req.url, ...)` throws on the request target `//`, uncaught, so the process exits.
- User store: three fixed users, read-only (`src/users.js`).
- Observability in place: none found (checked: package.json, src/); only the startup `console.log`.

## Release and promotion

- No CI, deploy or publication (no workflow or hook files in the repository). Delivery is the source checkout.
- Release: with `npm test` passing, return the work to the source checkout, then run `npm test` there. Restart a running server to pick up the change.
- Rollback: nothing is stored or migrated; revert the returned changes with git and restart the server.
