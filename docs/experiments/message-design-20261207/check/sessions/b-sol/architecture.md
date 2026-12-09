# Corner Shop architecture

## Stack
Node HTTP, fs and test modules with standalone browser HTML, CSS and JavaScript.

## Structure
shop.js serves the storefront and owns persistence. orders.js holds the state transitions. provider.js accepts a charge and schedules local HTTP callbacks.

## Interfaces and boundaries

### Messages
GET / serves the checkout. GET /api/state returns products and orders. POST /api/orders creates an order. POST /api/orders/:id/cancel requests cancellation. POST /api/payment accepts an outcome. The provider accepts POST /charge.

## Conventions
Use CommonJS with node: imports, integer cents, explicit status terms, and browser APIs with no dependencies.

## Real-boundary checks
R-1 by browser and process checks. R-2 by unit and live stock/restart checks. R-3 by two-process timing and callback observations. R-4 by node --test. NFR-1 by narrow and wide browser checks. NFR-2 by process logs and a failed call. Checks are planned until executable artifacts exist.

## Decisions
### AD-1 One loopback host
Bind both processes and constrain HTTP destinations to 127.0.0.1.

### AD-2 Durable transition ownership
The shop writes a complete candidate snapshot via temporary-file rename. The persisted deadline is authoritative on timer, request and restart. Provider acknowledgement leaves state unchanged.

### AD-3 Live browser updates
Poll the shop state on the same page and update order status and stock. Keep the form and controls in place during refresh.

## Superseded
No superseded decisions.
