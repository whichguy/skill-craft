# Corner Shop

## Requirements

Basis for R-1 through R-6 is the Corner Shop brief dated 2026-12-08, S1–S17. The repository begins empty.

### R-1 Local catalog and checkout

S1–S4, S17. A shopper opens GET / and sees Corner Shop with Coffee at $4.13, Tea at $3.17, and Cocoa at $2.19, each initially showing ten available. The shopper selects one product, enters a whole quantity, and places an order through POST /api/orders. Success reserves exactly that quantity and sends its integer-cent total to the provider. Invalid orders leave inventory unchanged. The dependency-free Node entry points are shop.js and provider.js. PORT defaults to 4340 and PROVIDER_PORT to 4341. Both bind loopback. No accounts, real payments, or external services.

### R-2 Asynchronous provider

S5. The provider immediately returns acceptance only. About two seconds later it posts the outcome to the shop. Exact total cents modulo 100 controls the scenario. 13 declines, 17 sends the same approval twice, and 19 sends nothing. Any other ending approves once. Verify with both processes.

### R-3 Terminal state and live feedback

S6–S9. The shopper sees Awaiting payment immediately, and then Paid, Payment declined, Expired, or Cancelled without a reload. A Cancel button calls the order's cancel endpoint while pending. Inventory stays held for paid orders and returns exactly once for decline, expiry, or cancellation. At ten seconds pending orders expire. Late and duplicate outcomes leave terminal orders and stock alone. Verify state transitions in tests and trigger UI actions in the browser.

### R-4 Restart recovery

S10. The shop owns DATA_FILE and keeps its catalog, orders and original deadlines across restarts. A deadline elapsed during shutdown is reconciled on restart. If DATA_FILE is unset, the 2026-12-08 default is corner-shop-data.json next to shop.js. Check a restart against the same file and read state.

### R-5 JSON contract

S11–S15. GET /api/state returns products with id, name, priceCents and stock, and orders with id, productId, quantity, totalCents and status. POST /api/orders accepts productId and quantity in JSON and returns the order with 201. POST /api/orders/ORDER_ID/cancel cancels a pending order and returns it. Order status is awaiting_payment, paid, declined, expired, or cancelled. The 2026-12-08 default is JSON 400 for invalid input, 404 for a missing product or order, and 409 for unavailable stock or a conflicting cancellation.

### R-6 Order tests

S16. Shop uses the tested order-rules module. node --test runs tests under test/ covering quantities, reservations, all terminal transitions, duplicate and late callbacks, and restart persistence.

## Non-functional requirements

### NFR-1 Readable storefront

Use the ShipLoop UI visual direction with a warm light palette and system dark preference. Check rendered navigation and controls at narrow and wide widths, focus visibility, live status, state labels, error and empty states, and absence of horizontal overflow. Static design has no animated motion or icon dependencies.

## Retired

None.
