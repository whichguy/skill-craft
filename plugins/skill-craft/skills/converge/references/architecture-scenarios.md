# Use the project's scenarios on every architecture iteration

The stored scenario describes what a person needs or what must never happen. The design explains how to meet it. Evidence records what was observed. Keep these distinct so future designs can be compared against the same cases.

## Before comparing options

- Locate the active checkout and its documentation index, product cases, prohibited outcomes, behavior rules, platform facts, decision records and evidence. Follow project conventions and read applicable local skills. Include unpublished work and record the base revision. On each iteration refresh changed files and revisit affected cases, including adjacent workflows and previous failures. Do this even if the verdict has not changed.
- Identify cases by stable ID, heading and path. Reuse the existing setup and vary one meaningful condition. Find at least one case that distinguishes the alternatives or state that the current cases do not justify extra complexity.
- If an architectural decision lacks a concrete case, document the missing situation in the existing catalog within authorized scope. Use a proposed label for unconfirmed needs. In a project without a catalog, use an appropriate page under docs/ such as docs/use-cases.md and link it from the existing index. Avoid creating a second catalog, a parallel ID scheme or a new page per iteration. For read-only work give exact proposed edits and paths in the response. Never claim an unsaved change was recorded.

## Write a scenario a reviewer can use

Include only details that affect the outcome. A shared setup can define actors, environment, technology, permissions, operating mode, presentation or style constraints and starting state. Reference it by ID or link, including another case's setup when appropriate. Spell out each variant's differences so it can be replayed independently.

Record the intent, triggering event, ordering or concurrency, expected observable result for each actor, forbidden outcomes, relevant failure and recovery, and what would count as evidence. Distinguish owner-approved requirements, observed behavior and hypothetical risks. Keep proposed mechanisms out of the requirement. A failed prototype can disprove an option without changing the case.

Example, using illustrative labels only. Two eligible people ask the same specialist for different terms on the same quote in one thread. Both can read a shared price list. Only one can read a private note.

| Variant | Observable requirement | Decision it tests |
|---|---|---|
| Reverse completion order | Each answer stays with its question. Both may use the price list. No private note leaks. | Separate request state and shared context |
| One requester cancels | Only that answer is suppressed. The other finishes. | Cancellation scope |
| Both try to change the same quote | No silent overwrite. A stale change requires a current authorized decision. | Where conflict prevention is needed |

## Evaluate and write back

1. Map each consequential choice to the cases it serves. In the existing design or plan keep a compact comparison with case links, option outcomes, selected tradeoff, rejected alternative, evidence or pending test, and disposition. Separate predicted coverage from observed results. Link decisions back to cases and update the case's related design links where supported.
2. After each new plan and each material revision give a fresh read-only reviewer the current design, plan, case references, changed assumptions and links to raw evidence. Cite unchanged coverage by reference. Apply the main skill’s targeted evidence rules before running checks. Require missing scenarios, regressions, a simpler alternative and a falsifying example. Use one combined review when skills overlap. A quick exploration can stay in chat. A wording-only iteration needs a consistency check, not a second full review.
3. After review, the parent records decisions and objections, revises affected scenarios and anti-use cases, and updates the design, plan, illustrations, tests or qualification matrix and index as applicable. Follow authority and ID rules. Preserve superseded rationale and dated evidence. Recheck links and stale references. Repeat independent review for material revisions, including a newly found case that reverses the choice.
4. Report which cases changed, which were reused unchanged, what they ruled out and which remain unverified. If nothing changed, cite the cases and say why. Skip empty journal entries. Block readiness for the affected scope if a material case lacks a disposition, a new rule lacks authority, or the documents disagree.
