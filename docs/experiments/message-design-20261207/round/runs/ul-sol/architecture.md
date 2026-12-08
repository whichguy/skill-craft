# Architecture

## Stack and structure

The dependency-free CommonJS HTTP server in src/server.js owns routing, request parsing and JSON responses. src/users.js owns the ordered in-process records. src/paginate.js handles page counts and slices.

## Decisions

### AD-1 Filter and page in the list route

Use the parsed URL's searchParams and the existing ordered list, filter through case-insensitive substring matching, then apply pagination only when requested. Validate raw decimal parameters before coercion. Keep the detail route independent. Round up the shared paginate helper's page count to retain partial pages. Keep validated page digits in the wire JSON so large pages preserve their value. The slice uses a capped page index because any page above the match count is empty.

## Real-boundary checks

- Planned TC-1 (R-1), at the work-item test stage: start the actual server with an ephemeral loopback port and check ordered arrays, the empty and literal filters, case folding, repeated keys and ignored parameters.
- Planned TC-2 (R-2), at the work-item test stage: assert full JSON envelopes for combined requests and each default, a final partial page, an out-of-range page and zero matches. Unit-check partial pages via TC-5.
- Planned TC-3 (R-2, NFR-1), at the work-item test stage: assert 400 and JSON error details for empty, nondecimal or out-of-range values. Check both valid size endpoints through TC-2.
- Planned TC-4 (R-3), at the work-item test stage: query the detail route with list parameters and assert the legacy found and missing responses. Full npm test also runs all existing tests.
- Planned R-3 and NFR-1 launch check at system test: run npm start with a nondefault free loopback port, assert the listening message and query the first page, then terminate only the started process.


## Structure

AD-1 places query parsing and response composition in the private server route and reuses the public CommonJS paginate and user-store functions. The fixed user data and its schema stay intact.

## Interfaces and boundaries

### Design basis

The local service responds synchronously from the ordered in-memory fixture. HTTP clients can retry reads independently. A page request bounds the item count at 100. The runtime limits request-header size. No network service or migration is involved.

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| GET /users | Request | Client -> server | HTTP | R-1, R-2 | Ordered array or pagination envelope returned, or validation error | An independent read can be retried |
| GET /users/:id | Request | Client -> server | HTTP | R-3 | Existing user or 404 | An independent read can be retried |

## Conventions

Follow src/server.js and test/server.test.js for CommonJS, two-space indentation, single quotes, and server lifecycle. Keep listing errors in the existing JSON error shape.

### AD-2 Expose validation through the HTTP response

Preserve the listener message for startup and use the existing JSON error response style to explain the rejected query parameter. A new logging pipeline would extend the scope of the local read-only feature. Observe these results in the startup test and TC-3.
