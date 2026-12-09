# Corner Shop architecture

## Stack

Node HTTP, filesystem, crypto and test modules.

## Structure

shop.js owns HTTP and the expiry scheduler. orders.js owns persistence and rules. provider.js owns acceptance and simulation. index.html serves the browser.

## Conventions

CommonJS modules, integer cents, generated order IDs, explicit status values, simple plain browser script and CSS.

## Interfaces and boundaries

Public JSON contracts are R-5. Private loopback POST /charge takes orderId, totalCents and shopPort. POST /api/payment-outcome takes orderId and outcome. Provider constructs a fixed IPv4 loopback URL and never follows redirects.

## Decisions

- AD-1 Persist a single authoritative state via atomic file replacement before publishing changes. A single process writes the file.
- AD-2 Make terminal order transitions absorbing and persist the original deadline. Expire on the deadline even if a scheduled callback wakes late.
- AD-3 Use one same-origin poll approximately four times per second. POST replies can display pending status immediately. Request ordering prevents stale polling from replacing newer action state.

## Real-boundary checks

- TC-1 through TC-6 exercise rules and persistence through the module using fake time and fresh data.
- TC-7 exercises HTTP with temporary data and separate loopback processes. A callback receiver observes both identical Tea callbacks independently of the shop's absorbing state transition. Verify initial stock holds, final stock, late expiry delivery and restart readback.
- UI-1 starts from fresh state in headless Chrome, opens /, submits a valid quantity, observes Awaiting payment then Paid without reload, cancels a second order and checks narrow layout. This product-boundary check follows a local stand-in probe.

### Design basis

Requests reserve before dispatch. The browser reads from the single authoritative store and keeps the form and order rows mounted between refreshes. A failed or missed callout leaves an order eligible for expiry and cancellation. The data file records product and order arrays and an absolute deadline for pending orders. Recovery reopens the same file and reconciles overdue orders before serving them. No legacy schema or migration.

## Superseded

None.
