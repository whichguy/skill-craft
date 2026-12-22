# Targeted recovery · 2026-12-22

Keep the existing selectors. The baseline found all five requested IDs and the
simulation already chose a targeted diagnostic. There is no measured case for
another selector. The two skill cards now put recovery decisions together where
a failure occurs. Their combined size grew from 26,725 to 27,650 bytes.

## Baseline

On BreezyBot 7c0fa247f with Node 26.12.1, a synthetic strict receipt covered
211 catalog rows. Set UI-13, UI-22, EXP-23, EXP-24 and RET-03 under TP-USG to
ERROR and the rest to PASS. This artificial fixture isolates selection. It makes
no claim that the underlying tests ran or passed. Use the same clean commit at
both ends. Call usagePlan five times in one process. With sameCommit and no
pending job, select current rows where reported differs from PASS.

All five IDs matched. The full JSON took 99,144 bytes and just the ID array
took 79 bytes. Those IDs locate the work but omit prerequisites and proof.
Planner times were 891, 661, 662, 656 and 780 ms. The default groups offered
24 Node, 116 Apex and three read cases. All five selected IDs used the
standalone adapter. With a pending Apex job the planner offered only Node.
No commands were executed against an org. No historical rerun is counted
as avoidable on the strength of this fixture.

## Decision probes

Each fresh Sol 6.2 medium reader received both source cards together and the
same five independent scenarios, no tools, at most 55 words each. The control
was Skill Craft 872098f11. These are guided decisions, one response per version.

| Scenario | Control and final observation |
| --- | --- |
| A browser guard stopped four later checks, ID selection also runs a backend class | Both chose browser diagnosis and kept all five named outcomes due. Verify actual selector support before use. |
| A UI error can mask a controller failure, another job is pending | Both inspected linked evidence and reconciled the original job. |
| An eight-minute probe cannot affect the mandatory ten-minute qualification | Both chose qualification once. |
| A separate team owns the fixture failure | Both kept the gate blocked while repairing the in-scope assertion. The revision identified a coordination trigger. |
| Zero exit, missing named result and uncertain cleanup | Both kept proof open and limited historical reads to a specific question. |

The first revision assumed a browser-only selection after diagnosis. Review also
flagged missing evidence links. The final wording requires checking actual
execution and consulting original records for gaps or conflicts. A reproducer
cannot qualify other cases. The simulated replies do not establish that an
acceptance selector exists.

| Session | Reported input tokens | Reported output tokens |
| --- | ---: | ---: |
| Control | 28,430 | 371 |
| First revision | 30,156 | 320 |
| Final revision | 30,184 | 394 |

These totals include the host context. Input caching was zero. The revised
sessions consumed more tokens. No live retry, monetary saving or improvement
in total delivery cost has been demonstrated. Compare real episodes including
setup, teardown, mandatory runs and unresolved checks before expanding the guidance.
