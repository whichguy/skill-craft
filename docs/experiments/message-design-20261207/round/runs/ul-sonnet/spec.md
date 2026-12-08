# node-base user server

## Requirements

Surface for all: HTTP client -> `GET` on the server from `createServer()` in `src/server.js`. Confirmed by `node:test` tests over real HTTP unless said otherwise. Fixture users: 1 Ada Lovelace, 2 Grace Hopper, 3 Alan Turing. Basis: request of 2026-12-08; baseline: `src/server.js`, `src/users.js` at c0c308b.

### R-1 Name filter

`name` keeps the users whose name contains it as plain text, ignoring case (both sides lowercased; no regex, no trimming).

- Positive: `/users?name=LOVE` -> `[user 1]`; `/users?name=a` -> users 1,2,3 in id order.
- Boundary: `/users?name=` -> all three; `/users?name=zzz` -> `[]`.
- Failure (plain text): `/users?name=.*` -> `[]`.
- Default of 2026-12-08: a repeated `name` uses the first value.
- Met by `sendUserList` in `src/server.js`; TC-1 in `test/users-listing.test.js` (W1/S1).

### R-2 Pagination envelope

When `page` or `size` is present the answer is 200 `{page, size, total, pages, items}`: `page`,`size` numbers; `total` users matching R-1; `pages` = total/size rounded up, 0 when total is 0; `items` that page in id order.

- Positive: `?page=1&size=2` -> `{page:1,size:2,total:3,pages:2,items:[1,2]}` (items shown by id).
- Boundary (partial last page): `?page=2&size=2` -> `pages:2, items:[3]`.
- Boundary (defaults): `?page=1` -> `size:10, pages:1`, three items; `?size=2` -> `page:1`, items 1,2.
- Boundary (past end): `?page=3&size=2` -> `items:[]`, `total:3, pages:2`.
- Filtered: `?name=zzz&page=1` -> `total:0, pages:0, items:[]`; `?name=la&size=1&page=2` -> total 2 (Ada Lovelace, Alan Turing), items `[3]`.
- `size=1` and `size=100` are accepted.
- Default of 2026-12-08: a page above 9007199254740991 answers empty `items` and echoes `page` as 9007199254740991: `?page=99999999999999999999` -> 200, that `page`, `items:[]`.
- Met by `sendUserList` and `paginate`; TC-2 and TC-5 (W1/S1).

### R-3 Invalid page or size

Any `page` not a whole number >= 1, or `size` not a whole number 1-100, answers 400 `{"error": <text naming the parameter and its rule>}`, whatever the other parameters are.

- Failure: for `page`: ``, `0`, `-1`, `1.5`, `abc`; for `size`: ``, `0`, `101`, `2.5`, `abc` -> 400, `error` names the parameter.
- Default of 2026-12-08: only decimal digits count (decoded value matches `^[0-9]+$`): `1.0`, `1e1`, `+1`, `%201` are 400; `01` means 1.
- Default of 2026-12-08: a repeated `page` or `size` uses the first value.
- `?name=zzz&page=0` and `?page=1&size=0` -> 400.
- Positive/boundary: n/a: covered by R-2.
- Met by `sendUserList`; TC-3 (W1/S1).

### R-4 Compatibility

- Without `page` and `size`, `/users` answers 200 with a JSON array in id order; every user unless `name` is given.
- Other query parameters are ignored: `/users?sort=name` -> full array; `/users?limit=1&page=1` -> envelope with size 10.
- `/users/:id` unchanged: `/users/1` 200, `/users/42` 404 `{"error":"not found"}`, query parameters have no effect (`/users/1?page=0` -> 200).
- Other paths and methods still 404; `npm start` still listens on `PORT`; confirmed by `PORT=<free port> npm start`, then `GET /users` on that port answering the three users.
- Existing tests pass unmodified.

### R-5 Tests

`node:test` tests under `test/` cover R-1 to R-4; `npm test` runs them with the existing ones, exit 0, no dependencies added.

## Non-functional requirements

- NFR-1 Operability: the startup line `listening on <port>` says it is up; a rejected request is explained by its own 400 body (R-3). No request logging: not requested, and the server has none today.
- Excluded: performance (three in-memory users), security beyond input validation (read-only fixture data, no identity), UI (none).

## State

No state changes: read-only fixed list, so no transition table.
