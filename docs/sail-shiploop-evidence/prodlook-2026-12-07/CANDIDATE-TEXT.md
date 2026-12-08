# Candidate wording (2026-12-07 evening). Old text is quoted from skills/shiploop/scripts/shiploop_prompts.py at origin/main.

## E1. `spec` stage, duty 6
OLD fragment (one occurrence; line breaks and indentation in the source are free):
    polished interface, not unstyled scaffolding, with observable criteria: a consistent visual system
NEW fragment:
    polished interface, not unstyled scaffolding, with observable criteria, each its own acceptance line naming what a check reads from the rendered interface and the value that passes (reading the source confirms none): a consistent visual system

## E2. `test-spec` stage, duty 2
OLD sentence:
    A UI criterion's row observes the rendered interface in both themes and at both widths (a contrast measurement, an overflow check, a focus-state capture); structure alone does not close it.
NEW text:
    A UI criterion gets one observation per acceptance line of the interface requirement and per concrete choice its UI direction records, each read from the rendered interface in both themes and at both widths (a contrast ratio against its bound, overflow under a viewport the test fixes, the focus indicator on a focused control, each designed state reached, a recorded size or shape from computed style); structure or source text closes none. A row due at system testing lists the lines it leaves to that stage.

## E3. `system-test-author` stage
(a) duty 2: directly after the sentence
    Choose cases: each due-later case from item 1 becomes a system case here or an open item with its due stage (item 7).
insert:
    A due-later case on a rendered interface observes every acceptance line of the interface requirement and every concrete choice its UI direction records, each as its own named sub-case read from the rendered interface (a contrast ratio against its bound, overflow under a viewport the test fixes, the focus indicator on a focused control, each designed state reached, a recorded size or shape from computed style); a line no sub-case observes is an open item (item 7).
(b) duty 5: directly after the sentence
    Run each system command once now and confirm its discovery and rerun work.
insert:
    Then prove that each case on a rendered interface can fail: break the product where the case looks (remove the rule, change the value, make the request fail), run the case and see it fail for that reason, restore the product and rerun. Record each in `break_checks`: `[{"id", "break", "failure"}]`. A case that passes on its break cannot fail: repair it before reporting.

## E4. `test` stage, duty 6: directly after the sentence
    ShipLoop's mutation check samples changed product files (excluding test and stylesheet paths) and skips this field when clean.
insert:
    A case whose subject that check does not sample (a stylesheet, markup, configuration, copy) is proven by hand the same way: break the subject, see the case fail for that reason, restore it, and record it in `break_checks` (`[{"id", "break", "failure"}]`).

## E5. `plan` stage, the UI part of the plan record (constant `_PLAN_RECORD_INTERACTIONS`)
OLD fragment:
    first UI planning reads the UI visual-direction guide and records or reuses an AD-<n> for the authorized art direction,
    task hierarchy, design system, tokens, components and theme;
NEW fragment:
    first UI planning reads the UI visual-direction guide and records or reuses an AD-<n> for the authorized art direction as values a fresh implementer can reproduce and a check can read from the rendered interface (every size of the type scale, the spacing scale, the palette tokens of both themes, the shape scale, the focal element of the primary activity, the one characteristic detail, each transition and its duration), with the task hierarchy, design system, components and theme;
