# skill-interop checklist

See also the [published skill-craft architecture](https://github.com/whichguy/skill-craft/blob/main/docs/ARCHITECTURE.md) for packaging layers and status labels.

## Classification

- [ ] Capability is prompt-only, script-backed, or mixed  
- [ ] Mixed: clear seam where prompts end and scripts begin  
- [ ] Engine (if claimed): orthogonal to mixed/script-backed; host matrix states runtime honestly  

## Layer 0 — contract

- [ ] Inputs/outputs documented (JSON schema or fixed text envelope)  
- [ ] Artifact names listed  
- [ ] Success vs failure explicit (including empty/no-op)  
- [ ] Product labels honest (e.g. unvalidated vs packaged)  

## Layer 1 — prompts

- [ ] No model names, provider URLs, effort knobs  
- [ ] No host CLI / “run this script” as the only procedure  
- [ ] Placeholders `{{LIKE_THIS}}` only  
- [ ] Empty outcome is explicit (not silent success)  

## Layer 2 — scripts (if any)

- [ ] One CLI family for all hosts  
- [ ] Injectable side effects for tests  
- [ ] stdlib-first when possible  
- [ ] Documented when full checkout is required  
- [ ] Scripts do not re-encode planning policy (call prompts instead)  

## Skill card

- [ ] Short router: when to use / not for  
- [ ] Canonical invoke matches real CLI or honest discovery-only claim  

## Runtime binding (SC-L3)

- [ ] Package root = directory containing `SKILL.md`  
- [ ] Script path is bound from the selected loaded `SKILL.md`, not ambient cwd, `PATH`, or a guessed cache; host aliases are expanded before binding
- [ ] Claude-only `${CLAUDE_SKILL_DIR}` text substitution is optional, never assumed as a cross-host shell variable
- [ ] Scripts resolve relative to package root (or documented `SKILL_ROOT`), not ambient cwd alone  
- [ ] Write-safe / runtime home / transport bins named separately (do not collapse into one env var)  
- [ ] Hermes skill-dir: materialization is a managed copy (not abs-symlink to external checkout)  

## Host adapters / distribution

- [ ] Skill-dir install path documented per host  
- [ ] Claude plugin view (if any) is derived from `skills/`, not a second SoT  
- [ ] Marketplace catalog entries contain no skill bodies  

## Honesty

- [ ] Discovery ≠ execution for engine/runtime claims  
- [ ] Host matrix cells for engines mean runtime capability  
- [ ] Foreign real trees never claimed as managed installs  

## Operator / CI

- [ ] Hermetic tests cover install and contract surfaces used by this skill  
- [ ] At a release commit, `sync-plugin-views.sh --check` is green; ordinary commits add a `changes/<leaf>/` note  

## Remote audit

- GitHub repository, commit, and tree metadata have an 8,000,000-byte limit per
  response. The GitHub file scan covers up to 60 candidates and reads up to
  250,000 bytes of each file. The reader uses one extra byte to detect an
  over-limit metadata or file response.
- Missing, malformed, or oversized required metadata stops the audit with
  exit 1 and a message on stderr, including in `--json` mode. Check access and
  the requested ref, or use `--from-dir` with an already available copy whose
  commit you have verified.
- When GitHub supplies a usable but truncated tree, the report marks
  `tree_truncated`. Skipped files, truncated files, and missing declared
  manifest entries also mark coverage incomplete. Review the uncovered
  contents at the pinned commit before installing.
- A report with incomplete coverage is at least `CONDITIONAL`. High-severity
  execution or lifecycle findings still trigger `REVIEW_REQUIRED`. Reports
  exit 0 by default. With `--fail-on-review`, a `REVIEW_REQUIRED` report exits 2.

## Host matrix

| Host | Prompt-only | Scripts | Install |
|------|-------------|---------|---------|
| Claude Code | | | plugin, or symlink skill-dir for development |
| Codex | | | plugin, or symlink skill-dir for development |
| Grok Build | | | plugin, or symlink skill-dir for development |
| Cursor | | | Claude Code's imported plugin, or symlink skill-dir for development |
| Antigravity | | | plugin |
| OpenCode | | | symlink skill-dir |
| Hermes (opt-in) | | | **materialized copy** (not abs-symlink to external checkout); materialization ≠ synced content |

## Anti-patterns absent

- [ ] No divergent prompt copies per host  
- [ ] No silent native↔measured mode switch  
- [ ] No unresolved `{{tokens}}` after render  
- [ ] No overclaim of validation/EVSI  
- [ ] No silent empty success  
- [ ] No abs external symlink as sole Hermes install into bind-mounted skill home  
- [ ] No engine multi-host claim without transport/binding  
- [ ] No unprovenanced materialized tree claimed as managed  
