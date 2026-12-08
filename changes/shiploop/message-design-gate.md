---
bump: minor
---
The plan stage now refuses a plan whose `messaging` concern row says it applies until KNOWLEDGE/architecture.md has a `### Messages` table with the seven columns (Message, Kind, From -> To, Channel, Causes (R-<n>), Reply or acknowledgment means, If repeated, late or lost) and at least one row with every cell filled, and the row's anchor names that table.
It also refuses a plan whose `observability` concern row says it applies until the row's anchor names an `AD-<n>` that has an entry in architecture.md.
When both are missing, one refusal names both, the messages part first, and says what to write; `ShipLoop check` gives the same answer before you submit.
The plan's result form now states what each of the two rows needs, and its "Checked by" line names both refusals. Rows that do not apply and items deferred to a later work item are not checked.
