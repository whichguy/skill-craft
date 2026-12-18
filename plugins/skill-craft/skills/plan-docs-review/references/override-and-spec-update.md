# Override & Spec-Update Guide

Follow this guide **only after** presenting the `plan-docs-review` findings and receiving the human owner's explicit decision.

## 1. Approval & Autonomy Gate

- **No silent edits:** Never modify `<repo-root>/docs/` or rewrite settled specs before explicit owner approval.
- **No blanket `"b"` or autonomous self-approval:** In headless or autonomous runs (`/goal`, `/ralph-loop`, `exec`), an agent MUST **never** self-approve overriding a settled spec or security invariant—either adopt the aligned Counter-Proposal (if goal-preserving) or halt and surface the exact IDs for human decision.
- **Per-ID confirmation:** For any `Overridable Policy Decision` (`UC`, `BEH`, `ADR`) or `Non-Overridable Without Explicit Security Boundary Amendment` (`AUC`, `AGENTS.md` invariant), require explicit approval naming each ID (and for security invariants, approving the corresponding guard/CI test amendments).
- **Platform / Empirical Facts (`SF-*`, measured postmortem constraints):** Cannot be overridden by policy wording; they may only be updated after a reproducible spike/test produces new empirical counter-evidence.

## 2. Never Corrupt Stable-ID History

- **Ban in-place semantic mutation of existing IDs:** Never rewrite the behavioral rule of an existing settled ID (`UC-NNN`, `BEH-NNN`, `ADR-NNN`) in place—doing so corrupts every prior journal, test, and evidence report citing that ID.
- **Behavioral / semantic overrides:**
  - Leave the old ID's original text intact and mark its status `Superseded YYYY-MM-DD by <NEW-ID>: <short rationale>`.
  - Allocate a **new ID** (`UC-NNN`, `BEH-NNN`, `ADR-NNN`, etc.) containing the new rule, `Status: settled (owner decision YYYY-MM-DD)`, and a pointer back to the superseded ID.
- **Non-semantic clarifications only:** Minor wording clarifications that do not alter behavior may append a dated `Note YYYY-MM-DD:` below the existing entry without changing its meaning.

## 3. Separate Overrides from Spec Additions (Non-Narrowing Invariant)

- **Non-Narrowing Invariant:** Any new entry that carves out an exception to, narrows, or alters an existing settled spec **is an Override (Section 2), never a Spec Addition**.
- **Explicit Status Defaults for Spec Additions:**
  - *Owner-approved requirements from this decision:* `Status: settled (owner decision YYYY-MM-DD)`
  - *Agent-uncovered edge cases / future behaviors not individually settled by the owner:* `Status: proposed (Added YYYY-MM-DD)`
  - *Unrun `Evidence Gap` / spike items:* `Confidence: open (awaiting spike — Added YYYY-MM-DD)` — never label an unrun gap as `evidence` or `documented`.

## 4. Follow Repository Conventions & Prevent ID Collisions

- **Multi-worktree ID check:** Before allocating new numeric IDs (`UC-NNN`, `AUC-NNN`, `BEH-NNN`, `ADR-NNN`), inspect both current `HEAD` and `origin/main` (running `git -C <repo-root> fetch origin main` when remote access is available) and take `max + 1` across both to avoid duplicate ID collisions with concurrent branches.
- **Match repo structure:**
  - *ID-indexed foundations repos* (`docs/foundations/`): place new entries under the matching topic section with `Added YYYY-MM-DD.`, keep IDs stable, and log the round in `docs/foundations-journal.md`.
  - *ADR-based repos* (`docs/adr/` or `docs/decisions/`): mark the old ADR `Superseded by ADR-NNN` and add a new numbered ADR capturing context, decision, rejected alternatives (including the counter-proposal), and consequences.
  - *General `docs/` repos:* keep existing settled rules intact with a `Superseded YYYY-MM-DD` note and add the new dated section/ID cleanly.
- **Worktree hygiene:** Apply all `docs/` edits inside the active working branch/worktree (never edit a shared main checkout when a repo uses worktree isolation).
