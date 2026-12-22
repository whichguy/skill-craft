---
bump: patch
---
A request that omits `capacity` now defaults to the detected host's worker limit when that is below five: three on
Codex, whose fourth agent slot the coordinator holds. An explicit `capacity` is used as given, and other hosts keep the
default of five. Set 2 when the coordinator is itself a Codex sub-agent, which the script cannot detect.
