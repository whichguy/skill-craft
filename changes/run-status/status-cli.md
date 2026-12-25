---
bump: minor
---
Add `scripts/status.mjs`, an atomic CLI (`init`, `phase`, `tick`, `done`, `render`, `clean`) matching the `render.mjs` schema with `0700`/`0600` permissions, flag validation, `--recent` replacement semantics, and `--now` forwarding. Reduces ad-hoc inline JSON patching errors and cost when maintaining status boards.
