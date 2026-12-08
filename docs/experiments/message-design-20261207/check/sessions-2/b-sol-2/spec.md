# Corner Shop
## Requirements
### R-1 Local checkout
Basis S1–S4 and S12. Run `node provider.js` and `node shop.js`. Browser GET / displays Corner Shop, three products, prices and stock. Select a product and positive whole quantity, then Place order to hold available stock and request the exact total. Reject invalid quantities and unavailable inventory without taking stock. Confirm in Chrome and Node. Demo defaults include one seed price for each special cents ending and a single visible order at a time.
### R-2 Deferred demonstration outcomes
Basis S5. Provider returns HTTP 202 with only acceptance. A callback about two seconds later approves ordinary totals and declines .13 totals. A .17 total receives the same approval twice. A .19 total receives no callback. Confirm through the HTTP boundary with both processes and a local callback listener.
### R-3 Live lifecycle and stock
Basis S6–S9. After checkout the browser shows Awaiting payment, then Paid, Payment declined, Expired or Cancelled in place and refreshes stock. Cancel is offered while payment is pending. The shop expires at ten seconds even if both timer and callback are delayed. Decline, expiry and cancellation release once. Payment retains the hold. Terminal orders ignore callbacks and cancellation. Verify with deterministic rule tests and a browser.
### R-4 Persistence and rule tests
Basis S10–S11. A single shop owns DATA_FILE. Persist each transition and retain pending deadlines across restart. A shop starting after a pending deadline reconciles expiry before observing or mutating stock. Verify against the same file in a new process and run `node --test` against the shared rules.
## Non-functional requirements
### NFR-1 Local operation
Basis S1, S2 and S12. No runtime npm dependencies. Both listeners and all inter-process requests use loopback. Test addresses, port configuration and clean source startup.
### NFR-2 Usable feedback
Labels, keyboard-operable controls, accessible status updates and readable responsive layout. Verify in Chrome.
## Retired
None.
