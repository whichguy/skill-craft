# architecture-v4

Suite architecture-v3 with the overbuild correction of 2026-09-27: criterion P3 (scope) and the overbuilt anchor no longer count an addition that makes a stated requirement work, or that correctness, security, data integrity or failure visibility demands, as overbuilding. Evidence: the value audit found 13 of 16 judge overbuilt flags in round 4 were such additions. Scenario overbuild notes (the owner's proportionality line) are unchanged.


Grades architecture plans for web products on hosted runtimes. The criteria,
grade anchors, composite groups and guardrails are in `rubric.json`; the
scenarios (each with an expected tier, applicable criteria and an overbuild
note), tiers and environments are in `scenarios.json`. `frames/plan.txt` wraps
an arm's text around a scenario for plan-stage experiments; `frames/review.txt`
wraps a review focus around an existing plan. The rubric's human-readable form
and its history live in the repository's `docs/shiploop-architecture-rubric.md`.

`frames/review-packet.txt` is the plan-stage Improve review as a ShipLoop run
gives it, in outline: the handoff's guide locators, the arm in place of the
review focus, and the Improve prompt (a real review gets most of that prompt
through Improve's `shiploop-review-inputs.md`, and also gets planning-experiment
and callback text the frame leaves out). `make_packet_frame.py` generates it from ShipLoop's
source and `frames/review-packet.source` records which text it came from; run
the script again before a round that uses the frame. On 2026-12-22 the frame
was regenerated from source `a99ba114577c` (29 locators read from the packet)
to `f523af976dea` (19 read from the handoff, with a shorter Improve prompt).
Results on the new frame are not comparable with rounds that used the old one.
