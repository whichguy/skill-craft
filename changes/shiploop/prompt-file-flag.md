---
bump: minor
---
Add `--prompt-file <path>` (with `'-'` reading UTF-8 from `stdin`) to `shiploop workspace start` and `shiploop init` so arbitrarily large specification files never hit shell or OS argument-length limits.
