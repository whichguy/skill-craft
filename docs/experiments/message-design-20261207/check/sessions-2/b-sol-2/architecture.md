# Architecture
## Stack
Built-in Node.js HTTP, filesystem and test runner, HTML, CSS and browser JavaScript.
## Structure
shop.js owns HTTP and persistence, orders.js owns the pure order rules, provider.js owns timed demo callbacks, public/ owns the page, and test/ covers rules.
## Conventions
CommonJS on the server. Integer cents and positive whole quantities. Random order IDs. Browser same-origin API calls.
## Interfaces
Shop uses GET /, GET /api/products, POST /api/orders, GET /api/orders/:id, POST /api/orders/:id/cancel and POST /api/payment-outcomes. Provider accepts POST /charge with orderId, totalCents and shopPort. It constructs the loopback callback from the port. The callback reports orderId and outcome.
## Real-boundary checks
- Planned, work-item test: `node --test` exercises validation, stock holds and release, terminal states, duplicate and late callbacks, and persisted deadlines.
- Planned, system: launch both programs on ephemeral or dedicated ports with a fresh DATA_FILE. Assert acceptance, callback counts, timing, restart and stock.
- Planned, product acceptance: local Chrome exercises the page controls and observes live status and inventory. Validate keyboard-operable controls and a narrow layout.
- Planned, returned consumer: `node --test` in a clean returned source copy.
## Decisions
### AD-1 State authority
Shop commits full atomic snapshots before publishing a state change. Absolute deadlines are checked before transition and on boot. One process owns each file.
### AD-2 Local asynchronous transport
Use only loopback listeners and addresses. Provider acknowledges synchronously and delivers callbacks later. Client polls same-origin JSON while mounted, refreshing stock and its selected order.
### Messages
| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| List products | Query | Browser -> shop | GET /api/products | R-1 | Current stock snapshot | Repeat safely |
| Place order | Command | Browser -> shop | POST /api/orders | R-1 | Hold durably created | A new submitted command creates a new hold if inventory allows |
| Read order | Query | Browser -> shop | GET /api/orders/:id | R-3 | Current durable status | Repeat safely |
| Cancel order | Command | Browser -> shop | POST /api/orders/:id/cancel | R-3 | Current status after the cancellation decision | Terminal state is unchanged |
| Request charge | Command | Shop -> provider | POST /charge | R-2 | Request accepted, outcome pending | Silence may lead to expiry; shop sends one charge request per order |
| Report outcome | Event | Provider -> shop | POST /api/payment-outcomes | R-2, R-3 | Outcome handled or previously terminal | Duplicate and late events have no effect; transport retries are bounded |
### AD-3 Local feedback
Use order ID for flow correlation and show checkout errors on the page. Process startup and transport or write errors go to the launching terminal. No external monitoring.
