---
bump: major
---
Split the 8 delivery-workflow skills (`shiploop`, `improve`, `improve-agent`, `ask-agent`, `in-parallel`, `plan-dispatcher`, `ci-strategy`, `test-harness`) and ShipLoop hooks into the dedicated `shiploop@whichguy` plugin, keep the 11 standalone skills in `skill-craft@whichguy`, add Gemini CLI extension packaging (`gemini-extension.json`, 19 public skills), and move the 2 repo-internal skills (`shiploop-e2e-audit`, `shiploop-run-review`) out of published plugins.
