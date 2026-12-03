---
bump: patch
---
Clarify in inner-loop and Improve close-out prompts that the Until Loop runtime automatically deletes its temporary state file (`innerloop-*.json`) on completion (never `rm` or edit loop state files) and that `complete` callbacks must run standalone without `&&` chaining; document `node --test` default `test/` discovery with `{ skip: !process.env.<FLAG> }` gating in `references/platforms/node-express.md` and generic fast-vs-opt-in E2E suite isolation in `references/repeatable-test-suites.md`.
