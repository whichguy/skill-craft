# Architecture

## Stack

- Node.js >=20, CommonJS, `node:http`, no dependencies.

## Structure

- `src/server.js` routes and parses query parameters; `src/users.js` owns the users; `src/paginate.js` slices pages.

## Conventions

- Errors are JSON `{ "error": "<text>" }`.

## Interfaces and boundaries

- `paginate(items, page, size)` -> `{page, pages, items}`.

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| GET /users | query | HTTP client -> server | request/response | R-1 R-2 R-3 R-4 | 200 list or envelope; 400 invalid page or size | read-only: safe to repeat; client retries |
| GET /users/:id | query | HTTP client -> server | request/response | R-4 | 200 user or 404 | read-only: safe to repeat |

### Design basis

Baseline `src/server.js` at c0c308b; delta is query parsing in the listing route. No state, async hop, cache or UI. Checks: TC-1 to TC-6.

## Real-boundary checks

- TC-1 to TC-4: local, real HTTP against `createServer()` on 127.0.0.1. Owner: the run.
- TC-6 startup: local `PORT=<free port> npm start`, `GET /users` answers 200 with the three users, then stop the process. Owner: the run, due at release.

## Decisions

- AD-1 (accepted): reuse `paginate`, fixed so `pages` rounds up; why: one pager; alternative: slice in the server.
- AD-2 (accepted): observability stays the startup line plus the `error` body of a 400; why: NFR-1, none exists, none requested; alternative: request logging.
- AD-3 (accepted): query parsing and name filtering stay in `src/server.js` (CommonJS), reading `URLSearchParams.get`; why: one route; alternative: a new module.

## Superseded
