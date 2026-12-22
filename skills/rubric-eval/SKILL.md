---
name: rubric-eval
description: >-
  Evaluate a prompt change against a rubric over a scenario catalog: run arms on
  a subject model (Grok by default), grade blind with one evidence-first judge,
  and decide by quality, then tokens, then time, with paired standard tests. Use when deciding
  whether to ship a change to a packet block, review focus, platform card or
  judge; for "run the rubric", "rubric eval", "A/B this wording across the
  scenarios", or confirming a change on the text that ships. For a quick
  pairwise check of two prompts on a folder of inputs, use compare-prompts.
version: 0.2.1
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: script-backed
---

# rubric-eval

Read [SPEC.md](SPEC.md) before an experiment; it is the reference for the
condition rules, models, judge, statistics, ship rule and change lifecycle.
This page is how to drive it.

The CLI is `scripts/rubric-eval` (Python 3, no dependencies). Each subcommand is
one step with a file contract, so other skills can call any step:

```sh
E=scripts/rubric-eval
$E extract skills/shiploop/scripts/shiploop_prompts.py --symbol CODE_CRAFT
$E build RUN --arm base=OLD.py::CODE_CRAFT --arm cand=NEW.py::CODE_CRAFT --trials 2
$E run RUN --model grok             # execution: grok-4.7, medium effort (or sol, astra, antigravity, carbon, sonnet)
$E judge RUN --model opus           # the one judge for the round: claude-opus-5-6, medium effort
$E analyze RUN --baseline base      # percent-of-points scores, paired tests, quality > tokens > time
$E reliability RUN --model opus --n 30   # measure 5.6 reliability before using a calibrated equivalence bound
echo "prompt" | $E call --model grok
```

Review experiments grade a review's revised plan: build with `--frame review
--plans-from PLAN_RUN --plans-arm ARM` and one `--arm` per review focus.

Opus 5.6 has no measured calibration in this package. Use `--model opus55`
for comparisons pinned to the earlier Opus 5.5 calibration.

## Workflow for a change

1. State the hypothesis and what the change might harm.
2. Extract arms from source (never retype them), then build, run, judge and
   analyze. Keep every arm under one condition (SPEC section 5).
3. Run `adversarial-review` on the change and its evidence, with a model family
   other than the one proposing it.
4. Turn each testable high or medium finding into an experiment with its
   refuting result stated first; run it; revise the change if a finding holds.
5. Rerun on the exact text that will ship. Ship only when `analyze` names the
   arm as `winner` there and the loop is complete (SPEC section 8). Quality
   decides first; tokens, then time, decide only between equivalent arms.
6. Record everything in the results doc (SPEC section 10).

Long runs:
- Name `--model` on every `run` and `judge` command, keep one grading loop per
  round, and confirm from the process list that a stopped loop is gone
  (SPEC section 11).
- Report progress at the interval the user asks for, as a narrative: where the
  work sits in the larger goal, what finished and showed, what is running and
  why, the conclusions so far with their strength, the learnings, and what
  comes next. Interim paired results stabilise as more cells finish.
