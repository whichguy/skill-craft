---
bump: minor
---
ShipLoop now designs the messages a product's parties send each other: the spec writes a transition table for each piece of state that moves between named states, more than one party can change or changes after its reply, and the plan writes a `### Messages` table in architecture.md with the channel for each hop and a rule for when to handle a consequence in the same call and when to chain a further message.
Built code changes authoritative state in one handler per message, and the step plan and step review ask for tests of the refused, repeated and late cases.
Discovery records the observability already in place, the plan reuses it, and when none exists the plan designs a small floor (one structured record per message and failure, a correlation ID, a health check where the product runs unattended) with no new collector or paid service.
