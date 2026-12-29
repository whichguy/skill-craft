# ShipLoop

ShipLoop delivery suite: markdown-authoritative SDLC harness with bundled Improve, Ask-Agent, In-Parallel, Plan Dispatcher, CI Strategy, and Test Harness.

## Install

Add the `whichguy` marketplace and install `shiploop@whichguy`, then start a fresh host session so it loads the packaged skills:

```sh
# Claude Code
claude plugin marketplace add whichguy/skill-craft
claude plugin install shiploop@whichguy

# Codex
codex plugin marketplace add whichguy/skill-craft
codex plugin add shiploop@whichguy
codex plugin add shiploop-hooks@whichguy

# Antigravity
agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/shiploop

# Grok
grok plugin marketplace add whichguy/skill-craft
grok plugin install shiploop --trust
```

## Use

Every skill is namespaced by this plugin: in Claude, invoke `/shiploop:<skill>` (for example `/shiploop:shiploop`); in Codex, ask for `$shiploop:<skill>`; in Antigravity and other hosts, select the installed plugin skill. Read each skill's SKILL.md before execution; it defines the workflow and any task-specific limits. When a skill invokes a bundled helper, resolve it from the loaded skill directory (for example, `skills/<skill>/scripts/...`), never from the consumer project's current directory.

## Skills

| Skill | Claude command | Version | Purpose |
|-------|----------------|---------|---------|
| [ask-agent](skills/ask-agent/SKILL.md) | `/shiploop:ask-agent` | 0.12.4 | A delegation skill, not an agent type. Ask native agents to work in the background, continue useful work in the main… |
| [ci-strategy](skills/ci-strategy/SKILL.md) | `/shiploop:ci-strategy` | 0.1.1 | Use when designing, auditing, or refactoring a repository's CI strategy and test-tier pipeline (for ShipLoop… |
| [improve](skills/improve/SKILL.md) | `/shiploop:improve` | 0.7.7 | Review and improve until a trivial pass |
| [improve-agent](skills/improve-agent/SKILL.md) | `/shiploop:improve-agent` | 0.1.3 | Run Improve in a fresh native agent |
| [in-parallel](skills/in-parallel/SKILL.md) | `/shiploop:in-parallel` | 0.1.2 | Use for "in parallel" or when one goal should be divided among independent native agents and returned as one verified… |
| [plan-dispatcher](skills/plan-dispatcher/SKILL.md) | `/shiploop:plan-dispatcher` | 0.6.7 | Use when executing or resuming an agreed dependency graph with one main dispatcher and parallel native workers: claim… |
| [shiploop](skills/shiploop/SKILL.md) | `/shiploop:shiploop` | 2.31.5 | Markdown-authoritative delivery harness. Start or resume once, follow the script's current action packet, and submit… |
| [test-harness](skills/test-harness/SKILL.md) | `/shiploop:test-harness` | 0.1.3 | Run harness, audit side effects, fix, rerun |

## Support

[Skill Craft source and issue tracker](https://github.com/whichguy/skill-craft)
