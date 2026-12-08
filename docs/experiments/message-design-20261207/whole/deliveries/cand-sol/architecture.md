# Corner Shop architecture

## Stack

Node.js built-ins on the server and native HTML, CSS and JavaScript in the browser.

## Structure

The shared order module controls reservation, expiry and terminal transitions. shop.js owns HTTP and durable storage. provider.js simulates asynchronous payment callbacks. The browser polls the shop state.

## Conventions

Integer cents for prices. Absolute millisecond deadlines. Lowercase product IDs and opaque order IDs.

## Interfaces and boundaries

The browser and scripts use the shop API. The shop posts the order ID and total to the provider, which acknowledges and calls back over loopback. A single process owns the local data file.

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| State | Query | Client -> shop | GET /api/state | R-3 | Current catalog and orders | Repeat reads safely |
| Place | Command | Client -> shop | POST /api/orders | R-2, R-3 | Durable stock reservation and order ID | Each valid submission creates its own order |
| Charge | Command | Shop -> provider | POST /charge | R-2 | Provider accepted work | Shop deadline releases a lost order hold |
| Outcome | Event | Provider -> shop | POST /api/payment-outcomes | R-2 | Shop received the outcome | Terminal orders keep their state |
| Cancel | Command | Client -> shop | POST order cancellation | R-2, R-3 | Pending hold was released | Terminal orders keep their state |

Payment uses the order ID across two processes because final delivery can outlast and fail apart from charge acceptance. The shop expires incomplete orders.

## Real-boundary checks

The implementer verifies R-1 in Chrome against real loopback servers. R-2 and R-3 use stock and order assertions against the API and the provider's 202 and delayed callbacks. R-4 restarts the shop twice on the same isolated data file. R-5 runs node --test. Repeat the dependency-free suite and acceptance checks before return.

## Decisions

### AD-1 Single writer with atomic file replacement

Serialize domain updates in the shop process and save before acknowledging state changes. Preserve absolute deadlines across restarts.

### AD-2 Provider simulation

Dispatch callbacks on a timer. Use the actual loopback shop port and apply transitions only while the order awaits payment. Use a direct HTTP connection that ignores global proxy configuration. Retry failed callback delivery briefly to tolerate a shop restart.

### AD-3 Local process output

Log startup addresses and payment-boundary activity with the order ID. Report delivery or persistence errors in the initiating process. Observe shop readiness via the state endpoint.

## Superseded

None.
