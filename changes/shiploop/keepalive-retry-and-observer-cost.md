---
bump: patch
---
Keep the session binding available when an interrupted hook cannot release its claim. Run claims and observer refreshes now serialize with session cleanup. Idle shell hooks skip unused imports and marker searches, and transcript observers decode recent telemetry rows on demand.
