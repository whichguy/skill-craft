# Architecture

## Stack
Node >=20, CommonJS, `node:http`, no dependencies.

## Conventions
`'use strict'`, 2-space, single quotes; JSON errors as `{error}`.

## Structure
- `src/server.js`: routing, query reading and validation, JSON responses.
- `src/users.js`: user store. `src/paginate.js`: page slicing and page count.

## Decisions
- AD-1: reuse `paginate` for the listing and fix its page count to round up; the server adds `size` and `total`.
- AD-2: query parsing and validation stay in `src/server.js` (one caller; no new module). Alternative: a separate query module; rejected as structure with no second user. Accepted.

## Real-boundary checks
- HTTP: `npm test` starts `createServer()` on a loopback port and sends real requests (local).
- Process entry: `PORT=<free port> npm start`, then `GET http://127.0.0.1:<port>/users?size=2` expects `{"page":1,"size":2,"total":3,"pages":2,"items":[ids 1,2]}`; stop the process by its PID (local, due at release verification; owner: the releasing run).

## Interfaces and boundaries
### Messages
| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
|---|---|---|---|---|---|---|
| `GET /users[?name&page&size]` | query | HTTP client -> server | request/response, handled in-process | R-1, R-2, R-3, R-4 | 200 array or page object; 400 `{error}` | read-only: a repeat gets the same answer; a lost one is resent by the client |
| `GET /users/:id` | query | HTTP client -> server | request/response | R-4 | 200 user or 404 `{error}` | same |

### Design basis
Unchanged: stateless read-only requests over a constant list; no async work, cache or deployment. Checks: environment.md `## Harnesses and suites`.

## Superseded
none
