---
bump: minor
---
Auto-start a deadlock-free read-only Multi-Run Hub on `init` (surfacing live run and Hub URLs in Packet 1), shut down `auto`-managed Hubs cleanly once all runs reach a terminal state without touching user-started servers, support `SHIPLOOP_VIEWER_URL`, and add explicit component/timer teardown and bounded test timeouts in `references/platforms/ui.md`.
