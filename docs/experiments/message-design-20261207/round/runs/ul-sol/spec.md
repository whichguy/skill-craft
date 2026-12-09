# User store HTTP API

## Requirements

### R-1 Ordered list and name filtering

Basis: December 8, 2026 request, S2–S3 and S7. HTTP client → GET /users with an optional name → src/server.js.

- Without pagination parameters, the response is a JSON array in ascending ID order. The unfiltered fixture has IDs 1, 2, 3. An empty name and unrelated parameters preserve that result. Confirm with HTTP assertions.
- A name filter matches a literal, case-insensitive substring. Confirm with `name=La` yielding IDs 1 and 3 and `name=.*` yielding an empty array.
- Default chosen December 8, 2026: when a recognized parameter repeats, the first value controls the response.

### R-2 One-based pagination

Basis: December 8, 2026 request, S4–S6. HTTP client → GET /users with page or size → src/server.js.

- Apply the name filter before taking the page. With `name=a&page=2&size=2`, expect page 2, size 2, total 3, pages 2 and ID 3. With `name=la&size=1`, expect page 1, size 1, total 2, pages 2 and ID 1. Assert the complete JSON response at the HTTP boundary.
- With only page, size defaults to 10. With only size, page defaults to 1. Out-of-range page numbers retain metadata with empty items. Zero matches produce zero pages. Check `page=2`, `size=100` and `name=missing&page=1` over HTTP.
- Page is a positive integer and size is an integer from 1 to 100. Blank, malformed or out-of-range input produces HTTP 400 with JSON error text naming the parameter and its permitted values. Test representative malformed strings and each boundary.
- Default chosen December 8, 2026: pagination values use decimal digits, with leading zeros accepted. Responses carry page and size as JSON numbers.
- The fixed in-memory records remain read-only and page requests carry no state across calls.

### R-3 Existing entry points and tests

Basis: December 8, 2026 request, S1 and S7–S9. Operator → npm start with PORT → src/server.js. HTTP client → GET /users/:id → src/server.js.

- The existing detail route returns its current response for records and missing IDs, including when listing query parameters appear on it. Test both outcomes.
- Keep the existing test files' tests and run the new node:test coverage under test/ with npm test. Preserve local startup and no npm dependencies. Confirm the suite and launch through npm start with a nondefault PORT.

## Non-functional requirements

### NFR-1 Local operation

The existing startup message exposes the listening port. For the new API, an invalid request receives a JSON error identifying the rejected parameter and why. Confirm through the startup and HTTP checks. There is no hosted target, UI, persistent migration or additional timing bound.
