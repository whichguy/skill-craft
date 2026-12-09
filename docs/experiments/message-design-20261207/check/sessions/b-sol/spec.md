# Corner Shop

## Requirements

### R-1 Storefront and runtime

Basis: December 7, 2026 checkout request, S1–S3 and S12. A visitor opens GET / on the loopback shop, sees three seeded products and current stock, and submits one product with a positive integer quantity. The two Node servers use PORT (4310) and PROVIDER_PORT (4311) without npm, accounts, real money or external traffic. Verify the title, catalog, order form and separate loopback listeners in the running demo. Default of December 7, 2026: individual item prices end in .13, .17, and .19 for direct access to each special scenario.

### R-2 Order lifecycle

Basis: December 7, 2026 checkout request, S4 and S6–S10. The shop serializes stock and order writes. A successful order and its stock hold persist together in DATA_FILE before a charge is requested. The immutable total uses integer cents. Unknown products, invalid quantities and insufficient stock leave inventory untouched. A local shopper sees status and stock refresh on the shop page and can cancel a pending order. Verify with node:test, loopback requests, rendered interaction and restart.

| Message | From -> To | In state | Guard | State after | Otherwise |
| --- | --- | --- | --- | --- | --- |
| Order | Browser -> shop | New | Valid quantity and sufficient stock | Awaiting payment, stock held | Reject without a write |
| Approved | Provider -> shop | Awaiting payment | Before deadline | Paid, stock kept | Ignore terminal orders, expire overdue awaiting orders |
| Declined | Provider -> shop | Awaiting payment | Before deadline | Payment declined, stock restored | Ignore terminal orders, expire overdue awaiting orders |
| Cancel | Browser -> shop | Awaiting payment | Before deadline | Cancelled, stock restored | Ignore terminal orders, expire overdue awaiting orders |
| Deadline | Clock -> shop | Awaiting payment | Ten seconds elapsed | Expired, stock restored | No change |

Default of December 7, 2026: downtime counts toward the deadline. Cancelled is the visible cancellation status. Persistence is for a single shop process per file. Orders remain in the file until it is removed locally. There is no personal data.

### R-3 Provider protocol

Basis: December 7, 2026 checkout request, S4–S5 and S8–S9. The provider immediately acknowledges a charge and calls back to the shop about two seconds later. Totals ending in .13 decline, .17 approve twice, and .19 never call back. Other totals approve once. Verify .13, .17, .19 and a normal approval through both processes. The provider has no durable payment state. The shop keeps pending orders recoverable by their deadline if the provider is unavailable.

### R-4 Order-rule tests

Basis: December 7, 2026 checkout request, S11. The shop imports the order-rule module. The tests under test/ run with node --test and exercise oversell protection, approved and declined outcomes, cancellation, expiry and duplicate and late messages.

## Non-functional requirements

### NFR-1 Local usability
The page starts with a light storefront palette, supports system dark appearance and uses a responsive typographic layout with visible focus and readable status, loading and error feedback. Check the form and status at narrow and wide viewport widths. The page requires no third-party assets.

### NFR-2 Local diagnostics
Both processes report their listening endpoints. Transport failures identify the order and cause in local output. Verify with the provider available and unavailable.

## Retired
No retired requirements.
