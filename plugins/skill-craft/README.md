# Skill Craft

Portable skills for decisions, plan review, delegation, focused testing, feature delivery, prompt evaluation and skill authoring.

## Install

Add the `whichguy` marketplace and install `skill-craft@whichguy`, then start a fresh host session so it loads the packaged skills:

```sh
# Claude Code
claude plugin marketplace add whichguy/skill-craft
claude plugin install skill-craft@whichguy

# Codex
codex plugin marketplace add whichguy/skill-craft
codex plugin add skill-craft@whichguy

# Antigravity
agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/skill-craft

# Grok
grok plugin marketplace add whichguy/skill-craft
grok plugin install skill-craft --trust
```

## Use

Every skill is namespaced by this plugin: in Claude, invoke `/skill-craft:<skill>` (for example `/skill-craft:c-plan`); in Codex, ask for `$skill-craft:<skill>`; in Antigravity and other hosts, select the installed plugin skill. Read each skill's SKILL.md before execution; it defines the workflow and any task-specific limits. When a skill invokes a bundled helper, resolve it from the loaded skill directory (for example, `skills/<skill>/scripts/...`), never from the consumer project's current directory.

## Skills

| Skill | Claude command | Version | Purpose |
|-------|----------------|---------|---------|
| [adversarial-review](skills/adversarial-review/SKILL.md) | `/skill-craft:adversarial-review` | 0.1.1 | Have an independent model try to break a proposed change and return its findings as testable hypotheses, each with the… |
| [agentic-execution](skills/agentic-execution/SKILL.md) | `/skill-craft:agentic-execution` | 0.1.1 | Decide what to keep in the main session and how much context to delegate for complex work. Use for delegation… |
| [c-plan](skills/c-plan/SKILL.md) | `/skill-craft:c-plan` | 0.1.2 | Resolve ambiguous user prompts by choosing whether to answer now, answer with assumptions, ask 1–2 high-value… |
| [compare-prompts](skills/compare-prompts/SKILL.md) | `/skill-craft:compare-prompts` | 0.1.4 | Compare two prompt versions (A vs B) by running both against a directory of test input files, then evaluating results… |
| [compare-ui](skills/compare-ui/SKILL.md) | `/skill-craft:compare-ui` | 0.1.1 | Compare UI layouts side by side. Produce two independent drafts, check rendered task fidelity, and get a blind… |
| [converge](skills/converge/SKILL.md) | `/skill-craft:converge` | 0.1.1 | Resolve an open discussion or investigation through scenarios, alternatives, evidence and a readiness verdict. Use for… |
| [finish-feature](skills/finish-feature/SKILL.md) | `/skill-craft:finish-feature` | 0.9.2 | Resume or deliver authorized work from a conversation under one durable Goal. Use for verified Git increments through… |
| [illustrated-authoring](skills/illustrated-authoring/SKILL.md) | `/skill-craft:illustrated-authoring` | 0.5.1 | Create or substantially revise human-facing Markdown and HTML explanations, guides, reports, and technical… |
| [plan-docs-review](skills/plan-docs-review/SKILL.md) | `/skill-craft:plan-docs-review` | 0.2.6 | Review any design spec, ADR/RFC, or implementation plan against the working repository's docs/ folder (use cases… |
| [project-chat-sync](skills/project-chat-sync/SKILL.md) | `/skill-craft:project-chat-sync` | 0.1.0 | Bring selected regular Claude or Claude Code conversations into a Codex project, or refresh existing mirrors with new… |
| [question-cards](skills/question-cards/SKILL.md) | `/skill-craft:question-cards` | 0.11.0 | Present unresolved decisions as interactive question cards. Stack editable pre-answers and compare recommendation… |
| [rubric-eval](skills/rubric-eval/SKILL.md) | `/skill-craft:rubric-eval` | 0.2.3 | Evaluate a prompt change against a rubric over a scenario catalog: run arms on a subject model (Grok by default)… |
| [run-status](skills/run-status/SKILL.md) | `/skill-craft:run-status` | 0.5.0 | Show a status board for any work that runs longer than about 2.5 minutes (a deploy, a test or build run, a migration… |
| [scoped-test](skills/scoped-test/SKILL.md) | `/skill-craft:scoped-test` | 0.1.7 | Choose a focused test suite for a specific change using project use cases, requirements, evidence and the actual diff… |
| [shape-and-ship](skills/shape-and-ship/SKILL.md) | `/skill-craft:shape-and-ship` | 0.5.11 | Shape a feature idea with the user and carry agreed work through verified delivery. |
| [skill-interop](skills/skill-interop/SKILL.md) | `/skill-craft:skill-interop` | 0.3.2 | Use when authoring or reviewing a portable multi-host agent skill (Claude Code, Codex, Grok, Cursor, Antigravity… |
| [test-runner](skills/test-runner/SKILL.md) | `/skill-craft:test-runner` | 0.1.2 | Execute a supplied selection of established checks or monitor a specific CI run. Return compact evidence for the… |

## Support

[Skill Craft source and issue tracker](https://github.com/whichguy/skill-craft)
