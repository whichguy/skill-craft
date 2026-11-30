---
bump: patch
---
Restore the workload/cost proportionality gate in `coding-practices.md` and `CODE_CRAFT`, keep trivial single-file fixes and inline tests out of unnecessary module/fixture ceremony, preserve caller-observable edge behavior alongside public consumer exports when consolidating, separate read/GET hot-path rate limiters (edge/LB or bounded in-memory buckets, never synchronous primary-DB writes per GET) from low-QPS cross-replica store limiters, specify replay-safe idempotency before OCC checks with atomic conditional CAS and outbound webhook SSRF guards, and add focus-restoration/row-semantics accessibility plus `409`/network rollback UX guidance in `ui.md`.
