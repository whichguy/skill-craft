# Skill Craft

Skill Craft: portable multi-host skills for architecture, planning, prompt engineering, evaluation, and skill authoring (Antigravity, Claude Code, Codex, Cursor, Gemini CLI, Grok).

## Install

Add the `whichguy` marketplace and install `skill-craft@whichguy`, then start a fresh host session so it loads the packaged skills:

```sh
/plugin install skill-craft --marketplace whichguy/skill-craft
```

## Use

Every skill is namespaced by this plugin: in Claude, invoke `/skill-craft:<skill>` (for example `/skill-craft:architect`); in Codex, ask for `$skill-craft:<skill>`; in Antigravity and other hosts, select the installed plugin skill. Read each skill's SKILL.md before execution; it defines the workflow and any task-specific limits. When a skill invokes a bundled helper, resolve it from the loaded skill directory (for example, `skills/<skill>/scripts/...`), never from the consumer project's current directory.

## Skills

| Skill | Claude command | Version | Purpose |
|-------|----------------|---------|---------|
| [adversarial-review](skills/adversarial-review/SKILL.md) | `/skill-craft:adversarial-review` | 0.1.0 | Have an independent model try to break a proposed change and return its findings as testable hypotheses, each with the… |
| [architect](skills/architect/SKILL.md) | `/skill-craft:architect` | 0.1.2 | Design system architecture and make technology decisions. Uses a structured inline design or an available independent… |
| [c-plan](skills/c-plan/SKILL.md) | `/skill-craft:c-plan` | 0.1.2 | Resolve ambiguous user prompts by choosing whether to answer now, answer with assumptions, ask 1–2 high-value… |
| [compare-prompts](skills/compare-prompts/SKILL.md) | `/skill-craft:compare-prompts` | 0.1.4 | Compare two prompt versions (A vs B) by running both against a directory of test input files, then evaluating results… |
| [plan-test](skills/plan-test/SKILL.md) | `/skill-craft:plan-test` | 0.1.3 | Generate comprehensive tests for code. Uses an inline strategy or an available independent test specialist for complex… |
| [prompt-align](skills/prompt-align/SKILL.md) | `/skill-craft:prompt-align` | 0.1.2 | Compare an agent or skill prompt against its test harness skill for phase-model, skip-condition, and wiring… |
| [prompt-audit](skills/prompt-audit/SKILL.md) | `/skill-craft:prompt-audit` | 0.1.2 | Audit an agent or skill prompt file for internal inconsistencies (phase numbering, behavioral contracts, terminology… |
| [prompt-migrate](skills/prompt-migrate/SKILL.md) | `/skill-craft:prompt-migrate` | 0.1.2 | TDD-based prompt migration — given a target agent/skill prompt and a remediation list, writes failing tests first… |
| [prompt-refine](skills/prompt-refine/SKILL.md) | `/skill-craft:prompt-refine` | 0.1.2 | Full prompt-improvement workflow — runs prompt-audit to find inconsistencies, presents a remediation plan, then runs… |
| [rubric-eval](skills/rubric-eval/SKILL.md) | `/skill-craft:rubric-eval` | 0.1.3 | Evaluate a prompt change against a rubric over a scenario catalog: run arms on a subject model (Grok by default)… |
| [skill-interop](skills/skill-interop/SKILL.md) | `/skill-craft:skill-interop` | 0.2.7 | Use when authoring or reviewing a portable multi-host agent skill (Grok, Claude Code, Codex, Hermes): scaffold a… |

## Support

[Skill Craft source and issue tracker](https://github.com/whichguy/skill-craft)
