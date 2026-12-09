# Corner Shop specification

## Requirements

### R-1 Local catalog and checkout

Basis: December 8, 2026 request, S1–S4 and S17. The shopper opens GET / and sees Corner Shop, Coffee at 4.13, Tea at 3.17 and Cocoa at 2.19 with ten each on first launch. Selecting a product and quantity submits to POST /api/orders. Confirm through a rendered browser with a fresh data file. Both processes communicate over loopback at PORT and PROVIDER_PORT with defaults 4320 and 4321. Verify listeners and requests with Node alone.

### R-2 Payment lifecycle and inventory

Basis: December 8, 2026 request, S4–S9. An accepted order immediately reserves inventory. Provider response acknowledges receipt before its callback about two seconds later. Final two cents digits 13 decline, 17 approve twice, 19 suppress the callback, and other digits approve once. Confirm the actual HTTP messages and state. The browser follows awaiting payment, paid, payment declined, expired or cancelled on the same page. The cancel control calls the order cancellation endpoint while payment awaits.

| Message | From -> To | In state | Guard | State after | Otherwise |
| --- | --- | --- | --- | --- | --- |
| Order | Browser/API -> shop | none | valid product and integer quantity within stock | awaiting_payment with stock reserved | reject and preserve stock |
| Approval | Provider -> shop | awaiting_payment | before deadline | paid and stock stays reduced | ignore duplicate or terminal outcome |
| Decline | Provider -> shop | awaiting_payment | before deadline | declined and restore quantity | ignore duplicate or terminal outcome |
| Deadline | Clock -> shop | awaiting_payment | at or after ten seconds | expired and restore quantity | ignore terminal order |
| Cancel | Browser/API -> shop | awaiting_payment | before deadline | cancelled and restore quantity | reject terminal order and preserve stock |

The local shop owns the shared inventory and persists orders with their deadlines. One process serializes updates. Verify each transition, inventory invariant and cutoff in domain tests and check real process delivery with HTTP.

### R-3 State API

Basis: December 8, 2026 request, S11–S15. GET /api/state returns products with id, name, priceCents and stock, and orders with id, productId, quantity, totalCents and status. POST /api/orders accepts productId and quantity as JSON and returns HTTP 201 with its order. POST /api/orders/ORDER_ID/cancel cancels a pending order. The API returns pending orders as awaiting_payment and uses paid, declined, expired and cancelled for terminal states. Check API shapes and totals on real HTTP requests.

### R-4 Restart persistence

Basis: December 8, 2026 request, S10. The shop stores quantities, orders and deadlines in DATA_FILE. Restarting with the same file preserves inventory and order history and applies elapsed deadlines before showing state. Check using two instances in succession with the same file.

### R-5 Dependency-free rule tests

Basis: December 8, 2026 request, S1 and S16–S17. Run node --test to execute domain tests under test/ against the same rules module used by the shop. Verify the app starts with Node built-ins and uses no accounts or external services.

## Non-functional requirements

- NFR-1. Check both processes announce the listening URL. A failed charge delivery identifies the order and error locally.
- NFR-2. Check the rendered storefront at narrow and wide widths for no overflow, visible keyboard focus, readable contrast in light and system dark appearance, and clear loading, empty and error text. Use a warm, high-contrast neighborhood shop palette, a consistent spacing scale and system type. The page uses text labels throughout.

## Retired

None.
