---
bump: patch
---
Fix the escaped whitespace regex (`\\s+` instead of `s+`) in `build-question-cards-bridge.mjs` and rebuild the vendored Antigravity host bridge so error messages collapse whitespace without stripping the letter `s`.
