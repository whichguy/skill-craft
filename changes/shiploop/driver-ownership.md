---
bump: patch
---
Reserve each unattended driver launch for its own session. On host exit or timeout, release only that launch's claim so a later session keeps its ownership. Warm resume uses sessions attributed to the driver, with fresh recovery when no eligible session was recorded.
