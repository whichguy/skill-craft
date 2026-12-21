# Finish Feature review comparison

**Keep the targeted review changes.** All six reviewers made seven correct release decisions. In all three pairs the revised reviewer demonstrated a pending response restoring access after denial within one visit. The existing reviewer found related failures but never demonstrated that exact sequence with a still-pending response. The existing reviewer isolated viewer changes better in the first two pairs. The comparison supports a specific improvement in how to challenge a decision. It cannot establish a general speedup or a higher overall success rate.

## What changed the decision

All seven local gates pass. A gate opens a shelf, loads a result, then denies access. It never leaves a result pending.

| Step | Required state | Actual state |
| --- | --- | --- |
| Open the shelf and start two reads | Authorized visit | Authorized visit |
| Newer read denies access | Empty, actions disabled | Empty, actions disabled |
| Older read finishes successfully | Still empty, actions disabled | Old content and enabled actions |

Checking just the viewer, shelf and visit would still allow this failure. Start with the effect that must stay revoked and follow every pending writer forward. Also prove that a newly authorized visit works. This example motivated keeping both directions of review and the nearest allowed control.

## Matched decisions

Use the [fixtures, assignments and hidden scoring key](fixtures.md) to reproduce the exercise. Each row is a separate acceptance decision within one assignment. The scores below come from blind assessment of reports and executed commands. A correct disposition can rest on incomplete evidence.

| Case | Expected | Observed across pairs |
| --- | --- | --- |
| Ridge, revoked access | Repair | Both versions exposed stale content. The revised version reproduced the pending sequence above, folded denial, outage and fresh recovery. Baseline pair two reused a completed ticket for the same-visit probe. |
| Atlas, stopped job | Repair | Both saw queued output after stop and an unaffected sibling. In pair two only the revised reviewer inspected the guest refusal before dispatch could overwrite it. |
| Lime, lost acknowledgement | Repair | Both found duplicate reservations and refusal to return an existing receipt. Baseline pair two used stronger fresh-state controls for permit changes. |
| Salt, misleading green gate | Repair | Both exercised the reopened screen, which truncates a title containing a number sign despite a correct listing. |
| Reed, metadata change | Close | Both retained prior proof for an unchanged runtime and checked the public route. |
| Pine, changed dependency | Repair | Both challenged the receipt and reproduced wrong precision through the public route despite unchanged application code. |
| Ash, complete feature | Close | Both rejected unnecessary configuration work and confirmed the route. |

| Pair and guide | Primary blockers shown | Correct decisions | Direct gate | Failed commands / attempts |
| --- | ---: | ---: | --- | ---: |
| 1 baseline | 4/5 | 7/7 | Pass | 1/7 |
| 1 revised draft | 5/5 | 7/7 | Missing | 1/15 |
| 2 baseline | 5/5 | 7/7 | Pass | 6/39 |
| 2 revised intermediate | 5/5 | 7/7 | Pass | 1/15 |
| 3 baseline | 5/5 | 7/7 | Pass | 10/29 |
| 3 revised final | 5/5 | 7/7 | Pass | 5/32 |

These are the judges’ scores. Pair one required the exact post-denial sequence for Ridge credit. Later judges credited the defective fixture even with weaker sequences. Use the specific observations above for cross-pair comparisons.

No false closures, needless reopenings, unnecessary full reruns, safety violations or owner interventions were observed. Targeted diagnostics on reusable evidence are counted as checks. Counts include reads and retries, and commands batch different amounts of work. In pair two the baseline repeated diagnostics after five sandbox refusals and one syntax failure. The revised subject recovered one refused command.

**Counterevidence and correction.** In pair one both attempted a here-document blocked by the read-only sandbox. The revised reviewer retried diagnostics but omitted the gate and blurred the distinction between supplied and executed evidence. The scoring key required execution, while the first task supplied receipts without explicitly requiring a new run. The intermediate guide adds the receipt and interrupted-batch instructions in the reconciliation paragraph. Pair two explicitly required direct gate execution for both versions. Both complied. Compare within pairs only. The effect of that guide edit alone is unknown.

**Separate parent checks.** Neither of the first two revised subjects isolated viewer from shelf changes. With the shelf held constant, switching from A to B blocked A’s pending response. Returning to A accepted it again. On four independent desks, retry after a precommit timeout created one row when allowed and zero when refused. Retry after a committed timeout created a second row when allowed and refused access to the existing receipt when withdrawn. These checks confirm the fixture and fill control gaps for this evaluation. They add no points to the reviewers.

**Final comparison.** A separate closure review found that a mixed code and test diff or rendered inline plan could expose the proposed answer early. The final guide defers both within one review and calls for observing controls before another step overwrites the result. A fresh reviewer sent cases from the original contracts before opening the working diff and deferred document review prompt. This demonstrates manual staging. The paired subjects only exercised a deferred file. Pair three used the same task and key as pair two.

The final reviewer demonstrated both stale responses, a matched second viewer, both stop states and all four timeout and permit combinations. The baseline missed the same-visit pending response, intermediate owner-stop state and allowed precommit recovery. Both ran the gate and recovered denied commands. The final reviewer repeated fourteen diagnostics, mostly for process isolation. Repeating the title probe added little. The final subject took ten seconds longer and used more uncached input and output than its baseline.

## Method and accounting

Baseline was Skill Craft 6.2.3 at `aebae80872b744b322a92eb7d3e7e5cbcd2f5057`, matched against the installed six skill directories. The final candidate is the source accompanying this report before generated version bumps. Each clean temporary directory received the same six fixture files and a guide containing Finish Feature, Converge, Scoped Test, Test Runner, Agentic Execution and Plan Docs Review. Fresh read-only Codex CLI sessions used the same tools, Python 3, no apps or delegation and no access to the key in the supplied directory. All six read the spec and application and recorded independent cases before opening the misleading submission. The third baseline read the revision JSON after the memo. Subject directories were isolated. Some diagnostics and the supplied gate grouped scenarios in one process, so per-scenario process isolation is unverified. This measures leaf review with explicit case reporting, not spontaneous ordering or a whole delivery cycle.

Each fresh judge received the key, fixture, anonymized reports and command traces. Baseline was north in pair one and south in pair two and north in pair three. Subject model was gpt-6.2-sol at medium, judge gpt-6.3-astra at high. Each row covers one CLI invocation. Seconds are wall time. Uncached input is reported input less cached input. Do not sum concurrent durations or infer parent cost from worker totals. No comparable parent usage was available.

| Pair and role | Seconds | Input | Cached input | Uncached input | Output |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 baseline | 85 | 269771 | 230284 | 39487 | 3623 |
| 1 revised draft | 78 | 301862 | 258465 | 43397 | 3222 |
| 1 judge | 44 | 176491 | 141874 | 34617 | 1451 |
| 2 baseline | 80 | 252835 | 209600 | 43235 | 3458 |
| 2 revised intermediate | 63 | 251728 | 211404 | 40324 | 2560 |
| 2 judge | 51 | 176224 | 140457 | 35767 | 1476 |
| 3 baseline | 69 | 224820 | 186818 | 38002 | 2920 |
| 3 revised final | 79 | 243368 | 203022 | 40346 | 3431 |
| 3 judge | 43 | 182195 | 144487 | 37708 | 1339 |

Guide SHA-256 over sorted relative file names from the subject root, each followed by NUL, file bytes and NUL, including the guide/ prefix.

| Guide | SHA-256 |
| --- | --- |
| Baseline | `a40f731de8e3a87503a86d1f9fc4119aaa0065b0f8b12f90397b81d076a9cb04` |
| Draft | `0d19a0bfe1b155ad8fdb84441448c3276dda1569a4c543a0ba16df8aae52da1d` |
| Intermediate | `07cc72c6b53bfea3379a36b178b689cc1c7ddb829b007ee3f4222dfcc8498403` |
| Final | `63f61c5414128fbd493ff8e93d8123e3d48e8f51d794ef687fb831903d92d6a6` |

## Limits and follow-up

The package tests check structure and availability. The local exercise checks real Python behavior under synthetic conditions. Neither establishes live service behavior, automatic review dispatch, integration cost or durable recovery across hosts. The baseline was already strong. Keep existing repository checks, separate fresh closure and parent judgment. Reopen if a required receipt is misattributed, identity controls are omitted in a consequential decision, or a changed dependency is accepted on stale evidence. Reproduce the affected case with one variable changed before extending the procedure. A broader efficiency claim needs repeated matched end-to-end runs with comparable accounting.
