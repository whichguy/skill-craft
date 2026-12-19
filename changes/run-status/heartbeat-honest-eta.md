---
bump: minor
---
Ticks print one line while nothing has changed (`--heartbeat`; a full board on any change, at least every 15 minutes
and when the run is done), so a long run stops filling the refresher's and its parent's context with the same board.
The ETA comes from phases that really ran, else from estimates, else it is left out (backfilled phases used to give
a wrong "by pace" ETA). A RUNNING run whose listed phases are all done now says the roadmap is missing the live work.
The refresher's tick finds the newest installed renderer, one refresher per run, archive it after DONE, and the guide
records what a nested refresher costs its parent.
