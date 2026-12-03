---
bump: patch
---

Document both halves of bare `node --test` default discovery (directory and repo-wide test-filename patterns) and both safe opt-in E2E isolation routes in `platforms/node-express.md` and `repeatable-test-suites.md`; document `"host_dependent": true` in `step-plan` and enforce in-place default-suite drift checking at inner `test` and rerun stages without extra command executions or floor poisoning.
