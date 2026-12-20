---
bump: patch
---
Use `shiploop-child` to check driven ownership and start independent commands without inheriting the driver's launch identity. Fresh driven sessions recover their own action before dispatching work. Driver logs timestamp each session and report ownership evidence when explicit Codex JSON output identifies the native thread.
