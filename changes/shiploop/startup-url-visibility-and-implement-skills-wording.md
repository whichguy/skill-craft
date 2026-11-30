---
bump: patch
---
Move the Packet 1 `Progress view:` line (live Hub URLs or `--serve` guidance) into the early `status` block right after `Keepalive marker:` so it survives Antigravity's ~10 KB middle-elision truncation, clarify `implement`'s `done_when` wording to name `not_covered` and `summary` (eliminating `unsupported fields: skills_used` refusals), and clarify `shiploop_concerns` `unknown concern` errors with `(key must be "id")`.
