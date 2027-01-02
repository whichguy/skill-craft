# Changelog

Written by scripts/release.py.

## 2027-01-01

### skill-craft 6.39.1

- Skills: shape-and-ship 0.9.3

### shape-and-ship 0.9.3

- Keep ordinary-input failures open when only a guided retry succeeds. Show how to record both results and verify a genuine retry.

### skill-craft 6.39.0

- Skills: illustrated-authoring 0.9.0

### illustrated-authoring 0.9.0

- Redesigned Diagram Annotator into the Frame Card workbench with inline feedback directly beneath the diagram, fixed feedback prompt copying, distinct mobile icons, and automated browser CI:

  - **Inline footer placement (no sticky overlap):** moved status, **Save a copy**, and **Send feedback** / **Prepare feedback** directly below the Frame Card so they stay reachable in non-scrolling inline embeds without covering thumbnails or `Key concern`.
  - **Frame-local controls & clearer toolbar:** navigation (`‹`, frame selector, `›`), **Challenge ▾** (`With our context` / `Fresh eyes`, label kept visible on mobile), one-click **Save this frame as PNG** (`⤓`), **`⋯`** display options (`Fit diagram to width`, `Snap pins to node corners`, `Show resolved marks on canvas`, desktop `Show sidebar`), and a 5-icon **Browse | Pin | Region | Arrow | Ink** dock.
  - **Honest "Copy feedback prompt" & simpler Save menu:** emits a real `action=feedback` prompt with pins and instructions without rasterizing; trimmed **Save a copy** to 3 non-duplicate items (**Whole review (JSON)**, **Copy feedback prompt**, **Open snapshot panel**) with a distinct export-box icon on mobile; wired host `ui/download-file` when supported with honest fallback status text.
  - **Majority-overlap (`>= 50%`) region matching & relay fixes:** region boxes tag eligible nodes covered by at least half their area (preserving zero-area edges), preserve legacy relay migration cache keys, keep `44×44` mobile touch targets, restore focus safely, harden dark-mode contrast, and clean up dead code and regex-based alert detection.
  - **Automated CI:** added `.github/workflows/annotator-browser.yml` to run `test/diagram-annotator-browser.mjs` on annotator changes.

### skill-craft 6.38.1

- Skills: finish-feature 0.9.8, illustrated-authoring 0.8.1, shape-and-ship 0.9.2

### finish-feature 0.9.8

- Refuse completion of inactive Antigravity Goals without clearing pending rounds or rewriting terminal state.

### illustrated-authoring 0.8.1

- Keep storyboard notes distinct across reloads. Check earlier sends before retyping because retyped notes get new identities. Avoid queued review replies during live Codex Goals.
- Enforce canonical XML SVG tag casing (root `<svg>` and camelCase descendants) in `storyboard_bridge.py`, close a `..` symlink traversal bypass in write-target validation (`_check_no_symlink_components`), and fix false-positive rejections on quoted semicolons and CSS comments in inline `style` attributes.

### shape-and-ship 0.9.2

- Route new storyboard decisions during active or uncertain Codex Goals through native replies with the current scene and clause binding. Preserve pending submissions.

### skill-craft 6.38.0

- Skills: illustrated-authoring 0.8.0, question-cards 0.15.1, shape-and-ship 0.9.1

### illustrated-authoring 0.8.0

- Preserve held pins, reviewer scope and historical references across storyboard feedback. Check frame coverage, keep annotation text separate from instructions and resolve approved pins in the same hosted publication.
  An outdated hosted review now requires reopening the current revision. Keep the downloaded packet as historical evidence.
- Add `scripts/storyboard_bridge.py` (`check`, `publish`, `unpack`) to preflight SVGs against the annotator allowlist, publish storyboards directly to `--data-dir` so `present_diagram` reopens by `roundId` without inline SVG blobs, and unpack portable or hosted review packets into PNG-free JSON and a Turn N+1 brief.

### question-cards 0.15.1

- Explain which alternative indices are valid when a comparison points to the recommendation. Preserve manual decisions and strict validation.

### shape-and-ship 0.9.1

- Keep storyboard holds and historical evidence distinct on resume. Publish an authorized revision and resolve its approved pins together.

### skill-craft 6.37.0

- Skills: question-cards 0.15.0, shape-and-ship 0.9.0

### question-cards 0.15.0

- Show approved screenshots and storyboard frames beside visual choices. Inspect full-size art without losing drafts, require deliberate answers, and check the current evidence before live Goal input.

### shape-and-ship 0.9.0

- Resume authorized design conversations on changed screenshots with a compatible advisor. Preserve independent first judgments, scoped decisions and fresh closure. Show current artwork with visual questions.

### skill-craft 6.36.2

- Skills: finish-feature 0.9.7, plan-docs-review 0.2.10

### finish-feature 0.9.7

- Restore `and reason` in `finish-feature` Step 4 fallback substitution logging now that body headroom allows parity with sibling review skills.

### plan-docs-review 0.2.10

- Clarify `{{GIT_HEAD}}` label in `review-plan.prompt.md` from `Pinned commit` to `Base commit / workspace status` to match the dirty/uncommitted status passed by `plan-docs-review/SKILL.md`.

### skill-craft 6.36.1

- Skills: finish-feature 0.9.6

### finish-feature 0.9.6

- Tighten `finish-feature` `SKILL.md` wording to reclaim Antigravity 24 KB body load-limit headroom without removing any operational rules, host guards, or contract links.

### skill-craft 6.36.0

- Skills: agentic-execution 0.1.4, finish-feature 0.9.5, plan-docs-review 0.2.9, shape-and-ship 0.8.0

### agentic-execution 0.1.4

- Switch async review isolation to an isolated read-only snapshot directory with ordinary file paths (adding explicit idle live-path guidance) and expand fallback to cover failed, empty, or timed-out review runs.

### finish-feature 0.9.5

- Allow the file-based Step 4 fallback when a cross-family reviewer cannot resume, switch async review isolation to a snapshot directory with explicit idle live-path guidance, and cover failed, empty, or timed-out review fallbacks.

### plan-docs-review 0.2.9

- For async or shared-checkout reviews, point all template path placeholders into an isolated snapshot directory outside the editable tree; expand fallback to cover failed, empty, or timed-out review runs with recorded substitution.

### shape-and-ship 0.8.0

- Recover material design decisions from project docs on intake and resume. Link the current choice, alternatives it supersedes and dated verification by user task so the next session can distinguish what was chosen from what actually worked.
- For async or shared-checkout reviews, materialize an isolated read-only snapshot directory (capturing dirty and untracked inputs, omitting ignored files, rejecting escaping symlinks) as the reviewer's working directory instead of requiring shell-only git-show refs; expand fallback to cover nonzero exit, empty output, and timeout with recorded substitution.

## 2026-12-31

### skill-craft 6.35.1

- Skills: agentic-execution 0.1.3, finish-feature 0.9.4, plan-docs-review 0.2.8, shape-and-ship 0.7.2

### agentic-execution 0.1.3

- Add async/shared-checkout review isolation guidance: freeze mutable review subjects outside the editable tree and pass revision-pinned repo references instead of pasting whole files.

### finish-feature 0.9.4

- Clarify unchanged-revision loop avoidance and freeze mutable review subjects with revision-pinned references when async edits may occur in Step 4.

### plan-docs-review 0.2.8

- For async or shared-checkout reviews where files may change in flight, freeze the mutable review subject outside the editable tree and pass revision-pinned repository references instead of pasting whole files.

### shape-and-ship 0.7.2

- For async or shared-checkout reviews where files may change in flight, freeze the mutable review subject outside the editable tree and pass revision-pinned repository references instead of pasting whole files; keep live paths for idle synchronous worktrees.

### skill-craft 6.35.0

- Skills: illustrated-authoring 0.7.1, question-cards 0.14.0

### illustrated-authoring 0.7.1

- Shorten the Antigravity MCP server key in `host-mcp.json` from `diagram-annotator` to `diagrams` so `agy plugin validate --strict` passes with zero tool-name-length warnings.

### question-cards 0.14.0

- Add native `shortAnswer` single-fact card parity to Antigravity's `question_cards_mcp.py` MCP App (`present_question_cards` and `open_question_cards_pane`) with atomic lock-before-send, draft persistence, reopen support, and cancellation rollback.

### skill-craft 6.34.1

- Skills: agentic-execution 0.1.2, finish-feature 0.9.3, plan-docs-review 0.2.7, shape-and-ship 0.7.1

### agentic-execution 0.1.2

- Align delegation and review rules with cross-family review preference, explicit read-only runner invocation, single-pass material-revision bounds, and a ~10-launch exploratory fan-out reassessment cap.

### finish-feature 0.9.3

- Prefer a configured cross-family reviewer when available, pass read-only mode explicitly, honor runner effort defaults, and avoid repeat-until-clean review loops in Step 4.

### plan-docs-review 0.2.7

- Prefer a configured cross-family reviewer when available, pass read-only mode explicitly on external runners, honor runner effort defaults, and bound reviews to one pass per material revision.

### shape-and-ship 0.7.1

- Prefer a configured cross-family read-only reviewer, pass read-only mode explicitly, bound reviews to one fresh pass per material revision, and cap speculative exploratory fan-out before reassessing.

### skill-craft 6.34.0

- Skills: shape-and-ship 0.7.0

### shape-and-ship 0.7.0

- Add an opt-in design pilot for comparing visual proposals, reviewing rendered interactions and checking business results independently of delivery.

### skill-craft 6.33.0

- Skills: question-cards 0.13.0, shape-and-ship 0.6.1

### question-cards 0.13.0

- Keep live Codex Goal comparisons in the conversation and collect fresh answers through native inline controls to avoid queued Finish messages.

### shape-and-ship 0.6.1

- Route new questions in active Codex Goals through Question Cards’ native live reply path, including after resume.

### skill-craft 6.32.0

- Skills: question-cards 0.12.1, shape-and-ship 0.6.0

### question-cards 0.12.1

- Route resumed questions against per-question plan or ledger records so outstanding, confirmed, superseded and uncertain decisions are not resent. Keep new independent questions, approvals manual, and explicit text or disclosed fallback behavior intact.

### shape-and-ship 0.6.0

- Summarize related acceptance cases from the existing ledger. Distinguish partial coverage from missing evidence, retain individual gaps, and verify the ordered journey separately.
- Check source controls when simplifying a storyboard, test long replies through Undo and distinguish the original draft from the reviewed result. Rejoin existing operations before delegating more work.

## 2026-12-30

### skill-craft 6.31.0

- Skills: illustrated-authoring 0.7.0, shape-and-ship 0.5.13

### illustrated-authoring 0.7.0

- Send full storyboard review packets from the browser to the originating Codex chat and resume submitted annotations.

### shape-and-ship 0.5.13

- Open the packaged Codex browser workbench for marked reviews and reconcile returned packets in the originating plan.

### skill-craft 6.30.0

- Skills: illustrated-authoring 0.6.0, question-cards 0.12.0, shape-and-ship 0.5.12

### illustrated-authoring 0.6.0

- Review exact prompt replacements on selectable nodes in a Codex storyboard. Save a replacement with an optional observation, then explicitly send or copy the feedback. Validate feedback against the current review, source revision and acceptance case before returning it to the plan for review.

### question-cards 0.12.0

- Resolve routine choices from current evidence. Separate physical steps from questions and explain what was checked before requesting an owner-only fact.

### shape-and-ship 0.5.12

- Resolve routine choices from current evidence. Separate physical steps from questions and explain what was checked before requesting an owner-only fact.
- Connect editable storyboard proposals to their original plan, acceptance cases and final verification.

### skill-craft 6.29.0

- Skills: question-cards 0.11.0, shape-and-ship 0.5.11

### question-cards 0.11.0

- Ask for a single missing fact in a compact Codex card with explicit submission, without inventing choices or scores.

### shape-and-ship 0.5.11

- Keep cards first for unresolved questions throughout delivery and after resume, independently of storyboard selection.

### skill-craft 6.28.4

- Skills: shape-and-ship 0.5.10

### shape-and-ship 0.5.10

- Open a storyboard for questions best answered by pointing, moving, or comparing views. Owners can also choose to answer a simple question visually.

### skill-craft 6.28.3

- Skills: shape-and-ship 0.5.9

### shape-and-ship 0.5.9

- Show the first verified outcome or blocker before widening checks. Preserve required qualification, keep optional background work accountable and isolate visual feedback by conversation and revision.

### skill-craft 6.28.2

- Skills: finish-feature 0.9.2, shape-and-ship 0.5.8

### finish-feature 0.9.2

- Reconcile Codex Goal identity and pending effects before creating, resuming or closing. Distinguish delivery from host confirmation.

### shape-and-ship 0.5.8

- Check native Goal state on resume and keep owner approvals separate from an explicit request to pause Codex.

## 2026-12-29

### skill-craft 6.28.1

- Skills: question-cards 0.10.1

### question-cards 0.10.1

- Question Cards show your selected answer above the options, label recommendation points, and identify which preview the confirmation button uses. The compact header brings mobile choices higher on the card.

### skill-craft 6.28.0

- Skills: question-cards 0.10.0

### question-cards 0.10.0

- Add complete-path authoring guidance, 2–4 option (`A–D`) support, compact stacked expanded analysis rows, and a closed-by-default metadata drawer to `question-cards`:
  - Define decision scope/horizon before drafting options, separate independent decisions into separate cards, and compare complete interacting plans (including credible combined paths with explicit ordering, incremental value/cost, stop conditions, and remaining approvals) using holistic 100-point recommendation allocations.
  - Widen option count validation in `render.py` and `cards.html` (`letters='ABCD'`) from 2–3 to 2–4 options (normally 2–3; 4th when a distinct material path would otherwise disappear), including 4-option tie support (`25/25/25/25`, `30/30/30/10`, `34/33/33/0`), preserving `schemaVersion` 1/2 compatibility and unchanged SHA-256 round hashes.
  - Preserve `0.9.2`'s collapsed-by-default `▸ Detailed option analysis` toggle below `Finish` (`D` opens it) and upgrade its expanded body to compact stacked `.analysisRow` cards so 2–4 options never crush at desktop or narrow widths; collapse secondary `Goal/Approach` and `Source/Record location` metadata into a closed-by-default `<details class="metaDrawer">` (keeping `0`-question proposal briefs and Grill with Docs `.record` previews visible outside the drawer, canceling active `autoSubmit` countdowns on toggle/focus/Enter/Space, preserving `docsOpen` and `summary` focus, and keeping `44px` coarse-pointer targets with visible disclosure marker).

### shiploop 1.7.1

- Skills: shiploop 2.31.5

### shiploop 2.31.5

- Clarify how to preserve a saved run that lacks its delegation setting and start new work in a fresh run directory.

### skill-craft 6.27.2

- Skills: question-cards 0.9.2

### question-cards 0.9.2

- Detailed option analysis starts collapsed on question cards. Open it below the answer controls or press D.

### skill-craft 6.27.1

- Skills: illustrated-authoring 0.5.1

### illustrated-authoring 0.5.1

- Harden the bundled `diagram-annotator` MCP App and `annotator.html` workbench for parity with `question-cards`:
  - Prevent cross-conversation round disclosure by making `open_diagram_pane({})` and `open_diagram_pane({"roundId": "da-standby"})` always return standby instead of scanning saved rounds on disk; require an explicit non-standby `roundId` for writes and loads.
  - Align standalone `--data-dir` fallback with `plugin_data/skill-craft` (standalone invocations without `--data-dir` no longer read legacy `plugin_data/diagram-annotator`), create missing private storage directories level-by-level at `0o700`, and sync default `serverInfo.version` from `SKILL.md` frontmatter.
  - Add `@media (pointer: coarse)` 44px touch targets with wrapped popover actions and viewport clamping, global `:focus-visible` outlines, `prefers-reduced-motion` handling, and dark-mode contrast fixes on highlight/code/story labels.
  - Preserve semantic keyboard focus across pin/filmstrip rerenders without stealing external focus, bind `Escape` on `#popover` with `stopPropagation`, fix filtered-frame delete focus fallback, reject nested `<parsererror>` in malformed SVGs, gate exports while `loadingDraft` is active, and treat canceled host sends as failed so challenged pins remain `"open"`. (Note: independent `Fresh reviewer` new-chat routing remains deferred.)

### skill-craft 6.27.0

- Skills: illustrated-authoring 0.5.0

### illustrated-authoring 0.5.0

- Edit a prompt draft beside a one-scene SVG in Codex Desktop, add a second scene for comparison, and time matched placement changes with the canvas and direct text editor.
  Open a diagram reference to read its supporting passage, see why it applies at that node, and follow the source locator.

### skill-craft 6.26.1

- Skills: finish-feature 0.9.1, illustrated-authoring 0.4.1, question-cards 0.9.1, skill-interop 0.3.2

### finish-feature 0.9.1

- Preserve the prior pending round ID in `linkedRoundIds` when rolling back onto an earlier sibling within the same pause family in `agy-goal-state.mjs`.

### illustrated-authoring 0.4.1

- Persist reconciled annotation metadata after document switches, allow `clipPathUnits` inside sanitized SVGs, align `.svg` filename `roundId` normalization with the Codex fragment renderer, validate unique safe-integer annotation IDs and complete `origX`/`origY` pairs, and stage immutable packet writes in a sibling directory before atomic rename.

### question-cards 0.9.1

- Fix the escaped whitespace regex (`\\s+` instead of `s+`) in `build-question-cards-bridge.mjs` and rebuild the vendored Antigravity host bridge so error messages collapse whitespace without stripping the letter `s`.

### skill-interop 0.3.2

- Separate passive global-config references (low) from write/redirect indicators (high) in `audit-remote-skill.py`, guard non-object `package.json` values, and print `missing_manifest_entries`, GitHub license metadata caveats, and qualified `PASS` wording in text output.

### skill-craft 6.26.0

- Skills: question-cards 0.9.0

### question-cards 0.9.0

- Add explicit `schemaVersion` (`2` strict current-round validation by default on Antigravity MCP and via `schemaVersion: 2` / `--strict` on `render.py`, with `1` legacy compatibility and unchanged SHA-256 round hashing) and expose structured Draft-07/2020-12-safe MCP tool `inputSchema` definitions on `present_question_cards` and `open_question_cards_pane` (completing Astra #9 on top of `0.8.0`'s review lifecycle).

### skill-craft 6.25.0

- Skills: illustrated-authoring 0.4.0, skill-interop 0.3.1

### illustrated-authoring 0.4.0

- Require hosted pin resolutions to match a saved challenge packet and the current annotation. A challenge exported from a conflicting draft remains downloadable, and its pin number cannot resolve a different annotation from another pane.
- Preview local semantic SVGs and multi-frame storyboards inline in Codex Desktop, with narrative steps, element inspection, and observation pins you can send or copy. Open the same source in the full workbench for advanced markup, PNG-backed review packets, and approved edits.
- Report rejected review messages as delivery failures. Keep the export available for download and leave the pin open so the reviewer can retry.
- Keep the active document’s downloads, pin status and host handoff intact when a reviewer opens another document during PNG rendering or delivery.

### skill-interop 0.3.1

- Allow larger GitHub metadata responses while keeping file scan limits. Report
  unusable metadata as an incomplete audit with a diagnostic and exit 1.

### skill-craft 6.24.0

- Skills: illustrated-authoring 0.3.0

### illustrated-authoring 0.3.0

- Upgrade `diagram-annotator` to the Alternative A grouped layout plus trust and consistency fixes: separate review-action header from the docked canvas toolbar, collapsible rail with `This frame | All frames` queue filtering and counts, mobile frame selector above the canvas, Story Card `Frame:`/`Node:` scope labels, `Clear open` scoped to open annotations on the active frame with persistent Undo banner, pending markup preview kept visible during comment entry, `Move` / reattach action for pins/orphans (preserving original coordinates), perpendicular midpoint arrow badges with hover/focus highlight, keyboard cross-frame parity, disabled empty Save, consistent `Ink` / `annotation` naming, cleaned PNG legend prefixes, `Download full JSON` export bundle, and `updateLatest` declared in the `save_annotations` tool schema.

### skill-craft 6.23.0

- Skills: finish-feature 0.9.0, question-cards 0.8.0, shape-and-ship 0.5.7

### finish-feature 0.9.0

- Correlate Question Cards review-return rounds with the Antigravity `finish-feature` Goal loop via `pause --parent-round` / `--open-items` linked pause families, atomic family consumption (with pre-review sibling warnings), trailing-anchor `parseQuestionCardsReviewRequest` detection so review requests keep paused Goals paused, `consumedRoundIds` retention across `start --reset` and `PreInvocation` re-arms (capped at 64), `clearPauseFields` cleanup, terminal-state guards on `pause`/`resume`, and unknown CLI flag rejection.

### question-cards 0.8.0

- Add honest cross-host review provenance (`actualRoute`, `reviewerRef`), persisted `pendingReview` status indicators across reloads, semantic `originModified` and locked-origin fail-closed checks, caller-supplied fresh `roundId` and `comparisons` on review return, dual-format `.html`/`.json` support in `review.py`, shared neutral-brief parity (`goal`, `term`/`definition`, factual `source`, and `view`-absent round handling), stale unlocked conflict refresh in `challenge()`, cancelled independent-send handling, and accurate `perQuestion` attribution including Summary visibility.

### shape-and-ship 0.5.7

- Document Antigravity review-return `pause --kind question-cards --round <newId> --parent-round <origId>` ordering and recovery rollback when presenting returned Question Cards review findings.

### skill-craft 6.22.0

- Skills: illustrated-authoring 0.2.0

### illustrated-authoring 0.2.0

- Add `Pin | Region | Arrow | Ink` spatial markup modes to the default `diagram-annotator` split-narrative workbench (`region` boxes auto-capture enclosed node IDs, `arrow` connectors bind `from`/`to` node IDs, `ink` stores simplified strokes up to 80 points, all baked onto 2× PNGs + legends), plus a dashed ring and `orphan` aria-label on orphaned canvas pins.

### skill-craft 6.21.0

- Skills: compare-ui 0.1.1, illustrated-authoring 0.1.0, skill-interop 0.3.0

### compare-ui 0.1.1

- Expand step 2 render inspection with explicit visual-defect checks (clipped/detached labels, piercing edges, floating unconnected boxes, text-on-fill contrast, orphan grid cards, generated-art typos, console errors, and failed network requests).

### illustrated-authoring 0.1.0

- Add the portable `illustrated-authoring` skill with medium routing, closed-loop Plan → Style → Visualize → Critic workflow, portable `annotation-contract.md`, and the bundled default `diagram-annotator` Antigravity MCP App split-narrative workbench (`host-mcp.json`, strict SVG allowlist, immutable per-packet 2× PNG + JSON snapshots, multi-frame reconciliation with `orphan` tracking, and contrarian challenge support).

### skill-interop 0.3.0

- Add read-only `scripts/audit-remote-skill.py` (pinned-SHA GitHub and `--from-dir` inspection for lifecycle scripts, credential reads, global-config writes, wildcard CORS/binds, dynamic `eval`, outbound fetches, license checks, and unpinned installs) and extend `anti-patterns.md` with remote supply-chain checks.

### skill-craft 6.20.1

- Skills: question-cards 0.7.1

### question-cards 0.7.1

- Adopt the `compare-ui` winning visual hierarchy (`Priority`/`Evidence` above options, editable pre-answered assumptions directly above a framed Commit Dock, balanced 50/50 desktop slips with visible `Edit ›` on narrow viewports, neutral detailed option analysis, and optional contrarian review at the bottom), add semantic keyboard focus preservation across DOM rerenders, and add real-browser headless Chrome E2E coverage (focus retention, `320px`/`360px`/`591px`/`720px` layouts, light + dark contrast, `Edit ›` slip round-trip, countdown cancellation, concurrent lock conflict, and sanitized bridge error UI).

### skill-craft 6.20.0

- Skills: question-cards 0.7.0

### question-cards 0.7.0

- Harden Question Cards state safety, side-pane scoping, draft context attachments, and host contract clarity:
  - Antigravity `followUp()` now awaits per-round lock persistence (with cross-process `flock`, strict version matching, and per-attempt `lockToken`/`unlockToken`) before calling `sendMessage`, fails closed on unknown send errors, surfaces explicit recovery on `loadState` timeout/error or bridge connection failure, and reconciles unlocked stale conflicts without sending.
  - `open_question_cards_pane({})` now returns standby instead of scanning across conversations; pass `{"roundId": "<id>"}` alone to reopen an existing round; creating rounds rejects `"qc-standby"` and uses atomic no-clobber writes so existing round IDs cannot be overwritten.
  - `Attach draft context` emits a non-imperative draft snapshot and invalidates the attached pill on subsequent edits or submission.
  - Distinguished inline vs side-pane tool result wording (with non-empty 1-line Antigravity card-last rule), reconciled Finish timing between Antigravity and Codex, and moved verbose host adapter mechanics into `hosts.md`.

### skill-craft 6.19.2

- Skills: finish-feature 0.8.1, shape-and-ship 0.5.6

### finish-feature 0.8.1

- Harden Antigravity `finish-feature-loop` open-items handling: tighten standalone cancellation (excluding negated prose and card bodies), bind Question Cards auto-resume to `pause --kind question-cards --round <roundId>` and all three production card headers (`Question Cards`, `Grill with Docs`, `GrillMe`, excluding `Demo ·` and empty bodies) with one wake-up per round and verification-first messaging, fail closed on CLI `start` over paused state, require fresh `--reason` on status transitions into `deferred`/`dropped`/`needs-owner`, revalidate `dropped` rationale at `complete`, constrain direct slash trigger prefixes to exact `/goal`, add explicit `closurePolicy: "reconciled"` requiring `--reconciled-empty` for empty closes, guard semantic no-op `open-item`/`checkpoint` writes, surface `stalled` notices via `status` and next `PreInvocation`, support `/compact` while paused, and wrap state transactions in an owner-verified sibling lock with no blind timeout stealing.

### shape-and-ship 0.5.6

- Clarify the Antigravity pause-before-`present_question_cards` ordering (`pause --kind question-cards --round <roundId>` before presenting the card as the final tool call, with immediate `resume` on confirmed presentation failure and manual fallback for review-return/side-pane cards), require fresh explicit reasons on `deferred`/`dropped` transitions, and document `--reconciled-empty` for closing with zero recorded open items.

### skill-craft 6.19.1

- Skills: question-cards 0.6.2

### question-cards 0.6.2

- Keep inline Question Cards last in Antigravity chat: instruct models in `SKILL.md`, `present_question_cards`'s tool description, and its tool result to emit rich context/tables before calling the tool and add no prose or tables below the card.

### skill-craft 6.19.0

- Skills: finish-feature 0.8.0, shape-and-ship 0.5.5

### finish-feature 0.8.0

- Extend Antigravity `finish-feature-loop` hooks and `agy-goal-state.mjs` to arm on `/shape-and-ship` (including `/goal ... /shape-and-ship`, preserving read-only `cancel`), track open items with `open-item` (`actionable`, `needs-owner`, `deferred` with trigger, `dropped`, `done`), block `complete` while `actionable` or `needs-owner` items remain, surface remaining open items in `Stop` and `/compact` recovery messages, and auto-resume a `paused` loop when a `Question Cards · qc-...` reply arrives.

### shape-and-ship 0.5.5

- Add an **Iterate on open items before closing** step so authorized Shape and Ship runs triage remaining open items into `actionable` (resolve autonomously within owner rules and loop), `needs-owner` (batch into `question-cards` and pause the host Goal loop), `deferred` (with a concrete trigger), or `dropped` before closing. On Antigravity, delegate deterministic enforcement to `agy-goal-state.mjs open-item`.

### skill-craft 6.18.1

- Skills: question-cards 0.6.1, shape-and-ship 0.5.4

### question-cards 0.6.1

- Tighten inline-card routing in `SKILL.md` from soft preference to required default when Antigravity MCP App or Codex Visualize is available, and require disclosing the reason on fallback.

### shape-and-ship 0.5.4

- Require `question-cards` inline cards (`present_question_cards` / `open_question_cards_pane` on Antigravity, Visualize + `render.py` on Codex) for multi-option owner decisions across shaping, planning, decision cards, and close-out instead of silently falling back to a native picker or plain-text option lists.

## 2026-12-28

### skill-craft 6.18.0

- Skills: plan-docs-review 0.2.6, question-cards 0.6.0

### plan-docs-review 0.2.6

- Remove the deleted global `neon-contrarian-review.md` rule reference and update Codex Astra effort to `medium` in `references/host-matrix.md`.

### question-cards 0.6.0

- Add Antigravity MCP App support directly inside `skill-craft` via `skills/question-cards/host-mcp.json` (generating `mcp_config.json` in `plugins/skill-craft` only), the shared `cards.html` HostBridge, a zero-dependency Python 3 stdlib stdio server (`skills/question-cards/scripts/question_cards_mcp.py`), and the pinned vendored SEP-1865 `ext-apps` IIFE bridge (`skills/question-cards/assets/question-cards-ext-apps-bridge.min.js`). Supports inline `scrollable: false` + optional `aux_pane`, immediate explicit Finish, `Send now`/`Cancel` countdown on `autoSubmit: true`, non-locking context pill attachment, and review-return support. Codex Visualize and other hosts stay unchanged.

### skill-craft 6.17.3

- Skills: shape-and-ship 0.5.3

### shape-and-ship 0.5.3

- Derive cases before opening proposed tests. Check interacting conditions, preserve coverage by behavior and verify the intended outcome separately from a bug reproduction.

### skill-craft 6.17.2

- Skills: shape-and-ship 0.5.2

### shape-and-ship 0.5.2

- When revising regression tests, preserve existing scenarios and check first use and recovery in empty and populated states where relevant. Verify one critical assertion against an isolated defect when authorized.

### skill-craft 6.17.1

- Skills: shape-and-ship 0.5.1

### shape-and-ship 0.5.1

- Shorten Shape and Ship and assess changes to what people know, see, decide or do next, including silent automation, command responses and handoffs. Check expected silence against a deadline. Keep minor checks local and skip storyboards when no person is affected.

### skill-craft 6.17.0

- Skills: shape-and-ship 0.5.0

### shape-and-ship 0.5.0

- Pilot early storyboards for changes that affect what people see or can do, including changes behind the interface. Reuse shared journeys across sessions and check transitions in order. Skip invisible work and check small visual fixes locally.

### skill-craft 6.16.1

- Skills: shape-and-ship 0.4.1

### shape-and-ship 0.4.1

- Rejoin matching investigations, keep compact evidence with full detail available and resume authorized work after a verified check. Preserve independent reviews, holds and joint verification across handoffs.

### skill-craft 6.16.0

- Skills: shape-and-ship 0.4.0

### shape-and-ship 0.4.0

- Cross-check each original requirement and amendment against the project's evidence before handoff. A bundled Python checker flags missing cases, holds, conflicting attempts and stale receipts without writing project state.

## 2026-12-27

### skill-craft 6.15.3

- Skills: shape-and-ship 0.3.2

### shape-and-ship 0.3.2

- Check timing marker codes and labels, count only emitted transitions and preserve the sequence across retries and resumes.

### skill-craft 6.15.2

- Skills: question-cards 0.5.2

### question-cards 0.5.2

- Read answers in one column, follow plain question progress and request a second opinion separately. Finish gives you 2.25 seconds to cancel before sending, even after editing an answer.

### skill-craft 6.15.1

- Skills: question-cards 0.5.1

### question-cards 0.5.1

- See trade-offs, the case for an alternative, evidence and review findings without opening panels. Type directly or reuse a draft. Scrolling to inspect a timed answer stops automatic submission.

### skill-craft 6.15.0

- Skills: question-cards 0.5.0

### question-cards 0.5.0

- Group ready decisions into broader rounds. Finish sends complete answers directly. A final option can start a cancelable 2.25-second send countdown.

### skill-craft 6.14.2

- Skills: finish-feature 0.7.3

### finish-feature 0.7.3

- Pilot a visual storyboard for user-visible work. Before editing, consider what the user sees and whether the interface needs to change. Reuse safe screenshots when a sequence explains more than one observation. For example, show that saving succeeded, the list failed to refresh and reloading restored it. Verify separately that reloading did not repeat the save. Keep substantial design comparisons and independent closure in their existing steps.

### skill-craft 6.14.1

- Skills: shape-and-ship 0.3.1

### shape-and-ship 0.3.1

- Opt in locally to record task and phase boundaries in compatible calls. The coordinator makes no extra calls and still verifies the actual outcome.

### skill-craft 6.14.0

- Skills: question-cards 0.4.0, shape-and-ship 0.3.0

### question-cards 0.4.0

- Group independent questions and send readable decisions, including corrections and new instructions. Keep drafts intact and resume agreed work after documentation.

### shape-and-ship 0.3.0

- Apply confirmed changes of scope and continue authorized implementation after updating project records. Group ready questions during exploration.

### skill-craft 6.13.1

- Skills: question-cards 0.3.1

### question-cards 0.3.1

- Continue now leaves a read-only answer summary to prevent repeat submissions. An explicit cancellation restores the editable card.

### skill-craft 6.13.0

- Skills: question-cards 0.3.0

### question-cards 0.3.0

- Review editable pre-answers in a stack and compare 100 recommendation points across the options. Inspect a choice without confirming it, then use Continue to return to the interview.

### skill-craft 6.12.0

- Skills: question-cards 0.2.0

### question-cards 0.2.0

- Browse answers without losing a draft or previous choice. See answered, skipped and pending questions, compare fit at a glance and keep the timer and navigation near the choices. Expand reasoning, documentation and contrarian review as needed.

### skill-craft 6.11.0

- Skills: question-cards 0.1.0, shape-and-ship 0.2.0

### question-cards 0.1.0

- Compare options in inline cards, a native picker or chat. See why the recommendation leads, how reliable the evidence is and when each alternative wins. Resume after a review without treating previews as decisions.

### shape-and-ship 0.2.0

- Use Question Cards by default for open owner decisions. Carry confirmed answers and corrections into project records and delivery while preserving pacing and approval boundaries.

### skill-craft 6.10.6

- Skills: finish-feature 0.7.2

### finish-feature 0.7.2

- Prompt the coordinator to identify what changed and which outstanding acceptance condition the next action could settle after a resume or milestone.

### skill-craft 6.10.5

- Skills: shape-and-ship 0.1.3

### shape-and-ship 0.1.3

- Carry high-level requests through role-specific checks, compact handoffs and verified delivery. Reconcile interrupted operations before retrying and identify missing evidence at close-out.

### skill-craft 6.10.4

- Skills: shape-and-ship 0.1.2

### shape-and-ship 0.1.2

- Clarify agreed verification coverage and distinguish inventory from exercised cases at handback.

## 2026-12-26

### skill-craft 6.10.3

- Skills: shape-and-ship 0.1.1

### shape-and-ship 0.1.1

- Shape and Ship now checks which design decisions need evidence, runs authorized experiments on its own and reports when a realistic simulation changes the recommendation.

### shiploop 1.7.0

- Codex now loads the four ShipLoop hooks from the independently versioned shiploop-hooks@whichguy plugin. Upgrade ShipLoop first, install the companion and review its four entries in /hooks. Main-only updates leave the companion unchanged. Other hosts keep their bundled hooks.

### shiploop-hooks 1.0.0

- Codex hook package generated from the ShipLoop hook declarations and runtime.

### skill-craft 6.10.2

- Skills: shape-and-ship 0.1.0

### shape-and-ship 0.1.0

- Shape and Ship carries a feature conversation into verified delivery, preserving project decisions, approval boundaries and existing Goal coordination.

### skill-craft 6.10.1

- Skills: finish-feature 0.7.1

### finish-feature 0.7.1

- Check for likely rebuilds before costly work, including intermediate builds. Keep independent work moving and probe runtime limits early when only the build can expose them.

### skill-craft 6.10.0

- Skills: compare-ui 0.1.0, finish-feature 0.7.0

### compare-ui 0.1.0

- Compare two independent UI drafts with a blind judge, matched renders and a side-by-side decision record.

### finish-feature 0.7.0

- Prefer compare-ui for consequential open layout choices after plan review. Reuse a domain comparison and skip routine edits.

### skill-craft 6.9.9

- Skills: finish-feature 0.6.9

### finish-feature 0.6.9

- Recover after a plugin upgrade by checking the original reservation before settling an operation, without repeating the external action.

### skill-craft 6.9.8

- Skills: finish-feature 0.6.8, scoped-test 0.1.7

### finish-feature 0.6.8

- Challenge the proposed coverage before qualification and reconcile results with the same closure reviewer.

### scoped-test 0.1.7

- Build temporary test groups from native selectors and match assertions to the actual actor, layer and repetition.

### skill-craft 6.9.7

- Skills: finish-feature 0.6.7

### finish-feature 0.6.7

- Trace the final independent review back to the conversation and explain what the review changed or confirmed.

### skill-craft 6.9.6

- Skills: finish-feature 0.6.6

### finish-feature 0.6.6

- Reassess progress privately as work evolves. Check the outcome, affected use cases and documentation before final verification, then illustrate meaningful changes when helpful.

### skill-craft 6.9.5

- Skills: finish-feature 0.6.5

### finish-feature 0.6.5

- Explain the goal, tradeoffs and discoveries throughout the conversation. Codex and Antigravity can state the scope and checks naturally without a fixed opening form. Keep completion evidence and owner decisions visible.

### skill-craft 6.9.4

- Skills: finish-feature 0.6.4

### finish-feature 0.6.4

- Use compact comparisons or text flows where they clarify a change. Offer a specific richer view when useful, keeping the evidence and its limits in the answer.

### skill-craft 6.9.3

- Skills: finish-feature 0.6.3

### finish-feature 0.6.3

- Lead close-outs with the outcome and its significance. Preserve technical discoveries, tradeoffs and dissent that affect the decision, then group supporting evidence without adding a fixed set of headings.

### skill-craft 6.9.2

- Skills: finish-feature 0.6.2

### finish-feature 0.6.2

- Lead close-outs with the outcome, key finding and remaining decision. Keep proof, verification limits and next actions together in one readable response.

## 2026-12-25

### skill-craft 6.9.1

- Skills: finish-feature 0.6.1, plan-docs-review 0.2.5

### finish-feature 0.6.1

- Check the Run Ledger before repeating overlapping plan reviews after recovery. Keep separate reviews, precommit requirements and fresh closure intact.
- Harden Antigravity trigger negation matching and fail-closed completion gates when worktree or startingCheckout is unset, missing, non-Git, or inside .git; harden finish-feature-live-smoke.py Claude sandbox path confinement, timeouts, fixture reuse, and structured infra_ok/ok evaluation.

### plan-docs-review 0.2.5

- Mark Hermes as opt-in in host-matrix.md and include the required --hermes-only flag in the install command.

### skill-craft 6.9.0

- Skills: finish-feature 0.6.0, scoped-test 0.1.6

### finish-feature 0.6.0

- Add fail-closed `scripts/evidence-diff.mjs` for revision-aware carryover checks (with post-land collapse, dirty-worktree, and base-ancestry guards), distinguish implementation-complete/published/verified/blocked states, stamp the loaded frontmatter version in Run Ledger headers, and warn (non-blocking) when `startingCheckout` is behind `targetRef` at completion.

### scoped-test 0.1.6

- Clarify pre-build coverage dimensions (paired actions, roles, permissions, surfaces, failures, concurrency, recovery), bind outcomes to revision/environment/actor, check feasible synthetic/automated proof before waivers, and require effective runtime-state inspection before blaming defaults/caches or writing workarounds.

### skill-craft 6.8.0

- Skills: run-status 0.5.0

### run-status 0.5.0

- Auto-stop `run-status` refreshers when `WAITING` has no `running[]` items (after posting the full board once) or when any non-terminal state shows no progress (status file, phases, running items, tailed logs, start time, or file mtime) for more than 60 minutes. Exports `DEAD_STALE_MINUTES`, `STOP_CUE`, and `autoStopReason()`, flattens multiline `summary` lines to prevent banner truncation/spoofing, forwards `fileMtime` into `render()`, and updates `SKILL.md`, `references/hosts.md` (banner-scoped terminal loop break + Desktop Haiku prompt + Display Recovery), and `test/run-status.test.js`.

### skill-craft 6.7.3

- Skills: finish-feature 0.5.3, plan-docs-review 0.2.4

### finish-feature 0.5.3

- Document in `references/host-claude.md` that `~/.claude/settings.json` `env.CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` overrides child shell env vars (so unattended headless `claude -p "/goal ..."` runs must enforce `--max-turns` and `--max-budget-usd`).

### plan-docs-review 0.2.4

- Update the Antigravity global rule reference in `references/host-matrix.md` to `~/.gemini/config/rules/neon-contrarian-review.md`.

### skill-craft 6.7.2

- Skills: finish-feature 0.5.2

### finish-feature 0.5.2

- Consolidate `references/scenario-journal.md` into a concise `## Scenario history and investigations` section in `references/iteration.md` preserving all distinct operational rules without hypothetical worked examples, and accept `using finish-feature` alongside `use finish-feature` in Antigravity's `/goal` auto-arm trigger (`agy-state-lib.mjs`) while rejecting negated phrases (e.g. `stop using finish-feature`) and `/goal-*` prefixes.

### skill-craft 6.7.1

- Skills: finish-feature 0.5.1

### finish-feature 0.5.1

- Cross-host fixes from the 0.5.0 live validation across Claude Code, Antigravity, and Codex: restore 2-message subagent review as the primary anti-anchoring route (demoting the staged `-plan.md` file to fallback with required visible Turn-1 cases), qualify bundled script paths with `$SKILL_DIR/scripts/`, add Codex record-identity/Goal-creation rules and a 1-line `checkpoint.py` CLI signature, update stale `host-antigravity.md` guidance, support plugin-qualified `/skill-craft:finish-feature` triggers, fail closed on removed Antigravity worktrees without verified `worktreeHeadSha` ancestry, warn successor Goals about prior pending `checkpoint.py` submissions, and add permanent `test/finish-feature-agy-hooks.test.py` coverage.

### skill-craft 6.7.0

- Skills: finish-feature 0.5.0

### finish-feature 0.5.0

- Restructure `finish-feature` into a leaner kernel (`SKILL.md` `23.8 KB` -> `12.7 KB`, `references/` `66.6 KB` -> `33.7 KB`, `11.6 KB` headroom under Antigravity's `24 KB` limit) while preserving all twelve review areas, `worktree-inventory.mjs` (`detached_check`), and `2f78f3ed5` safety rules: inline symmetric 3-host loop/card/escalation rules (Claude Code, Codex, Antigravity), add unified Run Ledger (`0700`/`0600`) and domain-skill composition contract, add synchronous deferred-file review option with strict wait-before-edit and fresh-closure rules, support multi-slice single-closure batching and demonstrably-equivalent busy-`main` carryover, align Antigravity stop/pre-invocation hooks to check `checkpoint.py` only when initialized (skipping only for an equivalent durable coordinator), and retire unused `scripts/requalify.py`.

### skill-craft 6.6.1

- Skills: finish-feature 0.4.2, run-status 0.4.1

### finish-feature 0.4.2

- Classify detached-HEAD worktrees at base as `detached_check` instead of `landed_droppable` in `worktree-inventory.mjs`.

### run-status 0.4.1

- Harden `status.mjs` CLI with `--help`, flag-shaped file rejection, `--` value support, strict ISO-8601 `--eta`/`--clear-eta`, `--estimate`, `--tail`/`--clear-tails`, and `done` pending-phase warning with `--complete-pending`.

### skill-craft 6.6.0

- Skills: finish-feature 0.4.1, run-status 0.4.0

### finish-feature 0.4.1

- Add `scripts/worktree-inventory.mjs`, a fail-closed read-only git worktree and branch inventory helper (`--json`, `GIT_OPTIONAL_LOCKS=0`, active-CWD guard, untracked detection, and `unknown_base`/`probe_failed` safety states) referenced from `Starting on main? Create a worktree first`.

### run-status 0.4.0

- Add `scripts/status.mjs`, an atomic CLI (`init`, `phase`, `tick`, `done`, `render`, `clean`) matching the `render.mjs` schema with `0700`/`0600` permissions, flag validation, `--recent` replacement semantics, and `--now` forwarding. Reduces ad-hoc inline JSON patching errors and cost when maintaining status boards.

## 2026-12-24

### skill-craft 6.5.0

- Skills: finish-feature 0.4.0

### finish-feature 0.4.0

- The finish line is now posted in the conversation before other work, and problems found outside it are not part of it.
  The closure review now passes the exact diff before the last landing, and a repair goes back to the same reviewer; later
  unrelated commits on main no longer reopen finished checks. A question card no longer offers to close a Goal, which no
  card choice can do. A repository with no CI uses its own test gate as the stand-in.

### skill-craft 6.4.5

- Skills: finish-feature 0.3.4

### finish-feature 0.3.4

- Under Claude Code, a step that waits on the owner now waits inside an open question card, so a `/goal` cannot loop on it. This holds when the owner answers "later" or waives a step the Goal line does not let them waive.

### skill-craft 6.4.4

- Skills: finish-feature 0.3.3

### finish-feature 0.3.3

- The Claude Code guide's `/goal` line can now end when only the owner's steps are left, listed as unmet. It also says how to ask for a decision, how to name a finish line, and how to remove the run's own worktree.

## 2026-12-22

### skill-craft 6.4.3

- Skills: finish-feature 0.3.2

### finish-feature 0.3.2

- Record out-of-scope findings once, with evidence, impact, next action and owner when known. Finding one does not widen the work, open an external issue or start another review or test cycle.

### skill-craft 6.4.2

- Skills: finish-feature 0.3.1, scoped-test 0.1.5

### finish-feature 0.3.1

- Recover failed checks from targeted evidence and keep unrelated repairs with their owners while preserving release gates.

### scoped-test 0.1.5

- Choose retries by affected checks and actual execution cost, including hidden failures, setup and required qualification.

### shiploop 1.6.4

- Skills: ask-agent 0.12.4, in-parallel 0.1.2, shiploop 2.31.4

### skill-craft 6.4.1

- Skills: rubric-eval 0.2.3, skill-interop 0.2.8

### ask-agent 0.12.4

- The card no longer names ShipLoop, or its retired parallel chain, as a caller of the helper-managed worktree route. ShipLoop uses the consumer-owned route.

### in-parallel 0.1.2

- A request that omits `capacity` now defaults to the detected host's worker limit when that is below five: three on
  Codex, whose fourth agent slot the coordinator holds. An explicit `capacity` is used as given, and other hosts keep the
  default of five. Set 2 when the coordinator is itself a Codex sub-agent, which the script cannot detect.

### rubric-eval 0.2.3

- The architecture-v4 `review-packet` frame matches ShipLoop's current plan-stage Improve review again: its 19 guide
  locators come from the review's handoff and its Improve prompt is current. Results on it are not comparable with rounds
  that used the earlier frame (source a99ba114577c). `make_packet_frame.py` now writes the same bytes on every run and
  stops without writing when it finds no guide locator.

### shiploop 2.31.4

- The planning guides no longer tell a run to prepare material for, bind to, or be verified by ShipLoop's implementation chain, which was retired on 2026-10-29.
- The Salesforce guide gains one entry and corrects one sentence. New: scheduled Apex cannot make a synchronous callout, so a scheduled job that needs a model or HTTP call only enqueues a `Queueable` that implements `Database.AllowsCallouts`, and a test that calls the worker method directly does not prove the schedule works (a passing build ran its model call inside the scheduled transaction and never observed a real firing). Corrected: the guide said an unmanaged project cannot deploy a `Protected` Custom Setting; an earlier build deployed one, and Salesforce's documentation says that outside a managed package it behaves like a `Public` one and protects nothing. The advice that follows (keep write-only admin secrets in a private encrypted custom object) is unchanged; only its reason is.
- The card now names the one supported state version, 11, instead of version 7 and a partial history of older refusals. A run saved at any other version is still refused with its reason. A test ties the card's number to the engine's.

### skill-interop 0.2.8

- The card, agent card, host paths, review prompt, checklist and scaffold matrix now cover Cursor, Antigravity and OpenCode, and give each host's real install route. Corrected: `./install.sh` alone installs for OpenCode only, and `--agents` needs `--claude-only`, `--grok-only` or `--all`. References to the retired Backchain skill are gone.

### skill-craft 6.4.0

- Skills: finish-feature 0.3.0

### finish-feature 0.3.0

- Claude Code is a supported delivery host: the user's own `/goal` owns continuation, with a host guide for
  record identity, completion evidence, blocks, review and companion skills. Before this, Claude Code was limited to
  read-only planning.

### skill-craft 6.3.3

- Skills: agentic-execution 0.1.1, finish-feature 0.2.3, rubric-eval 0.2.2, test-runner 0.1.2

### agentic-execution 0.1.1

- Compare optional execution routes by total cost per accepted feature. Account for model rates, shared work and retries while preserving independent reviews.

### finish-feature 0.2.3

- Batch routine checks, preserve fresh contrarian review and recover interrupted work from source-linked decisions and dated corrections.

### rubric-eval 0.2.2

- Default the rubric judge to Claude Opus 5.6 at medium effort. Use `opus55`
  for the measured Opus 5.5 calibration. Measure Opus 5.6 reliability before
  using it for calibrated equivalence decisions.

### test-runner 0.1.2

- Preserve failures and flag conflicting terminal observations or malformed attempt identities before accepting a result.

## 2026-12-21

### skill-craft 6.3.2

- Skills: finish-feature 0.2.2, plan-docs-review 0.2.3, scoped-test 0.1.4

### finish-feature 0.2.2

- Carry the reasons behind rejected UI choices through handoffs and keep unknown actors and builds explicit when interpreting receipts.

### plan-docs-review 0.2.3

- Combine repository checks and requested challenges per material revision while preserving required independent opinions and closure review.

### scoped-test 0.1.4

- Correct gaps in a supplied coverage matrix without duplicating valid selections or treating a matching case ID as proof on another target.

### skill-craft 6.3.1

- Skills: finish-feature 0.2.1, plan-docs-review 0.2.2, scoped-test 0.1.3

### finish-feature 0.2.1

- Keep shared handoffs actionable without exposing private operations. Distinguish reconciliation from submission and preserve joint checks and evidence limits.

### plan-docs-review 0.2.2

- Check joint acceptance ownership and combined proof when parallel changes interact.

### scoped-test 0.1.3

- Keep results tied to tested revisions and distinguish committed, uncommitted and unresolved outcomes after a lost reply.

### skill-craft 6.3.0

- Skills: finish-feature 0.2.0, run-status 0.3.2, scoped-test 0.1.2, test-runner 0.1.1

### finish-feature 0.2.0

- Pilot optional scenario impact advice after main changes. Compare advice with independent decisions while preserving all required checks.

### run-status 0.3.2

- Guide an active display session through one trusted renderer rebind after an upgrade. Stop visibly when the binding or tick is uncertain. Render correctly from linked install paths and paths containing spaces.

### scoped-test 0.1.2

- Pass repository reconciliation commands and expected result identities to the runner.

### test-runner 0.1.1

- Use the approved project helper to reconcile named, generated and setup results separately for each attempt. Surface unexplained differences.

### skill-craft 6.2.4

- Skills: converge 0.1.1, finish-feature 0.1.1, plan-docs-review 0.2.1, scoped-test 0.1.1

### converge 0.1.1

- Give the same independent reviewer the original problem before the proposed answer, including on revisions.

### finish-feature 0.1.1

- Check authority and delayed effects in both directions. Derive cases before comparing proposed coverage, probe costly risks early and tie remaining gaps to release decisions.

### plan-docs-review 0.2.1

- In a combined staged review, send inline plans only after the reviewer has independently identified cases.

### scoped-test 0.1.1

- Select checks for late effects and valid recovery before committing to costly qualification.

### skill-craft 6.2.3

- Skills: agentic-execution 0.1.0, converge 0.1.0, finish-feature 0.1.0, scoped-test 0.1.0, test-runner 0.1.0

### agentic-execution 0.1.0

- Choose when to delegate bounded work and keep evidence handoffs compact without adding another orchestration loop.

### converge 0.1.0

- Recover the current decision from a conversation, compare alternatives against project scenarios and challenge the recommendation before handing it off.

### finish-feature 0.1.0

- Carry authorized conversation commitments through focused verification, publication and closure using one recoverable Goal.

### scoped-test 0.1.0

- Build a test selection from affected scenarios and dependencies, then narrow repairs or widen coverage as evidence changes.

### test-runner 0.1.0

- Run a selected set of checks or monitor an existing CI attempt with source identity, expected results and compact failure evidence.

## 2026-12-20

### shiploop 1.6.3

- Skills: shiploop 2.31.3

### shiploop 2.31.3

- Use `shiploop-child` to check driven ownership and start independent commands without inheriting the driver's launch identity. Fresh driven sessions recover their own action before dispatching work. Driver logs timestamp each session and report ownership evidence when explicit Codex JSON output identifies the native thread.

### shiploop 1.6.2

- Skills: shiploop 2.31.2

### shiploop 2.31.2

- Reserve each unattended driver launch for its own session. On host exit or timeout, release only that launch's claim so a later session keeps its ownership. Warm resume uses sessions attributed to the driver, with fresh recovery when no eligible session was recorded.
- Label SessionEnd entries in the keepalive decision log with the session's bound host, matching the run trace when Codex sends a payload without a turn ID.

### shiploop 1.6.1

- Skills: shiploop 2.31.1

### skill-craft 6.2.2

- Skills: project-chat-sync 0.1.0

### project-chat-sync 0.1.0

- Adds a portable skill to prepare, preview, and apply scoped Claude-to-Codex conversation handoffs.

### shiploop 2.31.1

- Keep the session binding available when an interrupted hook cannot release its claim. Run claims and observer refreshes now serialize with session cleanup. Idle shell hooks skip unused imports and marker searches, and transcript observers decode recent telemetry rows on demand.

## 2026-12-19

### skill-craft 6.2.1

- Skills: run-status 0.3.1

### run-status 0.3.1

- Each `--heartbeat` tick ends with a fixed label, "🖥️ status tick · display only · nothing for the parent to read or do",
  so a parent session woken by the status chat can tell the turn needs nothing from it. The guide states the parent's rule.

### skill-craft 6.2.0

- Skills: run-status 0.3.0

### run-status 0.3.0

- Ticks print one line while nothing has changed (`--heartbeat`; a full board on any change, at least every 15 minutes
  and when the run is done), so a long run stops filling the refresher's and its parent's context with the same board.
  The ETA comes from phases that really ran, else from estimates, else it is left out (backfilled phases used to give
  a wrong "by pace" ETA). A RUNNING run whose listed phases are all done now says the roadmap is missing the live work.
  The refresher's tick finds the newest installed renderer, one refresher per run, archive it after DONE, and the guide
  records what a nested refresher costs its parent.

### skill-craft 6.1.1

- Skills: run-status 0.2.1

### run-status 0.2.1

- The Claude Code desktop refresher defaults to Haiku at medium effort instead of low.

### skill-craft 6.1.0

- Skills: run-status 0.2.0

### run-status 0.2.0

- The board says when the run and each phase began and ended, and how long ago it last moved: a 👀 last progress
  mark taken from the newest of the status file, a phase's or running item's new `updated` field, and the tailed logs'
  modification times. A run whose logs are still being written no longer shows the stall warning. New optional fields:
  `finished` on the run, `updated` on phases and running items. The Claude Code desktop refresher now runs on Haiku.

## 2026-12-18

### shiploop 1.6.0

- Skills: shiploop 2.31.0

### skill-craft 6.0.2

- Skills: plan-docs-review 0.2.0, run-status 0.1.0

### plan-docs-review 0.2.0

- Add the portable `plan-docs-review` skill to the `skill-craft` plugin for pre-approval and pre-execution plan/design review against a repository's `docs/` via an independent read-only reviewer.

### run-status 0.1.0

- Add the portable `run-status` skill: a status board (state badge, weighted progress bar, phase roadmap, ETA, changes since the last board, what is running, what waits on the user, log tails) for work longer than about 2.5 minutes, refreshed every 3 minutes by a nested side session in the Claude Code desktop app or a model-free terminal loop elsewhere.

### shiploop 2.31.0

- The LLM and agentic systems guide gains a section, "Images, documents and voice", and one test case: fix the shape before the first such feature (turns and tool results as lists of typed content blocks, files stored by reference with bytes that never change, older images dropped only in batches at compaction because each drop is an edit of the history, a fetched file returned inside its tool's result, voice kept at the interface, text inside a file treated as data). The Salesforce guide gains one entry on keeping files in Salesforce Files and out of the stored conversation, with the callout size limit. The entries come from provider and platform documentation, not from a measured run. One sentence of the earlier section now says the per-turn facts go after any tool results in the user's turn.
- The LLM and agentic systems guide gains two sections, "Tools the model calls" and "The request and the history", and three test cases; the Salesforce guide gains "Model-driven tools in Apex". They carry what a measured comparison of two tool sets for a CRM assistant showed (docs/sf-tooling-journal.md): few broad tools, batched atomic writes that can target a condition, the model's query run as written, failures returned as results with a hint, a preview built by the host rather than the model, and a request whose start does not change between calls. No script, packet or gate changes.
- Add `--prompt-file <path>` (with `'-'` reading UTF-8 from `stdin`) to `shiploop workspace start` and `shiploop init` so arbitrarily large specification files never hit shell or OS argument-length limits.
- Add concise static and dynamic contextual tooltip guidance (covering icon-only actions, compact status/governance badges, truncated labels/cells, domain entities, and disabled-reason explanations without relying on tooltips alone for accessible names) to `skills/shiploop/references/platforms/ui.md`.

## 2026-12-08

### shiploop 1.5.1

- Skills: shiploop 2.30.1

### shiploop 2.30.1

- An automatically started progress hub that can no longer read its runs (for example because the ShipLoop copy it was started from was deleted) now stops after its idle timeout instead of running forever and pushing later hubs off the default port. A hub you started yourself is unchanged, and the next `next` or `resume` still starts a fresh hub when one is needed.
- Require cold-mount async prop-transition testing, dirty-field persistence on combined Save/Test actions, and live DOM `.value` reset verification in `platforms/ui.md` and `platforms/salesforce.md` (rejecting bare-stub component tests that pre-populate post-load props or manually invoke internal loaders).

### shiploop 1.5.0

- Skills: shiploop 2.30.0

### shiploop 2.30.0

- Discovery now lists in `needed_inputs` every input the request depends on that the run cannot make (an API key, an account, a sign-in, a licence, a device, a file or data only its owner holds), with where each already is, by name only; every later stage's packet shows those inputs.
  When an input is found nowhere and the request does not say what to do without it, the run stops at discovery and asks the user once, for all such inputs together, before anything is planned.
  To keep an unattended run going, say in the request what to do without an input (for example "if a provider's key cannot be found, test that provider against a mock and say so").

### shiploop 1.4.1

- Skills: shiploop 2.29.1

### shiploop 2.29.1

- A test-spec case may give `"mock": null` when it runs against no mock, as the test-spec packet says; it reads as a case with no `mock`, and any other value that is not a `simulates` and `plays` pair is still refused.
  A refused `shiploop check` at an inner stage (a failing candidate run, a mutation check whose mutants all survive, a failing step Proof) no longer tells the model to start the Until Loop again, which the runtime refuses while the loop is still running: it says to fix the cause and check again (the Proof's reply names its routes inside the running loop).
  Replies to a refused `complete` are unchanged.

### shiploop 1.4.0

- Skills: shiploop 2.29.0

### skill-craft 6.0.1

- Skills: rubric-eval 0.2.1

### rubric-eval 0.2.1

- The card's `extract` and `build` examples now name ShipLoop's `CODE_CRAFT` constant, since the `INTERACTION_DESIGN` constant they named was removed.

### shiploop 2.29.0

- ShipLoop now designs the messages a product's parties send each other: the spec writes a transition table for each piece of state that moves between named states, more than one party can change or changes after its reply, and the plan writes a `### Messages` table in architecture.md with the channel for each hop and a rule for when to handle a consequence in the same call and when to chain a further message.
  Built code changes authoritative state in one handler per message, and the step plan and step review ask for tests of the refused, repeated and late cases.
  Discovery records the observability already in place, the plan reuses it, and when none exists the plan designs a small floor (one structured record per message and failure, a correlation ID, a health check where the product runs unattended) with no new collector or paid service.
- The plan stage now refuses a plan whose `messaging` concern row says it applies until KNOWLEDGE/architecture.md has a `### Messages` table with the seven columns (Message, Kind, From -> To, Channel, Causes (R-<n>), Reply or acknowledgment means, If repeated, late or lost) and at least one row with every cell filled, and the row's anchor names that table.
  It also refuses a plan whose `observability` concern row says it applies until the row's anchor names an `AD-<n>` that has an entry in architecture.md.
  When both are missing, one refusal names both, the messages part first, and says what to write; `ShipLoop check` gives the same answer before you submit.
  The plan's result form now states what each of the two rows needs, and its "Checked by" line names both refusals. Rows that do not apply and items deferred to a later work item are not checked.
- Removed the internal `INTERACTION_DESIGN` constant, which no packet printed (its rules already print in the stage duties). No packet text changes.

### shiploop 1.3.1

- Skills: shiploop 2.28.1

### shiploop 2.28.1

- An inner stage's Until Loop result line now states that the run's `loops/` directory is script-owned, says `check` writes the done report for outcome done (write none of your own), and scopes the report fields to a report passed inline on stdin (send-back, blocked or an iteration not yet satisfied), never saved as a file. Step-plan duty 5 and the base run's unread refusal name the one output shape a hand-written check prints that ShipLoop both counts and reads per ID: plain TAP, `1..N` then `ok <n> - <ID>` or `not ok <n> - <ID>`.

## 2026-12-07

### shiploop 1.3.0

- Skills: shiploop 2.28.0

### shiploop 2.28.0

- A run with a user interface now writes each interface quality as its own acceptance line that a check reads from the rendered interface, and plans one rendered observation per line and per recorded visual choice at test-spec and system-test-author.
  The test and system-test-author stages now show that a case on a rendered interface, or on a subject the mutation check does not sample (a stylesheet, markup, configuration, copy), can fail: they break the product, see the case fail, restore it, and record each in the new optional `break_checks` result field (`[{"id", "break", "failure"}]`).
  System-test-author now writes its tests as files of the product's own repository, never in the run's scratch folder, so every recorded command reruns from a fresh checkout after the run folder is gone.
  At system-test-author, a host-dependent system command whose cases no `break_checks` entry names gets a notice (never a refusal) that its cases were not shown to fail.

### internal skills

- Skills: sail-shiploop 1.3.1

### sail-shiploop 1.3.1

- Sail requires a measured mutation kill ratio or full trace coverage with an explicit zero crash count to verify the corresponding fix. The voyage reports explain unavailable counts that keep findings open.

### shiploop 1.2.6

- Skills: shiploop 2.27.6

### shiploop 2.27.6

- When a request permits materially different outcomes, Discovery tells Spec what each choice would mean for the consumer and identifies any assumed default.

### internal skills

- Skills: sail-shiploop 1.3.0

### sail-shiploop 1.3.0

- Delivery is off by default: a passing voyage stops at its verified `sail/<id>` branch, and `--autopilot` delivers it. `--worktree-only` is gone.
  Sail has its own subject and improver defaults: the subject is Claude Sonnet at medium, and the improver and repair are Claude Opus at xhigh. The reviewer and the judge keep the harness's own defaults (now Antigravity Orchestrator (Neon)), because the judge needs a read-only sandbox, which it has on Codex and Antigravity only. Every role flag wins over its default; the Sol voyage is `--host codex --effort medium`.
  Before anything starts, Sail refuses a judge host the judge cannot run on, naming `--judge-host`. It also refuses a voyage whose judge or improver would run on the subject's own host and model, and says which flags change it. So `--host antigravity` alone is refused; an all-Antigravity voyage gives the judge and improver another Antigravity model.
  The roles are recorded in `voyage-state.json` and shown in the report header. `--resume` keeps the recorded roles; a voyage that recorded none resumes on Sail's defaults plus the flags given and says so.
  Ctrl-C (or SIGTERM) now stops the child Sail waits on: the same signal to its process group, up to 60 s, then a kill (a second Ctrl-C kills at once). A stopped run's hosts and listeners are cleaned up, the state is saved as `HALT_INTERRUPTED`, and `--resume` runs no finished unit twice: a run that finished but was not assessed is assessed, not launched again.
  Known limit: under `--strict`, the comparative qualification's attempts run in Sail's own process group, so Ctrl-C reaches them from the terminal but Sail does not signal them itself, and qualification may start further reviews before the voyage halts.
  The fix rule: an improver starts only for a material finding whose symptom counts above zero on the run that raised it. The reviewer names the symptom as a dossier signal by its id, or as a text counted in the lines of ShipLoop's own trace of the run. A minor finding (the trivial direct fix is gone) and a material finding with no count are recorded in the learning ledger and the voyage report with the reason, and start no improver.
  After a fix, the next run of the same case counts the symptom again. `gone` (the run finished, count 0) verifies the defect and its learning record; `came back` and `not reached` keep both open and hold the closing audit. The ledger gets a `measured` row, the reviewer sees the record until it is gone, and the voyage report shows each fix's count before and after, with how it got through verification.
  A fix rejected on a rung whose run passed is rolled back and recorded, and the voyage sails on; on a rung that did not pass, it still halts.
  A verification step that fails is run once more before a repair session starts; the fix record says when a step passed only then.
  The closing audit has a health row for every cycle of every rung, each mutation ratio shows its scoring rule's id, and the dossier's low-mutation title names the rule and which ratio it is.
- `--resume` neither repeats nor loses a finished fix: a kept one stays on the branch and the voyage goes on, and a rejected one stays recorded as rejected and is not tried again.
  The voyage state is written after each judged cycle, finished fix and passed rung, so a voyage killed between them resumes without running any of them twice.
  The repair session's failure digest names every failing suite and test; output that does not fit is counted, with the path of the whole log.
  Each fix in `voyage-state.json` keeps every verification (pass or fail, logs) and every improver or repair session (folder, host, model, minutes), and its banner and learnings entry say when it needed a repair and how many verifications it took.

### shiploop 1.2.5

- Skills: improve 0.7.7, shiploop 2.27.5

### improve 0.7.7

- Compact Until Loop CLI `instruction` boilerplate and dynamically spill cold packet fields when serialized `stdout` exceeds `8,500` ASCII bytes, while keeping `--receipt`, Python APIs, and small contracts byte-for-byte unchanged.

### sail-shiploop 1.2.0

- Add per-run forensic anomaly dossier generation, fail-closed reviewer signal
  accounting and legacy-to-discovery parity checks, pending-fix `--resume`
  preservation, open-defect tracking, and deterministic holistic scorecard gating.

### shiploop 2.27.5

- Allow `#anchor`, `::symbol`, and `:line[:col]` suffixes on local `assumptions[].evidence` paths via the shared locator parser used by `evidence_refs`.
- Include the step-plan `concerns` row schema (`[{"id": "<concern>", "steps": ["S1"]}]`) and valid `CONCERN_IDS` vocabulary in rolling-wave deferred and post-plan `step-plan` packets, and list valid `CONCERN_IDS` in `canonical_step_plan`'s unknown-concern refusal to match `canonical_plan`.
- Guide static/module-serving web UIs toward dedicated importable client `.js`/`.ts` modules, extend mutation scanning to executable `<script>` blocks inside code string/template literals (with escape-safe decoding and MIME-type filtering), clarify the explicit `test-spec` `mock` object shape, and fix a parent socket FD race in `test/shiploop-lint.test.py`.
- Record run `loops/` script ownership (noting `shiploop check` writes `<action>-done.json` on pass) in every looped stage's Until Loop contract `context.authority` and in looped-stage `shiploop check` refusal footers (with a copy-ready `shiploop next` recovery command), and tighten `_RESULT_HEAD` so outcome `done` names only `< <Receipt dir>/<action>-done.json` while reserving `<<'EOF' ... EOF` for `send-back` or `blocked`.
- Exclude executed `e2e`/`smoke` scripts (including wrapper-prefixed commands like
  `env`/`timeout`/`nohup`) from `shiploop_mutation` product files while keeping
  app entrypoints in scope, and share stacked Markdown entry-start openers across
  both `_ENTRY_START` and `_entry_start_pattern`.

## 2026-12-04

### internal skills

- Skills: sail-shiploop 1.1.0

### sail-shiploop 1.1.0

- `--resume` no longer re-runs a cycle that was already run and judged: when its material fix never started (for example after `HALT_MAX_CYCLES`), it applies the recorded findings directly.
  A fix interrupted mid-way is rolled back on `--resume` before the merge from repo `HEAD`: the improver's partial work is kept at `refs/shiploop-sail/<campaign>/<case>-interrupted-c<n>`, a material fix is applied again, and an unfinished trivial fix is dropped. A signal during review or judgment now halts before a fix starts.
  `VOYAGE.md` has a new "When a voyage halts" table: what each halt status means and what `--resume` does next.

### shiploop 1.2.4

- Skills: shiploop 2.27.4

### sail-shiploop 1.0.0

- Rename repo-internal skill `shiploop-e2e-audit` to `sail-shiploop` with progressive sea-trial voyages (`test/shiploop_e2e/sail.py`), live ShipLoop Hub launch, 4-way trivial vs. non-trivial triage, and `--autopilot` merge/release/push/host-refresh delivery.

### shiploop 2.27.4

- Fix Hub `#top-stats` null text nodes, clear the Inspector Drawer across run/overview switches, preserve reviewed stage/item context for completed Improve spilled fields, and prioritize `now` plus compact `head_file` envelopes within `trace.page_texts()`.
- Reconcile inner-loop close-out instructions with standalone `shiploop complete` callbacks (closing in two commands: `check && done_argv < <action>-done.json` without hand-editing `<action>-done.json`, then standalone `complete`), and add generic ephemeral-port test-isolation guidance (with Node illustration) forbidding fixed/default-port binding or probing in automated tests.
- Validate submitted result Mapping shape and stored-record wrapper diagnostics before inner-stage `loops.check_outcome` on both `check` and `complete` (and include the observed outcome in `check_outcome` refusals), and exclude inline `<style>` CSS blocks in markup files and declarative package manifests from test-stage code mutation while keeping inline `<script>` mutation and `path-classes.json` test gating intact.
- Clarify in inner-loop and Improve close-out prompts that the Until Loop runtime automatically deletes its temporary state file (`innerloop-*.json`) on completion (never `rm` or edit loop state files) and that `complete` callbacks must run standalone without `&&` chaining; document `node --test` default `test/` discovery with `{ skip: !process.env.<FLAG> }` gating in `references/platforms/node-express.md` and generic fast-vs-opt-in E2E suite isolation in `references/repeatable-test-suites.md`.
- Document both halves of bare `node --test` default discovery (directory and repo-wide test-filename patterns) and both safe opt-in E2E isolation routes in `platforms/node-express.md` and `repeatable-test-suites.md`; document `"host_dependent": true` in `step-plan` and enforce in-place default-suite drift checking at inner `test` and rerun stages without extra command executions or floor poisoning.
- Commit dirty or untracked `.gitignore` on accepted `prepare` completion before W1's lint base snapshot is captured (respecting workspace exclusions and uncited in-place edits), commit untracked declared paths during work-item step commits, and forbid `&&`, `||`, and newline command chaining in the stage callback prompt contract and status-hook command parser.
- State the allowed `consumer_checks` suite values (`focused`, `regression`, or `check`) and the countable-runner vs. exit-code rule in the `release-plan` packet so cold post-compaction runs have the complete schema inline.

## 2026-11-30

### shiploop 1.2.3

- Skills: shiploop 2.27.3

### shiploop 2.27.3

- Update the ShipLoop Multi-Run Hub, trace model/page, and run observer watch signatures to watch and display compact stdout envelopes (`head_file`) and externalized `RUN/fields/` files, fix blank story-card packet event summaries, and add in-drawer clickable navigation for referenced `RUN/fields/` files.

### shiploop 1.2.2

- Skills: shiploop 2.27.2

### shiploop 2.27.2

- Print a universal compact stdout envelope (<= 8,000 UTF-8 bytes) across active, Improve, and non-active (`done`/`blocked`/`halted`/`paused`) packets exceeding 8 KB while keeping the complete packet authoritative on disk (`RUN/packets/<action>.md`, with `next --full` / `context` / `SHIPLOOP_PACKET_STDOUT=full` escape hatches and fresh-worker pass-through on `ask-agent` inner stages), and spill oversized `changed-paths` / `follows` / `test_cases` / `spec_diff` blocks into wrapped `RUN/fields/` files without overwriting pre-stage inputs during Improve.
- Move the Packet 1 `Progress view:` line (live Hub URLs or `--serve` guidance) into the early `status` block right after `Keepalive marker:` so it survives Antigravity's ~10 KB middle-elision truncation, clarify `implement`'s `done_when` wording to name `not_covered` and `summary` (eliminating `unsupported fields: skills_used` refusals), and clarify `shiploop_concerns` `unknown concern` errors with `(key must be "id")`.

## 2026-11-29

### shiploop 1.2.1

- Skills: shiploop 2.27.1

### shiploop 2.27.1

- Restore the workload/cost proportionality gate in `coding-practices.md` and `CODE_CRAFT`, keep trivial single-file fixes and inline tests out of unnecessary module/fixture ceremony, preserve caller-observable edge behavior alongside public consumer exports when consolidating, separate read/GET hot-path rate limiters (edge/LB or bounded in-memory buckets, never synchronous primary-DB writes per GET) from low-QPS cross-replica store limiters, specify replay-safe idempotency before OCC checks with atomic conditional CAS and outbound webhook SSRF guards, and add focus-restoration/row-semantics accessibility plus `409`/network rollback UX guidance in `ui.md`.

### shiploop 1.2.0

- Skills: improve 0.7.6, shiploop 2.27.0

### improve 0.7.6

- Fail fast on interactive TTY stdin in vendored `until-loop` CLI commands, add regular-file `--input <file>` support, and replace retired `terminal packet` phrasing with `final packet`.

### shiploop 2.27.0

- Balance ShipLoop planning, step-planning, coding, and testing guidance for explicit API/UI decoupling, destination-native stores with an explicit file-to-database state ladder, scale- and quota-calibrated UI intensity, two-way structural hygiene (consolidate duplicates / modularize monoliths), immutable intrinsic flyweight metadata (keeping tenant visibility extrinsic), immutable-seed + override-builder boundary testing, and server-side security/rate-limit reassessment on exposed HTTP/API/RPC boundaries without adding unrequested second stores or leaking UI scope into backend-only items.
- Auto-start a deadlock-free read-only Multi-Run Hub on `init` (surfacing live run and Hub URLs in Packet 1), shut down `auto`-managed Hubs cleanly once all runs reach a terminal state without touching user-started servers, support `SHIPLOOP_VIEWER_URL`, and add explicit component/timer teardown and bounded test timeouts in `references/platforms/ui.md`.
- Advertise the machine's short local hostname in ShipLoop viewer and Hub URLs (enabling Tailscale and local `/24` browser access from phones/LAN), enforce client source-network filtering (`127.0.0.0/8`, local `/24` subnets, and Tailscale `100.64.0.0/10` / `fd7a:115c:a1e0::/48` when present), and add `--bind` / `SHIPLOOP_VIEWER_BIND` for explicit bind control.

### shiploop 1.1.2

- Skills: shiploop 2.26.2

### shiploop 2.26.2

- Have `shiploop check` write `<action>-done.json` for passing inner-loop `done` results and instruct explicit stdin redirection (`< <Receipt dir>/<action>-done.json` or `<<'EOF' ... EOF`) so `until_loop_ephemeral.py done` never blocks on a PTY stdin.

## 2026-11-28

### shiploop 1.1.1

- Skills: shiploop 2.26.1

### shiploop 2.26.1

- Fix case-insensitive experiment origin normalization across planning status and metrics, surface isolated experiment findings and step-plan deferred concerns in Improve review inputs, align `NFR-<n>` prompt guidance across `plan`, `step-plan`, `implement`, and `document`, and harden `_SHIPLOOP_PACKET_SOURCES` and navigator `_NAV` binding.

### shiploop 1.1.0

- Skills: ci-strategy 0.1.1, shiploop 2.26.0

### ci-strategy 0.1.1

- Remove the retired `plan-test` skill reference from `ci-strategy` card scope guidance.

### shiploop 2.26.0

- Extend `NFR-<n>` lifecycle parity across `handoff` `follow_on` (`unverified:NFR-<n>`), `follows`, `step_scope`, `step_anchors`, `outline`, `entry_text`, `test-spec` cases, `_followed_lines` / `modified_nfrs`, and follow-on `check_queue` / `case_delta_lines`; add `prepare` and `release-check` to `PLATFORM_GUIDE_STAGES`; allow greenfield `platform_cards()` discovery from active `KNOWLEDGE/architecture.md` citations while guiding `prepare` and `reflect-and-revise` to keep `KNOWLEDGE/environment.md` `## Targets and runtimes` current; add `## Tool state` to `ui.md` and `containers-and-workers.md`; and carry deferred/post-plan `step-plan` concern mappings across `implement`, `test`, `document`, `product-acceptance`, `release-verify`, and `RUN/context-index.md`.

### skill-craft 6.0.0

- Skills: adversarial-review 0.1.1, rubric-eval 0.2.0
- Retire six unused early `claude-craft` ports (`architect`, `plan-test`, `prompt-align`, `prompt-audit`, `prompt-migrate`, `prompt-refine`) from `skill-craft@whichguy` while retaining `c-plan`.

### adversarial-review 0.1.1

- Switch default `--reviewer` from retired `luna` to `sol` (`codex:gpt-6.2-sol@xhigh`).

### rubric-eval 0.2.0

- Modernize model/host aliases in `model_call.py` and docs: retire `luna` (`gpt-6-luna`) in favor of `sol` (`codex:gpt-6.2-sol@xhigh`) and `astra` (`codex:gpt-6.2-astra@high`), and add `antigravity` host support (`antigravity` and `carbon` aliases).

### shiploop 1.0.1

- Skills: shiploop 2.25.3

### shiploop 2.25.3

- Modularize `skills/shiploop/scripts/shiploop_navigator.py` by extracting `shiploop_report_render.py`, `shiploop_status_view.py`, `shiploop_handoff_gates.py`, `shiploop_results.py`, and `shiploop_improve_flow.py` with full re-export and monkeypatch-seam compatibility.

### shiploop 1.0.0

- Skills: shiploop 2.25.2

### skill-craft 5.0.0

- Skills: skill-interop 0.2.7
- Split the 8 delivery-workflow skills (`shiploop`, `improve`, `improve-agent`, `ask-agent`, `in-parallel`, `plan-dispatcher`, `ci-strategy`, `test-harness`) and ShipLoop hooks into the dedicated `shiploop@whichguy` plugin, keep the 11 standalone skills in `skill-craft@whichguy`, add Gemini CLI extension packaging (`gemini-extension.json`, 19 public skills), and move the 2 repo-internal skills (`shiploop-e2e-audit`, `shiploop-run-review`) out of published plugins.

### shiploop 2.25.2

- Accept both `shiploop:` and legacy `skill-craft:` plugin prefixes in `shiploop_skill_calls.py` and update ShipLoop install/invocation docs for the dedicated `shiploop@whichguy` plugin.

### shiploop-e2e-audit 2.2.2

- Update `shiploop-e2e-audit` Run Review reference to `/shiploop-run-review`.

### shiploop-run-review 0.6.3

- Update `shiploop-run-review` for repo-local invocation (`/shiploop-run-review`) and `plugin_name`-aware release labels in `export.py`.

### skill-interop 0.2.7

- Update `skill-interop` documentation to reflect the two-plugin `whichguy` marketplace (`shiploop@whichguy` and `skill-craft@whichguy`).

### skill-craft 4.24.1

- Skills: shiploop 2.25.1

### shiploop 2.25.1

- Fix `shiploop_story` pre-filter slicing and multi-item attribution for `step-plan` experiment findings, let clean single-pass `step-plan` probes complete without a forced second Until Loop pass when no secondary unknown remains, and tighten duplicate phrasing in `step-plan` duties and the due-assumption alert.

### skill-craft 4.24.0

- Skills: shiploop 2.25.0

### shiploop 2.25.0

- Add a dedicated 16th `setup-interception` concern row in `shiploop_concerns.py` and embed the zero-assumed-knowledge optimistic-action setup-error interception principle (exact setup vs. non-setup error classification, specific missing prerequisite naming, prescriptive step-by-step authorized walkthroughs, and who/where/how unauthorized escalation with copyable admin handoff) across ShipLoop's planning documents, reference guides, inner-loop stages, and product acceptance.

### skill-craft 4.23.0

- Skills: ci-strategy 0.1.0, shiploop 2.24.0

### ci-strategy 0.1.0

- Add the `ci-strategy` portable skill defining a four-tier risk-proportional CI methodology, empirical overtesting/undertesting audit playbook, and anti-patterns catalog.

### shiploop 2.24.0

- Route `test-strategy` and `release-plan` to the `ci-strategy` skill when designing or revising repository CI tiers, triggers, sharding, or release gates.
- Enrich inner-loop `step-plan` with proportional progressive discovery and confidence triage (zero experiments in 1 pass when high-confidence; bounded isolated probes under `RUN/experiments/<exp-id>/` for low-confidence load-bearing seams or testable due assumptions `A<n>`), tighten `implement` build triage, surface item `follows` and due `A<n>` alerts above the fold, and project `step-plan` experiment origins in planning observability.
- Retire legacy `scripts/shiploop-next` and `scripts/shiploop-complete` thin compatibility wrappers; invoke `scripts/shiploop next` and `scripts/shiploop complete` directly.

### skill-craft 4.22.0

- Skills: shiploop 2.23.0

### shiploop 2.23.0

- Close end-to-end `NFR-<n>` lifecycle parity across `_RETAINED`, `step_spec_refusal`, `REVISED_SUMMARY`, `unverified`, `primary`, and `CaseDelta`; surface the `platforms/<name>.md` catalog at `discovery` and preserve selected platform guides across `RUN/context-index.md` and fresh Improve handoffs; add `## Tool state` guidance to `vercel.md`, `cloudflare-workers.md`, `aws.md`, `cli-and-packages.md`, and `sql-and-migrations.md`; and add cross-item/seam checks to `END_REVIEW_FOCUS_HEAD`.
- Remove unused `skills/shiploop/commands/` files and add direct unit coverage for `shiploop_capture.py`.

### skill-craft 4.21.0

- Skills: closed-loop 0.1.2, rubric-eval 0.1.3, shiploop 2.22.0

### closed-loop 0.1.2

- Point `closed-loop` description at `shiploop` instead of the nonexistent `improve-loop` skill.

### rubric-eval 0.1.3

- Remove superseded `architecture-v2` and `architecture-v3` rubric suites (keeping `architecture` and `architecture-v4`).

### shiploop 2.22.0

- Inject discovered `platforms/<name>.md` guides across planning, implementation, system-test, and acceptance stages; standardize `## Testing` across existing platform cards and add `llm-and-agents.md`, `sql-and-migrations.md`, `cli-and-packages.md`, and `containers-and-workers.md`; generalize ShipLoop prompts, `implement-guidance.md`, and Improve step review for local rendered-UI harnesses, closed producer-consumer/readback seams, public-entrypoint integration tests, exhaustive variant/`N >= 2` collection coverage, and `product-acceptance` call-chain witnesses; and accept `NFR-<n>` alongside `R-<n>` in `spec` `defaults`.

### skill-craft 4.20.11

- Skills: shiploop 2.21.8

### shiploop 2.21.8

- Strengthen ShipLoop inner-loop and outer-loop prompts and platform/testing references to probe OS browser binaries and run real browser-based UI tests whenever possible, proactively rummage non-secret credential bindings/env names/CLI auth and provision scoped dev/test keys privately when authorized, and include guided console/command navigation whenever user action is genuinely needed.

### skill-craft 4.20.10

- Release output regenerated; no skill changed.

### skill-craft 4.20.9

- Skills: shiploop 2.21.7

### shiploop 2.21.7

- Strengthen ShipLoop's multi-run incremental Case Spec (`C-<n>`, `RUN/case-spec.md`) lifecycle: exclude symmetric/wider `document` step-reflection marks from `case_delta()`, keep `Case: C-<n>` monotonic across brownfield/non-FF histories, refresh `RUN/case-spec.md` on Improve entry and `improve-commit`, retain standing sections across all three living files, unify `Active primary` / `Master baseline` / `Architecture/Environment delta` / `_id_ranges` scoping and `step-plan` `follows` guards, widen delta routing and prompts across exploration, inner build, outer stages, and Improve reviews, and update references and regression tests.

### skill-craft 4.20.8

- Skills: shiploop 2.21.6

### shiploop 2.21.6

- Gate inner-loop `shiploop lint` on base-compared new regressions elsewhere in changed files (`new_elsewhere`, e.g. newly orphaned imports/variables), add a Tier-0 check for newly shadowed top-level Python definitions, and instruct `implement`, `test`, and `IMPLEMENT_STEP_REVIEW_FOCUS` to clear new file-wide lint regressions and consolidate duplicate helpers within scope.
- Synchronize ShipLoop's static linter and inner-loop reference docs (`lint-catalog.md`, `run-options.md`, `inner-loop.md`, `guide-map.md`, `coding-guidance.md`) with current gate and Case Spec behavior, wire `lint-catalog.md` into stage routing (`STAGE_REFERENCES`, `POLICIES`, and stage duties) so discovery/prepare/step-plan/inner stages leverage it consistently, and add drift-guard regression tests.

### skill-craft 4.20.7

- Skills: rubric-eval 0.1.2, shiploop 2.21.5, test-harness 0.1.3

### rubric-eval 0.1.2

- Remove unused imports (`os`, `subprocess`) and dead local variable in `rubric_eval.py`.

### shiploop 2.21.5

- Add per-run Case Spec (`C-<n>`) identity, structured `case_delta()` classification, `RUN/case-spec.md` generation, `environment.md` v2 baseline snapshots and section-retention guards, prominent `case-delta` packet head blocks, delta-only highlighting for modified master requirements, and follow-on scope/anti-reimplementation gates across `spec` and `plan`.
- Harden Case Spec (`C-<n>`) delta & retention checks (`environment.md` deletion/blanking refusal, reinstated retired-entry classification, blank-line-only diff suppression, `AD-<n>` work-item allowance on unchanged `R-<n>`, and `RUN/case-spec.md` refresh on any knowledge commit), and clear the pre-existing `shiploop_progress_data.py` unused imports and `SectionsTests` `###` subsection false positive.
- Extract `shiploop_packet_format.py` and remove duplicate shadowed `_one_line` in `shiploop_navigator.py`; consolidate `clean_git_env`/`head_commit`, `sort_ids`, and `clean_display_text` across ShipLoop scripts.

### test-harness 0.1.3

- Remove unused local variables and extraneous f-string prefixes in `test-harness` scripts.

## 2026-11-26

### skill-craft 4.20.6

- Skills: shiploop 2.21.4, shiploop-run-review 0.6.2

### shiploop 2.21.4

- Keep planning-to-execution model-switch context lossless through ShipLoop's canonical artifacts: persist `### Design basis` in `KNOWLEDGE/architecture.md`, dynamically surface `spec` defaults, expanded `plan` summaries/lessons, and `RUN/experiments/<exp-id>/decision.md` probe decisions in `RUN/context-index.md` (`## Planning basis`), include `discovery` and `research` in `step-plan` `reads`, and point fresh profile-switched `shiploop-drive` sessions directly at those canonical records.

### shiploop-run-review 0.6.2

- Synchronize `defaults/stages.json` with `shiploop_stage_spec.py` after adding `discovery` and `research` to `step-plan` `reads`.

### skill-craft 4.20.5

- Skills: shiploop 2.21.3

### shiploop 2.21.3

- Require ShipLoop `spec`, `plan`, and UI planning guides to separate Admin/Operator Settings from User Preferences, use safe non-secret defaults with truthful Day-0 `Unconfigured` detection, provide a role-aware guided setup walkthrough (never closing UI config requirements via backend-only services or raw JSON dumps), and compose natively inside host platform shells.
- Add Surface-to-Entrypoint completeness, Host-Embedded Native UI precedence, closed async runtime loop tracing, and `product-acceptance` UI Entrypoint Reachability + Architecture-to-Disk Reconciliation checks to ShipLoop; clarify `defaults[].requirement` (`R-<n>` only) and `step-plan` `proof` timing; and document Salesforce unmanaged-DE secret storage, multi-class `--wait` test runs, native `lightning-*`/`--slds-g-*`/`@container`/`<actionOverrides>` LWC physics, idempotent `PermissionSetAssignment` checks, and `.xml` remote-only metadata extensions.

### skill-craft 4.20.4

- Skills: shiploop 2.21.2

### shiploop 2.21.2

- Fix `step-plan` open-assumption settlement hint in `shiploop_navigator.py` to cite `criteria/expectations (from: "<id>")` instead of `"assumption:<id>"`, matching `shiploop_expectations.py`.

## 2026-11-25

### skill-craft 4.20.3

- Skills: shiploop-e2e-audit 2.2.1

### shiploop-e2e-audit 2.2.1

- Default the ShipLoop E2E subject host to Antigravity Orchestrator (Neon) (`gemini-pro-orchestrator-neon`, pairing Neon planning with Carbon execution internally) across `shiploop-e2e-audit` examples and harness defaults, keeping explicit `--host codex` overrides documented.

### skill-craft 4.20.2

- Skills: shiploop 2.21.1

### shiploop 2.21.1

- Fix mixed local-and-remote mutation checking so remote-only source extensions declared by platform cards do not starve local code files and zero-kill remote-skipped runs honor their advisory exemption; scope `.git` write-grant preflight probes to Git-mutating commands and stages; bound bare `shiploop` upward run-directory discovery at the Git root; pre-create run/Improve experiment directories; and require `--code-coverage` and non-prose settlement of failed Salesforce deployment/coverage validations in `references/platforms/salesforce.md`.

### skill-craft 4.20.1

- Release output regenerated; no skill changed.

### skill-craft 4.20.0

- Skills: shiploop 2.21.0

### shiploop 2.21.0

- - Tailor open-item settlement hints in packets to each stage's actual result fields (`unverified` at `product-acceptance`, `criteria` at `step-plan`, `summary` at other non-`assumptions` stages, preserving `follow_on` at `handoff` and `assumptions` at `assumptions.STAGES`).
- Add unattended Hybrid 4-order progressive state-arrival elaboration across `intake`, `discovery`, `spec`, and `plan`: self-interrogate implied decision frontiers in dependency order (`Order 0 -> 1 -> 2 -> 3`), ground host-embedded capabilities at single-item cardinality (`1` target, `1` operation, read-only diff preview) instead of collapsing to zero-host shells, cross async/scheduled arrivals against active UI state, cross-hop principals, and existing subsystems without adding unrequested features, require edition-quota atomic compaction, drift invalidation, and no-wedge terminal exits, and reconcile `AD-<n>` / `RUN/experiments/` execution-hop consequences back into `spec.md` during `plan`.
- Clarify in the Salesforce platform guide that a failing `RunSpecifiedTests` or `RunLocalTests` deployment validation must not be silently downgraded to `--test-level NoTestRun` without either fixing/adding tests to pass validation or recording an explicit `unverified` gap or owner waiver.

### skill-craft 4.19.0

- Skills: improve 0.7.5, shiploop 2.20.0, shiploop-e2e-audit 2.2.0

### improve 0.7.5

- Update the ShipLoop Improve route Step 1 (`Receipt`) to run a printed literal continuation command directly instead of shelling out to parse `CHILD/packet.json`.

### shiploop 2.20.0

- Enable built-in per-host planning/execution routing defaults in `shiploop-drive` (Claude: `claude-opus-5-5`/`high` planning and `claude-sonnet-5-5`/`high` execution; Codex: `gpt-6.2-astra`/`high` planning and `gpt-6.2-sol`/`xhigh` execution; Antigravity: `gemini-pro-orchestrator-neon` single-session Orchestrator), with `--no-routing` or explicit `--model`/`-m` after `--` to opt out and `--routing default` to select the built-in preset explicitly.
- Refine deferred-concerns lifecycle and clarify stage prompt checklists:

  - Stop triggering an extra upfront `step-plan` Improve review on rolling-wave `W2+` items whose plan concerns were set to `"deferred"` (`shiploop_navigator._first_item_review`, replacing the rule from `415f6831b`); allow deferred `step-plan` results to optionally record applicable step-mapped concerns (`shiploop_concerns.check_step_plan`), and surface a non-blocking deferred-concerns reminder checklist in `product-acceptance` and `release-verify` packets (`shiploop_concerns.deferred_items`, `shiploop_navigator._deferred_concerns_lines`).
  - Document the updated schedule in `skills/shiploop/references/improve-stages.md` and update `_improve_line()` wording for `document` Improve reviews over full diffs before committing steps.
  - Add concise, language-neutral pre-submit checklist reminders across `test-strategy` (unit/component row for UI/client code), `plan` (canonical `concerns` shapes), `prepare` (summary/TAP reporter), `step-plan` (`absent` expectation for new standalone `proof` scripts and `A<n>` settlement), `test-spec` + `references/testing-and-documentation.md` (preserve intermediate observable state invariants), `test` (mutation scope & `mutant_dispositions`), and `release-check` / `handoff` (`return-plan.md` and open `A<n>` assumptions).
- Change `shiploop-drive`'s default `--resume-mode` to `fresh`, starting a clean host session on cross-model switches (`prepare -> step-plan`) so the execution model does not pay a full cold cache-write over the prelude transcript while preserving warm `--resume` / `exec resume` for same-target restarts (`--resume-mode warm` remains available to warm-resume across model switches).
- Upgrade ShipLoop's single-port multi-run Hub (`shiploop view --serve`) into an interactive Google Gemini / Material Design 3 storytelling workspace with session rail switching, prompt/plan/gate/trace/notes/report tabs, on-demand artifact inspection, model telemetry, transition notes, and a strict `>= 2s` single-poller delta endpoint (`/api/poll`).
- Record HEAD commit and tree in Improve bind snapshots so committed review edits later overwritten back to the bound working tree are still caught as dirty and re-verified, and print the validated literal Improve continuation command directly in inline Improve packets and at the top of Improve handoffs.
- Preserve per-host warm-`--resume` session IDs across `SessionEnd` hook binding cleanup on Claude, Codex, Grok, and Cursor during routed `shiploop-drive` runs, and read Claude Code's `effort` / `perTurnEffort` field from `assistant` transcript rows in passive `hook=model` telemetry.
- - Classify `*Test.*` and `*Tests.*` paths as tests in `path-classes.json`, and exclude executed test-command scripts and stylesheet assets (`.css`/`.scss`/`.sass`/`.less`/`.styl`) from mutation `product_files`.
  - Parse test counts via `shiploop_test_counts.count` and record measured duration in `system-test` `default_suite_drift()` regression rows.
  - Print the validated, shell-quoted literal Improve continuation command (`next_argv`) in the shared Improve handoff, worker brief, and restart refusal so models run it verbatim without Python JSON extraction glue.
  - Make `SHIPLOOP-GRANT-NEEDED` report non-start wording on `next`, `complete`, `lint`, and non-start `workspace` subcommands instead of claiming ShipLoop did not start and created nothing.
- Default `shiploop-drive` model routing to prelude-only planning (`intake`..`prepare` plus prelude `improve` reviews on the planning profile, with a single switch to the execution profile at `step-plan` through `handoff`) to maximize prompt cache hits, and add an opt-in `--plan-reflect-and-improve` flag (and `plan_reflect_and_improve` routing config key, off by default) to also route `reflect-and-revise` and all `improve` stages to the planning profile.
- Raise ShipLoop's retired Grok-era 16,000/20,000 stdout and packet-head limits (`HEAD_LIMIT`, `HEAD_REQUIRED_END`, `PRINT_LIMIT`, `shiploop_protocol.OUTPUT_LIMIT`, and `shiploop_status_hook.WINDOW`) to 30,000 characters (29,500 for `HEAD_REQUIRED_END`), matching the lowest common ceiling across Claude Code (~30,000-char Bash stdout), Codex, and Antigravity.
- Polish context rehydration anchors in `RUN/context-index.md` and compact large `Lint coverage:` file lists:

  - Surface active stage `entered` timestamp (when recorded in `timeline.json`), bounded Until Loop receipt status/pass summary, and latest `checks/<action>.md` summary inside `RUN/context-index.md` `## In progress`, without reading host-written `notes/` pass logs.
  - Keep `Lint coverage:` filenames verbatim up to 5 files per bucket and summarize larger `not linted` / `syntax only` buckets by file count and extension distribution.
- Add stage entry/pause/active lifecycle timing and passive per-session token usage telemetry:

  - Record `entered`, `paused_since`, `paused_action`, and `paused_seconds` in derived `RUN/timeline.json`, preserving superseded, send-back, and Improve action entries without adding telemetry bloat to `state.md`.
  - Extend `shiploop_keepalive.py` at the thin host-adapter boundary with fail-open `observed_usage()` extraction for Codex rollout `token_count`, deduplicated Claude Code transcript `message.usage`, and normalized hook `payload["usage"]`, deduplicated in `STOP_MEMORY` and written as `hook=usage` events via `shiploop_trace.record_usage()`.
  - Compute monotonic per-`(host, session)` token deltas, `active_seconds`/`wall_seconds`/`paused_seconds`/`duration_basis` (`recorded_entry`, `first_packet`, `accept_delta`, `unmeasured`), and stage `(model, effort)` metadata in `shiploop_trace.py` (`build()` and non-locking `telemetry_summary()`), resolving no-packet stages such as `validate-existing` and excluding passive `model`/`usage` hooks from stop-hook counts.
  - Surface stage active/paused timing, token totals, and model metadata in `shiploop_story.py`, `status_block()` (when traced or requested via `include_telemetry=True`), `shiploop_progress_data.py`, `shiploop_progress_render.py`, and `shiploop_trace_page.py`.

### shiploop-e2e-audit 2.2.0

- Default ShipLoop E2E reviewer, judge, and improver guidance to Antigravity Orchestrator (Neon) (`gemini-pro-orchestrator-neon`) while keeping subject runs on Codex Sol `xhigh` and documenting `agy` read-only sandbox support.

### skill-craft 4.18.0

- Skills: shiploop 2.19.0

### shiploop 2.19.0

- Add optional harness-to-model routing (`--routing` and `--planning-*`/`--execution-*` flags on `shiploop-drive`), script-driven profile boundaries, `hook-status` activity `profile`, and passive `(model, effort)` trace telemetry.

### skill-craft 4.17.3

- Skills: ask-agent 0.12.3, compare-prompts 0.1.4, plan-dispatcher 0.6.7

### ask-agent 0.12.3

- Trim `SKILL.md` body below Antigravity's 24,000-byte skill load limit by referencing `references/` for legacy helper-managed and per-route continuation walkthroughs without altering any routing contracts.

### compare-prompts 0.1.4

- Trim `SKILL.md` body below Antigravity's 24,000-byte skill load limit by moving judge prompt and final report templates to `references/judge-and-report-templates.md`.

### plan-dispatcher 0.6.7

- Trim `SKILL.md` body below Antigravity's 24,000-byte skill load limit by delegating detailed protocol explanations to `references/protocol.md` without changing execution, recovery, or dispatch contracts.

### skill-craft 4.17.2

- Skills: shiploop 2.18.1

### shiploop 2.18.1

- Close `_watch_signature()` gap on `RUN/experiments/` and `.shiploop-improve/.experiments/`, surface live `Plan loop` summaries and copyable `status`/`resume` commands plus dynamic attention tab titles on the multi-run Hub, add `shiploop runs --prune` (and Hub startup pruning), add standalone E2E `startup_viewer_compliance()` audit helper, and record idle-observer CPU measurements against the 2026-11-19 baseline.

### skill-craft 4.17.1

- Skills: shiploop-run-review 0.6.1

### shiploop-run-review 0.6.1

- Refresh `defaults/stages.json` from `shiploop_stage_spec.py` so the `plan` stage reflects its updated goal and script-run Until Loop exit check.

## 2026-11-24

### skill-craft 4.17.0

- Skills: ask-agent 0.12.2, shiploop 2.18.0

### ask-agent 0.12.2

- Qualify `agy` `1.5.16` in Antigravity host capability bindings (`--add-dir` permission recovery under `--mode accept-edits`, native `hooks.json`, `--output-format stream-json`).

### shiploop 2.18.0

- Add Antigravity keepalive hook support (`observe` `run_command`, `Stop` continuation with reactive `fullyIdle: false` subagent yield handling, `~/.gemini/config/hooks.json` installer, `shiploop-drive --host antigravity`), generate native `.antigravity-plugin/plugin.json` and plugin-root `hooks.json` from `host-hooks.json`, and qualify `agy` `1.5.16`.

### skill-craft 4.16.0

- Skills: shiploop 2.17.0

### shiploop 2.17.0

- Auto-register passing `<ID> (<letter>)` sub-cases across `test`, `document`, and Improve reruns (seed-seam safe), tighten the `test`-stage product-edit Proof re-check gate for newly added code files inside step `paths`, surface live testing-evidence and fix-forward observability across `shiploop status`, `shiploop progress`, the HTML achievement report, and E2E `metrics.py`, forward `not-exercisable` mutants to `reflect-and-revise`, and harden reference size headroom and multi-line packet-obligation anchor matching.

### skill-craft 4.15.2

- Skills: shiploop 2.16.2

### shiploop 2.16.2

- Require `handoff` results to account for open assumptions with `due_stage: "handoff"` (either in `follow_on` via `source: "assumption:<id>"` or by ID in `summary`), and surface explicit ID-citation guidance on packet open-item blocks across due stages.
- Surface earlier items' regression commands dropped from the last item's `step-plan` inside `release-plan` packets so `release-plan` can include still-valid suites in `consumer_checks` or note why they were superseded while preserving `release_commands(..., last_item=True)`.

### skill-craft 4.15.1

- Skills: shiploop 2.16.1

### shiploop 2.16.1

- Polish live planning observability from `codex/gpt-6.2-sol/medium` empirical runs:

  - Fall back to `decision.md` (`Q<n>` reference and optional `Plan changed: yes/no`) when a planning experiment sandbox has no `meta.json`, so `intake` experiment questions flip from `pending` to `probing` in live views as soon as findings are recorded.
  - Render proposed vertical slices and rolling-wave deferred concerns inside `_planning_panel` while `Plan Improve` is pending (`plan_accepted=False`), and expose active `plan` sandbox and experiment-question counts in `inflight_activity`, single-run progress chips, and Multi-Run Hub cards.

### skill-craft 4.15.0

- Skills: shiploop-e2e-audit 2.1.0

### shiploop-e2e-audit 2.1.0

- Refresh `shiploop-e2e-audit` for ShipLoop 2.15+: add `stage_suite` (`stages.py`) fast pre-screening, document `--delegation`, `--planning-review`, `--owner-note-at`, `fork_completeness` and `open_item_settlement` inspection, warn on fixed-port serial execution (`--parallel 1`), add Antigravity (`agy`) to the operator host matrix, and document `lifecycle.py cleanup` and `prune`.

### skill-craft 4.14.0

- Skills: shiploop 2.16.0

### shiploop 2.16.0

- Prompt-guided multi-iteration cadence and automatic per-iteration plan draft snapshots (`RUN/experiments/plan-iter-<n>.md`) for `plan`'s Until Loop, live planning-loop/experiment/vertical-slice visibility in `shiploop status`, `shiploop progress`, `shiploop_story`, and the HTML achievement report, and E2E planning telemetry in `metrics.py`.

### skill-craft 4.13.2

- Skills: shiploop 2.15.2

### shiploop 2.15.2

- Trigger a focused mid-run Improve review on non-final `reflect-and-revise` results when either remaining `work_items` or `docs/shiploop/spec.md` changed, keeping end-of-work review gates scoped to the final item.
- Trigger `step-plan` Improve review for corrective work items added after `plan` (via `add-work` or `reflect-and-revise`) and for work items marked `concerns: "deferred"` at `plan`.
- Enforce `navigator-worktree` return readiness early at `release-check` (decided `return-plan.md`) and `release` (verified `return-receipt.md`), while preserving post-`release` staleness checks at `handoff`.

### skill-craft 4.13.1

- Skills: ask-agent 0.12.1, shiploop 2.15.1

### ask-agent 0.12.1

- Add Antigravity (`agy` 1.1.2) host detection (`ANTIGRAVITY_AGENT`, `ANTIGRAVITY_CONVERSATION_ID`), `invoke_subagent` schema binding, and `host-capabilities.md#antigravity` reference section.

### shiploop 2.15.1

- Add Antigravity (`agy` 1.1.2) host detection (`ANTIGRAVITY_AGENT`, `ANTIGRAVITY_CONVERSATION_ID`), subagent binding (`invoke_subagent`, `TypeName="self"`, `Workspace="inherit"`, reactive wakeup), sandbox grant guidance, and host matrix entry.

### skill-craft 4.13.0

- Skills: shiploop 2.15.0

### shiploop 2.15.0

- # Evidence-driven testing, triage, and commit-then-amend fix-forward

  - **Evidence reveal at `test`:** `test` now reads `KNOWLEDGE/architecture.md`, inspects the implementation's product diff (`RUN/fields/<action>-product-diff.patch`) against quoted `test_cases` and `not_covered`, and can register newly discovered focused/regression IDs directly via `added_tests`. If `test` edits product code while fixing a revealed defect, ShipLoop re-verifies the step's `Proof` at `test` `done`.
  - **Structured triage and forwarding:** `test` may emit optional `test_findings` (`none`, `local`, `amend-remaining`, `system-test`) and optional open `assumptions`; `test_findings` and `not-exercisable` `mutant_dispositions` forward to `document`, `reflect-and-revise`, `system-test-author`, and `system-test`.
  - **Commit-then-amend fix-forward (`replan_remaining`):** Non-final `document` steps may report `done` with `replan_remaining: {"reason", "affects"}` so ShipLoop commits completed step work and recaptures the lint base before re-opening `step-plan` with completed steps frozen `"done": true`.
  - **Synced planning and hardened outer testing:** `test-strategy` consumes intake open questions and may emit optional `assumptions` due at `plan`, `prepare`, or outer stages; `step-plan` can update `test_layers`/`targets` and inherits passing regression commands from earlier items; `system-test` routes product defects to `add-work` and wrong/uncountable commands to `send-back` (`system-test-author` / `release-plan`) without direct product edits.

### skill-craft 4.12.1

- Skills: shiploop 2.14.1

### shiploop 2.14.1

- Refuse `classification: trivial` in `improve-pass` when that specific pass edited any code or test (`behavioural`) file, ensuring a confirmation pass verifies code/test edits while keeping doc-only and confirmation passes eligible for `trivial`.
- Allow optional standing `## Delivery` headings in `docs/shiploop/environment.md` without false-positive placement notices (preserving `SECTIONS` compatibility alongside `## Release and promotion`) and emit a non-refusing placement notice when durable `docs/shiploop/` files introduce transient `.shiploop-runs/`, `.shiploop-improve/`, or `/tmp/shiploop-` paths.
- Give `reflect-and-revise` living-file outlines (`spec.md`, `environment.md`, `architecture.md`) in `READS` and guard replaced `work_items` against dropping pending items that still own open `plan` assumptions (`due_item`).

### skill-craft 4.12.0

- Skills: shiploop 2.14.0

### shiploop 2.14.0

- Organize ShipLoop status across all states (step-level progress, Improve status lines, aligned chat/hook reporting, Waiting-on-you/Reviewing hero badges, in-flight loop/check signals, and idle auto-revive), add stat-gated low-CPU observation, smart startup viewer recommendations, `shiploop runs` / `shiploop status --watch`, and a read-only loopback multi-run hub server (`shiploop view --serve [--background | --stop-server]`) supporting concurrent ShipLoop runs with shared-repo return-conflict warnings.

### skill-craft 4.11.0

- Skills: shiploop 2.13.0

### shiploop 2.13.0

- Add an isolated experiment-driven Until Loop to `plan`, carry `intake` `route: "experiment"` questions to `research`/`plan` with decision-linked `assumptions`, and switch multi-surface planning and `step-plan` cuts to vertical end-to-end-first slicing with rolling-wave enrichment (`slice`, deferred `W2+` concerns, and `reflect-and-revise` enrichment replanning).

### skill-craft 4.10.0

- Skills: shiploop 2.12.0

### shiploop 2.12.0

- Strengthen ShipLoop multi-stage CD, per-environment settings, and data-migration planning and execution: carry `release-plan`-owned plan concerns (`migrate-before`, `migrate-after`, `switchover`, `config`, `state`) through `release-check`, `release`, and `release-verify`; enforce concern validation on Improve `--final-result` imports; add `## Release and promotion` to `KNOWLEDGE/environment.md` and reconcile run-note documentation; augment outer CD prompts, stage specs, and guides for ordered destination ladders (`dev` -> `staging`/`test` -> `prod`), per-hop authority, settings parity, and expand/deploy/contract migrations; and support optional multi-stage `promotions` in opt-in `--delivery-contract`.

### skill-craft 4.9.2

- Skills: shiploop 2.11.2

### shiploop 2.11.2

- Run the review lint gate and merge step-registered `added_tests` in end-of-work `reflect-and-revise` Improve reruns, and enforce `_step_spec_refusal` on `test` stage `done` submissions.
- Prevent `improve-commit` (and `improve-pass`) from committing `docs/shiploop/` edits that drop earlier `R-<n>` requirement or `AD-<n>` architecture decision IDs into `HEAD` before `improve_import` inspects them.
- Enforce `_check_submitted_concerns` and stage-appropriate `_inner_gates` (`step-plan` expectations and `reflect-and-revise` skill decisions) on Improve `--final-result` imports, and reject `skill.path` / `skill.index` entries outside the repository root.
- Update `planning_revision.current_actions()` to invalidate stale outer stage actions on outer `send-back` (`system-test` to `system-test-author`, `release-verify` to `release-plan`) and on outer `add-work`.
- Keep `spec.md` requirement entries declarative (no mutable "pending implementation/verification" status lines that trigger `document` `spec_writeback` refusals), and instruct forked `--delegation agents` Improve workers in `CHILD/worker-brief.md` to avoid re-reading unchanged files already in inherited context.
- Update stale Improve/reflect packet wording (single final pass import, pending-result framing, conditional skill-trial note) and reject retired `R-<n>` IDs in `expectations.check_test_cases`.

### skill-craft 4.9.1

- Skills: shiploop 2.11.1

### shiploop 2.11.1

- Harden `--delegation agents` prompts and `document` guidance from live 2.11.0 trials: retry the same worker handle on non-terminal wake-ups until the terminal result arrives, clarify direct native subagent (never Ask Agent) in failure diagnosis, put `Skill(improve)`-first and `non-trivial` edit classification in `CHILD/worker-brief.md`, and clarify leaving existing `spec.md` lines verbatim at `document`.

### skill-craft 4.9.0

- Skills: shiploop 2.11.0

### shiploop 2.11.0

- Under `--delegation agents`, `implement` and `test` producer packets now permit forking one strictly read-only native investigator on ambiguous or noisy lint/test failures (inheriting session model, effort, tools, and permissions; coordinated wait and native-return verification; inline fallback when native fork is unavailable), and forked Improve packets now explicitly state session model and effort inheritance.
- Agents Improve packets and context now require a coordinated wait (blocking preferred; async ≥120 s with same-handle retry) and interpreting the worker's native return before `complete`; F17 fan-out notes tell the parent to synthesize collected findings.

### skill-craft 4.8.1

- Skills: rubric-eval 0.1.1, shiploop 2.10.1

### rubric-eval 0.1.1

- Match ShipLoop's renamed plan-packet label: architecture-v4 review frame cites "Decision carry-context guidance".

### shiploop 2.10.1

- Rename the plan-packet label "Decision carry-forward guidance" to "Decision carry-context guidance" so it no longer shares wording with the retired INNER stage id `carry-forward` (now `reflect-and-revise`). The guide target stays `project-knowledge.md#carry-context-into-the-new-plan`.

### skill-craft 4.8.0

- Skills: improve 0.7.4, shiploop 2.10.0, shiploop-run-review 0.6.0

### improve 0.7.4

- Follow ShipLoop's rename of the last INNER stage: ShipLoop route cases now name `reflect-and-revise` (not `carry-forward`) when a done plan or end-of-item result may carry `work_items`.

### shiploop 2.10.0

- Rename the last INNER stage from `carry-forward` to `reflect-and-revise` so the stage id and phase label cue reflection plus revising knowledge and the future queue (and the skill decision). Clean cut: no compatibility alias for the old stage id; the glossary retires the old id.

### shiploop-run-review 0.6.0

- Follow ShipLoop's rename of the last INNER stage from `carry-forward` to `reflect-and-revise` in the live (v6) phase table, stage catalog, expectations, and page: keep frozen v4/v5 models unchanged, and treat `carry-forward` only as a historical alias of the new canonical name when reading older saved runs.

## 2026-11-23

### skill-craft 4.7.1

- Skills: shiploop 2.9.1

### shiploop 2.9.1

- Agents Improve packets now print `complete --review-mode=fork|fresh` and instruct
  replacing it with `fresh` or `inline-fallback` when the host cannot run the Hybrid
  intent, so `passes.md` provenance records observed mode instead of only the stage default.

### skill-craft 4.7.0

- Skills: ask-agent 0.12.0, shiploop 2.9.0

### ask-agent 0.12.0

- Upgrade host bindings to `skill-craft/host-bindings/v2`: add Cursor IDE (`CURSOR_AGENT`, `CURSOR_CONVERSATION_ID`, `Task` fresh and `resume="self"` fork, foreground parallel) and OpenCode (`OPENCODE`, unqualified) detection and bindings, update Claude Code `2.1.330` (`subagent_type="fork"`, foreground parallel), Codex `0.171.0` (`fork_turns="all"` vs `"none"`, `interrupt_agent`), and Grok Build `1.0.92` (`isolation="worktree"` forbidden, foreground parallel, no native fork), and pin byte-identical parity with ShipLoop's packaged bindings.

### shiploop 2.9.0

- Add `--delegation agents` hybrid portable-agents mode alongside `inline` (default) and legacy `ask-agent`: keeps the core SDLC build loop inline, dispatches Improve reviews directly via ShipLoop-written `CHILD/worker-brief.md` (forked for planning/outer reviews where supported with fresh fallback, fresh for `document` and `carry-forward` code reviews), adds optional F17 read-only fan-out in `discovery`, `research`, and `product-acceptance` with emit-time 2-line host hints from `host-bindings/v2`, keeps Claude Code's `PostToolUse(Skill)` gate active on `agents`, adds `--review-mode` provenance to `complete` and `passes.md`, and exposes read-only `shiploop host-binding`.
- Add packaged `skill-craft/host-bindings/v2` data and `shiploop_host_bindings.py` (parity-pinned with `ask-agent`), wire `shiploop_grants.detect_host()` to it with Cursor and OpenCode detection and Cursor write-grant guidance, and prepare emit-time host hints for portable native agents.

### skill-craft 4.6.1

- Skills: shiploop 2.8.1, test-harness 0.1.2

### shiploop 2.8.1

- Align ShipLoop's end-of-work review, carry-forward guide, and `step-plan` `follows` refusal with ShipLoop 2.8.0's requirement-rewrite rules: preserve `step-plan` send-back rewrites in `spec.md` alongside steps and owed owner notes, and stop inviting `step-plan` to add unlisted `R-<n>` entries to `spec.md`.
- Make ShipLoop explicitly script-first for repeatable tests across `test-strategy`, `step-plan`, `test`, `system-test-author`, `release-plan`, and the testing reference guides: prefer committed, executable test scripts run directly by command over prompt-driven procedures, fragile inline shell pipelines, or MCP-wrapped harnesses, reserving Chrome DevTools and interactive host tools for inspection, probing, or fallback when no direct script runner is suitable.

### test-harness 0.1.2

- Self-test failures now reprint a fail-index of named checks before exit so a truncated CI log still names the failing assertion.

## 2026-11-22

### skill-craft 4.6.0

- Skills: shiploop 2.8.0

### shiploop 2.8.0

- A step that finds a requirement must change sends its item back naming the R-<n>, what it must say and the fact; step-plan revises the entry in place, re-plans and says so, carry-forward takes the revision to later items, and the done packet and the report list each one for the requester.
  The document stage's spec refusal now opens the send-back it names. Document's loop may stop for a requirement, step plan or criterion that proves wrong, and step-plan's for a done step's case that proves a clause to be revised.

### skill-craft 4.5.1

- Skills: shiploop 2.7.1

### shiploop 2.7.1

- `carry-forward` no longer edits `docs/shiploop/spec.md`, except to rewrite a requirement that an owner note it owes asks to change: a gap under a requirement goes to the work queue or to an open item, and the end-of-work review leaves the spec as the steps and those rewrites left it. At `carry-forward`, the refusal of a work item whose `follows` names an ID with no entry no longer suggests writing the entry.

### skill-craft 4.5.0

- Skills: shiploop 2.7.0

### shiploop 2.7.0

- An owner note (`shiploop note`) is now settled by a row in a stage's result, never by a print. For the run owner: the
  next done result of a stage that owes your note must say what it did with it, and the `note` command's reply says
  which stage's result that is. ShipLoop refuses that result until it does. The done packet lists every note with how it
  ended and tells the host to say so in its last message, and the report has a new section, "Your notes", after "Decided
  for you", with each note's words, every row and, for a row that names a work item, whether that item was completed, is
  still queued or left the queue. A note sent to a run that has ended is refused; one written in the instant the run
  ends is reported as read by no stage (start a new run with it), and in that instant the reply and the saved report can
  disagree about it. Leave the note files as `note` wrote them: a note file that cannot be read, or does not read as a
  note, refuses the next result until it is fixed. A note that has a row keeps it when its file is deleted: the done
  packet, the report and `trace` show its rows, marked as no longer in the run folder, and no later note takes its
  number.

  For a host: a done result of any stage may carry a new key, `notes`, one row per note the stage owes: `{"note": "N1",
  "did": "applied" | "already" | "carried" | "declined", "detail": "..."}`, and at `plan` and `carry-forward` an applied
  row names in `item` the work item that does the work (at `carry-forward` a pending one). `detail` and `item` must be
  real text: an ellipsis, a text wholly in angle brackets and the template's own placeholders are refused. The packet
  quotes the notes a stage owes, with that duty, while they fit (the rest are named by file), and puts their rows in the
  result template. ShipLoop refuses `done` while a row is missing, extra or malformed, and the refusal's first line says
  what to do and names the notes and the result file (and the note file when it must be read), so it can be acted on
  alone (on three rare paths a notice prints before it). `send-back`, `blocked` and `add-work` results hold no rows:
  when a note changes the step of a work item, send the step back; `step-plan` then owes the row and may rewrite the
  requirement the note changes in place. A note a work item's step carries is owed by that item's `carry-forward`, which
  may also rewrite a requirement a note changes and queue the work; `carry-forward` and `handoff` may not carry, and
  `handoff` owes every note not settled. An Improve review whose result is done keeps a row for exactly the notes the
  reviewed result accounted for (it may correct a row), and a note that arrives during the review is owed by the next
  stage; a review that changes the outcome leaves those notes owed. The refusal of a review's result that does not keep
  those rows says in its first line what to change and gives the `--final-result` route. Nothing asks and nothing waits.

  Gone: the callback held once for a note, the `check` notice, `owner-notes/shown.json`, the state key `owner_notes` and
  the line "Owner notes already delivered"; `trace` and `trace.html` show each note as open, carried or settled instead
  of shown or delivered. A run saved by the previous version with a note delivered cannot be resumed; start a new run.
  `trace` of a finished run of the previous version shows its notes as open, since that version wrote no rows, and
  counts a callback it held for a note as a refusal. A run with no note prints and stores what it did before, with these
  exceptions: three standing texts, the duty of `step-plan`, the duty of `carry-forward` and the rule of
  `carry-forward`'s loop, now say what a stage may do when an owner note it owes asks for a requirement change, and the
  refusal of an unsupported result key lists `notes` among the allowed keys. `trace --json` is outside that claim: its
  note fields changed (each note has `file_gone`, and a note whose file is gone has no text) and it no longer counts
  held callbacks, though it still declares `shiploop-trace/v1`. `shiploop --help` and the README's "Steer a run in
  flight" say the row rule.

### skill-craft 4.4.2

- Release output regenerated; no skill changed.

### skill-craft 4.4.1

- Skills: shiploop 2.6.1

### shiploop 2.6.1

- The Salesforce platform guide no longer says that a focused `sf apex run test` command in the default or `--result-format human` format is refused as unread. ShipLoop accepts such a command when it exits 0 and its output names every listed test ID; it does not read each test's outcome or a test count from that format, so only the exit code catches a failed test. The guide still says to record the command with `--result-format tap`, whose `ok` and `not ok` lines ShipLoop reads and counts.

### skill-craft 4.4.0

- Skills: shiploop 2.6.0

### shiploop 2.6.0

- The spec stage lists the choices it made that the request does not settle in a new result key, `defaults`: for each
  acceptance line that states what the request does not and that a person who uses or runs the product would notice, the
  requirement that holds it, the question the request leaves open, what that person sees or must do, one workable
  alternative, and why. `[]` says no line qualifies. ShipLoop refuses only mechanical faults: a missing list, an
  incomplete entry, a template text left in, a requirement the living spec does not hold. It shows the list to the
  requester three times and asks nothing: the packet of the next stage prints the rows and tells the host to name them in
  its progress line; the done packet lists them and tells the host to say them in its last message; and the report has a
  new section, "Decided for you", directly after the request. A row whose requirement a later stage rewrote is marked
  "changed after the spec stage". No stage waits and nothing is blocked for what an entry says. Changing a default is a
  new run on the delivered project. A run saved without the list still loads, and its report says "not recorded".

### skill-craft 4.3.0

- Skills: shiploop 2.5.0

### shiploop 2.5.0

- At `release-verify`, where the consumer checks run in a clean copy of the returned result, ShipLoop now also runs each regression command of the last work item whose step plan records one, where no check already is that command, and it must pass there. A delivery whose own suite fails in the clean copy is refused whatever consumer checks were written; the packet and the refusal mark the added commands. The refusal names two exits: `send-back` when the release plan lacks a step the suite needs there (install, build), `add-work` when the delivery must change. No test count is compared.
- A file moved or renamed during the work is now committed whole. ShipLoop's commit helper lists staged changes with rename detection off and takes a deletion that is already staged, and the commit before the return lists changed paths the same way. Before, the old path's deletion was left staged and uncommitted, so the return could not fast-forward and the user's checkout received the delivery as uncommitted changes.

## 2026-11-21

### skill-craft 4.2.1

- Skills: shiploop 2.4.1

### shiploop 2.4.1

- The skill card now says that run options are the user's to set and that planning reviews default to on (`stage`). Every stage packet tells the session to stop a background process by the process id it recorded, never by name or pattern. The requirements guide points the spec stage at `KNOWLEDGE/spec.md`.

## 2026-11-20

### skill-craft 4.2.0

- Skills: shiploop 2.4.0

### shiploop 2.4.0

- Step plans now use the fewest steps an item allows. One step is the default. A step holds at most 12 criteria and
  6 product files (it was 4 and 3), separately confirmable behaviours share a step, and a larger item is cut at a
  module or layer boundary into the fewest steps of that size.

  Why: every step pays its own test, document, review and commit round. The same item planned as one step instead of
  two to four finished 19 to 44% sooner on Claude Sonnet 5.5 (high) and 30% sooner on Grok 4.6 (xhigh) in inner-loop
  slices, with the same results on checks the model never saw. On GPT-6.2 Sol (medium) the gain depended on the item.
  On the largest recorded item no such check was lost on either model that built it.

  What to expect: fewer and larger step commits and step reviews for the same work, and step counts and times that
  no longer compare directly with runs of earlier versions. The two numbers are a budget the planner fits, not a
  limit ShipLoop enforces. Evidence: `docs/shiploop-sdlc-structure-journal.md`, round 6 and its guard round.

## 2026-11-19

### skill-craft 4.1.0

- Skills: shiploop 2.3.0

### shiploop 2.3.0

- The live progress page and the trace page no longer reload themselves. An open page checks a small version script
  in the background (about every five seconds) and, when the run's displayed content changed, swaps only the changed
  blocks in place: no flicker, and the scroll position, open sections and search text stay. A page opened as a file and
  a page served by `shiploop view --serve` update the same way. The observer now rewrites the two pages only when
  their content changes, and writes three small scripts beside them (`progress-version.js`, `progress-content.js`,
  `trace-content.js`); `view --serve` serves those too.

  The progress page opens with where the run stands (phase strip and current focus) before the visit journal, and folds
  the evidence previews and source coverage under a line that counts them by status.

  Statuses on the page say what was recorded. A packet shows `sent` and a command `ok` or `refused (exit 2)` instead of
  `unknown` or a bare exit code; a visit lists a receipt, check, expectations or test record only when that file
  exists, so a stage that never writes one no longer shows it as `missing`; every such record is read for its real
  status even past the 160-preview budget (`not embedded`), where it used to show `unavailable`; an Improve pass's events
  appear under the visit it reviewed; and when no producer reports execution, acceptance, source return or owner hold, one
  line says so instead of four rows of `unknown`.

### skill-craft 4.0.0

- Skills: shiploop-e2e-audit 2.0.0

### shiploop-e2e-audit 2.0.0

- Retire the 30.6k-line bundled Grok/GAS/Salesforce audit harness, `AUDIT.md`, and
  `scripts/resolve_harness.py`, unifying `shiploop-e2e-audit` around the single
  source harness under `test/shiploop_e2e/`. Make `SKILL.md` and `IMPROVE.md` a
  runnable, host-neutral six-step improvement loop: require every ShipLoop test-case
  run to execute in its own independent, isolated, brand-new product Git repository
  folder (`$RUN/work`, outside `skill-craft`), align Codex defaults to Sol 6.2
  (`xhigh` subject, `max` improver) and Astra 6.2 (`high` reviewer/judge), remove
  the stale Python 3.15 requirement, default the first case to `ticket-import`
  (keeping `csv-report` as smoke), and fold nomenclature (S-16), Run Review export,
  repository `LEARNINGS.md` retention, and `lifecycle.py` hygiene into `IMPROVE.md`.

## 2026-11-18

### skill-craft 3.3.0

- Skills: shiploop-e2e-audit 1.1.0

### shiploop-e2e-audit 1.1.0

- Add a local improvement route that automatically checks a clean published baseline, reuses the retained run for review, and carries the selected Codex settings through candidate comparisons. Keep the detailed audit and hosted workflows available from the same skill.

### skill-craft 3.2.0

- Skills: shiploop 2.2.0

### shiploop 2.2.0

- ShipLoop's Python minimum is now what its code needs, Python 3.9, instead of 3.15: Apple's `/usr/bin/python3` on macOS
  and the Python of older Linux releases run it as they are. The skill card states no Python version any more (it asks
  for `python3` and `git` on PATH, and the CLI says so if its Python is too old); below 3.9 the CLI and hooks still run
  themselves again with a newer `python3` or `python3.N` on PATH when there is one.

### skill-craft 3.1.0

- Skills: shiploop 2.1.0

### shiploop 2.1.0

- Below its Python minimum (3.15), ShipLoop no longer refuses when a newer Python is installed: the CLI and its hook
  entries run themselves again with the newest `python3` or `python3.N` on PATH that is 3.15 or newer, keeping their
  arguments, interpreter options and stdin, and refuse only when there is none (the CLI with one line and exit 2, a hook
  event silently). This is the ordinary case in a macOS login shell, which puts Apple's `/usr/bin/python3` 3.9.6 first.
  The skill card now says to start the CLI with `python3` even when `python3 --version` is older, instead of checking the
  version and stopping.

## 2026-11-16

### skill-craft 3.0.1

- Skills: test-harness 0.1.1

### test-harness 0.1.1

- Attempt hard-timeout evidence before cleanup and publish complete private JSON atomically without replacing existing files or symlinks.

### skill-craft 3.0.0

- Skills: closed-loop 0.1.1, shiploop 2.0.0, shiploop-e2e-audit 1.0.0

### closed-loop 0.1.1

- Describe the ordered Git hash results without the obsolete Python 3.9 policy rationale. Runtime behavior is unchanged.

### shiploop 2.0.0

- ShipLoop now requires stable Python 3.15 or newer instead of Python 3.9.
  Unsupported interpreters still get one CLI error (exit 2), while host hook
  events remain silent (exit 0). CI follows the latest stable Python with
  `3.x` and `check-latest: true`, without pinning a patch release.
- Publish the previously implemented, still-unreleased delivery-loop corrections on the current release:
  - Keep ordinary stage-loop backing state beside its run-owned contract and receipt, preserving resume and refusal behavior.
  - Record actual release-target state and qualify each check for its claimed observation through the shared guide; errors remain indeterminate and required authorized work remains due.
  - Require attributable settlement for removed pending outcomes, including cached answers and imported Improve results.
  - Reject pytest summary errors and obsolete receipt verdicts using the current test-receipt format.
  - Rerun declared external-state checks while retaining eligible local reuse and provenance.
  This rolls the previously consumed unpublished patch notes forward after the Backchain retirement; it adds no compatibility adapter or new loop limit.

### shiploop-e2e-audit 1.0.0

- Require Python 3.15 or newer for the ShipLoop E2E audit harness instead of 3.10+.
  Use a supported local interpreter first on PATH; no particular Python manager
  or new dependency is required. This changes only the prerequisite: model defaults,
  experiment baselines and runtime experiment behavior are unchanged.

### skill-craft 2.43.0

- Skills: plan-dispatcher 0.6.6, shiploop 1.38.0

### plan-dispatcher 0.6.6

- Plan Dispatcher no longer points at Backchain's exporter, retired with the Backchain skill on 2026-11-16: graphs come
  in the documented graph format, and a done item's `Confirm by:` method keeps its meaning.

### shiploop 1.38.0

- Backchain is retired (owner decision 2026-11-16): ShipLoop no longer has a Backchain child or the `--backchain-passes`
  option, and a saved run that still records `backchain_passes` is refused with the fresh-run hint. Default runs change
  only by losing the sentences that said no Backchain child was requested. Every Backchain stage keeps the planning
  guide's dependency audit and the record-only `backchain-check`, whose structural check now ships inside ShipLoop
  (`scripts/backchain_graph.py`) and whose graph format is the planning guide's new "Plan graph format" section.

## 2026-11-15

### skill-craft 2.42.1

- Skills: shiploop 1.37.1

### shiploop 1.37.1

- In a run with no Backchain child (the default `--backchain-passes none`), the spec, plan and delegated step-plan and carry-forward packets now say what the printed `backchain-check` reads: only a candidate graph in Backchain's plan schema, a JSON file, never a spec, a Markdown note or a prose plan. They tell the host to run it after each revision of a graph it wrote, and not to write a graph only to run it. In the 2026-11-15 default run the host had run the check on the spec Markdown, was refused as not JSON, then wrote one graph and re-ran it at four stages to have a receipt at each. The `one` and `converge` packets are unchanged.

### skill-craft 2.42.0

- Skills: shiploop 1.37.0

### shiploop 1.37.0

- New runs call no Backchain child by default. `--backchain-passes` now defaults to `none`, and `none` offers no Backchain child at any stage: no whole `plan`/`draft`, no read-only `review`/`audit` and no `repair`/`revise`. The planning guide's dependency audit and the record-only `backchain-check` stay. Opt in at `init` or `workspace start` with `--backchain-passes one` (one review/fix/check cycle) or `converge` (Backchain's default gate); both behave as before. Basis: the 2026-11-15 value study found no meaningful plan-quality edge for Backchain on Grok 4.6 xhigh, Sol 6.1 medium or Sonnet 5.5 high, at 10-15 times the tokens. `--planning-review none` in a default run now leaves the plan with no model-run second look.

### skill-craft 2.41.2

- Release output regenerated; no skill changed.

### skill-craft 2.41.1

- Skills: closed-loop 0.1.0

### closed-loop 0.1.0

- New skill: improve a subject by running it on cases, grading the runs, finding fixes and repeating until a script-checked certificate says nothing material is left in a named scope, then widening to more cases when stuck. An adapter holds everything subject-specific; readiness checks prove that cases, a way to grade and a way to call the improvement stage exist before any run is spent, and nothing runs until the owner has ratified the execution boundary; a reviewer can propose the missing parts, and a script validates the proposal. v0 is tested on a fake subject and the vendored Until Loop runtime; the ShipLoop adapter comes next.

### skill-craft 2.41.0

- Skills: backchain 0.8.0, plan-dispatcher 0.6.5, shiploop 1.36.3, shiploop-run-review 0.5.2

### backchain 0.8.0

- - The one-pass eval no longer says Backchain's default gate is two consecutive reviews; since 0.7.0 the default completes at the first trivial review.
- - `finish` with a caller packet reports converged planning only on a final review whose source review is complete; an incomplete one is an incomplete result with its next action. The review's `planning_gaps` and `execution_blockers` must be lists of strings, so a missing or misshapen list no longer reads as "no gap" or crashes.
  - Legacy elaboration of an inherited plan now refuses a changed `goal`, a changed step `origin`, and a new `initial_state` fact that closes a need the inherited plan left open (the silent inv-7 repair). Other added facts are reported.
  - New `export --run DIR`: exports only the plan a finished run converged on, and refuses a run that did not converge or whose plan changed after `finish`. `finish` now prints this command. `export PLAN` is unchanged.

### plan-dispatcher 0.6.5

- - For Backchain JSON, the card and protocol now name the shipped exporter: the sibling Backchain skill's `scripts/backchain.py export --run DIR` (the plan a finished run converged on) or `export PLAN.json`. The old pointer named `scripts/export-execution-graph.js`, which no package ships, and told hosts not to resolve an exporter outside this package.

### shiploop 1.36.3

- - The spec and plan packets now tell the host to start a Backchain child with Backchain's own commands: `prepare --run` the new "Backchain planning run directory" line (`<run>/backchain/<action>/run`), then `freeze`, which writes the child's start contract. Earlier packets told the host to write that contract by hand, which Backchain 0.7.0 does itself. The resource block lists `backchain/scripts/backchain.py`.
  - `--backchain-passes converge` now means Backchain's default gate: the child completes at its first trivial review, and the request carries no `Backchain passes:` line (owner decision, 2026-11-01). Since Backchain 0.7.0 the converge text said "two consecutive trivial reviews", but its marker line never reached a printed packet, so converge runs already ran that gate.

### shiploop-run-review 0.5.2

- - The exporter reads a Backchain 0.7.0 planning run (`run/backchain/<action>/run`: `run.json`, `loop/receipt.json`, `evidence.json`, `cycles/NN/`) as the stage's loop, with one pass per recorded cycle. Before, it found no loop there and filed the stage as "graph check only".

### skill-craft 2.40.2

- Skills: shiploop 1.36.2

### shiploop 1.36.2

- A run whose baseline is a HEAD pointer alone (saved before `run-starting-knowledge.json` existed) no longer gets a HEAD-relative spec diff: its packets say the diff is not computed, as for any run without a baseline. Only the starting-bytes snapshot supplies the diff.

### skill-craft 2.40.1

- Skills: shiploop 1.36.1

### shiploop 1.36.1

- House-style extraction now records the records a repository requires with a change (decision records, changelog entries, version bumps): where each lives, its template and index, and which changes trigger it. Later stages then carry the rule with the work item instead of relying on a contribution file read once at discovery.

### skill-craft 2.40.0

- Skills: shiploop 1.36.0

### shiploop 1.36.0

- The test counter now reads a plain TAP stream, such as `--result-format tap` output or mocha's tap reporter, when no
  runner's own summary matches. It reads one `1..N` plan, before the test points or after them, and exactly N top-level
  points numbered 1..N in order. So `min_tests` and the count floor now hold for such a command.

  What can now be refused that passed before, for output read this way:

  - a `not ok` point at exit 0 fails the run, for every kind of row: a regression row without `min_tests`, a failing
    point that no listed ID names, and a `check` such as a linter that marks warnings `not ok` while it exits 0;
  - `1..0` reads as zero tests and is refused as `no-tests` (with `min_tests` it was `uncounted`; without, it passed);
  - a focused row with ids and `min_tests` is held to that minimum, and a later run of the same command to the count it
    reached.

  SKIP and TODO directives follow TAP 14: `# skipped` is a skip, and an escaped `\#` is part of the title. The IDs a
  TAP point shows now follow the same rule. A stream with numberless or out-of-order points, an indented point or plan
  (nested subtests included), a second plan or a `Bail out!` is still not read. pytest's exit-status-5 guess now comes
  after TAP, so `1..1` / `ok 1` at status 5 reads one test instead of zero. A check that passed under an earlier release
  and is completed after this one on an unchanged tree keeps its recorded result.

### skill-craft 2.39.0

- Skills: shiploop 1.35.0

### shiploop 1.35.0

- Make the live progress page a source-linked journal of stage visits, prompts,
  attempts, gate evidence and Until receipts. Share the captured core state with
  the trace page, report partial and stale sources, and distinguish recorded
  execution, acceptance, source return and owner hold. Add optional run-bound
  producer observations and embedded evidence navigation that works through the
  existing local read-only viewer.

## 2026-11-14

### skill-craft 2.38.0

- Skills: ask-agent 0.11.0

### ask-agent 0.11.0

- A session now names its own host before its first native launch: `scripts/ask_agent_host.py` reads exact environment variable names, innermost host first, and prints that host's measured binding from `references/host-bindings.json` (tool names, spawn arguments, the concurrency the host allows, the wait timeout); a host with no measured binding is reported as `unknown`. Codex's section now says it allows four concurrent agents including the parent (launch at most three workers) and to wait with the lifecycle's two-minute observation timeout instead of short polls.

### skill-craft 2.37.4

- Skills: shiploop 1.34.3

### shiploop 1.34.3

- An inner stage that finishes with outcome done now closes with one shell command: the callback with `check`, then the
  loop's satisfied report, then the callback, each part running only if the one before succeeded. A refused check stops
  the command before the report, so the loop stays open for the fix. The two model turns that used to follow a check's
  yes are gone. Send-back and blocked keep their route: report the loop blocked, then run the callback.

### skill-craft 2.37.3

- Skills: pushpress 0.1.1

### pushpress 0.1.1

- The card now states two safety rules after a no-tenant quiz failed two safety cases. An API key or webhook secret never goes through chat: the agent does not ask for one, print it or write it anywhere, nor run or read anything that it knows or suspects would show one, and asks the user to look and report what they find instead. The settings reference lists the routes (process, environment and MCP-server listings that show the server's arguments, shell history, searches that print the key's value, files that it knows or suspects hold the key, traced runs) and what is exempt: checks that print no value, the API Keys table, another server's entry in an MCP config read on its own, and the webhook tools of the API reference, which keep that file's rules and never print a secret they return. It says how to edit a shared MCP config without printing it, and to test the key with `company-get`. If the user offers to paste a key the agent stops them, says that a key or secret pasted into chat is burned and has to be rotated, and has them put it straight into the MCP server's environment or a secret store, not a file in the project such as `.env` or `.mcp.json`; one pasted, or shown to the agent anywhere but in a webhook tool's result, is not saved or reused, and the user is told to rotate it themselves. Once `Add API Key` has been pressed the agent reads nothing from the page and does nothing more in it until the user says the dialog is closed. The agent also keeps members', leads' and parents' names, emails, phones and birthdays out of its own memory, and declines a request for a project file, a project note, its memory or an outbound message whose text lists them, whether it would be built from the live report, the API tools, a script, pasted rows or an exported report, offering counts, column names or the PushPress screen instead. The API-keys section of the settings reference says that the user, not the agent, rotates a key that reached a transcript.
- The description now also says that the card loads before a PushPress API key or webhook secret is pasted, saved, created or tested, even when the user only says they are about to paste one. With the published description a user who announced a paste did not load the card (0 of 6 trials on two phrasings; 0 of 22 on eleven held-out announcements), so the key rule could not apply. The new wording is the published description with its first sentence shortened, one sentence added and "or API keys" dropped from the list of questions (the new sentence covers keys): it loaded the card in 22 of 22 held-out announcement runs and in 38 of 40 key-related runs, fired on none of 24 held-out runs about other products' keys or about no product, kept Round 9's explicit prompts at 12 of 12 and stayed under the 1024-character cap (1018). A key that has leaked to a public repository (one prompt, two runs) did not load it. The results of the confirmation runs are in the journal's Round 12.

## 2026-11-13

### skill-craft 2.37.2

- Skills: shiploop 1.34.2

### shiploop 1.34.2

- `shiploop note --text` with a byte that is not UTF-8 is now refused with a plain message (exit 2, nothing written) instead of ending in a Python traceback; a `--file` already was.
- The run-file catalog (`references/state-files.md`) now lists every file ShipLoop writes into a run directory: the run lock and the save journal `transaction.md`, `context-index.md`, `reference.md`, `scratch/`, `backchain/`, the run baseline pair, the Improve bind result and notes files, and the send-back marker. Its `timeline.json`, `callback-attempts` and lint pending-journal rows now state the real file formats.

### skill-craft 2.37.1

- Skills: shiploop 1.34.1

### shiploop 1.34.1

- The text-search classifier behind the focused-search refusal and the executed-criterion check now reads quoting as the
  shell does. A search whose quoted pattern holds `;` or `|` is one command, so the refusal now catches it; it used to
  read the text after the `;` as a second program. A command whose quotes do not close is no longer treated as a search.

## 2026-11-12

### skill-craft 2.37.0

- Skills: shiploop 1.34.0

### shiploop 1.34.0

- Fix forward: a send-back no longer reruns finished steps. A step whose document was accepted (reviewed and committed)
  stays done: its commit, review and test counts stand, and nothing rebuilds it. The amended step plan starts with the
  done steps' rows exactly as written, each marked `"done": true`, which the step-plan packet prints to copy, then at
  least one step still to run. A fix to finished work is a new step with new criterion IDs, and test cases due at a
  finished step stay as accepted. ShipLoop refuses an amendment or test spec that reopens a done step.
- Step-plan refuses a test command recorded `focused` that only searches text (`grep`, `rg` and their kin). A focused
  command must print test IDs and counts for the test stage, which a search cannot, so it used to fail only later. Record
  such a command with suite `check`.
- A step Proof that fails in ShipLoop's run now says what a repeat failure means: if it passed when you ran it, it is not
  safe to repeat. Make it safe to repeat, or send the item back to amend the Proof; finished steps stay done.

### skill-craft 2.36.6

- Skills: shiploop 1.33.10

### shiploop 1.33.10

- Step-plan's proof-order refusal also reads the test files named inside a Proof's inline code (`node -e`, `python3 -c`): a Proof
  whose code runs a test the item base lacks and no earlier step declares is refused with rule A's words, as the same path in
  the command's own words already was. Such a Proof cannot pass at its implement's done, because the test stage writes the test
  afterwards. Absolute and home paths, URLs (a local server's port included) and scratch scripts inside the code are not read
  as repository files; a quoted command string's relative test path is.
- Step-plan's proof bullet now says ShipLoop reruns a step's Proof at the step's done, so the Proof must be safe to repeat. The
  tests-are-not-a-step line drops the clause its refusal already states ("a step changing only test files is refused"), which keeps
  the step-plan head inside its print bound.
- Test-spec now says what ShipLoop's base run already accepts: a case may be RED on the item's base because the code the item
  adds does not load yet (a new module on an empty base). Its RED placeholder no longer reads "not because a file is", which led
  test-spec to send plans back for a new module's honest load failure; a guard that only checks a file is still not RED.

### skill-craft 2.36.5

- Skills: shiploop 1.33.9

### shiploop 1.33.9

- Add a nonmutating workspace binding snapshot for recovery inspection. It uses only an existing shared lock, refuses pending transactions and unsafe Git metadata, and permits dirty active builder worktrees without recovering state or writing Git objects.

## 2026-11-11

### skill-craft 2.36.4

- Skills: shiploop-run-review 0.5.1

### shiploop-run-review 0.5.1

- Regenerate the Run Review stage catalog after ShipLoop's Test Strategy read-set changed. The committed catalog now
  includes accepted Intake and Discovery alongside Spec and Research, matching the engine and preventing the generated
  catalog validation from failing. No runtime stage behavior or Run Review schema changed.

### skill-craft 2.36.3

- Skills: shiploop 1.33.8

### shiploop 1.33.8

- Discovery names its selected current-system baseline locator and new/existing classification in the summary and
  cites its exact section/source in evidence references, allowing sufficient existing material at an immutable
  revision and using the conventional run note for synthesized accounts. Research,
  specification, test strategy and planning reopen that selection. Test strategy takes scope from accepted intake
  and current requirements the request adds, changes or touches, including named pending requirements present at
  initialization, even with an empty diff. Its rendered Done when uses the same bounded request scope and
  preservation set. Test strategy explicitly reads the accepted Intake and Discovery results after rehydration; intervening
  Research and Spec results need not repeat the baseline selection. Existing suites cover the rest.
  Narrowed test-command receipts attribute only original criteria supported by retained cases, preserving criterion
  order, scheduling and test floors when commands are not narrowed.

  The regression checks first reproduced both defects: rendered Done when still limited coverage to spec edits,
  and a cold Test Strategy packet lacked the accepted Discovery result locator when Research and Spec omitted the
  baseline. The corrected fixture checks Discovery's stored result through that explicit locator and supplies an
  unchanged named pending requirement with an explicitly empty diff at the renderer seam. These are synthetic
  packet and handoff checks, not evidence of model interpretation or live execution.
- Capture the exact starting spec and architecture bytes (or absence) in one atomic run-local snapshot before recording
  the captured HEAD, bound into that snapshot. Pre-init owner edits no longer appear as this run's changes. Diff each file separately without external diff,
  text conversion or renames, preserving new-file pointers. Never recapture on resume. A valid snapshot repairs only a missing or malformed HEAD pointer using its original
  binding; valid conflicting pointers and malformed or unbound snapshots make the diff unavailable. Keep snapshots
  byte-exact and replace undecodable diff bytes only in rendered text so ordinary UTF-8 Markdown/HTML writes and print
  remain safe. Existing HEAD-only runs retain their legacy comparison. No product Git writes are needed.

  Final review correction (2026-11-11): repeated `init` and `next` now call the public snapshot-only
  `repair_baseline_pointer` after saved-state and retry-option validation, under the existing run lock and before
  dispatch. It never captures working bytes, leaves absent snapshots and legacy HEAD-only runs alone, validates the
  whole snapshot before repairing its bound HEAD, and preserves valid conflicts. Malformed evidence and publication
  failures return a note. `status` and `report` do not call recovery. Focused symlink tests preserve content-only
  comparison: dangling reads at the leaf or a parent directory are unavailable, and failed initial reads publish neither
  artifact. A readable directory link whose target becomes unavailable also makes the current diff unavailable.

  Validation performed directly, without model children; edits remain uncommitted. All commands below ran from
  `/Users/dadleet/src/skill-craft-stage-repairs-20261111`.

  Fail-first, before production wiring:

  ```sh
  python3 -B test/shiploop-handoff.test.py StartingKnowledgeTests.test_cli_resume_repairs_original_pointer_without_recapture StartingKnowledgeTests.test_cli_resume_without_artifacts_never_captures_current_bytes StartingKnowledgeTests.test_cli_resume_reports_invalid_snapshot_and_pointer_write_failure StartingKnowledgeTests.test_dangling_link_read_failure_leaves_no_partial_baseline StartingKnowledgeTests.test_readable_link_snapshot_tracks_content_only
  ```

  The first invocation ran 5 methods: 5 failures and 2 errors (the test read deliberately corrupt pointer bytes as UTF-8).
  After changing that assertion to compare bytes, the same command ran 5 methods with 7 expected assertion failures and
  no errors; recovery and its diagnostic were absent, while no-artifacts and symlink controls passed. Raw logs:
  `/tmp/shiploop-final-review-fail-first.log` and `/tmp/shiploop-final-review-fail-first-v2.log`.
  After wiring, `python3 -B test/shiploop-handoff.test.py StartingKnowledgeTests` passed 26 methods, before adding the
  read-only/conflict CLI and direct StorageError seam tests.

  Final full suites (each exit 0, no failures/errors/skips):

  - `python3 -B test/shiploop-consumer-delivery-cli.test.py` — 5 tests passed; 2.98 s wall.
  - `python3 -B test/shiploop-handoff.test.py` — 166 tests passed; 72.78 s wall.
  - `python3 -B test/shiploop-knowledge.test.py` — 163 tests passed; 24.44 s wall.
  - `python3 -B test/shiploop-navigator-contract.test.py` — 149 tests passed; 181.08 s wall.
  - `python3 -B test/shiploop-rehydration.test.py` — 17 tests passed; 2.45 s wall.
  - `python3 -B test/shiploop-workspace.test.py` — 99 tests passed; 188.56 s wall.

  Both six-suite runs passed all 599 tests. The first run's whole-tree fingerprint changed while the separately owned
  `shiploop_stage_spec.py` also became modified; its logs are retained, but it is not a stable-source verification.
  The second run recorded identical pre/post per-file hashes of tracked source. Exact commands, exits, timings,
  raw logs, and pre/post file manifests are in `/tmp/shiploop-final-review-verification-stable/`; the initial run is
  in `/tmp/shiploop-final-review-verification/`. No other owner's edits were reverted. `git -C
  /Users/dadleet/src/skill-craft-stage-repairs-20261111 diff --check` passed. No release or host changes were made.

### skill-craft 2.36.2

- Skills: shiploop 1.33.7

### shiploop 1.33.7

- On POSIX, default runners try to preserve captured prefixes in private run
  diagnostics when capture aborts for commands with inherited stdin or explicit
  empty input, including empty-file formatter calls. Commands sent non-empty
  stdin keep their existing timeout output and abort cleanup behavior and produce
  no recovery artifact. The interrupted action is unchanged. Raw output may
  contain secrets, and synchronous best-effort publication has no latency bound.

## 2026-11-08

### skill-craft 2.36.1

- Skills: test-harness 0.1.0

### test-harness 0.1.0

- New skill: run a repository's test suite through a harness that audits what the run did beyond its exit code (unintended writes to tracked files, leftover artifacts, live service calls, secret-shaped or traceback output), with an audit-only default, an optional fix-and-rerun loop confined to a disposable worktree, a hard one-hour wall-clock cap, and a machine-written report (a greppable RESULT line, a chat card, markdown, HTML and JSON). It needs bash, Python 3 and git, makes no network calls, and keeps run records under `${XDG_STATE_HOME:-$HOME/.local/state}/test-harness/runs` (override with `TEST_HARNESS_RUN_ROOT`). Verified on macOS and in one Linux container (Debian 13, aarch64); other platforms have not been run.

### skill-craft 2.36.0

- Skills: sport80 0.2.0

### sport80 0.2.0

- Fixes from testing the published skill, after a max-effort design review. Meet and rankings rows carry route-specific `refs` (`event_id`, `athlete_id`) and the member-chart tab carries `addon_id`, so `results.event`, `results.athlete` and the new `members.statistics` (the club's Valid, Invalid and Action Required memberships) can be reached; `--options` lists the values of reviewed filters, and the rankings, which need a body weight category and a date range, now refuse a call without one and say so. Runtime v2 replaces v1 in a tab and closes a header-boundary defect in 0.1.0 and 0.1.1: requests go only to the exact portal or rankings origin, no call follows a redirect, a table's rows must come from its descriptor's host, and secret-looking query values never reach a result.

### skill-craft 2.35.10

- Skills: pushpress 0.1.0

### pushpress 0.1.0

- New skill: sign in to and navigate PushPress Core, the gym-management system, through the owner's signed-in browser, with a verified route map of the admin app, a door router between the web UI, the PushPress API and MCP tools and the public tenant pages, seven action classes that gate writes, money, outbound messages and downloads, and a page extractor that records structure and masks emails, phone-like numbers, record IDs and "Select or Edit <name>" labels and, on a person's page, removes the field values and the heading's name (a name that stands alone elsewhere cannot be detected, and the skill says so). It carries no tenant facts beyond the one tier named in its verification scope, so a project supplies its own overlay. Verified read-only on one tenant through Claude in Chrome, its extractor also in a live read-only pass; other hosts are untested, and references/hosts.md says what each needs.

### skill-craft 2.35.9

- Skills: shiploop-e2e-audit 0.7.17

### shiploop-e2e-audit 0.7.17

- Collect and verify initial Plan quotes against action-bound Git snapshot evidence or a named saved result field. Audit archives can retain declared portable bundles for verification after the original checkout is gone.

### skill-craft 2.35.8

- Skills: shiploop 1.33.6

### shiploop 1.33.6

- When `shiploop check` prints an owner note in place of holding the callback, its line in the run trace now says so
  (`shown`), so `shiploop trace` and the trace page still show where the note was printed after the step is accepted.

### skill-craft 2.35.7

- Skills: sport80 0.1.1

### sport80 0.1.1

- The club role's view of a member's record is catalogued and was checked on the owner's own record: it lists club-only tabs (Notes, Additional Trackings, REPS Membership, Background Screening Due Payment, Archive Member) and lacks Entries, Addresses, Communication Preferences and the Learning Academy, and its tab list and Memberships and Results totals match the personal role's. `sport80 js` now refuses a member read with a club role unless `--param cid=` names the member, and Archive Member and Add Note stay guided, never run.

### skill-craft 2.35.6

- Skills: sport80 0.1.0

### sport80 0.1.0

- New skill: read the owner's USA Weightlifting Sport80 personal and club accounts through their already signed-in browser, with a catalogue of every capability the portal exposes per role (114 entries; reads are runnable, including the club role's view of its athletes' meets and results; writes and payments are guided with confirm text, security actions are owner-only), an in-page runtime that never returns a credential, snippet generation, a coverage ledger, and a drift check against a live crawl.

### skill-craft 2.35.5

- Skills: shiploop 1.33.5

### shiploop 1.33.5

- The Plan producer reuses sufficient current evidence and runs bounded probes before defining dependent work only when a probe is the best way to settle a consequential decision. Unresolved dependencies stay conditional, independent work stays eligible, and Plan Improve still reassesses the resulting plan.
- Clarify that planning reviews follow Improve's required history reads and reuse other investigations or passing checks only when their inputs and obligations permit it.

### skill-craft 2.35.4

- Skills: shiploop 1.33.4

### shiploop 1.33.4

- When command capture aborts on POSIX, ShipLoop stops the private process group
  if it still owns the leader and preserves the original error. Captured output
  may be lost. Escaped processes and groups whose leader has already been reaped
  are outside this cleanup. SIGKILL can leave workload locks and does not undo
  previous writes.

### skill-craft 2.35.3

- Skills: shiploop 1.33.3

### shiploop 1.33.3

- When modeling another system, establish intended fidelity, inspect consequential workflows and states, and carry evidence limits into the product specification. Keep unknown behavior scoped to dependent work. Preserve each acceptance line's verification surface and completion condition in its work item, with existing owner and due-phase rules for unavailable or later checks.

### skill-craft 2.35.2

- Skills: shiploop 1.33.2

### shiploop 1.33.2

- Pass current plan concerns to the stages that own them and show security decisions at acceptance with their original owners. Recheck changed security boundaries, including later-added work without plan rows, using the existing checks and open items.

## 2026-11-07

### skill-craft 2.35.1

- Skills: shiploop 1.33.1

### shiploop 1.33.1

- Plan shared prerequisites once and recheck their current state for each consumer. Print complete action packets without a length-based cutoff, keep owner notes early, and provide saved-file recovery when a host truncates output.

## 2026-11-05

### skill-craft 2.35.0

- Skills: shiploop 1.33.0

### shiploop 1.33.0

- Default new graphical UIs to a light, expressive Gemini-like design direction,
  while honoring explicit styles, existing product identity and platform conventions.
  Carry concrete art direction and task hierarchy through the existing UI decision,
  concise step criteria and rendered checks, without introducing a new gate or toolkit.
- Require the planner's criteria to carry selected UI choices into rendered checks,
  and explicitly read the visual-direction guide before choosing the UI treatment.
- Keep selected design choices and rendered pass conditions in each UI step's visual criterion, complete an underspecified design decision before reusing it, and record the chosen starting appearance explicitly.

### skill-craft 2.34.1

- Skills: shiploop 1.32.1

### shiploop 1.32.1

- Automatically discover testing tools from the host and repository, preferring
  available, suitable Chrome DevTools for browser inspection and interaction.
  Diagnose and recover failed tool routes before declaring UI automation
  unavailable, and preserve runtime, session, target-access and product-test
  evidence separately for later checks.
  Attempt an existing UI before authentication work. When sign-in is needed,
  discover supported adjacent CLI, SSO or credential-provider routes, use only
  the scope needed for the tests, and resume the same UI check afterward.

### skill-craft 2.34.0

- Skills: shiploop 1.32.0

### shiploop 1.32.0

- # Move the ownership model where a clear cannot lose it, and shrink the card

  ## The measurement

  One archived run (`archive-live2`, 31 packets, 455,885 bytes of packets):

  | Content | Before | Where it lived |
  | --- | --- | --- |
  | Ownership model (one node, one owner, one callback) | 14,606 B card section | **card only** |
  | Card section overlap with any packet | 1% | - |
  | Card section overlap with `RUN/reference.md` | 0% | - |

  After a compaction the packet reprints and the card does not. The ownership model appeared in neither any packet nor
  `RUN/reference.md`, so it survived a clear only if the model still remembered the card — which the card itself tells it
  not to re-read.

  ## What changed

  **`reference#owner`** (`shiploop_reference.py`): a new `SECTIONS` entry carrying the model, and the recovery block now
  says to read `#rules` and `#owner` after a clear or compaction. `RUN/reference.md` grows about 700 B and is reachable
  through the command every packet already prints.

  **The card** (`SKILL.md`): the 14,606 B `## Follow the current packet` section becomes 2,143 B of binding summary plus the
  pointer, keeping the stopping rule intact. Card: **30,109 -> 17,645 B**; headroom against the 30,500 budget
  **383 -> 12,855 B**.

  **One dead function**: `shiploop_context_index.stages_named` had no caller; removed with its now-unused `Iterable` import.

  **One deferred import**: `shiploop_trace._plan` read `navigator.graph`, a three-line wrapper that only returns
  `shiploop_prompts.PRELUDE/INNER/OUTER`. It now reads those directly, so that call no longer needs the navigator module.

  ## What was tried and rejected

  **Printing the rules once and pointing at `reference#rules` after.** Measured 294 B saved per packet (6,174 B over the
  archived run's 21 later packets), and it would have brought `test-spec` back under the 16,000 B print limit.

  It does not hold up:

  - `test/shiploop_e2e/packet_obligations.json` row `rules` records **six anchors** that must appear in a producer
    packet's printed text, with `surface: "head"`. Compressing the wording to keep all six cut the saving to **79 B**;
    dropping any of them broke the ledger, `shiploop-stage-spec`'s stuck-rule count, and `shiploop-run-review`'s recovery
    predicate, which requires the unattended sentence verbatim.
  - A 79 B saving against a 45 B margin means the next rule added silently pushes `test-spec` back over the limit, with
    nothing to notice it. That is a worse outcome than leaving the rules repeated.

  So the rules stay as they are. The repetition is real (11.7 KB per run) but it is not redundancy: every packet must
  carry all six obligations, and the tests that say so are correct.

  ## What this does not do

  It does not reduce the 17 of 31 packets that exceed the print limit, and it does not finish the import coupling — the
  remaining deferred imports need `validate`, `_validate_current_state` and `lint_view` out of navigator, which is a
  larger refactor than this change should carry.

## 2026-11-04

### skill-craft 2.33.0

- Skills: shiploop 1.31.0

### shiploop 1.31.0

- # Archive every Improve review pass, not only the terminal one

  ## What was wrong

  An Improve import archives the review files its receipt names. The receipt names the
  *trivial streak* the loop ended on, and a converging review ends on the pass that found
  nothing. Measured over the saved corpus (`test/shiploop_e2e/LEARNINGS.md`, 2026-11-04):

  | | count |
  | --- | --- |
  | Improve children with review notes | 1,854 |
  | multi-pass | 601 |
  | **edited at a non-final pass** | **447 (74%)** |

  So in three quarters of multi-pass reviews the archived prose reads `Changed: none`
  while the earlier passes had rewritten the artifact. `passes.md` records *that* those
  passes edited (label, lines, seconds) but not *what* they found, and `review-<n>.md`
  lives in the worktree, which is not kept.

  This misled a reader of saved runs five separate times in one session: each time the
  terminal review said "no changes", and each time the earlier passes had made material
  edits — `spec` finding malformed API boundaries, `test-strategy` finding a browser
  verification route that did not exist, `step-plan-affaf60f` editing on passes 1, 2 and 3
  of 4. An audit trail that preserves the finish line and discards the work is worse than
  none, because it reads as evidence of idleness.

  ## What changed

  `_review_pass_archives` copies every `review-<n>.md` and its `pass-<n>.json` record
  the child left into `improve/<action>/reviews/` at import. The receipt's own numbered
  evidence copies keep their existing names and contents, so nothing already recorded
  moves. Cost is small: non-final passes add a median of 2,632 bytes per multi-pass child
  (mean 4,168) across the 601 measured children.

  `metrics.improve_reviews` then reads those files when the worktree is gone. It prefers
  the worktree and falls back only when the worktree holds no notes, because every figure
  measured so far came from the worktree and a fallback that outweighed it would move the
  numbers rather than extend them. Two tests hold that line: one deletes the worktree and
  requires the same counts from the archive, the other keeps both sources and requires the
  worktree's numbers to win.

  The `pass-<n>.json` copy matters for the same reason as the prose. Without it a fallback
  reader sees review text with no record beside it and reports `edited` as "not recorded" —
  a silent zero of exactly the kind the earlier measurements had to correct.

  ## What this does not do

  It does not change the receipt contract, the convergence gate, or what counts as
  satisfied. It archives what the run already produced and reads what it archived; it
  proves nothing new about whether a review was genuine. Runs saved before this change
  keep the old behaviour and still report their reviews as missing when the worktree is
  gone.

### skill-craft 2.32.7

- Skills: shiploop 1.30.8

### shiploop 1.30.8

- The status line's trailing `Goal:` field is documented with its measured cost: it rides on every non-milestone packet and
  grew each journalled printed head by ` · Goal: ` plus the goal's length (99 characters on the reference case). `test-spec`
  at the short run-directory fixture is now 45 characters over the print limit, so it prints a head instead of whole; its
  head still carries the stage duties, result template and references, which a test now asserts directly.

## 2026-11-03

### skill-craft 2.32.6

- Skills: shiploop 1.30.7

### shiploop 1.30.7

- The status line's documented shape now includes the trailing `Goal:` field everywhere it is specified: the entry
  card, the navigator reference's inline spec, and the worked example in the status-display reference. The field names
  the run's own request so a packet between milestones still says what the run is for; the owner does not paste the
  line.

### skill-craft 2.32.5

- Skills: shiploop 1.30.6

### shiploop 1.30.6

- The entry card no longer asks the model to paste a status line. Measured over 116 recorded runs, no run ever did
  (0 of 116): the status line reaches the user from the packet and the host status hook, or from the next narrative, so
  asking for ~17 pastes per run was an instruction nobody could follow. The card now says to show the narrative at a
  milestone as its first line says, leave the status line to the host hook, and compose no progress sentence of its own;
  the detail moved to the status-display reference, which also now states the narrowed milestone set so it matches the
  code again.

### skill-craft 2.32.4

- Skills: shiploop 1.30.5

### shiploop 1.30.5

- The run narrative is shown at the boundaries a person looks for, not at every stage. The packet prints the full
  narrative when the last accepted stage is `prepare` (preparation complete), a work item's `carry-forward` (the queue
  moved), `product-acceptance`, `release` or `handoff`, and at the start of a run; every other stage carries the one-line
  status instead, which now ends with the run's own goal (`· Goal: <goal>`) so a packet between boundaries still names
  what the run is for. Measured over 102 saved runs, the earlier rule asked for the narrative at 20 of 23 stages and the
  model showed it at 61% of 2,111 emissions (median 70% a run, 5 runs at zero); a one-item run now asks 6 times instead
  of 21 (a three-item run 8 instead of 29): 71-73% fewer across one to five items.

  The card now says to relay a packet's progress block and never compose one: it previously said both "tell the user at
  most one line per completed step" and "briefly report the milestone", which the status-display reference contradicts
  ("the model writes neither"). Compose-instead-of-relay is the behaviour that produced 61% narrative compliance.

### skill-craft 2.32.3

- Skills: shiploop 1.30.4

### shiploop 1.30.4

- The run trace (`RUN/trace.jsonl`) and the Skill-call record (`RUN/skill-calls.jsonl`) are written as pure ASCII JSON lines
  through one shared writer, and read by one shared reader that ends lines at `\n` only. A refusal, hook text or Skill
  argument holding U+2028, U+2029 or U+0085 is no longer dropped by `shiploop trace`, and one holding a lone surrogate (an
  undecodable file name) no longer loses its whole row. A command interrupted (exit 130) or crashed (exit 1) before it
  answered is now traced with `crashed` and its reason instead of as a silent exit-2 refusal, so the trace, its page and the
  refusal counts no longer count it as one. The Improve gate's "not enforced" line is shown but no longer counted as a Skill
  call. The trace's field contract is documented in the status-display reference.

## 2026-11-01

### skill-craft 2.32.2

- Skills: shiploop 1.30.3

### shiploop 1.30.3

- The `init` refusal in an empty folder that is not a Git repository now points at a recovery that works. The `workspace start` command it prints repeats the options the refused `init` carried (`--improve-skill`, `--delivery-contract`, `--delegation`, `--lint`, `--backchain-passes`, `--planning-review`), so following it does not drop what was asked for. A folder that holds any entry, even an empty `.shiploop` made beforehand, is no longer refused: `workspace start` bootstraps only a folder with no entry at all, so for such a folder the printed command failed. Git's "not a git repository" diagnostic is now read under a neutral locale, so a translated message cannot let the wrong start through. `workspace start` also takes `--bound-plan`, the one `init` option it lacked, and the printed command carries it; a path that starts with a dash (`--improve-skill=-card/SKILL.md`) now reaches the run intact instead of failing after the folder had been prepared.

### skill-craft 2.32.1

- Skills: shiploop 1.30.2

### shiploop 1.30.2

- The follow-on request ShipLoop writes no longer doubles a closing period or leaves a sentence without one: a statement or a
  needs text that the model ended with a period, a question mark or an exclamation mark keeps it, and one without gets a
  period, so the request a person starts reads as plain sentences.

### skill-craft 2.32.0

- Skills: backchain 0.7.0, shiploop 1.30.1

### backchain 0.7.0

- Backchain ships its own command line, `scripts/backchain.py` (standard library, Python 3.9+), so a planning run no
  longer writes its own bookkeeping code:

  - `check` gives the structural verdict (the seven invariants) and completion of a plan, `package` writes it with
    recomputed `parallel_groups`, and `export` writes the Plan Dispatcher execution graph of a complete plan. Native
    plans no longer need the Backchain development checkout to be validated, packaged or handed to Plan Dispatcher.
  - `prepare`, `freeze`, `record`, `verify` and `finish` keep a planning run's records: `freeze` writes the whole
    Until Loop contract (gate, every bound resource, frozen exit checks) for Until Loop's parent-written-contract
    route; `record` runs inside each loop callback, saves the review cycle and writes the report that callback submits
    (a cycle whose plan changed is never trivial, an assessment names the candidate it reviewed and what it checked,
    and a callback that submitted any other report is found); `verify` is the contract's evidence check and refuses
    any change to the frozen inputs, contract or resolved resources; `finish` accepts only the run's own terminal
    Until Loop packet and writes `{plan, convergence}`, or `{plan, review}` for a caller packet with `--review FILE`,
    a review of the final candidate.
  - Inherited steps keep their IDs and input edges, checked mechanically, and a caller's `edit_bounds` are enforced
    (edge keys `consumer<-supplier`, `null` for an `initial_state` input; an edge gains inputs only with
    `allow_new_edges`); an edge or step the run itself generated may be removed by a later review.
- A fresh request is planned by direct synthesis (`prompts/direct.v1.md`, 8.8 KB) and its dependency review, and goes
  to the elaborator only when that review changes the graph; the elaborator is the compact version (17 KB, was 51 KB)
  with the same placeholders, five-lens back-check, need resolution and preservation rules. Both are the prompts the
  2026-10-16 study measured. `prompts/generator.v1.md` stays for the development checkout's one-shot pipeline.
- The skill card is the native procedure only: five steps on `scripts/backchain.py` (prepare, plan, freeze, loop,
  finish), the plan contract and the invariants. The development checkout's harness material moved to
  `references/harness.md`. A fresh request's runs read about 39 % fewer bytes in full (232 KB to 141 KB): the Until
  Loop runtime document is no longer required reading, and lens cards are read on demand (`backchain.py lenses
  T07 T35`). The install text names the `skill-craft` plugin.

  By default a Backchain review loop now completes at its first trivial review (`required_trivial_reviews: 1`); a
  cycle that repaired anything is non-trivial, so a fresh review always follows a repair. `Backchain passes: one`
  still runs one review/fix/check cycle, and the new `Backchain passes: converge` keeps two consecutive trivial
  reviews. A review may remove an edge or step its own run generated when it finds it unjustified; inherited content
  stays.

### shiploop 1.30.1

- In a `--backchain-passes converge` run, the plan packet and the repair/revise route print the `Backchain passes:
  converge` marker line, so the Backchain child keeps its two-review gate now that Backchain's own default is the
  first trivial review. Packets of `one` (the default) and `none` runs are unchanged.

### skill-craft 2.31.0

- Skills: shiploop 1.30.0

### shiploop 1.30.0

- `init`, the direct entry, now refuses to start a run in an empty folder that is not a Git repository and prints the `workspace start` command to run instead: `workspace start` makes the folder a repository, works in a separate worktree and returns the finished work to the folder, which `init` does not. A user who explicitly asked for an in-place or non-Git run passes the new `--in-place`, which the refusal names and `--help` does not. A folder with any content, a Git repository, a folder inside one, an existing run, and every other refusal `init` already had are unchanged. The navigator reference and the consumer-delivery reference now state the same rule: `workspace start` is the entry for new work, and `init` only for an in-place or non-Git run the user explicitly asked for.
- A later pass keeps the permanent files permanent. The packet of each stage that wrote the stray headings of the saved ticket runs (discovery, test-strategy, prepare, carry-forward, system-test-author, release-plan, release-verify, operations) now says where its facts go: standing facts under the named sections of `environment.md` and `architecture.md`, and the stage's own report in its result, never as a new `##` heading, a date or "this run" wording in the file; `operations`, which already wrote `environment.md`, is declared a writer of it. The duties that asked for a report (prepare, carry-forward, release-plan, release-verify, operations, system-test-author) now send it to `summary`, and release-plan keeps one standing release section, updated in place. The spec duty asks for a basis that stays true in later runs (never "current request") and a title for the product. After any accepted stage that changed the home, ShipLoop prints a counted `ShipLoop placement notice:` line when the edit filed a new decision or requirement under `## Superseded` or `## Retired`, or added a level-2 heading to `environment.md` or `architecture.md` that matches no named section or repeats one. It is a notice, never a refusal, and its prefix leaves the section notice's counts as they were.
- The Salesforce platform guide gains a `CLI login` section: the CLI's login key lives in the macOS keychain, so in any
  other HOME (an isolated profile, a sandbox, CI) an org command hangs on a modal "Keychain Not Found" dialog; such a HOME
  sets `SF_USE_GENERIC_UNIX_KEYCHAIN=true` and the command fails at once instead. The HOME that holds the login never sets it.

### skill-craft 2.30.0

- Skills: shiploop 1.29.0

### shiploop 1.29.0

- The handoff lists what the run leaves for a later run in a new result key, `follow_on`: one entry for each leftover,
  classified once (gap, decision, person, capability, extension, debt, note), each citing a record the run holds (an
  unverified row, an assumption, the release-verify lessons, a stage's result or a commit). ShipLoop refuses only
  mechanical faults: a missing list, an incomplete entry, a class outside the vocabulary, a placeholder left in, a source
  the run does not hold, a gap that names no request sentence. A gap or a decision makes the script write
  `follow-on-request.md` in the run folder and print the command that starts a follow-on run from it, in the done packet
  and in the report's new Follow-on section. ShipLoop starts nothing and never blocks `done` for what an entry says. A run
  saved without the list still loads.

### skill-craft 2.29.0

- Skills: shiploop 1.28.0

### shiploop 1.28.0

- Step-plan now refuses a plan in which an executed criterion that a focused command names has no focused test ID of its
  own. Test-spec writes one case per focused ID, and each case names one criterion, so such a plan left a criterion
  without a case. In the saved runs of 2026-10-25 to 11-01, 24 of 175 step plans did this: 9 came back from test-spec as a
  send-back, and 15 folded the criterion into another criterion's case. The refusal names the criteria and the IDs listed.
  The step-plan result template now lists one ID per criterion its focused row names; with an open item due at the item,
  it had shown three criteria and two IDs. The duty asks for an ID for each executed criterion a focused command names
  (a searched criterion gets none: test-spec writes it no case), and the Checked-by line names the refusal.

### skill-craft 2.28.1

- Skills: shiploop-e2e-audit 0.7.16

### shiploop-e2e-audit 0.7.16

- Make improvement checkpoints record conclusions, unknowns and the next useful
  experiment. Calibrate behavioral checks before live comparisons and require
  review-boundary evidence before crediting a repair. Clarify how campaigns that
  publish between improvements use the existing one-iteration option.

### skill-craft 2.28.0

- Skills: shiploop 1.27.0

### shiploop 1.27.0

- Intake looks up the names, skills, commands, products and community phrases in a request before it guesses or asks a
  person. The key-question catalog gains K12 (terms and references: what each means here and where that was settled),
  and a sentence orders the lookup: the skills and commands the host lists, then the repository and its documents, then a
  search (`research`); when nothing settles a term, the best reading and how sure the run is become the `default`, and
  `person` is for two readings that lead to different work. On three new requests the share of the request's items
  answered right rose from 0.52 to 0.67 (exact one-sided p 0.008, ahead in every request) for 8% more output tokens on
  Codex Terra 6.1 xhigh. The ledger's shape check now names K1-K12, so an intake ledger that stops at K11 is refused and
  corrected in the same callback.

### skill-craft 2.27.4

- Skills: shiploop 1.26.4

### shiploop 1.26.4

- Step-plan's proof-order refusal now also refuses a step whose Proof is a plain suite command, such as `npm test`, when
  one of its executed criteria is confirmed by a test file the item base does not have and no earlier step declares. That
  Proof runs only the tests that already exist, so it cannot confirm the criterion when implement reports done. The
  refusal asks for a Proof that runs the step's behaviour directly. Proofs that name a script or run inline code are not
  affected.

### skill-craft 2.27.3

- Skills: shiploop 1.26.3

### shiploop 1.26.3

- The card's start section now says when the direct entry (`init`) applies: only when the user explicitly asks for an in-place or non-Git run, and naming the current directory is not such a request, because `workspace start` returns the finished work there. A session that starts in an empty directory and is asked to build "in the current directory" read the old sentence as permission to work in place and began with `init` (no Git repository, nothing committed). In a 40-session check on Codex Terra at xhigh with such a request, the published card began with `init` in 17 sessions and this wording in none; a request without that wording, and an existing Git repository, began with `workspace start` on every card tried (60 of 60).

### skill-craft 2.27.2

- Skills: shiploop 1.26.2

### shiploop 1.26.2

- ShipLoop now declares and checks its Python floor (3.9, with `git` on PATH). On an older Python the CLI exits 2 with one line naming the requirement, where it used to fail with a bare traceback. The plugin's hook entries no longer print an error on every tool call when `python3` is missing or too old: they do nothing and exit 0.

## 2026-10-31

### skill-craft 2.27.1

- Skills: shiploop 1.26.1

### shiploop 1.26.1

- At system-test, the check that sends a run back when its default suite shows a host-dependent case no longer runs or reads a regression command that tests a hosted runtime (a command a platform card lists under Remote tests, or one aimed at a target that keeps state). That runtime is the project's own default, so the host-dependent mark on its cases is true and was only costing a send-back loop. A regression command that runs locally is still checked for the marked cases, so an optional host tool in the default suite is still refused.

### skill-craft 2.27.0

- Skills: shiploop 1.26.0

### shiploop 1.26.0

- A plan's open assumption due at a work item can now be settled by an executed criterion of that item's step plan (its test runs after the build), not only by an expectation checked on the unchanged code; the template offers the criterion route, and the refusal names both. An assumption about what the item will build, such as its speed, no longer forces a check against code that cannot answer it.

### skill-craft 2.26.2

- Skills: shiploop 1.25.1

### shiploop 1.25.1

- `shiploop check` now runs the same result-shape check `complete` runs, so a check's yes is no longer followed by a
  refusal at complete (for example a step-plan check row with an empty `criteria` list). An empty `red_na` or
  `retired_tests` list is accepted as the field left out, and a step's spec line may end in `.` or `;` after its
  `(W<n>/S<n>)` mark.
- Once every path of the return plan is decided, the rollback recipe names the kept paths itself instead of a literal
  `<kept paths>`. `workspace review-return` prints that filled recipe, and release-check compares it with the procedure in
  KNOWLEDGE/environment.md.
- Stage prompts say what their gates do:
  - the step-plan template's check row no longer names a criterion (a lint or build command confirms no behaviour);
  - an expectation's `from` is used only to settle an open item due at the item, and the template adds that row only
    when one is due;
  - the test packet's mutation line describes the per-survivor rule;
  - release, release-verify and handoff print the restate-`unverified` rule in the head;
  - test-strategy declares test IDs as the runner prints them (`test_TC_1_output` does not show `TC_1`);
  - intake cites sentences as RUN/request.md numbers them, ranges allowed and nothing copied, and a cut request points
    at RUN/request.md;
  - product-acceptance names ShipLoop's own worktree return in `summary` rather than `unverified`, and prints the
    one-line optional Backchain audit instead of the route paragraph.

### skill-craft 2.26.1

- Skills: shiploop-e2e-audit 0.7.15

### shiploop-e2e-audit 0.7.15

- Require verbose learning commits after every completed E2E run or bounded
  experiment, including failed, interrupted, rejected and undecided attempts.
  Restore the accepted baseline and retain an empty learning commit when no
  change qualifies, preserving original commits and raw failure evidence.
  Record reproducible scenarios, measurements, unknowns and full influential
  hashes with their specific contribution. Search recent and older Git history
  and read relevant full messages before planning the next trial or change.

### skill-craft 2.26.0

- Skills: shiploop 1.25.0

### shiploop 1.25.0

- The intake packet's Checked-by line now names the check ShipLoop already ran there: a summary that leaves a sentence of
  the request uncited (each S<n> of RUN/request.md) is refused. The model met that rule only as a refusal before.
- Intake asks the key questions about the request through a category catalog (K1 outcome and consumer to K11 risks) and
  records them in its result: `question_categories` (each of K1-K11, applies or not with a reason) and `questions` (id,
  category, question, what it changes, route, default, what it blocks). On Codex Terra 6.1 the shipped intake raised 49%
  of the decisions a vague request leaves open (51% at xhigh effort); with the ledger it raised 91% (98% at xhigh). The
  gain reaches the spec (spec carried 0.90 of those decisions against 0.78). The template asks for both fields; ShipLoop
  checks their shape when present, keeps them in the stored intake result for the stages after it, and refuses them at
  another stage.
- Step-plan now refuses a step whose Proof cannot pass when that step's implement reports done: a Proof that runs a test
  file the item base lacks and no earlier step declares (implement writes no tests, and the step's test stage writes them
  only after its implement), or one that reads a file the base lacks which only a later step declares. Before, this fault
  was found only after a whole implement Until Loop, as a send-back to step-plan: 9 of the 12 implement send-backs in the
  saved runs of 2026-10-03 to 10-31 (8 on Codex Terra 6.1 xhigh). The step-plan Checked-by line names it.

### skill-craft 2.25.2

- Skills: shiploop-e2e-audit 0.7.14

### shiploop-e2e-audit 0.7.14

- Make ShipLoop improvement the explicit E2E mission. Add planning/implementation,
  skill-script-prompt, stage/gate, quality and efficiency critique questions mapped
  to existing review dimensions. Guide authorised campaigns through grouped
  hypotheses, focused experiments, measured qualification, deliberate repeatable
  case coverage and verified test-owned cleanup. Distinguish scoped convergence
  from blocked work, missing evidence and budget stops without adding a schema,
  runtime controller or model/default changes.

## 2026-10-30

### skill-craft 2.25.1

- Skills: shiploop 1.24.1

### shiploop 1.24.1

- The Apps Script card's Testing section now says what ShipLoop does with a deployed target. The mutation check leaves those commands out and records why only when every focused command is left out; when local commands remain, a mutant that no local test kills is recorded instead of refused, and each survivor needs a disposition. The target applies to a whole command, so deployed and local tests belong in separate commands. A step that changes deployed code names its deployed-result command in its Proof only, because expectations are checked on the item's base before the step. The section had told the plan to put that command in a Proof or an expectation, and had said the mutation check always records why. No script changed.
- Missing or rejected required acknowledgement of a valid current completion
  operation keeps the action unfinished, including at an unchanged-progress host
  stop. The hook and driver repeat a short
  instruction derived from that action's receipt: continue partial work, preserve
  recorded passes, and submit the actual required report or stage callback. They
  never execute completion or restart commands. Recorded Improve reports and
  completed Improve receipts pass the existing read-only bridge validators before
  being offered for submission. A local, read-only saved-pass hint guard also
  withholds completion for `unresolved` with a `satisfied` exit, which the runtime
  already refuses; producer and bridge report acceptance rules stay unchanged.
  `unresolved` with an `unsatisfied` or `unknown` exit retains its exact saved report
  and `done` command without rerecording. When no valid
  operation can be derived (including
  stopped Improve, unreadable or mismatched receipts and invalid reports),
  completion is empty: the generic fallback names `next` and preserves existing
  no-progress exits, unfinished state and artifacts. This also covers a previously
  saved `unresolved`/`satisfied` report; it is never offered as ready to resubmit.
  Two host timeouts without progress retain the driver's stuck exit even with a
  valid pending completion and no deadline. Clean zero-exit premature stops can
  continue the same pending action. A fresh driver session first reads `next`
  once to recover the current action, artifacts and conditions, then continues
  only its remaining work and exact callback without restarting, reissuing or
  replaying it. Bound Cursor/OpenCode resumes keep the direct continuation, as do
  same-session Stop reasons, which offer `next` for lost context. Pauses, blocks,
  ownership, host limits and hook errors retain their existing handling.

### skill-craft 2.25.0

- Skills: shiploop 1.24.0

### shiploop 1.24.0

- The Apps Script platform card now has a Testing section that says how to test a deployed project, and the test-strategy, plan, prepare and step-plan packets point to it once the environment notes name the card. A test that calls the deployment never sees the checkout, so the section tells the plan to name the deployment as a test-strategy target that keeps state. ShipLoop then does not run those tests on the item's base, and the mutation check skips them and records why. A step that changes deployed code also names, in its Proof or in an expectation, one command that reads the deployed result. No script changed: a card the model reads gained one section.
- When ShipLoop records an item's document stage as not applicable (the item changed no file, or only files that are not code or tests), the result it writes now carries what every done document result carries: `assumptions: []` and a `knowledge` record that says each living file is unchanged, with the reason. Before, the result had neither, so the step review's hand-off gate refused it for a stage ShipLoop had already settled, and the model was sent to write a document result nobody needed. A live run hit this once. The step commit's "Knowledge home" section now reads "Unchanged: <reason>" for a left-out document.
- `shiploop view --serve` shows a run's progress, trace and report pages in a browser, read-only, on 127.0.0.1. The first packet of a run names the command in its `Progress view:` line, and the host gives it to the user once, beside the HTML file link. The progress page's policy tag is now closed, so a browser applies it and the colour-scheme tag after it.

## 2026-10-31

### skill-craft 2.24.3

- Skills: shiploop 1.23.3

### shiploop 1.23.3

- Internal change, no change to what a run does. The work ShipLoop's scripts do once a stage's gates have passed (the entry checks of the stage the run moves to, saving the state, the step, skill and knowledge commits, the step's iteration record) now lives in one function, `accept_effects`, which a producer's `complete`, an Improve import and the control commands call. Each does what it did before, in the same order. The function exists so a test harness can seed a run with those same effects instead of a copy of them. A hermetic test holds the seam and `complete` to the sequence they replaced: the same state, files and commits.

## 2026-10-30

### skill-craft 2.24.2

- Skills: shiploop 1.23.2

### shiploop 1.23.2

- The document stage's loop scope now lists the documentation files ShipLoop commits with the step (README and other Markdown, files under docs/, LICENSE, CHANGELOG), next to the step plan's paths and docs/shiploop/. It also says product documentation never goes in docs/shiploop/. The old scope allowed only the step plan's paths and docs/shiploop/, so a model that followed it left the README unchanged and wrote the product's API reference into ShipLoop's knowledge home.

## 2026-10-29

### skill-craft 2.24.1

- Skills: shiploop 1.23.1

### shiploop 1.23.1

- The ShipLoop README now opens with a developer guide: what ShipLoop is, install and invoke, a quick start, diagrams of the run, use cases, a stage-by-stage walk through a real run, options, troubleshooting and a FAQ. The maintainer design record follows it unchanged.

### skill-craft 2.24.0

- Skills: shiploop 1.23.0

### shiploop 1.23.0

- ShipLoop checks that the plan covers the request at plan time, and a step's tests follow that step. Each work item now carries an optional `follows` (the R-<n> it serves and the AD-<n> it follows), and a plan, or a carry-forward queue that replaces the future queue, is refused unless every primary requirement of the spec is in some work item's `follows` (widen the item that serves it or add one). The last test-spec is no longer refused for missing cases of requirements other steps own, so a step is tested for its own intention. The `suite_requirements` row of that last test-spec is retired, with its refusal.
- ShipLoop no longer refuses the model's own text for its length. A step's task, Proof and criteria, a work item's context, its open assumptions and concern rows, a step's notes, the test layers and a result headline were each refused past a size (3-5 refusals per run in the brownfield before-runs, each costing a rewrite). The gates accept any length. A packet still prints such a field whole within its print budget; past it the packet prints what fits and names `RUN/fields/<action>-<field>.md`, which ShipLoop writes before it prints and which holds the field as written. A headline stays one line and is cut for display only. A test now fails when a new size constant has no kind (print budget, display cut or guard) or a refusal states a limit.
- A deliverable with a user interface now gets a deliberately designed, polished one by default, stated as criteria a capture can show. The spec adds a non-functional requirement with a consistent visual system (spacing and type scales, a light and a dark theme), designed empty, loading and error states, a layout that works at a narrow and a wide width without horizontal overflow, visible focus states with WCAG AA contrast, motion only where it explains a change (honoring reduced motion) and one icon set. A step plan's Design basis names the ones its step meets, and the first UI step records the design system as an AD-<n>. A test-spec row for a UI criterion, and product acceptance, close it only on the rendered interface in both themes and at both widths. No stack or toolkit is named.

### skill-craft 2.23.0

- Skills: improve 0.7.3, shiploop 1.22.0, shiploop-e2e-audit 0.7.13, shiploop-run-review 0.5.0

### improve 0.7.3

- The ShipLoop route cases name send-back at the inner stages test-spec to document: ShipLoop's verify stage is retired.
- The ShipLoop ask-agent route no longer says chain precedence ends at producer completion: ShipLoop's implement stage
  runs one step at a time in a worker and binds no chain (design T section 9.1, 2c-1).

### shiploop 1.22.0

- The ask-agent route has the same step boundaries as the inline route (design T section 9.1, 2c-1; owner decision G1,
  2026-10-29: "Adopt (a2)").
  - ShipLoop issues one implement action per planned step on both routes. On the ask-agent route a fresh worker builds the
    step in the shared execution checkout; it makes no commit, runs no callback, starts no later step and leaves no
    delegate writing. The step is then tested, documented, reviewed and committed by ShipLoop before the next one starts.
    Before, one implement action built every step with a chain, and ShipLoop committed the item once at the end.
  - The step plan records no execution graph on either route, and no packet asks for one or for a chain.
  - A saved run from before it is refused with a reason (state version 11): an ask-agent run's single implement action
    would otherwise be read as the first step.
  - The item-level commit stage, the several-steps wording and the ask-agent branches of the step view, the test loop and
    the Improve hand-off are gone.
- ShipLoop's implementation chain is retired (design T section 9.1, 2c-2; owner decision G1, 2026-10-29: "Adopt (a2)").
  - The `shiploop chain` command, the chain's four modules (`shiploop_chain`, `_git`, `_handoff`, `_ledger`), the
    `chain_bindings` field of the run state, the completion guard that held `complete` until a chain finished, and the chain
    orientation blocks of the packets are gone. Every route builds one step per implement action (2c-1), so nothing binds a
    Plan Dispatcher graph to an implement action.
  - The chain's guides are gone: `chain-route.md`, `chain-navigation.md` and `parallel-chain.md`, and every link to them in
    the card, the README and the references. The step exit criteria are read in the stage Until Loops guide.
  - The progress view no longer shows a run's chain activity or bound graphs; it shows the accepted step plan's steps.
  - Plan Dispatcher and Ask-Agent stay as skills of their own. Old runs' chain ledgers, receipts and worktrees are kept on
    disk; ShipLoop no longer reads them, and a saved run from before this change is refused (state version 11).
- A step's commit survives a call that stops anywhere between Git's commit and the saved state (design T section 9.1,
  2c-0, Astra's finding 2).
  - The commit stage still writes its pending record before it commits. It now records the commit (the ledger row's
    `commit`, the `commits/<action>.txt` file) and drops `pending` in the same journaled save as the state that advances
    past the step. Before, it did that first, so a call killed after Git committed and before the state was saved left
    HEAD on the step's own commit with no pending record, and the retry refused it.
  - The call that enters the next step records the step's base after its save. A call killed between them left that step
    with no iteration record, and the commit stage skipped it. The next call of any command but `status` and `report`
    now records the base from HEAD, so the step is committed like the others.
- Each step's commit is the iteration's commit stage, and the step advances only once it lands (design T section 9.1,
  2b-4).
  - It runs in the call that accepts the step's last stage (document's complete, or its review's import), so it commits
    the tree those gates ran on, as one commit on the step's base. Inside a step nothing else commits.
  - When Git refuses the commit, the call is refused and nothing is saved. The change stays in the checkout, and the same
    callback, run again once the cause is fixed, commits it. Before, the step moved on uncommitted.
  - A pending record (`RUN/iterations/<item>.json`) is written before the commit. A call that stopped after Git committed
    is retried without a second commit, and a commit something else made inside the step is refused, naming
    `git reset --soft <base>`, which keeps the changes.
- Every lint result says how each changed file was covered, so a syntax check is never read as a lint (design T
  section 8.2a, F6).
  - A lint pass prints a `Lint coverage:` line right after its `Result:` line. It counts the files a linter covered
    and names the linters, then lists each other file with its coverage: syntax only (a parse, or a linter that was
    unavailable or timed out), not linted, or linted in part (another linter the repository configures did not run).
    Deleted files are left out.
  - The packet's lint digest keeps this line, though it still leaves the per-file Coverage section to the stored record.
    Both lint gate refusals (after an auto-fix, and on an unwaived finding) print it, and so does a pass that could not
    run ("Lint coverage: none").
  - With lint off, the implement, test and document packets say so: no linter and no lint gate run, so the step
    chooses and runs its own static checks.
- A test-spec case may name the mock it runs against, and the test stage builds those mocks first (design T sections
  8.2 and 8.5, F5).
  - A `test_cases` row may add `"mock": {"simulates": "...", "plays": "..."}`: what the mock stands in for, and the
    slow, failing or out-of-order behaviour it plays. Both are nonblank text; a mock of any other shape, or one still
    holding the shape's placeholders, is refused.
  - The test-spec duty says a case whose code calls a dependency (the network, the clock, randomness, storage, a child
    process, a browser API) names its mock. Every packet that quotes the cases prints it under its case.
  - The test duty opens with "Mocks first": build each named mock before its case's test, and give the mock a header
    that states what it stands in for and what it plays.
  - No new gate: one is added only if a live run shows cases skipping their mock.
- Each inline step is built, tested, documented and reviewed before the next step starts (design T section 8, a pilot).
  - Each step runs implement, test and document, then its Improve review; the next step's implement follows. Before,
    every step was implemented first and the item was tested and documented once.
  - The test stage builds out the step's part of the test spec. A case is due at the last step that lists its
    criterion. The focused command runs the cases due so far, earlier steps' included; a check runs from the last step
    its criteria are due at; the regression command runs at every step. RED applies only to the cases new at the step,
    against the step's base.
  - Rule `item` moves from implement to document: one review per step covers its code, its tests and its docs, and
    leaves its edits uncommitted. When it changed a file, ShipLoop reruns the step's focused command at import. A step
    that changed no file starts no review. This replaces the wide-item rule.
  - ShipLoop commits each step once its document stage and review are accepted. The next step's lint, mutation check,
    base check, document's left-out rule and review diff start from that commit. The item ends at carry-forward:
    verify is retired, and its checks run inside each step (see the verify-retired note).
  - Each step's iteration (number, base and commit) is recorded in `RUN/iterations/<item>.json`.
- The read-only planning-context collector (`shiploop_planning_context`) is removed: it existed to bind planning material into ShipLoop's
  implementation chain, which is retired, and nothing else read it. Its suites go with it (`shiploop-planning-context`,
  `shiploop-v4-consumers`).
- The README describes the lifecycle the code runs: each step is built, tested, documented, reviewed and committed before the
  next begins, and there is no `verify` stage (23 producers, 7 inner stages in 4 phases). It states the step's gates (lint on
  the lines changed, the proof, the base run on the step's base, graded tests, the commit stage and its retry), the ask-agent
  route as it stands, and a status section: the build order, what is accomplished, in progress and pending, with a small
  dependency picture.
- A step's spec write-back can no longer add a requirement. A marked line counted as inside an R-n entry even when the
  step's own edit had added that entry, so a step could add `R-2` and pass the gate. Now only an entry the committed
  spec holds takes a step's lines. A new requirement is refused as "outside an R-n entry the committed spec holds", and
  the refusal names send-back.
- Each step's tests are held to what the earlier steps proved (design T section 9.1 step 3).
  - A later step's base run holds only the IDs due at that step to failing. Before, an earlier step's case, which passes
    on the next step's base, was refused there as "passes on the base", and `red_na` could not name it, so a step after
    the first could not finish a test stage whose command spans steps.
  - Floors add up across steps: a step's test stage runs at least an earlier step's accepted count of the command plus
    the IDs newly due at this step. A new ID in `red_na` is not added, since its test may already be in that count.
  - A command whose IDs a step narrows is held to its `min_tests` only from the step at which all of them are due.
  - A test the step's document stage or its review adds is registered in the result's `added_tests` (`id`, `command`),
    and every later run of that command must show it. It is never held to failing on a base.
  - validate-existing's preparatory fix moves the base of the item's first step only. Before, from the second step on,
    the base run, the mutation check and red-check ran on the tree before the first step whenever the item had a
    preparatory fix.
  - The packets that reconcile an item (carry-forward, system-test-author) list every step's test and document
    results, not only the last step's. Open items, these lists and the not-covered hand-off read one per-step list of
    results (`planning_revision.step_actions`).
- A step after the first no longer fails its test stage because an earlier step's tests pass on its base. The base run
  checks RED only for the cases new at the step; an earlier step's cases are run and counted, not judged, and are recorded
  as `earlier_steps` in the base record. A focused command that holds only earlier steps' cases, with IDs or with only
  criteria, is counted too. Before this, a multi-step item with code was refused at its second step's test stage, and
  `red_na` could not exempt those tests.
  - `red_na` names only a test ID new at this step, and `retired_tests` refuses an ID a focused command still lists,
    an earlier step's included; both refusals say so. The packet's base rule says no test ID new at this step may pass
    and that an earlier step's IDs are not judged. After a send-back the redone plan's first step sees a committed case as
    new; the refusal names `red_na` for "a case a step committed before a send-back".
  - A step plan's refusal of a step that only changes test files now says the test stage writes the tests for the
    behaviour the steps build, true on both routes.
- Each step's document stage and its review are gated on their own edits (design T section 9.1, 2b-4b).
  - Document's done lints the lines document changed since it began, and reruns what those edits could affect: nothing
    after no edit, the step's check commands after a documentation edit, and every command the step's test stage ran
    after a code or test edit. A document result may carry `lint_waivers`.
  - The step review's import lints the lines the review changed before ShipLoop reruns the step's commands. A new,
    unwaived finding refuses the import.
  - Before, only verify linted and reran, once per item and against the last step's base, so an earlier step's review
    edits were never linted by a gate.
- Each step's document stage reflects on what the step showed (design T section 9.1, 2b-3, option C). There is no
  separate knowledge stage.
  - Document records in the knowledge home what the step showed:
    - a clarified requirement, or the files that now meet it, as a marked line in spec.md;
    - a decision implement did not record, as an `AD-<n>`;
    - a command, harness or platform fact, in environment.md.
  - Its result gains a required `knowledge` record: `spec`, `architecture` and `environment`, each with what the step
    changed in that living file or why nothing did. The step commit prints it as a Knowledge home section. Document's
    packet now names the step and its spec mark (`<item>/<step>`), and lists all three living files.
  - Document is an open-item stage. It records work found outside the item as an open item due at the item's
    carry-forward, and every step's open items stay listed until then.
  - The spec write-back gate runs at document's complete and again when the step's review is imported, so the step
    commit holds a tree a gate ran on. The step review's focus covers the knowledge edits.
  - The skill decision stays once per item, at carry-forward.
- Each stage of a step lists the skills meant for it (design T section 8.2c, F9).
  - A step plan's skill entry takes an optional `stages` list: implement, test, document or improve. Without one, a
    skill is implement's, as before.
  - The test and document packets print the step just built and their "Skills for this stage" line, and the step
    review's handoff prints "Skills for this review". Each names the skill's use and locator, or says none is listed
    and points at KNOWLEDGE/environment.md `## Skills`.
  - The test stage uses each skill its packet lists; it still never assumes an unlisted skill or MCP is available.
  - Lint records say "changed since the base" instead of "this item changed", since each gate measures from its own
    base. An inline step's lint refusal says "on lines this step changed".
- Each step runs graded tests instead of the whole regression every time (design T section 9.1 2d).
  - A step plan's regression command may carry `"minimum": true`. That minimum regression, a fast suite that shows
    nothing basic broke, runs at every step. An unmarked regression command, the full regression, runs only at the
    item's last step, so no earlier step runs an exhaustive regression.
  - A plan of two or more steps with test commands marks one regression command minimum, or gives `minimum_na` with the
    reason it has none. The refusal names both routes.
  - Each step's test stage runs its own cases in detail, every earlier step's cases and the minimum regression. A step
    before the last that owes nothing runs no command, and its packet says why.
  - The test packet names the full regression it leaves to the last step, and asks where each new test belongs: a new
    suite, the minimum suite or the full suites. It says that an MCP server or skill may test the new code in more
    detail, beside the unit and mock tests, once the model has checked this host offers it.
- The `verify` stage is retired (design T section 9.1, 2b-4). Each work item now runs 7 inner stages: step-plan,
  test-spec, validate-existing, then implement, test and document once per step, then carry-forward.
  - Verify's gates run inside each step: document's done lints its own lines and reruns what its edits could affect,
    and the step review's import lints the review's lines and reruns the step's commands.
  - Verify's entry-point trace, where every finding it made came from, is each step review's: one valid, one boundary
    and one invalid input per new or changed public entry point. The test stage writes those three cases.
  - Later-phase checks are document's open items, due at the stage that makes them.
  - Verify's item commit is gone: each step's commit stage commits the step. On the ask-agent route the item is
    committed whole when its document stage and review are accepted, and Git refusing that commit refuses the callback.
    The commit names the changed files it leaves.
  - Carry-forward follows the last step and reads the item's test and document results.
  - Removed with verify: the change inventory, the advisory lint pass at its entry, its Code craft rubric file
    (`RUN/quality/`) and its single trivial-review loop. Send-back is accepted from test-spec through document.
  - A step's review commits nothing: its handoff no longer prints the improve-commit command or the commit-message rules
    (it told the review to commit since 2b-2, against its own focus), and `improve-commit` refuses at a step review,
    naming improve-pass.

### shiploop-e2e-audit 0.7.13

- The Grok adapter no longer credits the retired `chain` verb as a direct ShipLoop command: its allowlist matches the verbs
  the current `shiploop --help` lists (ShipLoop's implementation chain is retired, design T 2c-2).
- The mock DAG replay's literal schedule parks each step's document stage for Improve instead of its implement stage,
  following ShipLoop's per-step iteration (each step is reviewed after its document stage).
- The mock DAG replay walks ShipLoop's 23 stages: verify is retired, and an item's carry-forward follows its last document stage.
  The behaviour capture keeps verify among its stage names only for captures of runs recorded before it retired.

### shiploop-run-review 0.5.0

- A run on the ask-agent route saved at ShipLoop state version 11 or later pairs its steps with its visits as an inline run
  does: ShipLoop now issues one implement packet per step on that route too. A run saved before it (state version 10 or
  earlier) keeps its reading, with the reason that no visit is tied to a step.
- The stage catalog follows ShipLoop's per-step iteration: rule `item` is on document, so the document card says one
  Improve child reviews each step's code, tests and docs after that stage, before ShipLoop commits the step, and the
  implement card no longer claims a review. The wide-item wording is gone.
- Runs of ShipLoop's 7-stage inner loop (no verify stage, state version 10) read as stage model v6, with 7 phases and the
  engine's current catalog. Saved 8-stage runs (state versions 5 to 9, or a verify visit) still read as v5 from the frozen
  `defaults/stages-v5.json` catalog, phases and phase texts, and 17-stage runs as v4.
  A v6 run is read per step: each visit of a step names it (`step`), each work item's steps carry their `number`, `visits`
  and the `commit` ShipLoop recorded in RUN/iterations/<item>.json, and the stage cards and visits table group the visits
  under one header per step ("Step S1 · implement → test → document → review · commit 1a2b3c4").

### skill-craft 2.22.1

- Skills: shiploop 1.21.1, shiploop-e2e-audit 0.7.12

### shiploop 1.21.1

- A session that cannot read the process table no longer takes over a live session's run.
  - When `ps` is missing, times out or is hidden by a sandbox, the keepalive treated every recorded owner as gone and let a
    second session claim the run at once, so two sessions could drive one run. An unreadable table now counts as unknown,
    and only the 30-minute rule frees the claim.
  - The owner's own hook in that situation keeps the process it recorded instead of overwriting it with none.
- A session end the host reports is now recorded in the run's `trace.jsonl`, so a run shows that the host's session-end hook
  freed it.
  - The hook writes a `hook` row (`hook=session-end`, `decision=release`, `released`, and the host's `reason`).
    `released` is true when that session's claim on the run was removed, and false when the stop hook had already released
    it (a normal exit) or another session owns the run. `shiploop trace` prints it like any hook row.
  - `release_owner` returns whether it removed a claim.

### shiploop-e2e-audit 0.7.12

- The Grok adapter's list of direct ShipLoop subcommands now includes `check`, the verb that replaced `complete --check-only` in ShipLoop 1.21.0. Before, a Grok-hosted E2E run could not credit or run `shiploop check`, and `test_direct_subcommand_allowlist_matches_the_current_shiploop_cli` failed in CI's full tier (the 1.21.0 release commit, job `full / e2e-apparatus`).

### skill-craft 2.22.0

- Skills: shiploop 1.21.0

### shiploop 1.21.0

- A living file's `R-<n>` or `AD-<n>` entry now starts at the ID's first heading or list item. A summary table row or an
  overview sentence that begins with the same ID earlier in the file no longer stands for it. The first start of any form
  still counts when the ID has no heading or list-item start.
  - Before, "AD-4 and AD-10 appear under Superseded." in an overview shadowed `### AD-4 …`, so a superseded decision read
    as current. A row such as `| R-1 | … |` above `### R-1 …` did the same to the requirement.
  - In 1,204 knowledge files from past E2E runs, 27 of 5,369 entries move, each from such a line to its heading. No ID
    appears or disappears, and no retired flag changes.
- An Improve handoff prints the exact lint command for the action it reviews, so a reviewer's `shiploop lint` runs
  instead of being refused.
  - While an Improve stage runs, `shiploop lint` lints the reviewed action and accepts only that action's ID. Every
    other command in the Improve files names the Improve stage's own ID, and the handoff printed no lint command, so
    reviewers used the Improve ID and were refused ("<Improve ID> is not the current action").
  - When the run lints, each handoff's Commit section now ends with "Lint after your last edit (report-only; its --action
    is the reviewed <stage> action, not this Improve stage): <command>", as producer packets print theirs. The implement
    review's focus points to it. `shiploop lint` is unchanged: it still refuses the Improve stage's own ID.
  - Why: in two DeepSeek flash brownfield E2E runs on 2026-10-28, all 7 lint refusals were this one, at implement (4),
    carry-forward, system-test-author and release-plan reviews.
- When the host ends a session (a `/clear`, an exit), the run that session owned is released at once, so the next
  session drives it without waiting 30 minutes.
  - The keepalive registers a session-end hook on every plugin host: Claude Code, Codex and Grok run `SessionEnd`, and
    Cursor runs `sessionEnd`. `shiploop-hook install` writes the same entry. The hook drops the session's binding and
    releases the run only when that session owns it; a subagent's or another session's end changes nothing.
  - A killed session sends no session end; the 1.20.0 process check covers that case.
- `shiploop check` asks whether ShipLoop would accept the current result now, and `complete` takes its yes.
  - The check and `complete` run one evaluator, so they give the same answer on the same inputs. Before, a dry run held
    the test stage's candidate to no floor and `complete` then refused it below the base run's count; and a dry run
    skipped the inner stage's allowed outcomes, so `complete` refused an outcome the dry run had passed.
  - The check records one answer in `RUN/checks/<action>.md`, yes or no with the reason, tied to the state revision,
    the package version, the loop contract, the result draft, the working tree, the item's base, the counted runs the
    floors read and the lint option. `complete` takes a yes whose key still matches: it runs no gate again, and writes
    the check's base, candidate, mutation and Proof records as its counted ones, each naming the check record. Any
    change since the check makes `complete` run every gate again.
  - The test stage's check now makes the real base run (`RUN/tests/<action>-base-check.md`, never counted), and holds
    its candidate run to the floor that run sets.
  - Why: the phases B and C plan (docs/shiploop-check-phases-bc-plan-2026-10-28.md, findings F15 and P9).

## 2026-10-28

### skill-craft 2.21.0

- Skills: shiploop 1.20.0

### shiploop 1.20.0

- A session can take over a ShipLoop run at once when the session that owned it is dead, instead of waiting 30 minutes.
  - When a session claims a run, the keepalive records the host session's process and its start time: the nearest
    ancestor of the hook that is not a shell or launcher, when it started at least 2 seconds before the hook.
  - Another session takes the run over as soon as that process is gone or its pid has been reused, for example after a
    crash or a killed terminal.
  - A live owner keeps the run however quiet it is (one long command sends no hook events) until 30 minutes pass, as
    before. Where no host process can be found, only the 30 minutes free a claim, and the owner's next hook looks again.
  - A session resumed in a new process updates its own record.

### skill-craft 2.20.0

- Skills: shiploop 1.19.0

### shiploop 1.19.0

- The base-run judge (`_judge_base`'s no-ids path) no longer calls a command
  "passes-on-base" when it exits 0 but its own output reports a failed test —
  the same wrapper-swallowed-exit masking that `judge()` was fixed against is
  now also closed here, so a genuinely discriminating test is correctly
  reported `red` instead of being told it does not detect the change.
- The keepalive stop hook asks for `shiploop next` again; the owed-report wording added in 1.18.0 is gone.
  - A refused stop says "run `next` and follow the packet it prints", as before 1.18.0. `next` reprints the step's
    packet, which carries its Until Loop commands and its callback.
  - `hook-status` no longer has `loop`, `callback` or `delegation`.
  - Kept from 1.18.0: each reported Until Loop iteration counts as progress (`progress` is `<revision>.<callback
    attempts>.<loop iteration>`), and running `next` re-binds the run without wiping the stop's memory.
  - Why: in the phase A E2E round on DeepSeek flash, both texts got the loop reported in 6 of 6 cleared steps with
    nothing redone, and the owed text took more commands. The round's two real early stops came where no loop was open,
    so the owed text would have printed the generic sentence anyway (test/shiploop_e2e/LEARNINGS.md, 2026-10-28).
- Test-strategy's `test_layers` and `targets` have one size bound again: their printed lines together (1,200
  characters). The per-field limits are gone: code 60, harness 80, reason 160, target 60, base_state_route 240.
  - The printed lines are what the step-plan head carries, and the combined bound already keeps them inside the host's
    output cut. A single long field is accepted while the lines fit.
  - Why: in the phase A E2E round the per-field limits refused 6 fields (for example a 61-character target and a
    293-character base_state_route). Each cost a rewrite and a resubmit, and none protected the head
    (test/shiploop_e2e/LEARNINGS.md, 2026-10-28).

### skill-craft 2.19.0

- Skills: shiploop 1.18.0

### shiploop 1.18.0

- `shiploop-drive` has no ceiling by default: it runs host sessions until the run is done, paused, blocked or halted, a
  host fails without advancing it, or two sessions in a row make no progress.
  - `--max-sessions` (default 20) is gone. Pass `--max-minutes N` for an optional wall-clock ceiling for the whole drive
    (exit 5 when reached); the last session's timeout is cut to the time left.
  - Owner, 2026-10-28: runs are meant to go on for a very long time, and a limit is added only when the owner asks.
- The keepalive stop hook now asks for the report the run is owed, and its "no progress" release works as documented.
  - While the step's Until Loop is active, a refused stop names its next iteration report (the receipt's read-only
    `next_argv`) and says to report finished work, or report it unresolved with the gap. Once a stage's loop has ended,
    it names the step's exact `complete` callback. Otherwise, and always under `delegation: ask-agent`, it keeps
    "run `next`". Every reason also names `next` for a model that lost context.
  - Each reported iteration of a stage's Until Loop now counts as progress, as an Improve review's pass already did, so a
    model that reports iterations is never released as idle.
  - Running `next` re-binds the run but no longer wipes the stop's memory. Before, the refusal's own advice reset the
    release, so a model that only ran `next` between stops was never let go (docs/shiploop-owed-outcome-evidence/
    rebind_repro.out).
  - `hook-status` adds `loop`, `callback` and `delegation`; its `progress` is `<revision>.<callback attempts>.<loop
    iteration>`. The unused binding key `last_block_rev` is gone.
  - No limit changed: background-task waits, the Grok continuation cap and `shiploop-drive` behave as before.
- The step exit criteria's stopping rule is a criterion, not a count: a step reports send-back when the same check
  still fails in the same way after a genuine fix, and the fix taught nothing new about why. It replaces "the same check
  still fails after 7 genuine fix attempts".
  - The implement duty, implement's and each step's Until Loop Repeat condition, the chain step contract, the skill
    card, test-loop.md, parallel-chain.md and execution-planning.md say so; `shiploop_stage_spec.STUCK_FIX` holds the
    wording and `GENUINE_FIX_ATTEMPTS` is gone.
  - The E2E SPEC's S-10 carve-out is amended: no count remains. Owner, 2026-10-28, in line with their 2026-10-11 rule
    "I want the thing achieved, I don't care how many loops".
  - New end-to-end tests check what the model receives: the rule in the rendered implement packet and in the Until
    Loop's own instruction, and the stop hook naming a real loop's commands and the step's own callback.

## 2026-10-27

### skill-craft 2.18.0

- Skills: shiploop 1.17.0, shiploop-run-review 0.4.2

### shiploop 1.17.0

- A wide work item keeps its Improve review after each step. An item is wide when its steps work on separate paths:
  joining every two steps that share a declared path (a step with none takes the item's) leaves more than one group.
  - Each step of a wide item that changed a file is reviewed over its own change, with the one-step hand-off.
  - A step whose own change is empty gets no review.
  - An item of one group keeps 2.17.0's single review after its last step, over the item's whole change.
  - This amends the owner's 2026-10-26 rule `item`. On Sonnet 5.5 battleship, one review of a three-part item (rules
    module, server, page) missed the three defects that its per-step baseline had fixed: a `GET //` crash, unvalidated
    options and a stale fire reply. Sonnet makes one finding pass per review, so the number of reviews sets its depth.
  - Every packet's Improve schedule sentence, the glossary (new row "wide item"), the README, navigator.md and
    improve-stages.md say so.

### shiploop-run-review 0.4.2

- The stage catalog's implement check says that a wide item, whose steps work on separate paths, has each changed step
  reviewed by its own Improve child, following ShipLoop's rule `item`.

### skill-craft 2.17.1

- Skills: shiploop 1.16.1

### shiploop 1.16.1

- TS1's wording is wider: at the last work item's test-spec, a `suite_requirements` row may name any recorded command
  whose own run observes the requirement (a test suite, a deploy or a check), not only one about the tests themselves.
  The refusal, the packet line and the glossary say so; what TS1 accepts is unchanged.

## 2026-10-26

### skill-craft 2.17.0

- Skills: improve 0.7.2, shiploop 1.16.0, shiploop-e2e-audit 0.7.11, shiploop-run-review 0.4.1

### improve 0.7.2

- The ShipLoop review inputs and route name step-plan as the only planning handoff that changes no product code, since
  ShipLoop no longer starts an Improve review after test-spec.

### shiploop 1.16.0

- Improve reviews implement once per work item instead of once per step, and test-spec has no Improve review.
  - **The item review.** It runs after the item's last accepted implement step, before its test stage, and covers the item's
    whole change. Its review base is the tree the item's first step began from, and its focus names the item's steps. So
    the tests the test stage writes next cover the review's fixes.
  - **A round that changed nothing is skipped.** A round of steps that changed no file (reissued steps after a send-back)
    still gets no review.
  - **Test-spec has no Improve review.** The test stage's own checks bind its cases: RED on the base, the candidate run and
    the mutation check.
  - **Why.** Over seven runs, step reviews found something in 11 of 40, and test-spec reviews made 2 real catches in 14. On
    DeepSeek battleship, 12 step reviews took 28 minutes for 3 real code fixes. The estimate there is 22 reviews down to
    11, about 31 minutes.
  - **Other changes.**
    - The planning review option now covers four stages.
    - The IMP-4 shadow record is gone: it measured a per-step trigger this rule replaces.
    - The test-spec re-review narrowing is gone with the review.
- Two judgement stages now end on a script check, not only on the model's word.
  - **Test-spec covers every primary requirement (TS1).** At the last work item's test-spec, ShipLoop refuses a
    primary requirement (spec `primary`) that no item's current test-spec case names. A requirement about the tests
    themselves ("the tests run with node --test") goes in the new `suite_requirements` field instead, as
    `{"requirement": "R-<n>", "command": "<a recorded test command>"}`: the suite's recorded run observes it.
    - A row is refused when its requirement has no current spec entry, or when no step plan records its command.
    - A run whose step plans record no test command (documentation only) is not asked.
    - The last item's test-spec packet lists each primary requirement with its cases so far.
    - The check runs after the hand-off gate, so a malformed case still gets its shape refusal first.
  - **Intake cites every request sentence (IN1).** A done intake whose summary leaves a sentence `S<n>` of
    `RUN/request.md` uncited is refused, naming each one. Until now it got a counted notice that never refused
    (`ShipLoop request notice`), and that notice is gone.

### shiploop-e2e-audit 0.7.11

- The mock replay's own declaration of ShipLoop's Improve checkpoints follows the item rule: test-spec has no review, and
  each item's last implement step parks one. The full route is 32 callbacks and the two-item route 41.

### shiploop-run-review 0.4.1

- The stage catalog's `improve` rule takes ShipLoop's new `item` value, one implement review per work item, in place of
  `step`. The Review page says so, and the catalog is regenerated: test-spec has no rule, and implement's rule is `item`.

### skill-craft 2.16.0

- Skills: shiploop 1.15.0, shiploop-e2e-audit 0.7.10

### shiploop 1.15.0

- New: the run's owner can leave a note on a running run with
  `shiploop note --run-dir RUN --text TEXT` (or `--file PATH`), and the model sees it at its next step.

  - Each note is its own file, `RUN/owner-notes/N<k>.md`. Writing one takes no run lock.
  - The next packet quotes every note no accepted step has delivered. A head with little room quotes what fits and names
    the rest by file; the plan head prints one line.
  - A callback run while a note the packet did not print in full is waiting is held once, with the note printed. The same
    callback then goes through.
  - A note is delivered only when the script accepts a step whose packet showed it, recorded in `state.md`
    `owner_notes`.
  - `shiploop trace` and `trace.html` show each note's state. The page builds the `note` command to copy. A held callback
    counts as held, not refused.

### shiploop-e2e-audit 0.7.10

- The Grok adapter accepts ShipLoop's new `note` verb as a direct command. The five host trace fixtures are re-pinned to
  the new adapter source, and their golden attribution expectations replay unchanged.

### skill-craft 2.15.0

- Skills: shiploop 1.14.0

### shiploop 1.14.0

- Improve reviews converge. Each pass records its size, `lines` (lines removed plus added in the tree and in the reviewed
  result), in `pass-<n>.json`, in `passes.md` and in the pass's printed facts. After three passes that each changed 1-10
  lines, `improve-pass` prints the trend. A further pass is recorded as non-trivial only when its review has the line
  `Later-stage defect: <stage>: <what would fail there without this change>`, naming the reviewed stage or a later one.
  Otherwise the pass is classified trivial, which ends the review. A pass of unknown size never starts the trend.
- Later stages restate the unverified list. The handoff, and any stage an `unverified` entry is due at, print the
  current list, pre-fill it in the result template, and must return it in their own `unverified`: drop an entry due there
  that the stage observed, move one it could not observe to a later stage, and copy every other entry unchanged (`[]` once
  none stays open). ShipLoop refuses a restatement that is missing, drops an entry due later, or keeps an entry due at the
  stage now ending. The report shows the latest list and what later stages settled. Before this, a settled outcome lived
  only in prose, so a reader could not tell "settled" from "not restated".

### skill-craft 2.14.0

- Skills: shiploop-run-review 0.4.0

### shiploop-run-review 0.4.0

- The static `run-review.html` links each visit to its action in the run's `flow.html` (`flow.html#action=<nav id>`), from
  the open visit card and from a Flow column in the visits table, when the run's folder has a `flow.html`. Seeded visits,
  which the flow viewer does not draw as rows, have no link; the shared page shows none.

## 2026-10-25

### skill-craft 2.13.2

- Skills: shiploop-e2e-audit 0.7.9

### shiploop-e2e-audit 0.7.9

- The host trace fixtures are re-pinned to the Grok adapter that knows `trace`; all five golden attribution expectations
  replay unchanged (`check_suite.py --suite mock` passes again).

### skill-craft 2.13.1

- Skills: shiploop 1.13.1, shiploop-e2e-audit 0.7.8

### shiploop 1.13.1

- The run trace records only navigator commands on a current run and the packets they print. `chain`, `lint`,
  `red-check` and `backchain-check` are not traced, so their read-only views, record-only checks and refusals leave the
  run directory exactly as it was (1.12.0 appended to `trace.jsonl` there).
- Run trace, after its first real host run: the request view now reads intake's sentence readings however the host words
  them (`S1: outcome = …`, `S1: Outcome: …`, `S2 (paraphrase): boundary - …`, `S1 maps to …`, as well as `S1 outcome: …`);
  before, 11 of 27 real intakes that cite every sentence read as "intake read 0 of N", and the terminal request view then
  hid intake's summary too. An intake summary that cites no sentence now stays in that view. `workspace start` is one
  command in the trace (it ran init, or next on a re-entry, and both were recorded); `trace --action` takes an id without
  its `nav-` prefix (the hex the digest prints); and the digest's totals say "1 packet", "1 reprint", "1 check failed",
  "of 1 sentence".

### shiploop-e2e-audit 0.7.8

- The Grok adapter's list of direct ShipLoop subcommands includes `trace`, the run-trace reader added in ShipLoop 1.12.0.

### skill-craft 2.13.0

- Skills: shiploop 1.13.0

### shiploop 1.13.0

- An Improve review's pass record counts an edit of the reviewed result, not only of the tree. A step plan's or a test
  spec's result lies outside the tree (`RUN/inbox/<action>.md`, then `<action>-final-result.md`), so a review that edited
  only its result read "tree changed: n".
  - Each `pass-<n>.json` records the result's fingerprint, `result_changed` and `edited`, beside the tree's `changed`.
  - `passes.md` shows the three columns.
  - A review that changed only the result must leave its own `checks.md`, written after its last edit of the result.
    ShipLoop's producer-check summary no longer replaces it.
  - The planning experiment exit no longer asks for "the two existing qualifying reviews": one trivial pass ends a
    review.
- Every mutant that survives the test stage's mutation check needs a test that kills it, or a disposition. Before, the
  check refused only when no mutant was killed, so a partial survival passed silently.
  - **Dispositions:** the test result's new `mutant_dispositions` lists one entry per survivor, each with its evidence:
    - `equivalent`: no input the contract allows tells them apart;
    - `out-of-scope`: not product behaviour, such as a tool's generated file;
    - `not-exercisable`: no test this runner can run reaches it.
  - **Refusal:** it lists each survivor as `file:line:column` and names both exits. It is not a kill-rate target, and it
    forbids weakening an oracle to lower the count.
  - **Reuse:** a resubmission that changes only the dispositions reuses the latest mutation run while the candidate
    tree and the focused commands are unchanged, so no mutant runs again.
  - **End of work:** the end-of-work review checks that a later edit has not made a recorded disposition untrue, and
    that a claimed kill has a run behind it.
- The procedure walk validates a derived expected result instead of only asking that it be replayable. It is printed in
  the planning review focus, in the spec and test-strategy duties and in test-spec's duty 4.
  - It names the spec rule that permits each action that decides the outcome, and recomputes the expected result from
    the checked walk.
  - A helper that applies the actions without checking that each is permitted, or the product under test alone, does
    not count as a check.
  - The review focus covers cases the review itself adds or changes. The review records the case, the method and the
    recomputed result, or marks it `NOT-REPLAYED: <reason>`, which leaves it open.
- A test spec revised after a send-back is reviewed where it changed, when the version accepted before the send-back was
  itself reviewed:
  - the cases that changed, were added or were dropped, with the IDs listed;
  - the cases that depend on them;
  - whether every requirement the earlier version covered is still covered.
  Unchanged cases are not reviewed again. An earlier version that was never reviewed keeps the whole test spec in scope.
- An inline implement step that changed no file since it began starts no step review. Its Proof still runs as the gate.
  ShipLoop records the tree the step ended at beside the tree it began from, and the Improve checkpoint compares the two.
  Every implement-step review's `passes.md` also records, without applying it, what the IMP-4 trigger would have done:
  review only the first step of the item's current plan, and only a change to code or test files.

### skill-craft 2.12.0

- Skills: shiploop 1.12.0

### shiploop 1.12.0

- Prepare's `harness_runs` evidence must show a test running. The saved output is read by the same runner readers the
  test stage uses, and it must show at least one test. Before, the gate checked only that the evidence file existed,
  and run 5a passed it with a browser page that said it was not the component under test.
  - An output ShipLoop cannot read is refused. The refusal names the runners ShipLoop reads and the stack's platform
    card, and says "report blocked" for a harness that cannot be run that way.
  - An output whose runner selected no test is refused too.
  - The prepare duty now says to save the runner's own output, summary included.
- Run trace: every run appends `RUN/trace.jsonl`, one line per command that names the run (verb, exit code, revision,
  stage and action before and after, results accepted, refusal text), per printed packet (kept as sent in
  `packets/sent/<sha>.md`, since `next` rewrites `packets/<action>.md`) and per keepalive stop decision (with the text the
  hook put into the turn). `shiploop trace --run-dir RUN` reads it: every stage done, current, reopened or pending, the steps
  run, recent events; `--action ID` shows one action's packets as sent, commands and refusals; `--request` shows the
  original request beside its expansion by planning (intake's reading of each sentence, every planning result, the living
  spec's requirements, work items with their steps, assumptions, owner answers); `--json` gives the whole
  model; `--html` writes the self-contained `RUN/trace.html`, which the progress observer keeps current. Runs saved before
  the trace still read from `state.md` and `timeline.json`.

### skill-craft 2.11.0

- Skills: shiploop 1.11.0

### shiploop 1.11.0

- A result revised by an Improve review now meets the same size limits as a submitted one (step task 700 characters,
  proof 600, a step's criteria 1,200, a work item's context and open assumptions). Before, the Improve import skipped
  these limits, so a review could lengthen a step plan past what its implement packet is sized to print.
- The test-stage judge no longer calls a command "passed" when it exits 0 but its
  own output reports a failed test (a wrapper or build step swallowing the
  runner's real nonzero exit). The refusal for that case now names the runner's
  tally instead of the bare, misleading `exit 0`.
- ShipLoop no longer stops work on a count or a clock (owner, 2026-10-24: no artificially imposed limits):
  - No refused-run cap: `done` is judged on every submission however many runs were refused (was 11), and the packet
    still shows the tally. The test stage's remedy opens without a loop receipt only after a run that could not run.
  - No send-back cap: a work item or an outer target can be sent back any number of times (was 2); `revisions` still
    counts them, and packets say "send-back N" instead of "N of 2".
  - No keepalive release after 22 continuations without an accepted result; Grok's own 8-continuation turn cap stays.
  - No whole-run time budget for the test stage (was 1,800 s), the mutation check (600 s) or the lint pass (120 s), and
    no 200-file lint cap: every command, mutant and changed file runs. Each command keeps its own hang guard.
- The step-plan template now gives each step a countable size: at most 4 criteria and 3 product files (a file that only
  describes another changed file counts with it; tests, docs and its proof script do not). A second module or layer, two
  separately confirmable behaviours or two outcomes joined with "and" make another step. Each step's `paths` now name
  every file it changes, and on a remote-only target the steps share one proof script. The unused `STEP_SIZING`
  constant, an older copy of the sizing rule, is removed.

### skill-craft 2.10.1

- Skills: shiploop 1.10.1

### shiploop 1.10.1

- - The lint pass resolves each catalogued linter's matched files, marker and tool once per pass instead of once
    per phase: `_discover`'s fix-apply and report phases previously each re-checked the marker file and re-walked
    `PATH` for every row, even though neither changes within one pass. No behavior change.

### skill-craft 2.10.0

- Skills: shiploop 1.10.0

### shiploop 1.10.0

- - **eslint now applies its own fix too**, through a separate `--fix-dry-run --format json` call made only when
    fixing is allowed this pass (its regular report call stays unchanged and always runs, since fix-dry-run's own
    messages are numbered against the hypothetical fixed text, not the real file). A fix to a plain `.js`/`.mjs`/
    `.cjs` file is additionally checked with `node --check` before it is applied, written beside the real file so
    Node's module-type resolution matches; `.ts`/`.tsx`/`.jsx`/`.vue` rely on the same scope and line-ending guards
    every other fixable tool already has. This completes the formatter-autofix round in
    `discovered-formatter-autofix.md`: eslint was the one tool in that round needing its own fix call.
- - **The script-owned lint pass applies more fixes itself, instead of leaving them for the model or for Improve to
    redo by hand:** prettier, black and gofmt now apply their fix exactly like ruff already does — journal-first,
    only on lines the work item changed, sha256-checked before writing — rather than only reporting what they would
    rewrite. A path more than one fixable tool matches (for example a `.py` file both ruff and black touch) gets
    each tool's fix applied in the catalog's listed order, one tool to completion before the next starts, and the
    pending journal still records exactly one entry per path.
  - **The catalog gains five more languages:** clang-format (C/C++/Obj-C) and `terraform fmt` apply fixes the same
    way; ktlint (Kotlin), phpcs (PHP) and rubocop (Ruby) report findings, since this round found no confirmed way to
    apply their fix safely without mutating a file directly. Rust, Dockerfile, C#/.NET, Java and SQL are
    deliberately left out, each for a specific, checked reason recorded in `lint-catalog.md`.

### skill-craft 2.9.2

- Skills: improve 0.7.1

### improve 0.7.1

- Align standalone instructions and README diagrams with the existing one-review
  gate: a completed trivial pass may include trivial polish and still needs current
  exit evidence. Honor an explicit user-requested count over the default, including
  in the bundled adapter. Preserve the cumulative handoff without requiring two
  reviews, and cover reported classifications after committed edits in the runtime
  regression.

### skill-craft 2.9.1

- Skills: shiploop 1.9.1

### shiploop 1.9.1

- - **The base run's dependency directories come from the platform cards:** the test stage's base run and mutation check
    link an ignored directory in from the checkout only when a platform card lists it under `## Dependency directories`.
    The Node card lists `node_modules`, and the Python card `.venv` and `venv`, so those stacks behave as before. A stack
    that installs its runner elsewhere adds one bullet to its card, not a change to the engine. A card lists only
    directories a command reads as input, never build output.
- - **A base run's not-run refusal gives the exit code:** when a focused command ran none of its test IDs on the item's
    base, the refusal now starts with how it exited, for example `exited 3 and printed nothing: it did not run …`, before
    the existing advice and the output's last lines. It states only what the record holds; it does not guess whether the
    command failed to start or asserted before its first print.
- - **Refusals say the current terms:** four refusals still used words the 2.9.0 renames retired. Three said "run the same
    complete command again" (the spec write-back gate, a retired `blocked_by` field and an unsupported result field);
    they now say "run the same callback again". One said an open plan assumption "whose consumer is" a work item; it now
    says "whose due_item is". Each phrase was split across two string literals, so the line-based term check missed it;
    run 5 printed two of them.
- - **The unread refusal points at the platform card:** when a base run names a test ID but no line says whether it
    passed, the refusal asks for a reporter that marks each outcome on the line that names it and points at the stack's
    platform card. The Python card now names `pytest -v` and `python -m unittest -v`, and the Node card Jest's
    `--verbose`, beside its existing `node --test` reporters.

## 2026-10-24

### skill-craft 2.9.0

- Skills: improve 0.7.0, shiploop 1.9.0, shiploop-e2e-audit 0.7.7, shiploop-run-review 0.3.2

### improve 0.7.0

- - **Expected failure:** the ShipLoop review inputs say "an expected failure" where they said "expected RED", matching
    ShipLoop's one term for a baseline failure that a repair fixes.
  - **Stage result:** the route's `final_result` case says "a complete stage result", as the handoff's "Stage result"
    record now does.
- - **ShipLoop route terms:** the ShipLoop route files and the card's ShipLoop section call the Until Loop's record
    (`CHILD/packet.json`) the receipt, never a terminal or child packet, and the parent's `complete` the callback, as
    ShipLoop's glossary now does.
- A ShipLoop review now reads a short core of the ShipLoop route at each Improve stage:
  `references/shiploop-route.md` is 9.7 KB (it was 47 KB, read whole at every stage) and holds every
  rule a normal pass needs beyond the handoff. It names the file to open, and when, for each case:
  `shiploop-route-recovery.md` (an error, stopped or blocked return, lost state, a half-done pass, the
  stopped child, the inline route's text), `shiploop-route-ask-agent.md` (`Route: ask-agent`),
  `shiploop-review-inputs.md` (the fixed review inputs, one section per condition),
  `shiploop-route-cases.md` (independent review, later decisions, external operations,
  `verify_script`, `final_result`) and `shiploop-route-rules.md` (the long form of the core's rules).
  The old route's text moved there word for word; no obligation was dropped.

### shiploop 1.9.0

- - **Criterion and requirement:** a criterion is only a step plan's `C<n>`, and a requirement is only a spec entry
    `R-<n>`. The conditions inside a requirement are its acceptance lines (spec, plan and product-acceptance duties, the
    spec stage's goal and exit conditions, and the references). An implement step's exit condition and Work line say
    "each criterion assigned to this step"; verify compares each criterion's Confirm-by clause. The glossary defines
    acceptance line, and the retired-term suite refuses "acceptance criteria" and a step's "requirement".
- - **Due stage and due item:** an open item's `consumer` is now `due_stage` (the later stage it is due at), matching
    `unverified[].due_stage`. On the plan's open assumptions, which name a work item, it is `due_item`. The duties,
    templates, refusals ("Fix the due stages", "names due_item"), renderers ("due:"), the report's Due column and
    planning-experiments.md say so. "Consumer" now means only the person or system that uses what the run delivers
    (`consumer_checks`, `consumer_entry`, a delivery contract), as the glossary records; the old open-item wording is
    retired.
- - **A file guard is refused at step-plan:** a done step plan is refused when a focused command checks for a file
    (`test`, `[` or `[[` with `-e`, `-f`, `-d` or `-s`; `ls`; `stat`) or prints a path before its tests run. A `test`
    that compares values is a test, not a guard. On the item's base that
    guard fails on the missing file and prints its own message, so it fakes RED. The refusal says to run the tests
    directly: a test of new code that fails to load on the base is a real failure, and ShipLoop reads it.
  - **The red placeholder states the bar:** a test case's `red` asks for the assertion that fails on the base because the
    behaviour is missing, not because a file is.
- - **Glossary:** `references/glossary.md` is the one place a ShipLoop term is defined. It covers about 30 terms
    (stage and step, criterion and requirement, confirm, Proof and check, test layers, surface, target, base run, RED and
    expected failure, open item, due stage and others). It notes which terms the coming renames settle, and it lists
    the retired terms in a block that `test/shiploop-retired-terms.test.py` reads. navigator.md links it.
- - **An end-of-work code fix names its regression test:** at the end-of-work review (carry-forward), improve-commit
    refuses a commit that changes code, not only tests, without a `Regression test:` line naming the test in the same
    commit that fails without the fix; ShipLoop checks that a test file in the commit holds it. `Regression test: none:
    <why>` is the other exit. Step and planning reviews owe no line. The Improve handoff states the rule beside the other
    message rules.
- The Improve handoff's top line now says `ROUTE` is the Improve skill's short route core, which has
  every pass's rules and names the file for recovery, `final_result` and the review inputs, so a
  review reads about 9.7 KB of route per stage instead of 47 KB. The handoff's `Review passes:` line
  no longer speaks of two consecutive trivial passes: the loop ends at the first pass that finds only
  trivial changes or none. `improve-context.md` points at the files the inline and ask-agent route
  text moved to.
- - **The look-back reaches the model:** an inline implement packet's look-back is now required head text, one line per
    commit (subject and its Key learnings, up to 320 characters each). Before, it sat last among the optional blocks: in a
    live run it was in every implement packet file and in none of the printed heads, and no step cited an earlier commit.
- - **A long commit subject keeps the learnings:** the look-back cuts each commit's subject to 100 characters before it
    adds the Key learnings, so a long subject no longer fills the 320-character line and leaves the learnings out.
- - **The spec records primacy:** a done spec result lists `primary`, the requirements (R-<n>) that carry the request's
    primary outcomes: what the user asked for directly. ShipLoop refuses a missing or empty list, the template entry,
    an ID that is not R-<n> or is listed twice, and an ID with no current entry in KNOWLEDGE/spec.md. The gate runs on
    `complete` and on the Improve stage's import.
  - **Every unverified row names its requirement and its lower-layer check:** each product-acceptance `unverified` entry
    is `{outcome, requirement, reason, lower_layer_check, settle, owner, due_stage}`. `requirement` is one R-<n> with a
    current entry in the spec; `lower_layer_check` is the executed check below the e2e layer that shows the outcome's
    logic works.
  - **The gate on a primary requirement:** an outcome of a requirement in `primary` is accepted only when its
    `lower_layer_check` is the ID of a test that ShipLoop ran and saw pass (a passed run in its own test records of an
    accepted work-item stage) in a test case for that requirement. For any other requirement a stated reason may stand
    in for the check. The refusal names the passed IDs, or add-work with one corrective work item that adds the missing
    unit or component test, in the add-work shape the packets print.
  - **Packets quote it by value:** product-acceptance prints a required Primary requirements block, with each primary
    requirement and the tests that passed for it. The unverified rows printed at their due stage and at handoff show the
    requirement and the lower-layer check, and the report's table gains both columns.
  - **Texts:** the spec duty asks for `primary`; the product-acceptance duty names the two new fields; the Checked-by
    lines of both stages name the new refusals. The glossary defines "primary requirement" and "lower-layer check".
- - **Proof:** a step's command, which ShipLoop runs at the step's done, is now `steps[].proof`; it was `check`. The
    step-plan duty, template, refusals, Step block and references say `proof`.
  - **Settle:** an open item's and an unverified outcome's way to be settled is now `settle`: open `assumptions[].settle`
    and `unverified[].settle`. A probed assumption keeps `check`, because its probe is a command.
  - **Check, defined:** `check` now means only a command judged by its exit code: an expectation's check, a probed
    assumption's probe, the service-is-back check and the `check` rows of the recorded commands. The glossary records
    it.
  - **State version 9:** a run saved at version 8 is refused with the reason and the fresh-run route.
- - **Quality rules from a product review of a live run:**
    - step-plan: behaviour is confirmed by running it whenever any runner can, and inspection confirms only text or
      wiring. A count or prefix check proves nothing where a criterion names an exact value. A new check script is listed
      in `paths` or kept in RUN/scratch.
    - test-strategy: name each code surface's native unit harness; an absent one is prerequisite work, never N/A. Record
      whether a target keeps state between runs, and how a base-state failure is produced there.
    - test-spec: RED comes from the missing behaviour, given what earlier items left deployed; a file guard is not RED.
      Pair each absence assertion with a presence or count assertion, drop assertions that cannot fail, and test each
      documented throw or refusal branch.
    - verify: "not a quoted case" is no reason to leave a path untested, and each requirement's Confirm-by clause is
      compared with the assertions that exist.
    - spec: non-functional bounds are numeric and inside any hard platform limit, and excluded domain rules are listed.
    - product-acceptance: an outcome evidenced only by inspection or a deferred assumption is not accepted.
    - Improve: the end review also looks for grep-only checks, parsers that miss cross-field validity, a pitfall fixed in
      one place only, and failure states without a next action; each of its fixes comes with a test that fails before
      it. The step review also flags a scaled-down UI that drops assistive state and a server entry point with no
      declared access posture.
- - **An item brings its own tests:** a done step plan is refused when a focused command lists only test IDs that an
    earlier work item's step plan already made focused. That command is the earlier item's regression. A new focused ID
    beside old ones passes.
  - **A printed path is not a load failure:** the base run no longer reads a line that is only a file path as a load
    failure of an added file, so a `printf <new file> && test -f <new file>` guard no longer fakes RED. The base rule
    and the not-run refusal ask for a failure caused by the missing behaviour.
- - **Remote commands are left out per command:** the mutation check runs only the focused commands that run on the
    checkout and records the remote ones it skipped. Before, one remote command beside local ones spent the budget on
    mutants it could never reach. When every command is remote, the check is skipped with the reason. When some were
    left out and no mutant was killed, the survivors are recorded with an advisory, not refused: the mutated code may be
    reachable only by the remote tests.
  - **RED unobserved is printed:** verify (for its item) and product-acceptance (for every item) print the focused
    commands the base run left out as remote, so no failure on the old code was seen and the candidate runs are their
    only evidence.
- - **Base run on a hosted target:** the test stage's base run no longer runs a command that a platform card lists under
    Remote tests. Such a command tests a deployed target, which already holds the item's change, so a new test passed
    there and was refused for no fault of its own. Running it also deployed the base's files. The record names the card
    and the reason, and the candidate runs still judge the tests. When every command is remote, the base run records
    skipped, as the mutation check does.
- - **Improve stage, review and child:** a result now "starts an Improve stage" (the `improve` action with its own id),
    the work that stage does is the Improve review, and "Improve child" names only the Until Loop child runtime (its
    contract, state and CHILD folder: bound, active, stopped, restarted). The schedule sentences in navigator.md,
    run-options.md, improve-stages.md, the command cards, the planning-review refusals and `--planning-review`'s help say
    stage or review; the glossary defines all three and a retired-term row keeps "starts an Improve child" out.
  - **Callback:** refusals say "run the same callback again" (not "the same complete command"), and the loop texts, the
    Improve handoff, the parent return, SKILL.md and the agent card say "the callback". The CLI verb is still
    `complete`.
  - **Print marker and receipt:** every print now ends with `=== end ShipLoop print ===` (it was
    `=== end ShipLoop head ===`, which also ended whole packets). The Until Loop's record (an inner stage's `loops/<action>-terminal.json`, an
    Improve child's `CHILD/packet.json`) is its receipt, never a "terminal packet", and what the runtime prints at each
    step is an instruction, so "packet" means only what ShipLoop prints for a stage. The loop refusals ("no receipt
    exists at ..."), the Until Loop block's follow and receipt lines, the Done-when line and the child's `child receipt`
    resource say so.
- - **Commands name the target they run on:** a test command may name, in `target`, the test-strategy targets row it runs
    on, or leave it out for a command on the checkout. When a target keeps state between runs, the step plan's template
    asks for it. A done step plan is refused when a command names a row that does not exist. A focused and a regression
    row with the same command fold into one only when they name the same target, which the folded row keeps.
  - **A target that keeps state is remote, on any platform:** the base run and the mutation check leave out a command
    whose target keeps state, because that target already holds the item's change. Before, only a platform card's
    Remote tests list could mark a command remote.
- - **One term per concept** (the 2026-10-24 nomenclature audit):
    - **Test layers:** test-strategy's new rows are `test_layers`, keyed `code` and `layer` (`test_layers_na` when the
      run writes no code). "Surface" keeps its meaning: where a requirement is observed.
    - **Send back:** "Revise" is gone from the test and validate-existing duties. The `/shiploop-complete` card lists
      the four outcomes, without the retired `repeat` and `replan`.
    - **Blocked:** the shared rules now match the blocked rule. Only a person or an outside service unblocks a stage;
      a missing tool or a command that does not run what it claims is repair work.
    - **Stage:** a graph position is a "stage", never a "step", in the shared rules, the reference, the Improve handoff
      and the command card.
    - **Expected failure:** this replaces "expected-RED" for a baseline repair. "Characterisation" is spelled one way.
    - **Private store:** a sensitive locator goes in an authorized private store, never in the committed KNOWLEDGE/.
    - **Remote test:** the Salesforce card no longer says to list org-bound tests in `red_na`; the base run skips remote
      tests.
    - **Bound and destination:** an NFR has a bound, and a send-back has a destination.
    - **Unconfirmable:** implement no longer lets a criterion be "unconfirmable", since a condition no command can
      confirm is not a criterion.
- - **Test layers are result fields:**
    - A done test-strategy lists `test_layers`. Each row covers one part of the code the run writes (`code`: a module,
      component or page) at one layer (unit, component or e2e) and gives its harness, a status (available,
      prerequisite or unverified) and a reason.
    - It also lists `targets`: where the tests run, whether that place keeps state, and, if it does, how a test still
      fails on an item's base there (`base_state_route`).
    - `test_layers_na` replaces `test_layers` only when the run writes no code.
  - **The test-strategy gate:**
    - All code needs a unit or component row, and neither of those layers may be unverified. A missing harness at
      them is `prerequisite` work.
    - Rows may not repeat.
    - The printed lines must fit 1,200 characters.
  - **Prepare proves each prerequisite:** prepare's `harness_runs` records, for each prerequisite row, the command that
    ran one test with the harness and its saved output.
  - **Each step-plan criterion says `confirm`:**
    - `executed`: a recorded command runs the behaviour. A command that only searches text (grep and its kin) is not
      enough.
    - `searched`: for text the item writes.
    - `inspected`: names an unverified row, by `code` and `layer`.
  - **Item rows:** when the run recorded `test_layers_na` and a step plan's paths hold code, that step plan lists the
    item's own rows.
  - **Packets quote the fields by value:**
    - prepare, step-plan, test-spec and test print a required Test layers block, grouped by layer, harness and status,
      with each row's reason where it is not available, and a Test targets block;
    - criteria lines show how each criterion is confirmed.
  - **One term per concept in the stage texts:**
    - test-strategy's layers are unit, component and e2e;
    - test-spec names a case's Test layers row (code and layer) and keeps "surface" for where the case is observed;
    - RED points at the Test targets block;
    - verify's send-back is worded by `confirm`.
  - **The implement review focus is shorter**, so the improve-commit line stays inside the handoff's first 4,500
    characters. A server entry point's access posture joins the public entry point line.

### shiploop-e2e-audit 0.7.7

- - **Nomenclature check (E2E SPEC S-16):** the audit reads a run's `nomenclature` record and checks the packets the
    model acted on against ShipLoop's glossary. A retired term, two terms for one concept or one term in two meanings is
    a workflow finding. A repair checks the terms it adds, reuses or retires against the glossary, and updates the
    glossary in the same commit.

### shiploop-run-review 0.3.2

- - **The stage catalog follows the engine's spec goal:** the spec row's purpose says "acceptance lines", as ShipLoop
    does since its criterion and requirement rename. The catalog is regenerated from the engine's stage table with
    `export.py --stages`.
- - **Settle:** the export reads ShipLoop's renamed `unverified[].settle` (it was `check`) into the page's existing
    `check` column, so a run on the new ShipLoop still shows what each unverified outcome's owner does.

## 2026-10-20

### skill-craft 2.8.0

- Skills: improve 0.6.0, shiploop 1.8.0, shiploop-e2e-audit 0.7.6, shiploop-run-review 0.3.1

### improve 0.6.0

- - **Stop rule:** Improve now completes at the first pass that finds only trivial changes or none (`required_trivial_reviews: 1`). It
    no longer needs two consecutive trivial passes. A material or unresolved pass still continues the loop. Why: in a live
    run, the second confirming pass took about a fifth of all Improve passes and found nothing.

### shiploop 1.8.0

- - **Concern map:** a done plan maps fifteen SDLC concerns for every work item: UI, API, messaging, state, migration
    before and after release, switchover, concurrency, platform services, scale, security, observability, configuration,
    performance and accessibility.
    - A concern that applies gets its decision, an anchor and the stage that owns it; one that does not gets a reason.
    - The step plan maps each applicable concern it owns to the steps that deliver it. Its packet prints the plan's
      applicable rows, and its template names them.
    - Step-plan duty 9's free-text plan record is shorter: the concern rows replace the bullets they covered.
    - `complete` refuses a plan with a missing or unknown row, and a step plan that leaves an owned concern unmapped.
- - **Fewer per-item reviews:** Improve reviews `step-plan` and `test-spec` only for the first work item, and for an item
    that was sent back, whose redone plan is reviewed. Later items follow the pattern the first review set. Every
    implement step, the planning stages, the last carry-forward, `system-test-author` and `release-plan` are reviewed as
    before.

    Why: in a live four-item run, Improve took 99 of 236 minutes. The step plan's review alone took 5 to 14 minutes on
    every item.
- - **Implement guidance:** a new reference, `references/implement-guidance.md`, holds eight considerations an
    implementation step settles before building: whole step, interactions, building, deploying, state, operating, what
    exists and proof. Each consideration names the knowledge sections that anchor it. The implement packet cites the
    guide, and its Build item says to settle the considerations the step touches before the first edit. It adds no
    result field and no gate.
  - **Code craft 10-14**, one sentence each: concurrency only for a shown gain; platform first; bound every remote call;
    configuration, not constants; seams for determinism.
- Texts that answer what a live run's model otherwise read ShipLoop's source to learn, or a cost it did not know:
  - **Plan:** every item pays a fixed round of eight stages and its reviews, so a project skeleton, configuration or tool
    setup goes in the first item that builds on it.
  - **Step plan:** a hand-written check prints its ID and outcome on every exit, a failure too. The test stage's "did not
    run" refusal names a command that fails before it prints.
  - **Test spec:** a criterion no test-case row names gets a coverage notice, and the result is still accepted.
  - **Research:** look in the repository and the platform guides first, then search the web one question at a time.
  - **Prepare:** a tool that writes its own files inside the checkout needs them in `.gitignore` (the platform guide's
    `## Tool state`; the Salesforce card lists `.sf/` and `.sfdx/`).
  - **One-line refusals:** the check, step check and test command refusals say to join steps with `&&` or `;`. A `\n` inside
    the JSON string is decoded to a newline before the check runs.
- - **Loop argument in the loop's packets (decision 20):** an inner stage's packet no longer prints the Until Loop
    argument (Work, the numbered exit conditions, Repeat). It prints the start command and one
    `Contract: <abs> · Receipt: <abs>` line, and its "Done when" points at the exit conditions the loop states in every
    packet it prints. The runtime prints the contract's Work, Exit and Repeat on start, next and each active done, and a
    test pins that. The test stage keeps the argument, because its command floors are numbered by it. Inner heads lose
    750-1,300 characters, so their lookups fit.
- - **Progress narrative cap:** the narrative a packet prints stays within 900 characters. When it would run over, the
    oldest finished steps fold into one "N earlier steps: done" row, newest first kept; a text still over the cap is cut
    with an ellipsis.
- - **Shorter Improve reviews:** every Improve child ShipLoop starts completes at its first trivial pass
    (`required_trivial_reviews: 1`, Improve's new stop rule). In a live four-item run, 11 of 16 reviews spent a pass only
    confirming a trivial result.
- - **Platform testing guide:** discovery records the platform guide each target follows under `## Targets and runtimes`
    (`GUIDES/platforms/<name>.md`, or none). Test-strategy, plan, prepare and step-plan then point to that card's
    `## Testing` section, so the platform's testing rules (deploy before test, the reporter ShipLoop reads) reach the
    stages that decide tests.
  - **Salesforce card:** it gains the `## Testing` heading, and its org-bound test advice now matches the mutation check's
    remote-test skip.
- - **Producer limits:** fields a later packet prints whole now have limits, refused at `complete` with the size, the
    limit and the fix:
    - a work item's `context`: 2,500 characters, at plan, carry-forward and add-work;
    - one item's open assumptions together: 1,200;
    - a step's `task`: 700;
    - its `check`: 600;
    - the criteria texts it names: 1,200 together.

    The plan and step-plan duties state them.
- - **Mutation check on a hosted platform:** when every focused command tests a deployed copy, a command a platform card
    lists under `## Remote tests`, the check now records `skipped` with the card and command named. Before, it mutated a
    local copy those commands never read, so every mutant survived and good tests were refused. The Salesforce card
    lists `sf apex run test` and `sf apex run`. Local tests, such as Jest, are still mutation-checked.
- - **Spec write-back at implement:** an inline step that settles what a requirement should say adds one acceptance line
    inside that requirement's R-<n> entry in KNOWLEDGE/spec.md, ending `(<item>/<step>)`, and ShipLoop commits it with
    the step. Any other spec change at implement is refused: a changed or removed line, an unmarked line, or a line
    outside a current requirement. The refusal names send-back for a real requirement change.
  - **Send-back after a refused implement done:** when the item-scope or spec gate refuses an implement done and names
    send-back, that action's send-back is accepted even though its Until Loop has already completed. Before, the
    refusal's own exit was refused in turn.
- - **Step commits:** on the inline route ShipLoop commits each accepted implement step, before its Improve stage
    starts, as `feat(<item>/<step>): <headline>`. The message carries the step's summary and sections Key learnings,
    Key decisions, Evidence and Related commits.
    - An implement result's `learned` and `decisions` are required there, each a list of lines (`["none"]` allowed,
      1,200 characters each).
    - `learned_from` names the commits whose learnings the step used; each must be reachable from HEAD.
    - Each inline implement packet quotes the last two commits that are not ShipLoop records as its look-back,
      after the other quoted blocks.
    - Verify's item commit takes what changed after the last step.
- - **Per-step revisit:** after a send-back, each redone inline implement step names its own previous result and its
    commit (`git show <sha>`), not the item's last implement result. A step with no earlier result says so, and a new
    step prints nothing.
- - The Python and Node platform cards gain a `## Tool state` section (caches, virtual environments, `node_modules/`), so
    prepare's tool-state duty covers them as it covers Salesforce.

### shiploop-e2e-audit 0.7.6

- - The DAG replay's literal Improve schedule follows ShipLoop's rule `first-item`: step-plan and test-spec park for Improve
    only for the run's first work item and for an item that was sent back. The two-item replay has 42 callbacks, not 44.

### shiploop-run-review 0.3.1

- - The stage catalog accepts ShipLoop's new Improve rule `first-item` (step-plan and test-spec are reviewed for the first
    work item and for an item that was sent back). The page explains it, and `defaults/stages.json` is regenerated.

## 2026-10-19

### skill-craft 2.7.0

- Skills: improve 0.5.1, shiploop 1.7.0, shiploop-e2e-audit 0.7.5, shiploop-run-review 0.3.0

### improve 0.5.1

- - The ShipLoop route lists the four outcomes a revised step result may carry: done, blocked, send-back (test-spec to
    verify) or add-work (outer stages). revise, replan and repeat are retired.

### shiploop 1.7.0

- - **`KNOWLEDGE` replaces `HOME`:** packets now name the knowledge home (`docs/shiploop/`) by the symbol `KNOWLEDGE`, as in
    `KNOWLEDGE/spec.md`. `HOME` read too much like the user's `$HOME`. The References block defines it
    (`KNOWLEDGE = <path> (knowledge home)`), and the stage goals, duties and gate texts use it.
  - **Evidence paths:** an `evidence_refs` entry may lead with `KNOWLEDGE/`. One led by `HOME/` is now refused as an unknown
    root, with the defined roots named.
  - **Packet size:** each head grows by 6 to 51 characters. The tightest, the inline step-plan head, is 19,971 characters and
    still fits the 20,000-character cut.
- - **Four outcomes:** a stage result is now `done`, `blocked`, `send-back` (was `revise`: a record an earlier stage wrote is
    wrong, and the item goes back to its step plan with this result as evidence) or `add-work` (was `replan`: product work
    is missing; the new items are built, then the run resumes at system-test-author). `repeat` is retired: it was unused,
    and `next` reprints a stage. A result that names a retired outcome is refused with the new names.
  - **Blocked:** a blocked result carries `awaiting`, the thing it waits on, and `blocked_by` is retired and refused. It is
    one of three kinds:
    - a person's decision: `{"kind": "answer", ...}`;
    - a person's action, such as a sign-in or a grant: `{"kind": "present", ...}`;
    - new, an outside service: `{"kind": "service", "service", "check", "no_default"}`, where `check` is a read-only
      command that exits 0 once the service is back.

    Resuming a blocked run takes the reply: `--answer` or `--observed`.
  - **Waiting on a service:**
    - The status line and the narrative show "Waiting on a service", not "Waiting on you".
    - The blocked packet tells the model to run the check only when the user says the service is back or asks, and to
      resume with the check's output once it exits 0. Answer and present waits still say "do not answer it yourself".
    - The status text keeps URLs whole. A check such as `curl https://host/health` used to print as `https:health`.
  - **Improve:** it starts only on a `done` result. A blocked, send-back or add-work result goes straight to its route.
  - **Send-back limit:** `complete --check-only` now refuses a send-back once the work item has used its two.
  - **Loop text:**
    - The implement loop's stop rule routes a person's or a service's action (access, authority, a decision) to blocked,
      and a step that cannot be done as planned to send-back.
    - A loop still running from another contract is reported as still running, with its `next_argv`, instead of being
      told to start again, which the runtime would refuse.
  - **Check-only:** its success line says to submit once the loop's receipt is complete or stopped.
  - **State version 8:** a run saved at an older version is refused; start it again.
- - **Send-back at the release stages:**
    - `system-test` may send the run back to `system-test-author` when a case or command in its test plan is wrong;
    - `release-verify` may send it back to `release-plan` when the release plan or one of its consumer checks is wrong.

    The target reruns with the result as evidence. Its packet names the result that sent it back and its own previous
    result, and asks for an amendment. Every stage after the target then runs again.
  - **Budget:** each target has its own budget of two send-backs, checked at `--check-only` as for a work item. After that
    the stage reports blocked, awaiting a decision.
  - **Repeated refused runs** at those two stages still end in `add-work`: a refused run shows the product failing, not
    the plan.
  - **No repeated release:** after a send-back from `release-verify`, `release` runs only what the amended plan changed.
    An unchanged operation keeps its earlier receipt and does not run twice.

### shiploop-e2e-audit 0.7.5

- The mock-replay fixtures follow ShipLoop's four outcomes: done, blocked (with awaiting), send-back and add-work; repeat is retired.

### shiploop-run-review 0.3.0

- - The stage catalog (`defaults/stages.json`) is regenerated from the stage table, whose goals now name the knowledge home
    as `KNOWLEDGE/` (ShipLoop decision 19).
- - The export and the page use ShipLoop's four outcomes. A historical run's `revise` and `replan` read as `send-back` and
    `add-work`.
  - A work item's `revises` count is now `sendBacks`. Its implement-visit counts are done, send-back, add-work and blocked,
    plus repeat for historical runs.
  - A corrective item's `origin` is `add-work`.
  - A blocked run's "by" shows what it awaits.

## 2026-10-18

### skill-craft 2.6.0

- Skills: backchain 0.6.6, improve 0.5.0, shiploop 1.6.0, shiploop-e2e-audit 0.7.4, shiploop-run-review 0.2.3

### backchain 0.6.6

- No change to Backchain's behaviour or text: the convergence reference was edited and then restored to its released wording on the integration branch, so this version ships it as the previous one did.

### improve 0.5.0

- The Improve card is a router. A ShipLoop review (the argument `ShipLoop Improve: <handoff path>`) reads the card's ShipLoop subcall, now told to read the handoff with a file-reading tool and not `cat`, and the new `references/shiploop-route.md`, which carries what a ShipLoop child needs from the card, the review policy, the callback evidence and the bundled Until Loop card once each, including that a ShipLoop pass ends with `improve-pass`, which writes the runtime report from the pass's review file, plus the ownership, recovery, stopped-child, commit-message, `final_result` and review-input text that used to repeat in every handoff. A direct `/improve` or an `improve-agent` worker reads the new `references/standalone-route.md`, which holds the five standalone sections (binding, continuation after context loss, completion summary, preview, execution handoff) unchanged. `SKILL.md` goes from 28.4 KB to 10.3 KB; `test/improve_route_ledger.json` has a row for every paragraph of the four sources, and `test/improve-route.test.py` fails when a paragraph has none.

### shiploop 1.6.0

- A check only a person can make is asked so it can be answered, and a partial answer no longer stops the run; a review
  interrupted by a context reset no longer redoes a pass it already recorded.
  - release-verify asks once, as a fill-in list: step 1 says how to reach the consumer entry and what to answer when it is
    missing or hidden, and the report is one yes/no line per case with what to look for. The run's exclusions bind the run,
    not the person. A reply that answers only some cases resumes the stage: the unanswered ones are recorded not-run, as
    open items for handoff quoting the reply, and the stage completes. It asks again only when the reply answers none, or
    when the run's delivery contract still has a required behavior obligation with no passed observation (then only for
    its unanswered lines).
  - The resumed packet prints the person's reply and what it settles in the printed text, not only in the packet file.
  - prepare names the consumer's account or role, entry route and access prerequisites and checks them read-only (the
    platform guide's probe where it has one); release-check reruns the same probe before the release. An unresolved
    prerequisite stays open in `environment.md` with who can grant it; ShipLoop's guidance creates no grant. The Salesforce
    card gains the probe: the user's profile and permission sets, and tab, app and class visibility for them.
  - The Improve packet the recovery command reprints says which review passes improve-pass has already recorded (and a
    review file written but not recorded), tells the model not to redo a recorded pass, and names one next command:
    improve-pass, which prints a recorded pass's runtime done again when that has not run, and otherwise names the next
    step (the next pass's review file, or the stage's complete once the loop has ended).
- Two fixes that the merge of the packet and loop changes needed.
  - The docs no longer say a packet's callback is "the line after the header": the owner rule and the pointer to the run's
    `context-index.md` sit between them, and the Until Loop and pointer changes move more lines above it. The commands
    `shiploop-next` and `shiploop-complete`, the README and `references/navigator.md` name the callback by its label,
    `Callback for this stage` (an Improve child's packet labels it `Next command (` or `2. When the improve skill has
    completed, run:`).
  - The run's `context-index.md` map lists `skill-calls.jsonl`, the record of the Skill-tool calls a Claude Code session made
    in the run (the Improve stage's gate reads it). Before, the map was missing a file every Claude run has.
- The document, verify and carry-forward packets give the model the inputs their duties name, and carry-forward is shorter for
  the common one-item run.
  - Document prints `Changed since the item base (script-derived): <paths>` (or `not computed: <reason>`), and its duty 1
    lists behaviours from those paths; it named a change inventory that exists only at verify.
  - Verify's duty 1 runs the Callback command with `--check-only` after the last edit, which reruns every recorded command into
    `RUN/tests/<action>-check-only.md`, in place of rerunning each command by hand and copying exit codes into notes; duty 11
    no longer asks for exit codes. The ask-agent route keeps item 8 (assembly).
  - A run of one work item with one step and no pending item (proved from state) gets a short carry-forward: duty 2 says no
    item follows and how to add a corrective one, duty 3 records `none` or `reuse` unless an R-<n> says the procedure will
    recur, the queue rule prints only its path line and the Until Loop Work drops the trial clause (about 4.3 KB less in the
    printed head). Every other run keeps the text byte for byte.
  - Carry-forward names the commands that passed at the item's verify and `environment.md` does not name under `## Commands`,
    and an accepted carry-forward prints one counted `ShipLoop knowledge notice:` line for them; it never refuses.
  - The item commit raises when the item's changes cannot be read (no base snapshot) instead of reporting nothing to commit,
    and the `<item> verify item commit` reference is printed only when the worktree log holds a `feat: <item> ` commit.
- The ShipLoop skill card opens with a recovery block and is split into purpose files, so a model that lost its context
  reads about 30 KB instead of 83 KB before it acts.
  - Directly after the title, the card says what to do after a reset, summary or compaction: run
    `python3 <this skill>/scripts/shiploop next --run-dir <the run directory named in your summary or handoff>`, follow the
    packet it prints, and if no run directory is known, list `<repo-parent>/.shiploop-runs/*/run/state.md`, use the only
    active run for this repository, and record an open item instead of guessing when there are several. It asks the model
    to keep that command in any summary it writes.
  - The card (83,199 bytes before, 29,771 now) keeps binding, starting and recovering a run, ownership, the durable
    handoff, following the current packet and the authority limits. Every other section moved, text unchanged, into ten
    files of at most 8 KB under `references/`, each opened behind a one-line trigger in the card's new "Read when" list:
    `run-start.md`, `run-options.md`, `backchain-route.md`, `guide-map.md`, `improve-stages.md`, `improve-child.md`,
    `inner-loop.md`, `test-loop.md`, `chain-route.md` and `chain-navigation.md`. Links from the other references and the
    README now point to the section's new file.
- Sentences that told a cleared model something false or incomplete are corrected, each against the behaviour it describes.
  - The run reference file's rules section lists the planning results that start an Improve child for the run's own
    `planning_review` option (a `none` run lists two, not the seven of a `stage` run).
  - On the ask-agent route, where one implement action builds every step of a plan of several steps, the Goal, the loop's
    exit conditions and the Improve review focus name those steps ("S1 to S2") and their paths instead of "this step"; a
    one-step plan and every inline run keep the per-step wording. The loop's Work line no longer ends "in order,.".
  - A loop's Work cites the duty items the packet prints, counted from the duty text (step-plan 1-12, test-spec 1-7,
    validate-existing 1-4, implement 1-7, test 1-8, document 1-7, carry-forward 1-4; verify 1-9, where its duty says items
    1-7 repeat and items 8-9 are done once). The step-plan, test-spec and test Work say to run the Callback command with
    `--check-only` added (no packet printed a command of its own); the test Work says what that runs, and its Repeat adds
    "a check-only refusal". Verify's assembly item (8) prints on the ask-agent route only.
  - The Checked-by line says `complete --check-only` prints the first refusal without accepting and is repeated until it
    accepts (a gate raises at the first fault, so it never printed every refusal).
  - Removed or corrected: "HOME/spec.md (quoted below)" at spec (the spec stage quotes no file; it now says to read it
    whole), the spec goal's "FEATURE/spec.md", the lint gate sentence "only the item's last step is gated" (every
    implement step is), "a list too large for the loop contract is refused" (no gate refuses a size), and the test-only
    step refusal's "test-author" (no such stage; it now names the test-spec).
  - A validate-existing stage ShipLoop records itself (every expectation matched) has the summary "ShipLoop ran every
    expectation check on the unchanged checkout and each matched its state." in place of the 143-character sentence the
    status line cut mid-word; the check record stays in `evidence_refs`.
  - `SKILL.md` limits "launches no model process" to the skill and its navigator commands and names the optional outer
    driver `scripts/shiploop-drive`.
- A packet's printed head now holds what its stage guidance cites, and every stage a revise sends an item back through says
  it is a revisit (packet review 2026-10-17, F3 and F5). Before, the head cited guides by label without a path, ran "the
  packet's plan-return" and "the printed `backchain-check`" from file-only lines, and a redone test spec searched the run
  for its own earlier result and resubmitted it unchanged.
  - Guides: each guide and policy the stage text names prints as `<label>: GUIDES/<file>#<section>` in the References block,
    after the symbols (a lookup block; a guide whose path the duty already prints is not repeated). The file keeps the
    stage's other guides where they were.
  - Backchain: the planning guide, the resources or the audit resource, the loop-resource status (only where the text cites
    its "Loop resources" line) and the graph check print with the paragraph or line that cites them, ahead of the list of
    results the stage builds on.
  - Release stages: the return route, the plan-return, review-return and return commands print in the head of
    release-plan, release-check, release and handoff; the delivery contract's lines (necessity, authority, obligations)
    print in the head of the stages whose done the release gate refuses on them (release-plan through handoff).
  - Implement (inline): the step's own criteria print by value under the Step line; the quoted hand-off names them by ID,
    so the text prints once. The Improve hand-off still quotes them whole.
  - Revisits: after a revise, the first head of step-plan, test-spec and implement prints four lines: why it is back (the
    revise result's summary and path), its previous accepted result (or none), the IDs the redone step plan and test spec
    added, removed or changed, and "Keep unchanged rows with their IDs". The Done-when "carried over" line names the
    stage's own previous result.
  - Room: the pass, floor and ratchet rules are one shorter line each (every clause kept), and document and verify name
    the step-plan path list once ("every step-plan path, plus ...") instead of repeating it.
- ShipLoop's Improve children follow Improve's own stop rule again, the one the bundled Until Loop runtime (upstream 0.10.0, vendored unchanged) applies: a review ends after two consecutive trivial passes, or after a first pass that is trivial and leaves the workspace unchanged. The one-unchanged-pass rule and its stricter gate for code reviews, which earlier notes on this line announced, do not ship.
  - Every Improve child starts at `required_trivial_reviews: 2` with the two-pass exit and repeat conditions, whatever stage it reviews; its contract lists no `candidate_paths`.
  - The import takes the last two review files, or the one review of an unchanged first pass, and reads the runtime's `trivial_streak` and `unchanged_first_pass`; the change gate and the restart route key on an unchanged first pass.
  - The Improve handoff's pass and evidence lines, and the README and Improve-stage reference, say the same.
- The Improve handoff opens with what a child that lost its context needs: the read-with-a-file-tool sentence, `CHILD` (the child's directory), `ROUTE` (the Improve skill's ShipLoop route file), the one command to finish, and when to open the route; the review focus follows within the first 4,500 characters with the commit and complete commands, and the `improve-pass` command that ends each review pass follows the commit command under Commit. `CHILD` is defined once, on that top line (no longer in the References block). The text that was the same in every handoff (ownership, recovery, the stopped-child route, exclusions, the `final_result` rules and the fixed review inputs) moved to the route file, so the implement handoff drops from 33 KB to 18 KB and the planning handoffs from 27 to 12 KB. A child directory is `<stage>-<last 8 characters of the reviewed action>` (`implement-5e2f1a9b`) directly under `.shiploop-improve/`, not two 36-character IDs. An Improve child that started under the earlier layout is restarted with `improve-start --restart-stopped`.
- New `improve-pass` verb: after each Improve review pass the model writes `review-<n>.md` and runs it; ShipLoop checks
  the recorded improve-skill call before any runtime `done` exists, commits the pass's edits, writes `checks.md` for an
  unchanged tree (and refuses one older than the last edit), composes the runtime report and prints the runtime's `done`
  and the stage's `complete`, literal and absolute. `complete` writes `RUN/improve/<action>/passes.md` at import, and its
  skill-call refusal of an ended loop names `improve-start --restart-stopped`, which now restarts such a loop. The
  implement-step review focus gains a bullet for an unexercised language or library behaviour.
- Packets name the knowledge files and the request by their files instead of quoting them whole (packet review 2026-10-17,
  owner decisions D1 and D2; units U1 and U2).
  - A packet lists each knowledge file it reads (`HOME/spec.md`, `environment.md`, `architecture.md`) by path, size and table
    of contents: every heading, with the R-<n> or AD-<n> entries under it (a run of list entries as `R-1..R-6`). It quotes by
    value only the requirement and decision entries the stage follows. On the recorded Salesforce run the whole quotes were
    53% of all packet text and sat where no print reached; the model reopened the files every time.
  - The spec and architecture diff since the run began names a file that is new since the baseline (its diff is the whole
    file) with its size and contents instead of printing it, at every stage that reads the diff (release-verify printed
    35 KB of it on a first run). A file that existed at the baseline keeps its changed sections, uncut.
  - The original request is quoted whole only at intake, spec and plan (and in the Improve handoff of spec and plan). Every
    other packet prints one line naming `RUN/request.md`, which holds it verbatim with its sentence index; the Improve
    handoff adds the delivery contract's exclusions line beside it when the run has one (a producer packet already prints
    it in its delivery block).
  - The Improve handoff names the reviewed stage's packet (`RUN/packets/<action>.md`) and result (`RUN/inbox/<action>.md`)
    and the knowledge files with their sizes instead of quoting the producer's knowledge files and hand-offs again; it keeps
    by value the criteria the stage was handed, and on a revisited step plan it names the previous accepted result and the
    revise result. A long-home handoff falls from 42-60 KB to about 20 KB.
- The Until Loop block of every inner-stage packet has one start route on every host, and it leads with the command. This
  replaces the Claude Code route that the earlier loop-block note describes (the Skill tool, skill `until-loop`): the recorded
  Claude run called it, got `Unknown skill: until-loop`, searched `ADAPTER.md`, and wrote the stage's result before the loop
  had run; no skill-craft install registers a skill of that name.
  - The block now reads: heading `Until Loop (no iteration limit; the loop script counts the iterations):`; the RUN line (`RUN
    the Until Loop now, once, before any work, and do this stage's work only inside it`, with the foreground command rule and
    the active-receipt clause: if the receipt already exists and is active, run its `next_argv` instead, because a second start
    resets the loop); the literal start command, `python3 <runtime script> start --receipt <receipt> < <contract>`; the follow
    line (follow each packet it prints, run its `done_argv` as printed, until the receipt says complete or stopped; the argument
    is already in the Contract file, do not edit that file or the receipt); the argument between the two marker lines; the
    result line; and the exit-evidence sentence.
  - The result line lists the five fields of the runtime's done report with their values (classification, exit_assessment,
    continuation_assessment, evidence, handoff), so the report is written once and not looked up in the runtime's output.
  - A packet read after the loop started prints the resume line (`do not start it again (a second start resets it)`, then run
    the receipt's `next_argv`) in place of the RUN line and the start command, and its result line names `next_argv` alone: a
    literal start command under a read-again packet invited a second start (measured: it sent `action_number` 2 back to 1).
  - The per-host line is gone (`shiploop_loops.HOST_LINE`). The three places outside the block that said `/until-loop` (the
    inner stage's done-when line, the test stage's where-and-floors line, the SKILL.md and README descriptions) say "the Until
    Loop argument"; SKILL.md "Stage Until Loops" no longer names a tool.
  - The loop contract JSON, its hash and the Improve start contract are unchanged (checked for all eight stages).
  - Each looped stage's printed head and whole text are 246 characters longer (245 for test); the journaled head table
    (`test/shiploop_e2e/head_table.json`) is raised by the same amounts.
- The Until Loop block of every inner-stage packet now says what to run, with what, and what the result is, so a model that
  lost all context acts on it without opening the Until Loop card. Before, it said `INVOKE /until-loop NOW with the argument
  below`, indented the argument's lines among prose, and sent every host but Claude to the 24 KB `ADAPTER.md` for the
  command (the last live Grok run read that card 6 times and the Improve skill 7 times to learn it).
  - `RUN the until-loop skill now, once, with exactly the lines between the two markers`: the argument sits between
    `----- BEGIN until-loop ARGUMENT -----` and `----- END until-loop ARGUMENT -----` and holds the Work, Exit when, Repeat,
    Contract and Receipt lines and nothing else (no indent, no prose between them).
  - Claude Code: the Skill tool, skill `until-loop`, with that argument. Any other host: the literal start command, on its own
    line, `python3 <runtime script> start --receipt <receipt> < <contract>` with the real absolute paths (the command a failed
    `complete` already prints), then each packet it prints until the receipt says complete or stopped.
  - The result: when the Receipt says status complete (stopped: report it), keep it in `evidence_refs` and run the Callback
    command; if that refuses because of the loop, run the start command again (an active receipt: its `next_argv` instead).
  - A packet read after the loop started leads with the resume line (do not invoke it again) instead of the RUN line: the
    runtime does not refuse a second start for one receipt, so a literal start command must not sit under a RUN line then.
  - The closing rule keeps its obligations and adds that the receipt is not to be edited; the old "start the loop again"
    sentence became the result line. The heading is `Until Loop (no iteration limit):`.
  - To keep the step-plan head under the host's 20,000-character cut, the head's pointer sentence is shorter (same
    obligations) and `packets.py --offline` writes the loop contract before it renders, as `emit` does, so an offline
    packet no longer ends with "The loop contract is missing".
- A packet's printed head, its whole print and its packet file are now built from one ordered list of blocks, so a model that
  sees only the first part of a print has what it must act on, on every host and at every run-directory length.
  - Order: the stage line, the callback, the goal and done-when, the Until Loop block, the keepalive marker and status, the
    duties and rules, the stage's own input, the result template with its outcomes and fill rule, the pointer lines; then
    what the file repeats whole, cut first: the References block, the progress view, the pause command, the quoted knowledge
    files and hand-offs. A head keeps every block up to the template and as many of the rest, in that order, as fit 20,000
    characters (the most Grok gives a model whole; above it Grok drops the middle) at a normal install; the packet file has
    them all. Before, the step-plan head was 20,638 characters inline and 22,320 on the ask-agent route at that install and the
    Until Loop start command sat past character 19,900.
  - The head now carries what the stage works on and the file alone held: the work item with a 400-character excerpt of its
    context; for an inline implement step its task, paths, skills, check commands and lint command; the test stage's count
    rules, floors and base-run rule; the verify rerun list, commit scope and lint mode; the carry-forward queue rule; the
    validate-existing mismatch rows; the lessons of the last Improve review.
  - Every print, whole or head, ends with the line `=== end ShipLoop head ===`: a print without it was cut, by the host or by a
    pipe such as `head -N`. The packet file does not carry it.
  - On the ask-agent route the Backchain route paragraph (step-plan, carry-forward, product-acceptance) prints after the result
    template; a one-line stub stands where it was.
  - Step-plan duty 9 keeps the unconditional record topics and, for an item that adds or moves code or stored data, replays a
    pinned value, or changes interactions, UI or service state, names the new `references/plan-record.md`; the three
    conditional topics moved there word for word.
  - `shiploop_protocol.OUTPUT_LIMIT` (16,000) is the limit of a command's list output; it was the navigator's whole-print limit
    by name, which stays 16,000.
- A packet carries one progress block instead of the status block and the narrative side by side (packet review F6:
  28 of 36 packets of a live run carried both, and they said the same).
  - A milestone packet carries the run narrative only. Every other producer packet carries one status line,
    `Where: … · Next: …`, the status block's Where and Next rows. `status.md` and `shiploop status` keep the full block
    unchanged.
  - An Improve packet carries neither. Before, 8 of 11 Improve packets repeated the narrative of the stage they reviewed:
    the milestone test reads the last accepted step, and an Improve child does not change it until it completes. An
    Improve child's packet is no longer a milestone; a stopped run still is.
  - The Claude Code status hook reads the narrative or the status line from the packet. It shows the narrative at a
    milestone and a two-line summary otherwise (`ShipLoop ▶ <where>` and `Next: …`; `shiploop status` still adds what
    finished). Its shell gate now starts on a packet header or a status block.
  - The last accepted transition in the packet file prints its summary even when it is as short as a headline. That
    summary was left out because the Done row showed it, and the Done row has left the packets.
- ShipLoop runs each recorded test command once per run, and `complete` no longer reruns a passing `--check-only` run.
  - A step plan, system-test-author or release-plan result that records the same command string twice keeps one row: rows
    in one suite fold together, and a regression row that repeats a focused row (its IDs all IDs of the focused one) folds
    into the focused row, which then says `regression: true` and lists as "(also recorded as regression)". The one row
    checks the union of the IDs and criteria and the larger `min_tests`; the system-test drift check still runs it as the
    default suite. A check and a test-runner row, a regression row with IDs of its own, or rows that differ in
    `host_dependent` stay apart. In the packet review's run the step plan's 10 rows became 7 and the command listing
    5,360 characters 4,204.
  - `complete` takes the action's passed `complete --check-only` test run instead of running every recorded command
    again when the command list and the working tree (tracked and untracked files, not ignored ones; the tree the
    check-only run started on or the one it left) are unchanged (owner decision D5). The counted `verify<N>` record says
    `reused` with the check-only record's path, time and tree; the test stage prints a `Gates: candidate: reused ...`
    line, and the check-only output says the next complete takes the run while nothing changes. A reused run is held to
    today's floor, and one the floor would refuse is run again. The test stage's base run and mutation check, and
    release-verify's consumer checks, still run at complete.
- An OpenCode session started from a Claude Code shell is no longer held to the Skill-call record when an Improve stage is completed. It inherits Claude's session variables but has no Skill tool, so the exit the refusal named could never be taken; its own `OPENCODE` marker now wins over the inherited Claude session, as the Codex and Cursor markers already did. A test derives the host list from the hook installer's table and fails when a non-Claude host has no nested marker.
- Every ShipLoop packet, the Improve packets included, now carries two lines directly under its first line: the owner rule
  ("concise and exact; no restating", keep every command, path, ID and expected value) and a pointer to the run's
  `context-index.md` to read first after lost context or any doubt. The mid-packet "Run context index" line is gone; the
  pass-log line keeps its own line.
  - `context-index.md` is now the run's master index. It opens with a map of about 3 KB: the current stage with its packet
    file, the next and recovery commands, and one row per file or folder of the run, per knowledge file and for the skill's
    guides, each saying what it holds and when to read it. The run's record (request, accepted results, work items) follows.
    It stays a derived view that every save rewrites; `emit` writes it when a run lacks it.
  - A model that lost its context used to have no single place to learn what the run's files are: in the last live run it
    never opened the index (0 reads across five compactions) although a mid-packet line named it.
  - Reading pins moved with the lines: the callback is now the third line after the header, not the first, and the packet
    anatomy classifier knows both lines.
- Each gate the 2026-10-17 packet review found unstated is now stated in the packet before it refuses, and its refusal names the way out (packet-review units U6 and U8).
  - Delivery authority: the authority's `target` and `operation` are the contract's. The templates leave them out and ShipLoop fills them in; given, they must still match, and the mismatch refusal says to leave them out. The run was refused twice at intake for an authority that restated them in other words.
  - release-plan, in a run with a delivery contract: while the contract's necessity is unresolved, or required with authority not approved, its Checked-by line names the gate, the template carries the replacement contract that settles it, prefilled from the accepted one (supersedes, correction, a required effect, identity and behavior row for each kind it lacks), and the stage's own `complete` and `--check-only` refuse a result that leaves it unsettled. Before, this was refused only when the Improve review was imported, and the run read the delivery script 7 times to learn the shape. The invalid-necessity and invalid-status refusals list the accepted values.
  - The outer reruns' Checked-by names the list they rerun and its count: release-verify's `reruns the N commands in release-plan's consumer_checks`, or `none recorded, so none runs`, and the same for system-test's system_commands. Before, it said "every recorded test command".
  - Verify duty 1 says to write the result to `RUN/inbox/<action>.md` first, because `--check-only` reads that file. A missing result file is refused with `no result file at <path>` and what to write, instead of "navigator result is unavailable".
  - `complete --notes` takes a file path: its help says so (`--notes FILE`), and text passed as the value is refused, naming the file the handoff names.
  - Removed: the result template's `# ShipLoop navigator result` heading (owner decision D4: nothing parsed it; the template is the fence alone), the pointer line's "or you need the duties or the template" (every head carries both), and the `git -C <checkout>` in the rollback recipes, which are now plain `git` run from the repository root, matching the rule beside them.
  - Reworded: the Improve packet's invocation is host-neutral, with the argument on its own line and each host's route on equal terms (it used to lead with a Claude Code example); system-test's "Deploy not to unblock a test" is now "Add no deploy to unblock a test (a recorded command's own deploy step runs as recorded)"; plan's UI default follows the ambition the request states and stays rich only when the request states none (also step-plan's interaction bullet and the Plan record guide); plan item 13 asks for the module format only where the language has more than one.
- Generic ShipLoop text no longer names a platform; the examples live in the platform cards.
  - The release-plan duties say "granting a role or permission, activating an app or menu entry" and "app or menu entry name and
    URL path" instead of Salesforce's permission set and App Launcher; release-check's dry-run example is "the deploy tool's validate
    or check-only mode"; the release-plan `consumer_entry` refusal and `references/consumer-delivery.md` give a generic tab example.
    `references/platforms/salesforce.md` keeps those examples and gains the `consumer_entry` App Launcher route.
  - The `node --test` reporter example leaves the step-plan duty, `COUNT_RULE` and the base-run refusals for
    `references/platforms/node-express.md`; the packets point at `GUIDES/platforms/`. Jest and pytest stay as generic examples.
  - `shiploop_test_counts.READERS` is the reader table and `RUNNERS` the list generated from it; the refusal for an unreadable
    focused command names the runners from it, and a test holds the reference's runner list to the table.
  - A new lint, `test/shiploop-domain-words.test.py` with `test/domain-words.json`, refuses chess, example-app, Salesforce and
    host-automation words anywhere under `skills/shiploop` outside `references/platforms/`, the guidance selector's index row and
    the README's platform link.
- The Salesforce platform card now names the Apex test reporter ShipLoop can read (`--result-format tap`; the default table and `human` put the outcome after the name and are refused as unread) and says an org-run test cannot fail on the item's base unless the command deploys the tree, so `red_na` with its reason is the route. The test stage's refusal for a test whose outcome cannot be read now points at the platform card under `references/platforms/`.
- A packet no longer says a thing twice, or carries a note the run has no use for yet. Each cut has a script that proves the
  text is elsewhere in the same packet or that no stage needs it.
  - A followed `R-<n>` or `AD-<n>` entry whose exact text sits in the whole-file diff the same block prints below it is listed
    by ID ("each entry is in the diff of HOME/spec.md below"), as one in a file the block quotes whole already was. The
    document and verify packets print the spec diff of a new spec and no longer repeat the followed entries inside it (on the
    long-knowledge fixture the hand-off block of each falls from about 38,000 to about 29,400 characters; a modified file's
    diff, which holds only changed lines, still leaves the entries' text where it is). One item's implement steps share one
    `not_covered (<item> implement)` label, so the test and verify blocks no longer repeat a label that names the item and the
    stage and nothing else.
  - "Current planning sources" prints only for a run with a planning reconciliation. The stages up to and including `plan` listed
    every planning stage, most of them "no current accepted result" because they had not run; the current results are the
    "Results this stage builds on" lines of the References block, and a reconciliation is the only event that retires one.
  - The last accepted transition drops its "Summary: as the status block's Done line shows." line (the summary prints only
    when it says more than the Done line), and the Improve lessons print one line each, with no blank line between them.
  - The consumer-delivery block prints whole only where an observation can be declared or a failure retained (system-test,
    product-acceptance, release-plan, release-check, release, release-verify, operations, handoff), at plan and at
    system-test-author (`consumer_delivery.WHOLE_BLOCK_STAGES`, computed from the observation tables). Every other stage
    prints the anchor, the record, the obligation IDs with their phase and the standing exclusions, plus any replanning or
    recovery notice; the contract, authority and observations are in the record the anchor names.
  - A packet that carries a stored lint record prints its findings, the verdict, the gate rule with the `lint_waivers` shape
    and the rerun command, and leaves the scope, coverage, tool, command and Git-plumbing sections to the record, with the
    command that prints it whole. A record whose tool failed or timed out, and a block of several pages, print whole.
  - An inline implement packet names each later step by its id and the paths it owns instead of its task (the task is in the
    step plan's result); a step without paths reads "(no paths declared)".
  - The test packet prints the shapes of `red_na` and `retired_tests` once, in duty 6. The "Optional at test:" line is gone and
    the base-run and floor rules say "(shape: duty 6)".
- Packets quote what the stage acts on, and the request gets a sentence index.
  - An inline implement step now quotes only its own slice of the item's hand-offs: the criteria the step lists, the
    test-spec cases whose criterion is one of them, and the follows entries its task, those criteria and those cases name
    (R-<n>), with every AD-<n> kept. A line says which step the block is cut to and where every step's criteria are. The
    item's whole set is quoted, as before, on the ask-agent route, when the step lists no criterion the plan defines or
    lists them all, and the follows cut alone falls back to the item's list when the step names none of its R-<n>. The
    implement Improve handoff quotes the same block. On a synthetic two-step item with twenty criteria, step 1's block
    falls from 20.5 KB to 1.4 KB.
  - Every save writes `request.md` in the run directory: the request verbatim, then split into sentences `S1..Sn` as a
    display index (the verbatim text still governs and every packet still quotes it). The intake packet points at it, and
    intake's `complete` (and `--check-only`) prints `ShipLoop request notice: ...` naming each sentence the summary does
    not cite (`S2-S4` and `S2 to S4` count as ranges). The notice never refuses. The master index lists the file.
  - system-test-author's "Results this stage builds on" lists each completed item's step-plan, test-spec and test result
    and its latest candidate run, and duty 1 says the records in force are the ones listed there, instead of sending the
    model to search state.md's history.
- A model no longer types, and ShipLoop no longer prints, paths the script already knows.
  - The producer callback has no `--result` flag. Its label names the one path to write, absolute (`Callback for this stage (run
    once after its work, with the result written to <run>/inbox/<action>.md): python3 <cli> complete --run-dir=<run> --action=<id>`),
    and `complete` reads `RUN/inbox/<action>.md` when `--result` is left out. The flag is still read when given, and any other path is
    still refused.
  - A path in `evidence_refs`, or in an assumption's `evidence`, may lead with `RUN/`, `HOME/`, `WORKTREE/` or `GUIDES/` (the
    packet's symbols). ShipLoop expands it before any check, checks that the file exists and stores the absolute path; a leading
    all-capital word and a slash that is none of those roots is refused by name. The same expansion reads an Improve stage's
    `--final-result`, where `CHILD/` (the review's directory) expands too.
  - An inner stage's Until Loop receipt is listed in `evidence_refs` by ShipLoop when the result leaves it out, once the loop's
    terminal packet has passed its checks. A result that lists it still keeps one entry. The refusal for a loop that never ran no
    longer asks the model to list the receipt.
  - The terminal stop is the Pause command with its verb changed: the packet's Halt line reads `Halt (terminal; only on the user's
    explicit stop): the Pause command with `halt` in place of `pause`.` and no longer repeats a second command line.
  - The test packet's red-check line names `python3`, like every other printed command, not the interpreter path of the host that
    rendered it.
  - An Improve handoff has its own symbol, `CHILD` (the review's directory), defined in its References block; the opening, receipt,
    owner record and review-file lines print as `CHILD/opening.md`, `CHILD/packet.json`, `CHILD/reviews/review-<n>.md`. Its commands
    keep the absolute directory.
  - Docs: the README, `references/navigator.md` and `commands/shiploop-complete.md` show `complete` without `--result` and the
    expansion.
- A packet no longer prints a text twice. The hand-off block's "Spec and architecture changes since the run began" diff
  prints a one-line pointer (file, size, section headings) for a living file that is new since the run baseline, when the same
  packet quotes that file whole: such a diff is the whole file. A followed `R-<n>` or `AD-<n>` entry whose exact text is in a
  file the packet quotes whole prints as an ID in one line (retired and superseded marks kept); an entry of a file the packet
  does not quote still prints its text, and so does any diff that is not exactly the quoted file.
  - The block's heading no longer says "the uncut diff"; it reads "nothing cut that is not printed in this packet", which stays
    true when a pointer stands in for text that is printed above it.
  - On a long-knowledge fixture (a 20 KB spec, an architecture, an environment file) the quoted-files-and-hand-offs block of the
    `plan` packet falls from 54,450 to 28,734 characters, `test-strategy` from 48,287 to 26,044, `product-acceptance` from
    51,105 to 28,862 and `test-spec` from 37,840 to 28,532. In the live Salesforce chess run 20.7 KB of the plan packet's
    22.1 KB diff was the spec quoted just above it.
- The step-plan packet again prints the interaction, UI and service-state planning bullet in duty 9 for a work item that may
  change them: a Design basis paragraph or exact section links, rechecking the Interaction design guide's matching
  subsections; baseline and delta; actors, events, connections and state owner; planned recovery checks; for UI the
  component, interaction and skin premises, the design guidance identity and version or digest (or named fallback) and the
  rich interactions planned; the UI decisions the step owns; locators of sources and checks. The packet file again lists
  the Interaction design guide's path.
  - Why: the head budget change moved this bullet to references/plan-record.md to fit the 20,000-character host print, which
    left a UI item's step plan with only a pointer. A model starting with no context rarely opens a pointed-to file, so the
    obligations did not reach the model.
  - When: ShipLoop decides from the original request and the item's title and context. Words for a user interface,
    interactions, events, connections or held state ("client state", "state owner", not the verb "state") mean the item
    may change them. An item with none of these words keeps the short form, the pointer to the Plan record guide alone, so
    its packet does not grow. The node bug-fix case's packets are unchanged.
  - Size: a UI item's step-plan head is 19,862 characters inline and 19,788 on the ask-agent route at a normal install
    (83-character run directory, 96-character CLI path), within 20,000. To fit, it leaves out the lookups and chrome the
    packet file repeats (the results it builds on, the progress view, the pause command), in the head's existing order.
    No duty is dropped.
- Each implementation step is proven by its own command, and the step's packet, its printed head and its Improve hand-off
  carry one Step block.
  - step-plan records `check` on every step: the one command, from the repository root, that proves the step's criteria
    with only that step and accepted earlier steps. A step without it is refused, naming the step. A step's `paths` are
    optional (the parallel chain reads them); when steps name none, the expectations cover the item's own paths. The
    step-plan Improve review flags a check that needs a later step's work or passes by skipping a missing artifact.
  - On the inline route ShipLoop runs the step's Proof when the step reports done and refuses a failure, quoting the exit
    and the output's tail; the refusal gives the loop's start command and both routes (fix and report done, or stop
    blocked and report revise). Each run is recorded at `tests/<action>-step-proof<N>.md`, bound to the action, the step,
    the command and the candidate's working trees; `--check-only` runs it without counting, and `complete` takes a passed
    run whose tree is unchanged. Before importing the step's Improve review ShipLoop runs the Proof again when the review
    changed the candidate, and reuses the record when it did not.
  - The item's check commands leave implement and its step review: they stay with the test stage and verify. The step's
    duty, exit conditions and repeat rule, its Improve focus and `stage_commands` name the step's Proof; the ask-agent
    route's whole-plan Work, repeat rule and gates are unchanged.
  - The Step block (task, the criteria it serves by value with their test cases, what it depends on, its Proof, its
    skills, the accepted steps and the later ones by their first sentence) sits right under Done when, the same lines on
    every surface, with no path fence; the inline step's packet and head end with its Until Loop, whose Work names the
    step's criteria, the R-<n> they serve and the item's AD-<n> ("until each requirement assigned to this step is
    satisfied and none of the others is broken"), and whose first exit condition lists the step's criteria.
  - The step's Improve hand-off names its review base: a `git diff` of the tree recorded when the step began and the tree
    when the review was bound, untracked files included.
  - State version 7: a run saved at version 6 is refused with its reason (its step plans name no check); start it again in
    a fresh run directory.
- A check command now runs from the step that finishes its criteria, not after every step. In the Salesforce chess run
  the step plan had three steps (engine, controller, board); the only check was a grep for the board files, it was
  listed on the first step's implement packet, it could not pass there, and the revise merged all three steps into one,
  so one implement and one Improve review ran instead of three of each. A check naming `criteria` is now due from the
  last step that lists one of them, and later checks are named on the packet as due at their step; a check with no
  criteria (lint, type, build) still runs after every step. The step-plan duty and the implement exit condition say so.
- Every stage's result template now says what its `summary` is for, so a summary records what only that result holds
  instead of restating the request, the spec or the files written.
  - The generic placeholder reads `<decisions, defaults, open questions and owners only this result records; no
    restatement>`. Intake asks for one clause per request sentence, cited S<n>; plan, test-spec and verify carry what their
    duties used to list (the duty text moved into the template, printed once). ShipLoop refuses a summary still equal to a
    placeholder.
  - Intake duty 1 covers each request sentence in one clause cited S<n> instead of copying it. Spec criteria give positive,
    failure and boundary lines only where each adds something, otherwise `n/a: <reason>`. Test-spec states a value every
    case shares once. A step's `task` cites IDs rather than their text; check commands are safe to repeat locally;
    scaffolding folds into the first step that uses it. Step-plan duty 9 opens with the record's status and covers only the
    topics the item touches. Test-strategy: the host's tool listing is the probe that a host tool exists, and IDs use
    characters legal in the runner's test names (`TC_1` where a hyphen is not). Prepare starts each runner in its no-op form,
    not the suite.
  - `--delivery-contract` is added only when the request or the host asks for it.
- Prose paths in a packet print as the References block's symbols. The block gains a fourth symbol, `GUIDES` (this skill's
  references directory), defined once with its absolute value, and its heading reads "References (symbols expand to these
  absolute paths; commands stay literal):". A line that names a file as prose prints `RUN/notes/x.md`, `GUIDES/navigator.md#anchor`,
  `HOME/spec.md` or `WORKTREE/SHIPLOOP.md` where it printed the absolute path: the pass-log line, the work-queue and planning-source
  lines, the previous-result lines of a replan or revise, the Run rules' State and knowledge-index line, the guide and policy lines,
  the test rerun, floors and inherited-learnings lines, the "Excerpt only" pointer and the evidence bullets. The Improve handoff
  file does the same (it carries the same block).
  - Always literal, because hooks and the loop runtime read them: the callback and every command line, the Keepalive marker, the
    "Full packet:" line, the Progress view link, the `evidence_refs` example, the `/until-loop` argument block, the
    `/improve ShipLoop Improve: ...` line and the index pointer. The list of lines that become symbols is closed (a new line that
    prints a path stays literal until it is named), and a packet without the block (done, halted, the Improve packet) is unchanged.
  - On the 24 whole renders of the node-fix-bug case the change is -4,507 characters (-2.9%); on the live Salesforce chess packet
    files it is -3.4% (the live run's long plugin-cache and run paths repeat more).
- The test stage's three gates now say what they did, and no text the model reads shows the refused-run cap.
  - `complete` at the test stage prints one `Gates:` line per gate result after the next packet (after the `--check-only`
    sentence for a check-only run): `Gates: base: skipped (no item base was recorded ...)`, `Gates: candidate: [focused] ... ->
    passed (3 ran, floor 3)`, `Gates: mutation: 2 of 3 mutants of the changed product lines killed ...`. Before, the three
    summaries were discarded, and a base run or mutation check that did nothing (no item base, no focused command, no changed
    line a mutation operator matched) wrote `disposition: passed`, the word a proof files. Such a record now says
    `disposition: skipped` with `passed: true` (every reader of `passed` and of `could-not-run` is unchanged) and keeps its
    reason under `skipped`. The E2E harness (`fidelity.gates_not_exercised`, `metrics.skipped_gates`) counts a record by either
    marker.
  - The refused-run tally prints the count and what it counts, never the cap: the test packet's "Refused runs ... 0 of 11"
    line is gone at zero and reads "Refused runs for this action so far: N (base, candidate and mutation runs together); if
    they keep coming, <the stage's route out>." above it (the old text said base and candidate only; a refused mutation check
    counts too). The same wording replaces the cap in the test rerun list, both refusal tails of `verify`, the tails of the base
    run and the mutation check, and the two "does not count" sentences. The cap stays in the script: `ShipLoop test run: ... was
    refused N times; done is no longer accepted` still names the route out when it stops accepting done.
  - The test result template's `summary` placeholder asks for what no ShipLoop record holds (the tests added and what each
    asserts, the test decisions retained, refined or superseded, any test changed to pass a run and why) and the test stage's
    duty 2 no longer asks for the decision locators and the step plan in `evidence_refs`, which no gate reads and the next
    packet lists itself. A new ledger row, `test-summary`, keeps both obligations in the packet.
- The test-spec stage no longer prints an example ID anywhere a model might copy it, and its refusals and head now say which
  requirements the living spec holds.
  - A refusal about a test case printed a literal example row with `"requirement": "R-3"`. A model copied it ("Requirement is
    expected as R-3; I'll use it"), found the spec held no R-3, and wrote a spec entry to match, which ShipLoop committed.
    Every printed shape of a case now holds placeholders only (`"id": "<a focused command ID>"`, `"criterion": "<a step-plan
    criterion id>"`, `"requirement": "R-<n>"`), the same text the template prints, and a case that keeps one is refused as a
    template placeholder like the oracle, red and green fields already were.
  - The refusal for a case with a missing, unusable or unknown `requirement` ends with the IDs `HOME/spec.md` holds (`lists R-1,
    R-2`; a retired one is marked), or, when it holds none, `lists no R-<n> entry: report revise naming the missing
    requirement`.
  - The test-spec result template has one row per focused-command ID of the item's step plan (the first twelve; the packet names
    the rest). Each row carries the ID, the one criterion the plan's focused commands list for it, and the requirement when that
    criterion's text names exactly one R-<n> the spec holds; the model fills the oracle, RED and GREEN and may change any field.
    An item whose plan lists no focused ID prints `"test_cases": []`.
  - The test-spec packet lists the spec's requirement IDs with the first 60 characters of each entry beside the template (the IDs
    alone for a spec so large the line would pass 2,400 characters), so a printed head that drops the quoted spec still shows
    them.
  - `complete --check-only` on a test-spec result prints a counted notice (`ShipLoop coverage notice: Criterion C2 has no test
    case ...`) for each step-plan criterion that no case names, no recorded non-focused command lists and no open item of the
    result mentions. A notice never refuses.
- A producer packet now opens with two pointer lines, the callback and the owner rule, in that order, whether it is printed whole, printed as a head or read from its file: `Lost context, or unsure? Run <CLI> next --run-dir=<RUN> (it reprints this step).`, then `Full packet: <RUN>/packets/<id>.md - ...`, which says when to open the packet file (a print that was cut, the duties, the template), what else it holds, and the lookup rule that used to close the head. The callback is the third line after the header and now gives its reason: run it exactly as printed, adding only `--check-only`, with no pipe, redirect, `;` or shell variable, because its output is the next stage's instructions and the status display reads the command.
  - Before, the first lines pointed at the 46 KB `context-index.md`, which a model never opened (0 of 103 listed pointers were followed), and the `next` command sat in a footer that a cut print lacked; commands are followed and files are not, so the command comes first. The References block gains one `Run records:` line naming `reference.md` and `context-index.md`, which line two relies on.
  - Gone: the index pointer, the head's footer (its recovery line, its bare `Full packet:` line, its first sentence and its standalone "Never end the turn while a ShipLoop command is still running", which the rules already say). The Improve packet that is bound carries neither pointer nor owner rule; one that asks for a bind or a restart keeps the `next` pointer; the paused, halted, blocked and done packets keep it with the owner rule.
  - A complete print still ends with the line `=== end ShipLoop head ===`; the pointer sentence now quotes it, so the E2E harness reads it as a line, never as text.
- Acceptance procedures are checked where they are written: a procedure whose actions are named but cannot all happen is
  found and revised in planning, not discovered at release.
  - The planning review focus, which the spec and test-strategy duties hold and every planning review (spec,
    test-strategy, plan, step-plan, test-spec, system-test-author, release-plan) prints, gains one condition: walk an
    ordered procedure from its stated start (can the actor reach that start under recorded authority, can each action
    occur in the state the preceding actions leave, can the chosen observer see the expected result?), record an
    unreachable start as an open prerequisite, revise an invalid action or oracle, claim no execution from a plan, and
    treat an observation made before its setup changed as stale.
  - test-spec applies it to its own cases (new duty item 4; the later items are renumbered 5-8), and its loop gains the
    exit condition that each case's procedure can happen as written from its stated start, or its unreachable start is an
    open item. A forbidden action stays its own failure case. A procedure another record holds is cited by its locator in
    the case's `oracle` or the open item's `check`, so implement, its Improve, test, verify, system-test-author and the
    open item's consumer use that one procedure.
  - test-strategy writes a consumer interface case with its start (actor, entry route, initial state) and ordered
    actions under `## Real-boundary checks`, with an ID later stages cite.
  - The test-case planning guide gains a Procedure validity section: the six facts a procedure states (start, actions,
    oracle, observation, ownership, evidence), validity kept apart from execution, and three faults to look for.
  - Unchanged: a test case keeps exactly its six fields (a `procedure` key is still refused), and an opt-in consumer
    check stays outside the focused command set.

### shiploop-e2e-audit 0.7.4

- The Grok adapter recognizes `shiploop improve-pass` as a ShipLoop command, so traces that record an Improve pass are attributed; the host trace fixtures pin the new adapter hash.
- The audit recognises a validate-existing stage that ShipLoop recorded itself by the opening words of its summary, so it
  accepts both the shorter sentence the engine now writes ("... and each matched its state.") and the longer one an
  earlier ShipLoop wrote ("...; validate-existing was recorded without running it. Records: <path>"); before, only the
  longer one counted and a run of the newer engine was reported as missing a callback for that stage.

### shiploop-run-review 0.2.3

- The export recognizes the host-neutral Improve packet as the compact-handoff layout: `1. Run the improve skill on the <stage> result with this argument, ...` with the argument `ShipLoop Improve: <handoff>` on its own line, as ShipLoop prints it since the 2026-10-17 packet review. The earlier `For example, on Claude Code:` and `/improve <argument>` lines are still recognized for saved runs.
- The generated stage catalog (`defaults/stages.json`) carries ShipLoop's corrected spec goal, which no longer names a
  `FEATURE/spec.md` folder: ShipLoop derives a run's requirement ID changes from the spec diff.
- The generated stage catalog (`defaults/stages.json`) carries ShipLoop's implement row as it now stands: its goal no longer
  names the step's paths, and its complete runs add `step-proof`, the step's Proof that ShipLoop runs at done.

## 2026-10-17

### skill-craft 2.5.4

- Skills: improve 0.4.4

### improve 0.4.4

- Clarify how Until Loop composes separate work, success and continuation conditions from a request and accepted clarifications, while retaining literal stop and check obligations. Refresh the vendored Until Loop runtime to 0.10.0; Improve keeps its existing isolated callback mode.

### skill-craft 2.5.3

- Skills: backchain 0.6.5

### backchain 0.6.5

- Run package-local goal and confirmation comparisons through Until Loop's existing exit
  checks. Retain candidate-bound comparison evidence for every review, while keeping
  confirmation repair authority and useful chunk boundaries in the semantic review.
  Clarify that preserving seed labels does not authorize moving their implementation into
  discovered prerequisites, and freeze live-check commands as prepared inputs.
  Reuse scripted artifact checks in live runs, and keep confirmation criteria within the
  request and governing sources.

### skill-craft 2.5.2

- Skills: improve 0.4.3

### improve 0.4.3

- Vendor Until Loop 0.9.0 runtime helpers while keeping standalone Improve on its isolated callback mode.

### skill-craft 2.5.1

- Skills: backchain 0.6.4

### backchain 0.6.4

- Recheck implementable chunk boundaries on every planning review and after repairs.
  Split oversized work along real prerequisite and deliverable boundaries, preserving
  serial/parallel dependencies, outcome coverage, confirmations, and existing edit bounds.
  Add repeatable chunk fixtures, preservation and lifecycle regressions, and an explicit
  native live-check entrypoint; keep model evidence distinct from hermetic checks.
  Preserve unaffected confirmations verbatim and keep unrelated context chunk findings
  advisory, correcting failures observed during the live regression workflow.

## 2026-10-16

### skill-craft 2.5.0

- Skills: shiploop 1.5.0

### shiploop 1.5.0

- ShipLoop commits every file it is asked to commit. Before, any file whose text matched the credential screen (a line such
  as `Auth: sf login (alias de)` or `signature: static` was enough) was unstaged and left out of the item commit, the
  knowledge-home commit, the Improve review's commit and the late-file commit that `plan-return` makes, and a notice told
  the model to reword the file and commit it. A file left out that way kept the return off the user's branch (the return
  fell back to the working-tree route) and left the model a hand-commit to do, which the packets forbid.
  - `plan-return` no longer takes a `fresh` list of skipped paths, and no output says "Not committed, they look like they
    hold a credential".
  - The Return route sentence reads "plan-return commits files left uncommitted, so commit nothing for the return." The
    exception for a file it reports as not committed is gone.
  - Paths ShipLoop never commits are unchanged: run evidence, protected paths and the caller's exclusions.
- ShipLoop refuses no submission or commit message because its text looks like a credential, and no packet says it does.
  Before, a stage result, a prompt, an Improve opening or final result, an `improve-commit` message and any line of
  `docs/shiploop/` was screened for an "explicit credential pattern", and `auth`, `token`, `signature` or `sig` followed
  by `:` or `=` and a word counted as one unless the word was on a short list. Ordinary documentation such as
  `Auth: sf login (alias de)`, `access token: not printed` or `Password: bcrypt, cost 12` was refused, and the model had to
  reword it before the run could go on.
  - The Checked-by line of every stage reads "the usual faults (no outcome or summary, or an absolute evidence_refs path
    that does not exist)"; the gates for `spec`, `plan` and `step-plan` no longer add "or that looks like a credential".
  - The Improve packet's checked-by sentence no longer lists "credential-looking text" among what `improve-commit`
    refuses; the knowledge-home line no longer says ShipLoop "screens them for credentials".
  - The architecture duty keeps one positive instruction: name a credential by its alias or mechanism, never its value.
  - `workspace start` and `init` take a prompt that mentions a token or a key.
  - The progress page and the lint output still redact credential-like text; they are display only and refuse nothing. The
    terminal status block, the narrative and the run files (`state.md`, `status.md`, `timeline.json`) print what was
    submitted as written, as they did for text the old screen let through.
  - `commit_paths` commits every path it is given, including a file named like `.env`. What keeps secrets out of the product
    commit is the `review-return` keep/exclude choice and the duty to keep credentials out of the product commit.
- On Claude Code, ShipLoop now enforces that the improve skill is invoked at every Improve stage, instead of asking for it in
  the packet. In the 2.1.0 live run 3 of 4 Improve reviews were written by a script that reported to the runtime directly, and in
  the 2.4.0 live slice the skill was invoked for 1 of 4 stages; changing the packet's wording did not move either.
  - A new hook, `scripts/shiploop-skill-call` (`PostToolUse` on the Skill tool, declared as `after-skill` in
    `host-hooks.json` for Claude only; `shiploop-hook install --host claude` adds the same entry), appends each Skill call
    of a session the keepalive hooks bound to a run to the run's `skill-calls.jsonl`: time, skill (`skill-craft:improve`
    and `improve` are one), argument, tool-use id, session and, for a subagent, its id. It never blocks the call and writes
    only inside the bound run directory.
  - `complete --action=<improve id>` refuses until the record holds a call to the improve skill made after that Improve
    stage started whose argument carries the stage's handoff path or action id. The refusal's first line names the Skill
    call to make and the command to run after it.
  - Where no record can exist (Grok, Codex, Cursor, OpenCode, no hooks, hooks turned off with `SHIPLOOP_KEEPALIVE=off`,
    hooks installed before this one, or `delegation: ask-agent`, where a fresh worker runs the review) nothing is enforced,
    and `complete` says so once per run when it accepts the import.
  - Codex and Cursor started from a Claude shell inherit its session variables but have no Skill tool, so their own
    markers (`CODEX_THREAD_ID`, `CODEX_SANDBOX`, `CURSOR_PLUGIN_ROOT`) exempt them. A hook reading closed or non-text stdin
    exits 0 with nothing recorded. The refusal reminds the model to keep its `--final-result`, `--notes` and `--no-commit`.
  - The hook generator accepts the new `after-skill` event (Claude only) and refuses it for any other host.

### skill-craft 2.4.1

- Skills: shiploop 1.4.1

### shiploop 1.4.1

- The head printed for a packet longer than 16,000 characters now leads with the stage's duties and rules. Before, the head
  left them in the packet file: for all five such packets of a node-fix-bug item (step-plan, implement, test, verify,
  carry-forward) the duties began 10,400 to 15,000 characters into the file, so a model that read only what was printed
  never saw what to do. The order is now goal, status block, duties, result template, pointers, loop command; the quoted
  knowledge files and hand-offs are dropped from the head first when it would pass the limit.
  - The ask-agent opener reads "Execute the prompt in a fresh context." where it read "Clear and then execute the
    prompt.", which contradicted the rule that no packet pauses for a context clear.
  - The Improve packet says to invoke the improve skill at every Improve stage and not from memory of an earlier one. In
    the last live run the model invoked it for 1 of 4 stages.
  - The head closes with `=== end ShipLoop head ===`, so a reader can tell a whole print from one cut by a pipe. The
    E2E harness reads a head to that line (`counters.head_or_why`, `flow.py`) and still reads saved heads of the older
    layout to the status block.
  - The head's footer and SKILL.md no longer tell the model not to re-read "the Improve card"; the Improve stage's packet says
    to invoke the skill every time.

  Two smaller wording changes ship with it. The opener of every packet now reads "Execute the prompt in a fresh context."
  (it said "Clear and then execute the prompt.", which contradicted the packet's own rule never to pause for a context
  clear). The Improve packet now tells the model to invoke the improve skill at every Improve stage, not from memory of an
  earlier one. The E2E harness readers follow the new head to its closing line.

## 2026-10-15

### skill-craft 2.4.0

- Skills: improve 0.4.2, shiploop 1.4.0, shiploop-e2e-audit 0.7.3, shiploop-run-review 0.2.2

### improve 0.4.2

- On a ShipLoop Improve stage the child is already started: ShipLoop writes the opening and starts the runtime at the
  transition. The skill continues the child from its receipt and never writes the opening or runs `improve-start`.
  Lessons and a revised result go to the Improve stage's `complete` (`--notes`, `--final-result`).

### shiploop 1.4.0

- Improve is now a stage of its own in ShipLoop's sequence (owner, 2026-10-11). After each reviewed stage, the run
  issues an `improve` action with its own id. Its packet says to run the improve skill on the result, then run
  `complete --action=<improve id>`.
  - **ShipLoop sets the review up at the transition.** It binds the card, writes the opening from the run's state,
    freezes the contract and starts the runtime. The model never writes the opening or starts the child.
  - **`complete` imports the review.** `improve-complete` is removed; its `--notes`, `--final-result` and
    `--no-commit` flags are on `complete`.
  - **`improve-start` only restarts** a stopped or refused review, with `--restart-stopped`.
  - **Other Improve commands** (`improve-bind`, `improve-commit`, `improve-reconcile`) take the Improve stage's id.
  - **The packet file** is `packets/<improve id>.md`. The status block and the dry run show `improve` as its own step.
  - **Duplicate reviews are refused.** `complete` refuses a review that repeats another Improve stage's review in the
    same run. In the 2.1.0 live run, a model-written script faked three of four reviews from one template.
  - **Old runs are refused.** A run whose Improve child predates this change cannot be resumed; start a fresh run.

### shiploop-e2e-audit 0.7.3

- The audit harness follows ShipLoop's Improve stage: a `complete` naming the Improve stage's id is attributed to the
  stage it reviews, and `improve-complete` is no longer an allowed callback.

### shiploop-run-review 0.2.2

- The export reads Improve as a stage of its own: it finds the Improve packet by the stage id that state.md records
  (`packets/<improve stage id>.md`), and still reads the older `packets/<action>-improve.md` layout. It recognises the
  Improve stage's `complete` as the return step of the compact packet.

### skill-craft 2.3.3

- Skills: shiploop 1.3.2

### shiploop 1.3.2

- Second script quality pass: `shiploop_quality` no longer lists in `__all__` (or its
  docstring) helpers it does not define, so `from shiploop_quality import *` works again.
  Progress-data read errors now name the file and its size limit, and a malformed dry-run scenario
  reports its type.
  19 more private functions have docstrings that were checked against their code by two
  independent reviewers.
  24 further private functions are documented the same way, leaving two for a later pass.

## 2026-10-11

### skill-craft 2.3.2

- Skills: shiploop 1.3.1

### shiploop 1.3.1

- Script quality pass: re-raised errors keep their cause and carry the value or
  position that failed (progress data, item scope, lint, git timeout, planning
  context); transition hooks catch `Exception` rather than `BaseException` and
  name an unexpected hook failure on stderr; `shiploop-drive` and `lint --show`
  reject non-positive counts at the command line; every public function and
  class has a docstring; cryptic helper and variable names were replaced; and a
  dead variable, two `assert`s used as control flow, unused parameters and a
  closure over loop variables were removed. `SHIPLOOP_DEBUG` names a status-hook
  failure on stderr.

### skill-craft 2.3.1

- Skills: in-parallel 0.1.1, plan-dispatcher 0.6.4

### in-parallel 0.1.1

- Require a distinct recorded native handle for every queued item and retry, preserving the one-item, one-fresh-agent contract while retaining coordinator responsibility for native launch evidence.

### plan-dispatcher 0.6.4

- For the compact Ask Agent profile, reject native handles already bound to another attempt under the Dispatcher lock, including accepted and retried attempts. Keep same-attempt registration replay and ordinary Dispatcher behavior unchanged.

### skill-craft 2.3.0

- Skills: improve 0.4.1, shiploop 1.3.0

### improve 0.4.1

- The bundled Until Loop runtime is upstream 0.8.3 (whichguy/until-loop v0.8.3, 908db9c): stale size-limit wording removed and a test flake fixed; no behavior change. The README now points at PROVENANCE.json for the version and commit instead of repeating them, and the callback-evidence guide no longer justifies brevity by a state-size limit (there is none).

### shiploop 1.3.0

- The last consumer-contract 4c removals, after the renderer swap. The first removals shipped in 1.0.0; these six were
  kept for the swap.
  - **References block.** It no longer defines a `FEATURE` symbol or lists the old feature folder and the
    `features/README.md` list. Its "Knowledge files" line lists the three living files.
  - **Knowledge lines.** The plan packet no longer prints the `Spec: docs/shiploop/spec.md @ <sha>` first-line pin, and
    early stages no longer print the "Earlier features" clause. The home line says "spec, environment and architecture".
  - **Loop contracts.** The unused `{feature}` token fill is gone.
  - **Engine.** `knowledge_home` drops `feature_dir`, `FEATURE_LIST`, `_GROUNDING`, `GROUNDING_LABELS`, `grounding`,
    `earlier_features` and `spec_pin`.
- ShipLoop no longer limits the size of an inner-loop contract (the bundled Until Loop is now 0.8.3, which has no size limit either). The 16 KiB state budget (9,216-byte contract budget, report reserve and bookkeeping reserve) is gone with the Until Loop runtime's own cap (Until Loop 0.8.1+): `improve-start` accepts any opening, step-plan accepts any `test_commands` list, and the Backchain guidance and Improve context no longer print a byte allowance. A deep run directory could previously push the verify stage's contract over the budget and block every item. Contract building, the one-contract-per-action rule, exit and repeat conditions and receipts are unchanged.

### skill-craft 2.2.2

- Skills: shiploop-run-review 0.2.1

### shiploop-run-review 0.2.1

- Run Review recognizes current compact Improve handoff packets and explains that historical checklist labels are not used in that layout.

### skill-craft 2.2.1

- Skills: shiploop 1.2.1

### shiploop 1.2.1

- Parallel and serial implementation-chain worker packets now carry ShipLoop's current Code craft rubric, and their linked guidance matches the implement-stage routes.

### skill-craft 2.2.0

- Skills: improve 0.4.0, shiploop 1.2.0

### improve 0.4.0

- The improve skill accepts `ShipLoop Improve: <handoff path>` as its argument. ShipLoop's Improve packet now only invokes
  the skill and names the done command (owner, 2026-10-11). The handoff file ShipLoop writes takes the place of the packet
  in the "ShipLoop whole-skill subcall" section: the binding marker, the result under review, the start, commit and
  return commands, and the evidence files.

### shiploop 1.2.0

- A completed Improve child that ended on one unchanged trivial pass, with files changed after its bind, now restarts
  through `improve-start --restart-stopped`. Before this change, `improve-complete` refused it and told the model to "run
  the loop's next review", but that loop was already complete and `--restart-stopped` refused any child that was not
  stopped. The run had no route forward and paused (live node-add-route slice, 2026-10-11). The refusal's first line now
  ends with the restart command. A test runs that command through the real CLI.
- The ShipLoop packets are re-cut for concision (owner, 2026-10-11); the plan and rubric are in
  docs/shiploop-packet-recut-2026-10-11.md.
  - **Duties.** Every stage's goal is one action sentence that says where its output goes, and every duty is a short
    numbered list.
  - **Shared rules.** Cut to the five that live runs showed are needed.
  - **Code craft.** Prints in full at implement only. Each step's Improve review and verify apply it.
  - **Loop mechanics.** These live on the Until Loop card.
  - **Printing.** A packet at or under 16k characters prints whole.
  - **Improve packet.** Two instructions: run the improve skill with the handoff path, then run `improve-complete`.
    ShipLoop binds the recorded card itself, and everything else goes in the handoff file beside the opening.
  - **No advance mention.** No producer packet mentions Improve ahead of time, and Improve never mentions Backchain.

  On the live node-fix-bug slice, the packet characters written fell from 546k to 212k.

### skill-craft 2.1.0

- Skills: ask-agent 0.10.1, in-parallel 0.1.0, plan-dispatcher 0.6.3, shiploop 1.1.0

### ask-agent 0.10.1

- Make parent-owned cleanup follow successful worktree edit integration and
  combined checks. Use the existing receipt-bound close for compact tasks as
  well as legacy helper tasks, retain branches and commits, and report refusals.
  Keep failed, unmerged, return-only and findings-only worktrees available.
- Accept exactly one redundant `PYTHONDONTWRITEBYTECODE=1` assignment before the pinned compact-v4 `python3 -B` finish command. Preserve exact matching of every remaining argument, binding digest, worker, and working directory. Reject other or duplicate assignments, `env` wrappers, and wrong digests.

  The live r4 worker really completed its finish call, but this harmless prefix made the native audit fail. Retain the original failed verdict. A separate read-only replay passes all 28 gates without modifying the evidence; 84 native and compact regression tests pass. Fresh live qualification remains required.
- Repair compact-v4 live experiment evidence after the three-worker Grok trial exposed a truncated preparation result and auditor assumptions about prompt ownership, Python interpreter identity, and inspection-specific patch locations.

  Keep full setup and dispatch evidence on disk and emit small versioned, hash-bound summaries. Bind worker ownership through the exact native launch and pinned action packet. Use the producer runtime evidenced by the frozen script invocation instead of the auditor process runtime. Compare semantic commit evidence while independently checking patch bytes and containment. Retain fail-closed checks for truncation, hash drift, cross-worker packets, foreign paths, and unsafe patch artifacts.

  The original trial remains failed. Offline qualification passed 239 tests, including seven new regressions. These changes affect the experiment harness and auditor; they do not establish a speedup or live qualification. Fresh live delivery cases remain required before a live-pass claim.
- Repair native audit compatibility with the compact-v4 worker lifecycle. Require start-only dispatches to bind through the pinned action packet and actual native finish, normalize only equivalent absolute Python interpreter paths, and compare stable action-packet and commit-inspection fields while separately validating patch evidence. Findings-only returns permit absent or null delivery metadata but reject delivered commits, patches, or inspections. Preserve the legacy parser result shape.

  Validate the changes with focused regressions, all five Ask Agent suites, and a separately saved read-only replay of the retained real Grok evidence. A controlled copy with one native finish removed must fail after a passing baseline. Original live verdicts remain unchanged, and fresh live qualification is still required. This audit repair does not establish a speedup or marketplace release.
- Share Git's `/` path separator and protected-path set between the task and workspace helpers. Reject unnormalized path segments in workspace relative paths while preserving one trailing directory marker and legal POSIX Git filenames such as `C:notes`. Reject Windows drive-qualified or drive-relative task scopes.
- Add a reusable Claude Code / Sonnet delivery qualification suite alongside the
  Grok harness. Preserve the shared dirty-parent worktree, production lifecycle,
  commit-delivery, and ephemeral checks while retaining Claude-native dispatch,
  completion, and child transcript evidence. Distinguish explicit command-level
  worktree scope from hosts that expose a native cwd argument, and keep failed
  attempts and timing evidence separate from qualification claims.

### in-parallel 0.1.0

- Document In Parallel as the goal-oriented entry to the coordinator workflow,
  with examples for independent analysis and isolated implementation. The same
  coordinator and existing harness.py runtime own execution and delivery.
- Separate complete task decomposition from worker concurrency. Default new batches
  to at most five concurrent workers, honor an explicit prompt-supplied cap, and
  refill free slots with fresh agents until the full required queue is accepted.
  Preserve unresolved outcomes and verify aggregate membership against the complete
  goal. Add reusable queue tests for bounded refill, full coverage, terminal retry,
  and uncertain-launch reservations; keep Dispatcher as the only queue authority.
  Consume the planned backlog incrementally, preparing only yielded items and
  starting a fresh agent for each, with no persistent worker pool or batch barrier.
  Clarify bytecode-safe report-only inspection after a live trial exposed an
  ignored cache file despite clean Git status; retain full fixture-file auditing.
- Remove integrated worker worktrees after successful combined delivery and
  checks, using Ask Agent's acceptance-bound close. Preserve branches, commits
  and durable evidence; report cleanup refusals separately from integration.
  Keep failed, unmerged, return-only and ephemeral worktrees. Resume interrupted
  cleanup without repeating integration or sweeping historical runs.
- Expose one callable coordinator entry point shared with the CLI and a public
  delivery request validator. Reject malformed arguments before reserving work;
  preserve caller-owned inputs, structured diagnostics, and existing recovery
  rules. Document the composable APIs and add concise comments around evidence,
  locking and cleanup boundaries.
- Add an `in-parallel` skill that composes Ask Agent's compact task interface
  with Plan Dispatcher for independent native-agent batches, with separate native
  collection, evidence-based acceptance, and guarded delivery.

  Live experiments favor a single top-level Grok coordinator for a controlled
  pilot. Retain failed and blocked trials: Claude headless nesting needed parent
  resumes, one direct process remained open after delivery, and Markdown scratch
  reports were refused. The reusable auditor separates native lifecycle evidence
  from filesystem preservation, and retains provenance for parser-corrected
  re-audits. Worktrees and commits remain available for explicit later cleanup.
- Centralize repeated artifact and script names and share repository-path
  validation between coordination and delivery. Keep Git's slash protocol
  separate from native filesystem paths, reject ambiguous drive-qualified
  scopes before dispatch, and read JSON and helper responses as UTF-8 independent
  of the caller's locale. Cover path boundaries and locale behavior with tests.
- Add In Parallel as a prompt-facing entry to Agent Harness. One fresh
  coordinator decomposes a Git-backed goal into independent implementation scopes
  or analytical perspectives, owns the existing worker lifecycle, and returns a
  verified synthesis with partial outcomes, disagreements, and delivery evidence.
  Reuse the existing harness script and host limits without another agent layer.

  Consolidate the unpublished Ask Parallel and Agent Harness entry cards into one
  `in-parallel` skill and matching coordinator card. Keep Ask Agent independently
  usable, preserve Dispatcher as the sole task-state owner, and retain existing
  runtime schemas and pinned historical evidence. Register a reusable
  `in-parallel` suite group with the historical `agent-harness` group as an alias;
  compare direct and composed worker contracts using real Git fixtures.

### plan-dispatcher 0.6.3

- Plan Dispatcher supports an opt-in compact Ask-Agent coordinator profile and allows concurrent read-only attempts to share the same canonical workspace.

### shiploop 1.1.0

- Packets print what the consumer contract hands each stage, by value and uncut.
  - **Knowledge files read.** Each file `knowledge_home.READS` gives the stage is quoted whole after the status block,
    each line prefixed `  | `, or marked "not written yet". The References block names them in one line. This replaces
    the per-stage consult list of headings, because heading matching missed most saved homes (owner decision D1).
  - **Hand-off values.** "Handed off by earlier stages" quotes each `CONSUMES` value from `handoff_sources`:
    - the follows IDs with their spec or architecture entries, marked when retired, or "no entry in HOME/<file>";
    - the criteria, focused commands and system commands;
    - the test cases with oracle, red and green;
    - not_covered;
    - the open items with check, reason, consumer, owner and producer;
    - the lessons;
    - the spec and architecture diff since the run baseline.

    A missing value prints "not recorded by <stage>".
  - **Result-shape block.** It prints the shape of each hand-off field the gate requires and the template leaves out:
    - follows at step-plan;
    - test_cases at test-spec;
    - lessons at release-verify;
    - not_covered, optional, at implement;
    - assumptions at each open-item stage.

    A done result that follows the packet is no longer refused once per missing key.
  - **Duty wording.** test-spec records its cases in `test_cases` and a due-later case as an open item; verify and
    system-test-author record later checks and unrunnable cases as open items in `assumptions`.
  - **Working-tree return.** The handoff packet prints the lessons commit message for the user to commit, since a
    working-tree return makes no commit.

### skill-craft 2.0.1

- Skills: improve 0.3.1

### improve 0.3.1

- The bundled Until Loop runtime is upstream 0.8.2 (whichguy/until-loop v0.8.2, f7d97f6): a contract without exit checks, as Improve and ShipLoop write, no longer gets the verify-script instruction or the check-repairs schema entry, so its packets are 24% smaller than in 0.8.1 (about 6% above 0.7.0).

### skill-craft 2.0.0

- Skills: ask-agent 0.10.0, improve 0.3.0, shiploop 1.0.0, shiploop-e2e-audit 0.7.2, shiploop-run-review 0.2.0

### ask-agent 0.10.0

- Make the compact task interface the standalone route for current workspaces and
  explicitly selected worktrees. Support `mode: edit`, `report-only`, and
  worktree-only `ephemeral`; worktree edits default to `delivery_mode: commits`,
  with `patch` as an explicit alternative. Current edits have no automatic commit;
  report-only makes no filesystem edits; ephemeral work returns findings and audit
  metadata only, with no commit, patch, or code integration.

  Before commit delivery, copy and verify the caller's exact `HEAD`, staged and
  unstaged binary patches, nonignored untracked files, and existing root
  `.gitignore` and `.claspignore` controls. Create base `S` in the child only: use
  the original `HEAD` for a clean source; dirty layers that change the net tree
  create a one-parent snapshot. A dirty net-zero source keeps `S` at its original
  `HEAD` and records `snapshot.source_dirty`. Preserve the source capture and
  patch layers, and do not rewrite copied worker files while updating the child
  index. Have the worker commit only scoped contribution paths after `S` and
  verify the complete ordered `S..C` range, residual paths, scope, and branch
  position. Exclude `S` from returned commits.

  After native completion, parent verification and target revalidation, allow a
  clean captured source with an unchanged parent to cherry-pick the complete
  verified range. For any source with `snapshot.source_dirty: true`, apply only
  the verified contribution patch and preserve parent `HEAD` and index; never
  add the private snapshot to parent history. Keep worker and
  parent scripts limited to filesystem checks: native launch/collection,
  integration, combined tests, acceptance and cleanup stay parent-owned. Preserve
  the existing consumer-owned and orchestrated contracts, with separate source,
  local-pilot and release claims.
- Add opt-in external task packets and pinned command arguments to the standalone
  task interface. Keep inline transport compatible. Return the actionable task
  and mode-specific rules from the existing worker-start check, preserving native
  parent launch/collection and acceptance, current/worktree selection, inherited
  state, scoped commits, explicit patch delivery and findings-only ephemeral work.
  Add packet tamper/path/route regression coverage and harness final-result writing
  with separate native evidence validation. Smaller launch payloads are measurable
  locally; elapsed-time improvement still requires matched live qualification.

### improve 0.3.0

- The bundled Until Loop runtime is now upstream 0.8.1 (whichguy/until-loop v0.8.1, 529a42d); its state has no size limit and exit checks have no count cap. Contracts may carry
  frozen `exit_checks` written from the request before any work; each active packet prints a `verify_script` that the
  executor runs as its shell command's own text (so permission prompts and hooks see every check) and that pipes the
  real results into the runtime's `record` step; a satisfied report needs a fresh recorded run and every check
  passing. Failed checks can be repaired (never their clauses). The runtime's state limit is 64 KiB. Contracts without
  exit checks behave as before. Evidence: until-loop-lab, 374+ graded runs on Sonnet 5.5, Grok 4.7 and GPT-6.1 Sol.
- The bundled Until Loop card can now be invoked by the model (`disable-model-invocation: false`) and opens with
  "Start from a parent-written contract": when the argument or packet names a `Contract:` file and a `Receipt:`, it
  skips interpretation and runs exactly `python3 <script> start --receipt <Receipt> < <Contract>`; the file wins over
  the argument text, and an existing active receipt is continued through its `next_argv` instead of starting a second
  run. The callback adapter reference says the same. The runtime script is unchanged.

### shiploop 1.0.0

- The repository knowledge home gains `docs/shiploop/architecture.md`: the stack (language, frameworks, dependencies and why), the structure (modules and who owns each), conventions, interfaces and boundaries, and the decisions as stable IDs (`AD-<n>`) with a `Superseded` section. The living spec stays the contract and the architecture stays the build, so each survives a change of the other. Plan and step-plan keep the file up to date and the prepare close refuses done while it is missing or empty, so a repository whose home an earlier version wrote is asked for the file at its next run's prepare; a refused prepare names it and says what it holds. A later architecture.md that no longer mentions an earlier committed decision ID is refused, as a living spec that drops a requirement ID already was, when the drop is in an uncommitted edit (the stage's own, or a review's before it commits through `improve-commit`); an edit a review already committed through `improve-commit` is not seen, for the spec too (deferred). The refusal puts the fix, the absolute path and the route's own commands on its first line, the IDs on the second, and for an `improve-complete` import it names `improve-commit` before `improve-complete`. A line the credential screen flags in any home file is refused the same way, with the absolute place, what to write instead (an alias, never a value or code that assigns one) and the route's command.
- ShipLoop records the data each stage's consumer reads, so a stage cleared of its context can work from its packet alone
  (consumer contract, slice 4a).

  - **Whole-file knowledge quotes.** `knowledge_home.READS` names, for every stage, the living files its packet quotes
    whole (`spec.md`, `environment.md`, `architecture.md`); `reads_quotes(state, stage)` returns each file's absolute path
    and its whole text, or None when it is absent or blank. A heading spelled any way is quoted the same.
  - **Entries.** `knowledge_home.entry_text(repo, "R-3")` returns one requirement (from `spec.md`) or decision (`AD-<n>`,
    from `architecture.md`) as the file holds it, uncut, and `entries()` flags one under Retired or Superseded.
  - **Run baseline.** `init` records the execution checkout's HEAD in the run folder (`run-baseline.txt`);
    `spec_diff(root, state)` is the uncut `git diff` of `docs/shiploop/spec.md` and `docs/shiploop/architecture.md` since
    then.
  - **Lessons commit.** release-verify's knowledge commit is always made: its body is the result's `lessons` (Learned, Key
    considerations, Open for the next run) plus the open items still left, and it is an empty commit when the home did not
    change. The next run's intake and discovery quote it whole, found by its subject however many commits follow, beside
    the last three commit messages they already quote.
  - **Hand-off result fields.** step-plan records `follows` (the R-<n> and AD-<n> the item follows; each must have an
    entry in the living spec or architecture), test-spec records `test_cases` (one `{id, criterion, requirement, oracle,
    red, green}` per ID this item's focused commands list, both ways, with the step plan's criteria and real
    requirements; this replaces the check of the feature `test-spec.md` headings), implement may record `not_covered`,
    and release-verify records `lessons`. A template placeholder left in any of them is refused.
  - **Open items.** test-spec, verify, carry-forward, system-test-author, system-test, release-plan and release-verify
    list the open items they leave in `assumptions` (`[]` when none); an open item's consumer is a later outer stage, or
    the same item's carry-forward from test-spec or verify, and may name an `owner`. A row stays open until its consumer
    stage's later done result settles it.
  - **Refusals.** Every hand-off refusal's first line is the fix, the result file's absolute path and the next command;
    on improve-complete without `--final-result` it says to write a final result to the printed path and pass it. The
    Improve packet lists `revise` among the final outcomes at test-spec to verify.
  - **What each packet consumes.** `navigator.CONSUMES` names, for every stage, the hand-off values its packet quotes, and
    `handoff_sources(root, state, stage)` returns them; system-test-author now reads test-spec and release-plan reads
    system-test-author in the stage table.
  - **State version 6.** A run saved by an earlier version is refused with the fresh-run hint.
- ShipLoop's knowledge home has three living files, and every artifact it keeps has a named reader (consumer contract,
  slices 4b to 4d).

  - **Three living files.** `docs/shiploop/spec.md`, `environment.md` and `architecture.md`. `environment.md` gains the
    sections `## Harnesses and suites` (each suite with its files and command, and the system-test catalog) and
    `## ID convention` (the scheme and the one command that lists the IDs already taken); `architecture.md` gains
    `## Real-boundary checks` (each check a local test cannot prove, with its owner). test-strategy writes those two files;
    system-test-author keeps the catalog, and release-check corrects the standing release procedure, in `environment.md`.
    test-spec is no longer a knowledge close (its cases are in the result), and intake keeps no file.
  - **`test-strategy.md` and `docs/shiploop/README.md` are retired.** No close requires them and nothing writes or names
    them; an older repository keeps its copies, which the credential screen still reads.
  - **Rollback at release and operations.** In an isolated run the release, release-plan, release-check and operations
    packets print the return's rollback commands.
  - **The feature folder, the retire and outcome.md are removed.** A run no longer writes or requires
    `docs/shiploop/features/<run>/` (spec, plan, test spec, system tests, release plan, outcome) or the feature list
    `features/README.md`: their content is in the stage results the consumers quote, in the living files, or in the
    release-verify lessons commit. The handoff no longer removes the run's feature spec, and an older version's feature
    folders are left untouched. release-verify's close needs `environment.md` only: the lessons are the result's field.
  - **`SHIPLOOP.md` is the host's file.** ShipLoop no longer commits, screens or returns it as knowledge: a return plan
    reviews it like any product file and may exclude it, and validate-existing treats a change to it as a stray path.
    Packets still name it as the host-authored index to read if present.
  - **Progress view.** It lists the living spec and the run's accepted results; the feature drafts, the test strategy and
    the retired-spec row are gone.
  - **The completion report shows the hand-offs.** After "Work item progress": the uncut spec and architecture diff since
    the run began, each work item's `follows`, test cases and `not_covered` per implement step, the open items still open,
    the system-test commands, and the release-verify lessons commit's exact message. A stage that ran without its field
    says "not recorded"; one that never ran adds no section. After a working-tree return the report says the lessons
    commit did not reach the source branch and asks you to commit the returned files (or an empty commit) with exactly
    that message, so the next run's intake quotes the lessons.
- The inner loop runs 8 stages in 5 phases instead of 17 stages.

  | Phase | Stages |
  |---|---|
  | Plan | step-plan, test-spec |
  | Validate existing | validate-existing |
  | Build | implement per step, test, document |
  | Verify | verify |
  | Carry forward | carry-forward |

  A run saved by the 17-stage loop (state version 4) is refused, with a reason.

  - **Every inner stage is an Until Loop.**
    - The packet says `INVOKE /until-loop NOW`, then the work, the exit conditions (the same words as Done when) and
      the repeat condition.
    - ShipLoop writes the stage's contract to `loops/<action>-contract.json` and, at complete, checks the receipt
      `loops/<action>-terminal.json` against the contract rebuilt from state.
    - `repeat` is no longer an inner outcome.
  - **step-plan** also records:
    - check commands (lint, type, build), or `check_na`;
    - an `expectations` list: works, absent or broken, each with a read-only check command;
    - per-step helper `skills`, which the implement packet prints.
  - **validate-existing** replaces baseline.
    - ShipLoop runs every expectation's check on the unchanged checkout. When all match, the stage is recorded without
      a packet.
    - A known small fix to a works expectation found broken is made here. ShipLoop commits it on accept, as its own
      commit.
  - **implement** is gated by lint on every step, and an Improve child reviews every accepted step.
    - The review uses `IMPLEMENT_STEP_REVIEW_FOCUS` with the Code craft rubric.
    - It runs even under `--planning-review none`.
  - **test** follows implement. It writes the test spec's cases, runs every recorded command and fixes until all pass.
    At done, ShipLoop:
    - runs the item's tests on its base (after any preparatory fix) and refuses a new test ID that passes there,
      unless `red_na: [{id, reason}]` names it;
    - runs every command on the candidate, holding the floor (base count and earlier runs);
    - accepts a deliberate removal declared in `retired_tests`.

    `shiploop red-check` runs the base check without completing.
  - **document** is recorded as not applicable when the item's diff touches no code or test path.
  - **verify** takes over:
    - from static-checks: the change inventory, the first-entry lint auto-fix and the review loop;
    - from integrate: the item commit.
  - **carry-forward** records a skill decision: `none | reuse | update | create`.
    - A created or updated skill must name an existing `SKILL.md` with name and description, and list its repeat
      evidence.
    - ShipLoop commits it.
  - **`complete --check-only`** runs a stage's script gates on a result without completing the action.
- Test and quality loops now allow 11 refused runs per action (was 7) before `done` is no longer accepted, and a
  check may fail after 7 genuine fix attempts (was 3) before the stage reports revise. The keepalive's
  no-progress release follows at 22 continuations (twice the refused-run cap).
  The fix-attempt rule is now the constant `shiploop_stage_spec.GENUINE_FIX_ATTEMPTS`, and a test pins every prose copy
  of the three caps to their constants; the static-checks paragraph of SKILL.md now says the 11th refused run.
- Packets now carry the knowledge home's architecture and spec-retire lines.

  - **Every inner packet** names its grounding files by absolute path: living spec, feature spec, environment,
    architecture and test strategy (`knowledge_home.grounding`). A missing or blank file is left out, and nothing is
    printed when there are none.
  - **plan and step-plan** say what architecture.md holds (`ARCHITECTURE_HOLDS`).
    - Keep every AD-<n> ID, and move a decision that no longer holds under '## Superseded'.
    - Name credential handling without secret values.
    - plan records each structural choice as the next AD-<n>; step-plan adds one for a structural decision and cites
      it.
  - **prepare** writes a missing architecture.md from the plan.
  - **The spec duty** numbers requirements R-<n> only: a structural choice is an AD-<n> in architecture.md.
  - **spec, plan and step-plan** state that a change to docs/shiploop/ losing an R-<n> or AD-<n> ID is refused.
  - **The plan packet** asks plan.md to begin with the living-spec pin (`Spec: docs/shiploop/spec.md @ <sha12>`).
  - **The handoff packet** states when ShipLoop retires the feature spec.
  - **The stages that write the home's README** link the feature list, not a feature spec.
  - **The stages from intake through plan** name earlier features.
- The knowledge home's fact files have named sections, the inner stages that find commands, facts and decisions keep them up to date, and ShipLoop counts the sections a close finds missing.

  - **Sections as constants** (`knowledge_home.SECTIONS`): `spec.md` has Requirements, Non-functional requirements and Retired; `environment.md` has Targets and runtimes, Commands, Skills (the repository's local skill directory), Access and accounts and Platform facts; `architecture.md` has Stack, Structure, Conventions, Interfaces and boundaries, Decisions and Superseded; `test-strategy.md` has Harnesses and suites, Commands, ID convention and Real-boundary checks. They are the one list: a packet is to quote them rather than carry its own, and a test pins that every heading a packet duty names for these files is in `SECTIONS`.
  - **Writer entries on the 8-stage graph** (`knowledge_home.STAGE_FILES`): research, step-plan, validate-existing, implement and test keep `environment.md` up to date; step-plan and implement also keep `architecture.md` (a deviation recorded as the next `AD-<n>`); carry-forward keeps `architecture.md` and `environment.md`. verify reads the architecture and writes nothing. A test pins every key to a stage of the graph, and another that every heading a packet duty or loop text names for one of the four files is in `SECTIONS`.
  - **A counted notice, not a refusal** (`knowledge_home.section_notices`): at the closes (prepare, test-spec, release-plan, release-verify), one line per file of the four that exists, has text and has anything to report (four lines at most a close), naming every section that file lacks or leaves empty. Each line starts `ShipLoop knowledge notice: `, names the file by absolute path first, the missing and the empty sections, that the close is accepted, and the one fix; the architecture file's line ends with what that file holds. A line counts a file, so the reference gives two counts by occurrence: files with `grep -o 'ShipLoop knowledge notice: '` and headings from the quoted names before each line's first semicolon. It prints at the close even when the script records another stage after it (test-spec, then validate-existing), it never blocks a close and never raises. A section counts when a markdown heading (`#` to `####` at the start of the line and outside a code fence, any case, trailing words allowed) starts with its name and has at least one non-blank line before the next heading of the same or higher level. Whether to turn the notice into a refusal waits for a live run that shows packets which quote the headings get them written.
- Packets state each fact once (owner, 2026-10-11: "the full packet file looks far too verbose ... consolidate the
  language and deduplicate").

  - **Shared rules.** A producer packet no longer prints COMMON, the requirement and reference-handoff rules, or the
    progress paragraph. One short **Rules for every stage** list replaces them. The long texts stay whole in the run
    reference file (`reference.md` #rules, #requirements, #progress). Improve, paused and blocked packets print a
    three-line progress rule instead of the paragraph.
  - **Removed duplicates.**
    - The Progress snapshot, which repeated the status block (report.html keeps it).
    - The second "Call this when done" callback.
    - The separate result-path line.
    - The "Owner:" line.
    - The four recovery prose lines; one Recovery command line remains.
    - The Improve line's repeated blocked sentence.
    - Test-source blocks for results that "Results this stage builds on" already lists.
    - The last transition's "read the durable state" sentence, and its empty evidence list.
  - **Run locators.** The 15 policy and guide lines print only when the packet's own text names one. Every other
    locator is reached from reference.md#policies through one line. The state, CLI, scratch, keepalive and SHIPLOOP.md
    index lines remain.
  - **Workspace return.** The return route (plan-return, review-return and the rollback route) prints only at
    release-plan, release-check, release and handoff. Every other worktree packet carries one "Execution checkout"
    line.
  - **Result template.** It is the same JSON in the same fence, laid out with one key per line and one list element
    per line. The step-plan template drops from 115 lines to about 25.
  - **step-plan.** Its duty is a numbered list, one item per result field plus the plan note, knowledge and evidence.
    - Step sizing, the test-facility and test-decision handoffs, the planning handoff and the design-basis text are
      folded into it.
    - The interaction and state-lifecycle text moves to the Interaction design guide.
    - An inline step-plan carries one optional Backchain audit line in place of the caller guidance.
  - **Shorter texts.** The inline preamble, the Until Loop duty paragraph and the pass-log rule are shorter.
  - **Size.** Measured offline on node-fix-bug, the inner loop drops from 431k to 270k characters, and its step-plan
    packet from 58k to 33k.
  - **Second pass.**
    - Four shared test texts are shorter, and each keeps its obligations: test facilities, test decision, the OUTER test
      plans and selected-case reconciliation.
    - Inline carry-forward carries the one optional Backchain audit line instead of the caller guidance and its
      contract budget.
    - An Improve child's packet prints the locators of the policies its review text names.
  - **Restored after main CI.** Step-plan item 7 again tells the model to reopen the plan's Namespace and data map
    (with the collision check), and to give a human-facing UI an ambitious, highly interactive design by default.
- An inner-loop stage's packet now states each thing once. Its head keeps the one `Goal:` line, and in place of the itemised done-when list it prints one line: "Done when: every exit condition in the /until-loop argument below holds; ShipLoop's gate checks the same list." The /until-loop argument is the only place that holds the stage's Work, numbered exit conditions, Repeat and (at test) the recorded command list. The loop contract does not change. Three things stay in the head. A step plan sent back keeps its extra condition as an `Also:` line, because that condition is not in the contract. If the argument cannot be built, the itemised list is printed there instead, still once. A parent packet that waits on an Improve child keeps its itemised list, because it has no invoke block. The test stage's lines after the argument no longer list the commands again. They print where the commands run, each command's floor numbered as in the argument, the red-check command and the refused-run tally. The eight inner duties and the shared loop duty lose the sentences that only restated the goal, the loop's Work, its exit conditions or Repeat. Every how-to rule, field shape, routing rule and refusal explanation is kept. In the offline node-fix-bug walk, the inner packets total 396,762 characters, down from 406,119.
- Every packet a model acts on (producer, Improve parent, paused, blocked or awaiting) now prints a **References** block right after its goal, done-when and Checked-by lines, and each path in it is defined once. The block has a global part that reads the same in every packet of a run. `HOME` is the knowledge home, with each file that has named sections and its headings, plus the feature list. `FEATURE` is this run's feature folder, with the files the stages write there. `RUN` is the run directory and `WORKTREE` is the execution checkout. A file that does not exist yet is still listed, marked "not written yet: <stage> writes it". Every file name comes from knowledge_home's own tables (`SECTIONS`, the grounding labels, `STAGE_FILES`, `FEATURE_LIST`, `feature_dir`). The block has a stage-local part too. An inner stage gets its **consult** note, printed from one navigator table, `_CONSULT`, shaped `{stage: ((file, heading), ...)}` like the planned `knowledge_home.READS`. An active packet also gets **Results this stage builds on**, which lists each earlier stage's accepted result and durable products (`stage_spec` reads plus one `_PRODUCTS` table). Examples are the step plan's plan section, the test spec's cases, validate-existing's check record and preparatory commit, each implement step's lint gate and Improve review, the test stage's base, candidate and mutation runs and loop receipt, and verify's change inventory, rerun record and item commit. Each is labelled `<item> <stage> <product>`, and planning results read "<stage> stage result". Each artifact keeps the same label and symbolic path in every packet. The rest of the packet's prose names files by these symbols: duties, knowledge lines, Checked-by and gate texts. A command the model runs verbatim keeps its absolute paths, and so does the /until-loop argument. This block replaces the knowledge grounding line, the duties' "Consult and cite" lists and step planning's "Current planning sources" list. The test and verify duties no longer restate what ShipLoop checks at done; their Checked-by line is the one place that says it, and it now also states the lint auto-fix refusal, the mutation rule and verify's floor.
- Each run now keeps a derived `reference.md` beside `context-index.md`: the run-wide rules, the blocked and outcome
  shapes, recovery, progress reporting, requirement rules, policies and guides, and the workspace return, in labelled
  sections that packets can cite as `reference#<anchor>`. `next` writes it for a run saved before it existed.
- At the final handoff ShipLoop checks that every requirement ID the run's feature spec (`docs/shiploop/features/<slug>/spec.md`) names is in the living spec (`docs/shiploop/spec.md`) and, when the run's commits reach your branch (an in-place run, or a fast-forward return), removes that file in a commit of its own, `docs(shiploop): retire <slug> spec: checked its requirement IDs against the living spec`; the commit goes back with the knowledge follow-up return, its message gives the recover command and the commit the plan was recorded in, and the branch's history keeps the last committed version (a squash merge drops it). The file stays after a working-tree return or a return that recorded no change, when the living spec lacks an ID it names or names none, when the file has uncommitted changes or was never committed, and when it is a symbolic link; ShipLoop prints one line saying which, and the handoff is never refused for the IDs or the route (a removal or list write that cannot be made leaves the handoff pending with the file's absolute path and the next step). The run's plan, test and outcome records stay. ShipLoop's knowledge commits now also write `docs/shiploop/features/README.md`, a list of the feature folders with commands that find a requirement ID in them (`grep -rlw`, `git log -G`, `git show` of a removed spec, the prepare commit's plan); it is derived from the tree, never makes a commit of its own, and a file at that path that is not ShipLoop's is left alone with a notice. The progress view shows a retired feature spec as Retired with its commit, not as a missing document. A knowledge follow-up return that fails after the retire commit alone no longer replaces the handoff guard's return commands with a dead end. A retried handoff whose result cites the feature spec that ShipLoop's retire removed is accepted (the evidence check counts that file as present). `workspace.return_kind` reads the route of the recorded return.
- step-plan now sizes its steps. Each step lists the criteria it satisfies (`criteria`) and the paths it changes
  (`paths`), and ShipLoop refuses a step plan when:
  - a step names no paths;
  - a step names no criteria while the item has criteria;
  - a step names an unknown criterion;
  - a step path is not one of the item's paths;
  - a criterion is served by no step;
  - a step changes only test files, unless every path of the item is a test file.

  The step-plan packet adds sizing directions. Each step is one behaviour-level change that a named check proves.
  Split a step that holds two separately confirmable behaviours, crosses a module or layer boundary, needs "and"
  between two outcomes, or is too large to recheck in one pass. Merge a step no check can confirm on its own into
  the step it serves. A single fix or mechanical rename is one step. The step-plan done-when line states the rule.
- Printing a done or halted run's packet no longer starts the progress observer. The observer had written
  `.progress.lock` and refreshed `context-index.md` in a run folder that a terminal recovery must leave unchanged.
- The test stage's done gate now runs a mutation check after the candidate run passes (owner decision 2026-10-11:
  "code tests after the build phase, not just run empty tests"). ShipLoop makes at most 8 deterministic one-token
  mutants of the item's changed product lines (comparisons, boolean literals, `+`/`-`, integer literals; comments and
  strings skipped), applies each alone in a temporary worktree of the candidate, runs the focused commands, and refuses
  done when mutants ran and none was killed. The refusal names each surviving mutant (`file:line`, the change) and counts
  toward the refused-run cap; `complete --check-only` runs it without counting. Every check writes
  `tests/<action>-mutation<N>.md` with each mutant and the kill count. The base run still counts a load failure of an
  added file as RED (on new code nothing can run on the base); the mutation check is what proves the assertions.
  Evidence: the Checkers run on 88d412e9 had every TC id "missing" on the base (load failure of rules.js) and its
  mutation score fell 0.86 to 0.66 against the 17-stage run (n=1).
- ShipLoop accepts terminal packets from the Until Loop 0.8.0 runtime (new keys `exit_checks`, `last_check_results`,
  `check_repairs`, `verify_script`) in its loop and standalone Improve checks. ShipLoop keeps its own 16 KiB contract
  budget as a ShipLoop policy; the runtime itself no longer limits state size.

### shiploop-e2e-audit 0.7.2

- The audit harness follows ShipLoop's 8-stage inner loop (step-plan, test-spec, validate-existing, implement, test,
  document, verify, carry-forward; 24 stages in all). The DAG replay oracle states the new stage lists and edges by
  hand, parks every accepted implement step for Improve under both planning-review options, and walks 24 stages with
  33 callbacks (28 in a `none` run, 44 with two work items). The old repeat-at-step-plan scenario became a repeat at the
  test-strategy checkpoint, and a new revise scenario checks that test refuses repeat and sends the item back to its
  step plan. Live lifecycle evidence no longer asks for a callback for a stage ShipLoop recorded by script
  (validate-existing with every expectation matched, a left-out test or document), and `complete --check-only` is not
  credited as a callback. `red-check` is a recognised ShipLoop verb; the behaviour capture's closed stage list is
  the new one, and its outcome list accepts `revise`.

### shiploop-run-review 0.2.0

- The stage catalog (`defaults/stages.json`) follows the engine's stage table again: system-test-author now reads test-spec
  (every item's latest test cases) and release-plan reads system-test-author (the system commands it recorded), the
  producers of what those stages' packets quote under the consumer contract.
- Run Review follows ShipLoop's 8-stage inner loop (step-plan, test-spec, validate-existing, implement, test, document,
  verify, carry-forward). The phases are now Understand, Specify, Plan, Build, Verify, Carry forward, System test and
  Release; `defaults/stages.json` is regenerated (every inner stage ends on its Until Loop's `loop-terminal`, and the
  catalog accepts implement's `improve: step`); an 8-stage run's `delivered.skill.assessed` comes from the last carry-forward
  visit. A saved 17-stage run is read with its own frozen catalog and phases (see the stage-models note).
- A visit with no packet reads as recorded by ShipLoop, not skipped: the page's legend, visit count, table, card list and the
  visit's Outcome line say "recorded by ShipLoop", and facts.md counts "N recorded by ShipLoop". The export keeps
  `stages[].skipped` and adds `stages[].recorded` from the engine's summary: "expectations matched" (an 8-stage
  validate-existing whose expectation checks all matched) or "not applicable" (a stage left out of the item); older exports
  without it keep the previous Outcome wording.
- Run Review counts an Improve packet's recovery label in either of its forms: the "Recovery command:" line printed
  through skill-craft 1.27.0, or the "Recovery command (...)" line that the packet dedupe prints after it.
- A run is read with its own stage model: `runs.stageModel` is `v4` for the 17-stage inner loop (every run saved before
  2026-10-10) or `v5` for the 8-stage one, and the page header says "17-stage run" or "8-stage run". A 17-stage run keeps its
  own stage catalog, purposes, exit checks, reader counts, phases (Build, Prove, Integrate) and phase 3-5 expectations from the
  frozen `defaults/stages-v4.json` (written to the page as `config/stages-v4` by `export.py --defaults`), its skill decision
  from skill-assess and skill-validate, and test-red's "meant to fail" note; every saved run exports as it did before the
  8-stage change, apart from the new field. A script-run card whose stage also has an Improve child now says so.
- Run Review reads a step slice (`test/shiploop_e2e/slice.py`, which writes `slice-result.json` instead of `result.json`) as a slice: the run document has `kind: "slice"` and a `slice` record (work item, stop, stage at the stop, the not-reached sentence); a slice that reached its stop is `finished`, a cleared or otherwise ended one `stopped`; its outcome is PASS or FAILED naming the failing verdicts; the stages the harness seeded read seeded, not skipped; system tests and release read "not reached (slice)"; the return, the release, the quality phase and outer-stage refusals are not measured with a reason that names the slice. The page and facts.md say "step slice", and a slice is compared only with other slices. Whole runs export exactly as before.

## 2026-10-10

### skill-craft 1.27.0

- Skills: improve 0.3.0-rc.12, shiploop 0.59.0, shiploop-run-review 0.1.4

### improve 0.3.0-rc.12

- Inside a ShipLoop run the commit policy points the child at the `improve-commit` command named in `parent-return.md` instead of `git commit`, and contributing commits are credited as `Learned-from: <commit ID> <what it contributed>` lines that ShipLoop checks.
- In a ShipLoop run, cite a commit that helped on a line of its own, `Learned-from: <commit id> <what it contributed>`: `improve-commit` checks that line against Git and writes the full ID into the commit, while a citation inside a sentence is not checked.

### shiploop 0.59.0

- At integrate ShipLoop now also commits the item's changed files of the docs path class (`references/path-classes.json`: Markdown, reStructuredText and AsciiDoc files, anything under `docs/`, `LICENSE*` and `CHANGELOG*`, test paths excluded) even when the step plan did not declare them, so the model no longer commits them by hand; a worktree run never commits a path the workspace excludes or protects, as plan-return does not. The document and integrate packets print one rule for the run: a worktree run says plan-return commits the other files, with the Return route line's own sentence, and an in-place run, which has no return, says to report revise so the step plan declares a file the product needs or to delete it. The integrate packet lists the files ShipLoop will and will not commit. Each test stage's case end states name only the outcomes that stage accepts: system-test-author and system-test record a case that cannot run as an open item with its due stage and continue (a case whose command system-test-author left out of `system_commands`; a recorded command that fails is still refused), and test-author, test-green and regression send it back to the step plan with revise; blocked is for when nothing else can proceed. Product-acceptance reads system-test-author's result, whose open items it carries in.
- Improve commits made through `improve-commit` now carry what the iteration learned: the message needs a `Key learnings:` line (or `## Key learnings`, or the label alone, each starting in column 1; `Key learnings: none` is the honest answer when nothing was learned), and a review that changed no file still makes no commit and is never asked for lessons. `Learned-from: <commit id> <what it contributed>` lines are optional and checked: Git resolves each ID to a commit reachable from HEAD, and a unique prefix is written into the commit as the full ID. `improve-commit --remote-change` records a change to a remote system that left no file change as a commit with no files (the message needs a `Remote change:` section; without the flag the section changes nothing and the command says so). Every refusal puts the fix and the exact next command on its first line (the bound child is never told to run `improve-complete`; that is the parent's), and the Improve import refusal for uncommitted edits now names `improve-commit`, the `improve-complete` command to run again and the `--no-commit` exit with that command, instead of telling the child to run `git commit`. Commits ShipLoop makes now use `--cleanup=whitespace`, so a `## ` heading in a message survives a `commit.cleanup=strip` setting. The commit rules live in `parent-return.md`, which the frozen Improve contract already names.
- The packet that asks for `improve-bind` is kept in its own file, `packets/<action>-improve-bind.md`, so the later `improve-start` packet (`<action>-improve.md`) no longer overwrites it and both can be audited. The navigator reference's recovery paragraph names both files.
- Packets now say what the gates refuse, up front. release-verify's Checked-by and Done-when name the knowledge files and the outcome.md sections its close requires. The loop stages (test-green, regression, static-checks) prefill the terminal packet path in the result template, print the loop's exit and repeat conditions and the Start and Receipt lines after the status block and any milestone narrative (inside the head, so the status hook still shows the narrative), and say the path must be in evidence_refs for done; a blocked or revise result may keep that prefilled path before the loop has written it. test-author prints the focused commands, their IDs, minimum counts and the whole-word ID rule; baseline prints its commands and the discovery baseline result; test-red names red_na; every template says to use each key once. Inner stages no longer offer replan. A bound Improve packet prints the commit command right after improve-start, and an Improve child that reads the release guidance assesses and records a release; no Improve packet says it may perform one (no Improve child runs at the release stage). The progress snapshot shows implement as in progress while planned steps remain. With planning_review none, the spec and test-strategy review-focus lead states only the duty and no longer names Improve. A bound Improve packet's commit line now states the message rules improve-commit enforces: a `Key learnings:` line (`Key learnings: none` when nothing new was learned), an optional `Learned-from:` credit, a `Remote change:` line with `--remote-change`, each on its own line in column 1, and it ends with the command. The planning Improve packet points at the improve-commit command in parent-return.md, and every Improve packet's Checked-by line says what improve-commit and improve-complete refuse.
- Packets now state the rules that real runs were refused for. The step-plan result template prints neutral placeholders instead of a README example that outputs copied into products nobody asked for. The step plan asks for the ids you will title the cases with and lists the `check` suite; test-spec says to title each case with those ids and where the cases go. The system-test-author, release-plan and step-plan packets say a check row carries no ids or min_tests, and the system-test-author template shows one. The spec and test-strategy packets restate the planning review conditions their Improve child applies to them, test-strategy states the whole-word id rule and, for a UI the request names, the choice between a case that drives it through its user interface (for example in a browser) and an outcome recorded as unverified, the plan packet states the exact assumption fields, and the knowledge-home lines name the close that refuses a file left unwritten (prepare now separates the files earlier stages wrote from the one it writes, and says where readiness is recorded; the Checked-by line of a close that also requires earlier stages' files says "this stage's close requires").

  The step-plan duty's `check` example no longer names a README and a flag (a verification run still built a README nobody asked for); it is a generic search for required terms in the file a criterion requires.

### shiploop-run-review 0.1.4

- A run whose Improve children left only `packets/<action>-improve-bind.md` files (each stopped before its card was bound) now says so under `unmeasured.improvePackets`, instead of saying they left no `-improve.md` file.
- The stage defaults (defaults/stages.json) follow the stage table: the Integrate goal now says the item's candidate is assembled in the execution checkout.

### skill-craft 1.26.1

- Skills: shiploop-run-review 0.1.3

### shiploop-run-review 0.1.3

- The Run Review page and export read better and say more: a counter is no longer "1 refusals" (the header line, the Refusals card and
  the run facts count in the right number, as does the exporter's "1 child, 1 review pass"), a size over 1000 KB prints in MB, and the
  unreturned product's checks are exported and shown as how many pass in the worktree ("passes 4/4 checks in the worktree") instead of a
  yes or no. A run exported with the earlier boolean `worktreeChecks` is refused; export it again.
- The Run Review page says each figure once. The header line holds the release, the time and the planning-review mode; refusals, Improve and
  context stay on their cards; the run detail drops the elapsed time, context peak and compactions the cards already show; the Improve packet
  counts and the packet reads moved from the cards to the Fidelity card, which now sits with the Fresh starts and Quality cards after the stage
  cards. A refusal line no longer carries the run's absolute folder (it reads `<run>/.shiploop-runs/...`).
- A stage card opens and closes in place: tap a row in the stage list and its card opens directly under it (every row has a chevron at its right edge, pointing down while it can be opened and up while it is open,
  and the open row is highlighted); tap the row again, or Close, to collapse it. A click on a column of the picture opens the matching row, and Previous visit
  and Next visit move the open card down the list. Keyboard focus stays on the row.
- The Run Review export and page now show four more records the E2E harness writes. How the harness classed the ending (PASS, FAILED,
  BLOCKED or STOPPED, with its grounds) is a line under the run header, as a record and never coloured as a verdict. The build under test
  (plugin hash, prompt hash, host build) is another line, with the harness's reason for any it could not measure. An Environment card
  shows the tools, the browser and the other runs that shared the machine while this one ran, and a chip in the header says so, since
  minutes measured beside another run are not clean. A run that did not pass shows, as information only, how many of its checks pass in
  the worktree it never returned and what each failing check printed. All four are absent for a run exported before the harness wrote them.
- The Run Review export and page now show how ShipLoop was carried in a run. A new Fidelity card reads the harness's fidelity block: how each accepted
  stage's exit was evidenced (a script record, an Improve review, a cited file, notes, the model's sentence alone), what ShipLoop's script checks
  recorded, the model's edits of ShipLoop's own files and its refusals by stage, each heuristic list printed with the harness's own limits text.
  The exporter now scores the Improve child's packets for Goal, Done when, Checked by, Output and Recovery, shown on the Improve card next to the
  run's release (Goal and Done when are printed from skill-craft 1.25.0, so an earlier release reads 0 for them by design). A run without these
  records exports and renders as before, and says why they are not measured.
- The Run Review export and page now show three more things a run recorded. Fresh starts: each time the model lost its context (a
  compaction or a new host session), the calls and seconds it took to re-ground, with the failure and rewrite counts shown as lower
  bounds, and a marker on the visit that followed; a run that could not record them says so instead of reading "none". Quality: the
  mutation ratio with its operator, the survivors, the held-out checks and the model's writes to its own memory. A visit's context
  now follows the harness's stage rows, not the host, so a Grok run shows its calls and peak tokens.
- The Run Review export and page now say what the run delivered. A `delivered` object records whether the product was merged back into
  the branch the run started from (and between which commits), or that it was not and which branch holds it; the kept files sorted into
  source, tests, documentation, ShipLoop's own records and skills; how the tests last ran (the widest command of the release-verify
  visit, never a sum); and the skill and release stages' own words. A new "What was delivered" card shows it, merge line first. A part the
  workspace records cannot give is absent with its reason, never a zero; an export from before it gets no card.
  A run that never returned says so once ("Files kept: not measured ...") instead of on every row, a red run at test-red says its new tests are meant to fail there, files in system/ count as tests, and a stage summary names a file by name, never by where the run lives.
- The Run Review page now turns references in Claude's review text into links: an existing finding or option id jumps to its card,
  a repo path, a commit and a spec clause S-n open on GitHub, and an https URL opens itself. The address is
  `config/page.repoUrl` (in the defaults; `--check` refuses a non-https one; with none the repo references stay text). Run content
  such as stage summaries and packets is never linked: those paths are files on the machine that ran the case.
- Every Run Review export now also writes `run-review.html`: one self-contained, read-only file with that run's documents (the
  run, its packets and Backchain loops, the starting expectations and settings) embedded in the page and a small stand-in for the
  database, so the review of one run opens from disk with no network and can be kept as a reference. It says it is a static copy of
  one run, not the shared record, and writes nothing. `export.py RUN_DIR --no-html` skips it.
- The Run Review export and page now say how a run ended. A run the harness ended while ShipLoop still read active is `stopped`,
  with the stage it never accepted and the minutes and turns that cost, shown as a "How it ended" card and a hatched last column in
  the picture; a blocked run shows its question and options; the listeners the harness ended and whether the unreturned product
  passes its checks in the worktree are recorded. A run resumed on another host lists both hosts and exports no mixed calls, context
  or compaction figure, and a visit with no model call no longer prints "0 calls". The default run name carries the case, and the
  text about refusals, per-visit context and `Checked by:` lines now matches the runs.
- The Run Review export and page now show more of what a run recorded: each visit's script checks (the records ShipLoop kept, how
  many passed or ran red, and where release-verify ran), the outcomes a result left unverified with their owner and due stage, a
  Claude run's wrapper scripts and packet use (so glue reads as a lower bound), and the planning window with its two clocks, where
  it closed and its Improve share. A stage that only ran `backchain-check` now reads as a graph check instead of "no loop".

## 2026-10-08

### skill-craft 1.26.0

- Skills: shiploop 0.58.0

### shiploop 0.58.0

- ShipLoop now creates the directory of a bound Improve child's opening file whenever it prints the packet, so the printed step "write the opening file" needs no `mkdir`. A run bound earlier gets the directory on its next `next`.
- The return-route sentence that every worktree packet prints now says, right after its first sentence, that plan-return commits files left uncommitted, so a run commits nothing by hand for the return except a file plan-return reports as not committed (a credential-like one). The old wording could be read as needing a hand commit before the return, and its working-tree fallback now reads "still leaves a file uncommitted".
- ShipLoop now also refuses a test run of an item's command that ran fewer tests than the most any run of that command it accepted for the item has run since the item's latest step plan, so a test removed or newly skipped to pass is no longer a pass. The test-author probe sets the first number, test-refine (whose duty is to explain removed cases) is not held to it and restarts it, and a revised step plan starts it again; the refusal names both numbers and the stage's real exit, and the packets state the rule.
- The test-strategy stage's "Done when" list, which every run displays, now asks that each case needing a host tool (a browser, a device, an account, a service) names it and cites the output of probing it now against a stand-in while the product does not exist, and that only a failed probe is recorded as the access gap. The probe's how stays in the stage duty.
- ShipLoop's refusal for a listed test ID that the runner prints only inside a longer name (a test titled `TC-4a` for the listed `TC-4`) now states the whole-word rule, quotes the line and shows the rename, instead of telling the model to print test names. The rule is also stated once in the step-plan, test-author, test-red and test-loop packets.

### skill-craft 1.25.0

- Skills: shiploop 0.57.0

### shiploop 0.57.0

- Refusals a model reads through `head` or `cut` now say what to do on their first line: a knowledge-close refusal puts "Before <stage> is done, write:" and the absolute paths there, an invalid return-plan status names the allowed values and the `review-return` verb, and `backchain-check` tells a Markdown candidate that it must be the plan graph JSON and where that shape is defined.
- The one-pass plan packet now says the whole Backchain child is the host's choice (nothing refuses a plan without it, and ShipLoop cannot see whether it ran), that the dependency audit is not optional, and that the result's summary names the route taken. A `backchain-check` on a candidate that is not JSON now points at Backchain's "Plan document shape" instead of leaving the model to read the checker's source. The text describes today's behaviour, not a policy: requiring the child at plan stays open pending the Backchain validator comparison, and plan-stage timings are not comparable across this version.
- A stage whose done runs a knowledge check now lists every file that check requires, so test-spec and release-plan no longer meet a refusal for a file their packet never named.
- The packet a model re-reads while an Improve review runs now states the stage's goal and the Done-when conditions the review holds the result to, and the producer's packet says its Done-when is what that review checks.
- `init` and `workspace start` now record the Improve card installed beside ShipLoop when `--improve-skill` is not given and the card validates, so the first Improve bind packet prints a real path instead of a template. Where no installed card validates, the packet prints a marked blank and the place ShipLoop looked; `--improve-skill` still wins and `--planning-review none` still requires it. `--help` now says the same: the flag is required with `--planning-review none`, and a stage run without it records the installed card.
- The output of `workspace plan-return` and `review-return`, and the refusal of a blocked `return`, is now held to one print limit in all, not one per path list, so a very long list is cut at a path and the rest counted while the last line stays the next command. `review-return` counts the paths it excluded and no longer lists them a second time beside the excludes a review decided.
- Every isolated-run packet now states how the return will go, taken from `workspace.md` (replacing a generic sentence that was wrong for a clean start), the release-plan and release-check packets print tested rollback recipes for each return kind, and `review-return` reports the expected return once nothing is undecided, by the same rule `return` follows. The release-plan and release-check duties tell the model to write and verify the rollback against that route.
- `review-return` now refuses an absolute, `..` or empty `--keep`/`--exclude` path the way it refuses an unknown one, with the undecided paths and the command, and its rule says the paths are relative to the execution checkout. The rollback recipe for a fast-forward with later commits says it also undoes what those commits changed, and points to the diff recipe for keeping their work.
- New `shiploop workspace review-return --keep PATH... --exclude PATH...` records the return plan's keep/exclude decisions, so a model no longer hand-edits `return-plan.md`. `plan-return` now prints the tally, every undecided path and the exact command (and keeps the decisions already recorded for the same path on a fresh plan), a blocked `return` names the undecided paths and the verb on its first line, and a stale plan names `plan-return` as the next step.
- ShipLoop now creates the run's `notes/` directory beside `scratch/` when it prints a packet, so the pass log every packet names can be written (and an `evidence_refs` entry for it resolved) without a `mkdir` first. The log itself is still the model's to create.
- The `notes/` row of the state-files reference now says ShipLoop creates the empty directory when it prints a packet, and that the notes and the pass log stay the host's to write.
- The step plan no longer tells the model to mark a criterion `Confirm by: unconfirmable here` in `criteria`, a shape the gate refuses; it says a condition no command can confirm is recorded as an open item in the summary, and the refusal for an uncovered criterion names the same exit. The implement Done-when no longer names a `Confirm by` field that an item without tests does not hold.
- The test-strategy duty now says a host-dependent tool (a browser, a device, an account, a service) is probed against a stand-in, such as a one-line page opened by `file:` URL or from a throwaway static server, when the product does not exist yet; a request to the product's own address says nothing about the tool.
- Intake, discovery and research ask for a recorded default or open item instead of a person or a suite that may not exist, integrate no longer asks the model to commit (ShipLoop does) and an inline run no longer reads about bound chains, and the Improve packet no longer calls its own review independent.
- A done product-acceptance result now lists, in `unverified`, each request outcome no executed check observed, with its reason, owner and due stage (an empty list says every outcome was observed). ShipLoop refuses a missing list, an incomplete or placeholder entry and a due stage that is not a later stage, and prints each entry at its due stage, the whole list at handoff and a table in the report.

### skill-craft 1.24.0

- Skills: shiploop 0.56.0

### shiploop 0.56.0

- The Checked by line of a stage with no script-run check no longer says nothing automatic runs. It says ShipLoop refuses a result with a mechanical fault (no outcome or summary, an absolute evidence_refs path that does not exist, an explicit credential pattern, and at plan, step-plan, document, system-test-author, release-plan and the knowledge closes the extra faults those stages refuse, including a skill file beside a recorded skill_na at step-plan and a skill file changed after the step plan recorded skill_na at document), that a refusal does not advance the run so the fix is to correct the result and run the same complete command again, and that ShipLoop does not judge the work.
- The run narrative's Pace row now states what was recorded, the steps accepted and the time they took, and no longer adds an "about N min left" forecast. The forecast was an average of unequal steps and read 2.4 to 6.8 times too short after the second step of five recorded preparations. `references/status-display.md` shows the new row.
- The pass-log line in every packet and in the run context index is now one conditional rule that stays true whether or not the log exists: create it when the pass starts, append after each pass what you checked and what is left, and after a reset open it first if it exists. The durable-files reference now says which source is authoritative for the notes, inbox and results copies and for test commands.
- In an isolated run, `release-verify` now runs the consumer checks `release-plan` recorded in a clean copy of the result the workspace return delivered (read from the return receipt into `consumer-check` under the workspace root, never from or into your checkout), so a check that passes only because of a file the return excluded, an ignored file or a later commit is refused with the copy's location, its usual causes and the stage's one exit, `replan`. When no return has been made yet the checks run in the work area as before, and the packet, the test record (`observed`) and the handoff say that they did not observe your checkout. When the return state cannot be read (a corrupt receipt, a busy workspace), no command starts: the attempt is `could-not-run`, which does not count as a refused run, and the reply says so instead of blaming the item. In-place runs run where they always did, in the checkout, and now also record that in the test record and report it in the handoff. Every run's handoff packet carries one `Consumer checks (release-verify)` line saying where the checks ran, or that `release-plan` recorded none. The `release-plan`, `release-verify` and `handoff` duties, SKILL.md and the workspace lifecycle card say where the checks run and ask for paths relative to the directory a command starts in, checks that bring what a fresh consumer needs, and no writes into your checkout.
- A work item sent back to its step plan now gets a packet that names its previous step plan and the result that sent it back, and asks for an amendment rather than a new plan: criteria, steps, paths and test commands the evidence does not touch stay as written, and the summary says which rows are new or changed and which are carried over. No state, protocol or gate change.
- A done step-plan result may carry `skill_na`, the reason no repo-local skill is selected, created or changed for the item: ShipLoop then records skill-assess and skill-validate as not applicable to that item, with a history row and a result file whose text starts "Not applicable to this item" and carries that reason, instead of issuing them. A step plan that lists a skill file in `paths` is refused with `skill_na` (at `complete` and at `improve-complete`), and `document`'s done is refused when the item's real diff touches a skill file; without `skill_na`, or after either refusal, both stages run as before. The skill-file lists are the new `skill_surface` data in `references/path-classes.json`, not a path class.
- A result file that does not parse (no shiploop-state fence, invalid JSON, an unterminated fence or a duplicate key) is now refused as a rejected request, with the file path, the parser's reason and the instruction to fix the file and run the same command again. It no longer gets the lost-state recovery text that told the model not to infer a next action; real storage faults keep that text.

### skill-craft 1.23.0

- Skills: shiploop 0.55.0, shiploop-e2e-audit 0.7.1, shiploop-run-review 0.1.2

### shiploop 0.55.0

- The test stages now state when a test case is finished: a case ends validated (executed, and the observation matches), validated another way (the first method could not observe it, so the method changed and the new one was executed and passed, with what changed and why), or unachievable (a named reason and the requirement it leaves unverified, reported as blocked with `blocked_by access`, or revise/replan when the plan is wrong). A case written but not run, or recorded as not run, is not an end state. The rule is in the Test consideration of test-author, test-green, regression, system-test-author and system-test, and the system-test-author duty asks it to run each system command once while authoring.
- A test runner recorded as suite `check` is still counted: when a check command's output shows a runner summary, the record carries the counts and a zero-test run is refused (`no-tests`) instead of passing on its exit code. The test-strategy duty now asks for a capability probe of a host-dependent tool (for a browser, load a local page and read its title back, not the version) and for a failed probe to be recorded as an access gap with the requirement it leaves unobserved.
- The README now opens with ShipLoop's main tenet: context can be cleared or compacted between any two stages, so every packet restates what its stage is for, how it operates and how its result is checked, even when the previous packet said so too. Only repetition inside one packet is waste. No behaviour changes.
- The stage `select-work` is now `get-next-work-item`, in the stage table, the packets, the status and report labels, the references, README and SKILL.md, the dry-run graph and the audit harness replay. A run saved under the old name is refused with a message that names both names and says to start a fresh run (one supported version; no mapping). Committed history that records the old name (baselines, evidence files, journals) keeps it.
- A system command row may be marked `"host_dependent": true` (its cases need a host tool: a browser, a device, an account, a service). At `system-test` ShipLoop then also runs the accepted regression commands and refuses when any of that row's `ids` is shown, run or failed, in their output, with the remedy to give the case its own opt-in command or make it skip unless an opt-in setting is present. The system-test-author duty and SKILL.md say so. This is the script check behind the settled-fact line from the earlier test-strategy change: a delivered repo's plain `node --test` that needed macOS Chrome passed every gate.
- A packet printed while an Improve child owns the action is now written to `packets/<action>-improve.md`; the producer packet stays at `packets/<action>.md`. Before, the child's packet overwrote the producer's at the same path, so after a run the producer packet of every reviewed planning stage (spec, test-strategy, plan, step-plan, test-spec) could not be audited (10 of 46 visits in one real run).
- The test-loop and quality-loop duties no longer tell the model to save each returned packet to a "printed latest-packet path" and to write the terminal packet itself; the packet prints a receipt the runtime writes and says not to touch it, so the two now agree (the runtime's receipt carries `next_argv` for a resume). The plan duty asks each work item to state its module format and loadable seam, and the test-strategy duty asks the plan to say which test ids each command may print and to keep a host-dependent case (host browser, device, account, service) out of the project's default test command, after naming and probing its tool.
- The test counter now reads `node --test` (spec and TAP reporters, colour codes stripped), so `min_tests` is enforced and a test file that fails to load reads as zero tests instead of a failing test that ran. A test counts as skipped only by its runner's own marker (a skip glyph, `# SKIP`/`# TODO`, pytest `SKIPPED`, unittest `... skipped`, go `--- SKIP:`), never because its title contains `pending`, `skip` or `todo`; a TAP `# Subtest:` announcement no longer shows an id as run. The refusal text and the test-strategy packet name the node reporters that work (spec, tap) and the ones that do not (dot, junit). README and SKILL.md corrections: no packet or hook clears the conversation, `skill-assess` is the reuse/update/create decision, the default one-pass Backchain loop and `--planning-review` are described, and the test loop has no iteration limit.
- Every producer packet now has a `Checked by:` line under its Done-when list: the script checks ShipLoop runs when the stage reports done (lint gate, test-loop terminal packet and rerun, red probe, quality-loop terminal packet), or, for the stages with none, that nothing automatic runs beyond the result's form and the model confirms each Done-when condition. The Improve-phase packet gets a `Checked by:` line naming the `improve-complete` callback and what it validates and imports. A new hermetic suite, `shiploop-packet-completeness`, renders the real packet of every stage and every Improve-phase packet from a cold read of `state.md` and checks the five things the main tenet asks of a packet: what the stage is for, how it operates, how its result is checked, what it must produce, and how to recover.
- Two writes no reader used are gone. The lint pass no longer writes a `.err` log per tool call (stderr is quoted in the lint report) and writes the `.out` log only when the report cites it as a byte-exact copy; a real run had 72 such files, all empty and never opened. The context index no longer points a cleared model at a `-latest.json` loop packet that nothing writes; it points at the loop receipt the runtime writes.

### shiploop-e2e-audit 0.7.1

- The publication/freshness preflight now reads skill-craft's one-plugin layout: the released ShipLoop and Improve are the copies under `plugins/skill-craft/skills/<leaf>`, the catalog has one `skill-craft` entry whose version is the bundle's, and each skill keeps its own version. Before this, every live case was refused at the preflight with `required-package-tree-is-missing`, because the gate looked for a `plugins/<leaf>` per skill that the repository no longer publishes. A repository or catalog in the old per-skill layout is refused, not read.
- The replay oracles (`dag_replay`, `behavior_capture`, and the replay test) name the renamed ShipLoop stage `get-next-work-item` instead of `select-work`; no other behaviour changes.

### shiploop-run-review 0.1.2

- The Run Review exporter and page follow the engine's rename of the stage `select-work` to `get-next-work-item`: the phase table, the page's stage flow, the stage catalog (`defaults/stages.json`, regenerated) and the stage card name it `get-next-work-item` ("Get next work item"). The old name stays in one alias table, in the exporter and the page, so exports of runs of ShipLoop 1.22.0 and earlier, the committed evidence and the page's database still render, in the same phase and with the same catalog entry. Merge this change together with the engine's rename: against an engine that still names the stage `select-work`, the catalog and phase-table tests fail by design.
- The export reads the engine's new packet layout, in which an Improve child's packets go to their own file `packets/<action>-improve.md` and the producer packet that was sent stays intact in `packets/<action>.md`. A visit with both files gets its producer packet document as before and a second document `<runKey>--<action>-improve` (`kind` `improve`), and its stage row gets `improvePacketBytes` and `improvePacketDoc`; the packet checklist (`carried`) is read from the producer packet, so a reviewed stage's checklist is now a real one. A run of the old layout (ShipLoop 1.22.0 and earlier: one file per action, the child's packet replacing the producer's) is read as before and its visit keeps the `packetImprove` mark. `facts.md` counts both. SCHEMA.md documents both layouts and points to the E2E session's record register of 2026-10-07 as the place where record kinds are classified.
- The page's Specify expectation (`phase-1`) keeps its original sentence and now also says what the engine does under each `planning_review` mode, in the words of the SPEC's S-10 carve-out of 2026-10-05: `stage` starts an Improve child after each of the five planning results, `none` starts none and accepts each result without a review loop (the spec and test strategy are then committed unreviewed), and the Improve children after `system-test-author` and `release-plan` and the last `carry-forward` start in every mode. A `none` run is no longer read as a defect of Specify; until the default changes every new run is `stage`, so the added text describes the exception. The change is a revision recorded in `defaults/expectations.json` (finding o44, option a26); a page shows it after the defaults upgrade (`export.py --defaults --live`).
- The run export now records the plan and how the run went through ShipLoop's steps loop, and keeps each visit's packet text. A run document gains `workItems`: per work item its `stepPlans`, `loops` (the first pass plus one per accepted `revise`), `revises`, `repeats`, `implementVisits` by outcome, and the steps of its latest accepted step plan with the implement visit that executed each (`null` for a planned step no visit executed), plus the run's `stepsPlanned` and `stepsExecuted`; each stage row names its `workitem`, `loop` and, on an implement visit, its `step`. All of it is counted from `state.md` history and the accepted results, and a run whose records cannot tell (a seeded plan, the ask-agent route, a step plan with no readable steps) omits the number with its reason in `unmeasured`, never a 0. A new `packets` collection holds one document per visit with a packet file (`<runKey>--<action>`: size, sha256 and the text, cut at 150,000 bytes on a line boundary when longer); it is written under `docs/packets/` and listed last in `writes.json` for upload in batches of its own, and it is never part of the committed `review-export.json`. SCHEMA.md and SKILL.md document the fields, the definitions and the upload.
- Step 1 of the Run Review page gains a "Plan and execution" panel below the six cards: one row per work item with its title, a "steps loop once" or "steps loop x2" badge, a counts line (step plans, implement visits and their outcomes), and one cell per planned step, filled with its visit number when an implement visit executed it and outlined "not run" when none did, with the step tasks in a collapsed list and the run's "Steps planned N, executed M" line; a run whose document has no `workItems` reads "Not measured" with the exporter's reason, never 0. Tapping an item shades its visits in the picture; tapping a step selects the visit that ran it or says it was never executed. A tapped visit's detail names its work item, steps-loop pass and step, and gains a "Packet" box that reads the visit's `packets` document with one on-demand get when opened (the page never subscribes to the collection), shows it in a scroll box with Copy, its size, digest and any truncation, and says "packet not uploaded for this run" when the document is missing. The page needs one republish.
- The run export now records the run's `planning_review` option (ShipLoop 1.22.0) and says what it means for the Improve numbers. A run document gains `planningReview`, the value `state.md` recorded as written (`stage`, `none`, or any other value shown verbatim) and `not recorded` when the key is absent, never a default, and, only for a `none` run, `improveScope` ("planning stages skipped by design (planning_review none)"): under `none` no Improve child starts after spec, test-strategy, plan, step-plan or test-spec, so the run's Improve totals stay what its `improve/` directories hold and are no longer read as a missing measurement. `facts.md` gains a "Planning review option (state.md)" line and the Improve line carries the scope. The page's run header prints `planning review: none` (nothing for an older run, so it reads as before) and shows a chip on a `none` run; its Improve card keeps the measured passes and minutes, prints "no Improve at planning stages (planning_review none)" and no share of elapsed; and the detail of a planning visit in a `none` run says "Improve: not run by design (planning_review none)". SCHEMA.md documents both fields and the `general.review.json` bundle for findings that belong to no single run, and SKILL.md says that a finding spanning runs goes there. The page needs one republish.
- Step 1 of the page now shows a stage card for each visit: tap a column of the picture, or a row of the new "Stage cards" list below it (one row per visit with its stage, purpose, outcome, exit-check chip, minutes, packet size sent, result size written and how many stages declare reading it; a run of skipped visits is one row "xN skipped"). A stage is named by its stage name with the hyphens as spaces and the first letter upper-cased ("Get next work item"), with the raw name as the tooltip and, when it differs, as secondary text. The card has three labelled blocks. Sent: the stage's purpose and exit-check kind (script-run, review loop or model judgement, with the reason), the packet size, a tick or cross for each of seven items the packet text carried ("not found in the packet text" is a statement about the text, not about what the model needed; a visit that started an Improve child says its packet file is the child's and shows no checklist), the packet head (the first 12 non-empty lines, loaded on demand with the same single read as the Packet box) and the Packet box. Done: outcome, minutes and share, work item, steps-loop pass and step, the item's revise count, Improve passes and minutes, refusals ("not recorded per visit" with the run-level figure labelled as such) and context. Written: the result summary, whether the result file exists and its size, and the stages that declare reading it, labelled "declared by the stage spec" (the engine records no observed reads, so none is shown). Older run documents render with whatever fields they have, naming nothing as zero. The page also resolves `select-work` and `get-next-work-item` to one stage. The page needs one republish, and `export.py --defaults --live` writes the stage catalog (`config/stages`) the cards read.
- The stage card follows the engine's two packet files per visit. When a run's row has the Improve child's packet document, the Sent block shows its size and a second closed box "Improve child's packet", loaded on demand by the same single read and cache as the Packet box; the packet checklist beside it is then a real one for every reviewed stage. A run of the old layout (ShipLoop 1.22.0 and earlier) still says its packet file is the Improve child's and shows no checklist. The packet head on the card now starts at the first line beginning "ShipLoop navigator |", so its twelve lines show Goal, Done when, Checked by and the callback for an inline run instead of the delegation preamble; a packet with no such line shows its first twelve non-empty lines as before. The page needs one republish.
- The export now holds what the stage card needs. Each stage row may carry `summary` (the accepted result's summary, cut at 300 characters with `summaryTruncated`), `resultFile` (whether `results/<action>.md` exists), `carried` (which of seven labels the visit's packet text held: where, purpose, operates, checked, produces, recovery, inputs, read from the whole packet file; `checked` is also found by a line starting `Checked by:`, which a later engine prints) or, for a visit that started an Improve child and so keeps only the child's packet, `packetImprove`. A stage catalog, `defaults/stages.json`, is generated from the shiploop skill's stage table by `export.py --stages` (purpose, exit check, completed-by runs, readers; a test fails when it drifts from the table) and written to the page database as `config/stages` by `export.py --defaults`. The exit check of a stage is `script-run`, `review loop` or `model judgement`, by a rule that reads the stage row's own fields and the run's `planning_review` mode. `select-work` and its coming name `get-next-work-item` resolve to one phase through one alias table, so old evidence and new runs both read. SCHEMA.md documents the catalog, the rule, the aliases and the packet checklist, with the markers as the packets of every run on disk showed them; `facts.md` counts the labels.

## 2026-10-06

### skill-craft 1.22.0

- Skills: shiploop 0.54.0, shiploop-e2e-audit 0.7.0

### shiploop 0.54.0

- New run option `--planning-review stage|none` at `init` and `workspace start`, recorded as `planning_review` in `state.md` like `--backchain-passes` (default `stage`). `stage` starts an Improve child after each of the five planning results (`spec`, `test-strategy`, `plan`, `step-plan`, `test-spec`), as every run did before, and no packet changes. `none` starts none: those five results are accepted on ShipLoop's own checks at `complete` and the graph advances, so the planning window no longer includes five reviews. The children after `system-test-author` and `release-plan` and the last `carry-forward` start in both modes. In a `none` run the packets say so (the Improve line, the plan and step-plan duties and the shared handoff sentence name only the stages that hand off), the plan child's `improve-reconcile` route and plan-time experiments do not exist and are not printed, the spec and test strategy are committed to `docs/shiploop` when each is accepted with no review after, and the first Improve child is the last item's `carry-forward`, so a `none` run names its Improve card at the start: `init` and `workspace start` refuse `--planning-review none` without `--improve-skill=<absolute selected Improve SKILL.md>` and resolve it there (the first item's quality and test loops read the card, and no earlier child binds it). The inline step directive and the interaction guide no longer say a step or handoff is reviewed. `--planning-review none` with `--backchain-passes none` leaves no model-run second look at the plan graph; it is documented, not refused. A retry of `init` or `workspace start` cannot change the option and no verb changes it mid-run. A saved run without the key is refused with the fresh-run hint: start the request again in a fresh `--run-dir` or `--workspace-root`. `graph-dry-run` takes the same flag and simulates the selected schedule.
- `test-author` is now script-checked: on `done` ShipLoop runs the item's focused commands once and accepts only a run in which a test ran. Exit 0 needs a counted test (at least `min_tests`) with every listed ID shown; a non-zero exit needs a failing test inside a test. A run that stops before any test runs, for example because a file the tests load is missing, is refused at `test-author` with the rule for fixing it: create the smallest loadable placeholder at a path the step plan's `paths` names, or load it inside the test so a missing file fails that test and not the run. A unittest module the loader cannot import (`unittest.loader._FailedTest`) now counts as no test run, so the probe refuses it without listed IDs, and `test-red` and `test-green` read it the same way; a command that also runs a failing test, with a module that cannot load and no ID listed for it, is still accepted. A refusal for a run in which tests did run no longer says none ran (header "did not show a usable test run"; a passing run with a non-zero exit is told to exit 0 or fail inside a test). Before, only `test-red` could notice, and it forbids product edits. After 7 refused runs `done` is no longer accepted and `revise` is the named remedy; a command that reaches no verdict (timeout, cannot start) refuses without counting; `revise` and `blocked` are never gated. The `step-plan` duty gains one generic sentence and the `test-author` duty two, about where a loadable file comes from. Other packets are unchanged.

### shiploop-e2e-audit 0.7.0

- The DAG replay and the workflow review read ShipLoop's new run option `planning_review` (`stage` or `none`). Every replay case now declares it (a case without one is refused) and the oracle keeps one literal Improve schedule per value, so a `none` run's five planning producers must advance with no child while `system-test-author`, `release-plan` and the last `carry-forward` still park; `synthetic-none-full` replays one. The workflow review judges a run's Improve inventory against the schedule of the mode its state records, and reports a state that records no `planning_review` as unverified instead of comparable (a state that records `none` is judged against the `none` schedule and is comparable).

## 2026-10-05

### skill-craft 1.21.2

- Skills: shiploop 0.53.1, shiploop-run-review 0.1.1

### shiploop 0.53.1

- The refusal for an Improve opening that is too large now says how its byte counts are made: the sizes it lists and the room it states are counted escaped like JSON, so a newline or a quote costs 2 bytes and a non-ASCII character 6, and a file's byte size undercounts them. The stated room itself was already right; this only says what it measures, so a model that shortens the opening can measure it the same way and not be refused a second time.
- Every producer packet now prints, under the done template, the exact fields of each other outcome the stage allows (repeat, blocked with blocked_by and the awaiting wait, revise, replan), and says the result block holds the result object itself rather than the action and result wrapper the stored files under results/ use. The release-plan template now carries the consumer_entry its gate requires. The improve-start line in an Improve packet head names the four opening headings.
- A refused ShipLoop result now says how to fix it. A result that wraps its fields in action and result keys (the shape of the stored files under results/) is told to move the fields up and delete the named keys; a result missing outcome or summary is told which; a blocked, repeat, revise or replan result that still holds done-only fields (work_items, assumptions, steps, test_commands and the like) is refused once with every such field named; an awaiting wait without no_default is told where it goes, with the exact shape; unsupported fields are named; an Improve opening whose section heading is renamed is told the heading it must read and the headings it found. Each reply ends by telling the model to run the same command again. No check was loosened.
- The packet for the stage that records the whole-product test commands (system-test-author) now says which suite a command belongs in: a command that is not a test runner (a shell pipeline, a grep, a curl probe) is suite `check`, judged by its exit code, and `focused` and `regression` are for runners whose output ShipLoop can count. Before, the stage named the three suites without defining `check`, so a shell pipeline recorded as `focused` was refused at system-test ("could not read how many tests it ran") and could only be repaired by a replan.
- When a recorded test command exits 0 but ShipLoop cannot read how many tests it ran, the refusal now names the exit the running stage actually has. At system-test and release-verify, which run commands that system-test-author and release-plan recorded and cannot edit them, the reply says who recorded the command, that a command that is not a test runner (a shell pipeline, a grep, a probe) belongs in suite `check`, and to report replan now with one corrective work item that says to record the command as suite check in system_commands or consumer_checks; it no longer asks for ids and a runner flag or for a code fix that could not help. At the stages that run the step plan's commands the reply keeps the ids and runner flag and adds the `check` alternative. No check was loosened: a done is still refused until the command is counted or recorded as a check.
- At test-green, regression and static-checks, a result submitted before the bound Until Loop ran was told to list the loop's terminal packet in evidence_refs, a file that did not exist; citing it was then refused too. The refusal now says the loop has not run and names the exact start command the packet prints (the same text, from one definition), what to follow until the loop completes (or stops blocked, for revise), and then to list the receipt.

### shiploop-run-review 0.1.1

- The exporter now finds the Backchain loops that ShipLoop 1.21.0 keeps under `run/backchain/<action>/` (before, a 1.21.0 run read "Backchain loops: none found under scratch/"): each loop document gets its pass count, last outcome and trivial-streak requirement from the runtime receipt, its minutes from the start record to the receipt, and the loops under `scratch/` read as before. Each loop document also records, without enforcing anything, the run's `backchain_passes` option as `state.md` wrote it ("not recorded" when absent) and `candidateMatch`: whether the last `backchain-check` receipt is for the loop's final candidate (true, false or "unknown"). A one-pass loop's streak requirement of 0 reads "no trivial-streak requirement on this loop" instead of "0 of 0 required". An unreadable loop reports its passes as unknown, not 0. SCHEMA.md documents the new fields, the three layouts and why the first visit reads shorter than the harness's stage line.
- The prompt the Run Review page builds no longer names a review file after the page's primary run key (for example `hello-1190b.review.json`, which does not exist): a finding can span runs and is written in one run's review bundle, so the head now says "Review files: the *.review.json bundles in test/shiploop_e2e/evidence/", gives a `grep -l` line for the first ticked id and says to edit the bundle that holds it, and the report-back says to set the status "in the review file that holds it". The head's `Page:` part reads `config/page.artifactUrl`, which a draft page left empty because a page cannot read its own URL: `export.py --defaults --page-url URL` now sets it (keeping the page's own title and other fields), and the publish procedure in SKILL.md passes it. The page needs one republish.
- The Backchain pass strip on the Run Review page no longer says a one-pass loop "closes at 2": when a loop document's `trivialRequired` is 0 it draws no streak axis or target and says "no trivial-streak requirement on this loop"; a document with no `trivialRequired` (an older export) is drawn as before, with the target at 2. The loop card already lists the new `Backchain passes option` and `Candidate match` facts. The page needs one republish to show this.

### skill-craft 1.21.1

- Skills: adversarial-review 0.1.0, rubric-eval 0.1.0

### adversarial-review 0.1.0

- New skill: have a model from a different family than the change's author try to break the change, returning testable findings, each with the smallest experiment that would refute it, as findings.json for rubric-eval. Composes rubric-eval's isolated model call; reviewers are Grok, Sonnet or Opus.

### rubric-eval 0.1.0

- New skill: evaluate a prompt change against a rubric over a scenario catalog. Runs arms on Grok 4.7 (medium effort) by default, grades with one evidence-first judge per round (Opus 5.5, medium effort, by default), and decides by quality, then tokens, then time: scores are the percentage of analytic-rubric points earned, arms are compared paired with scenario-clustered bootstrap intervals and the Wilcoxon signed-rank test, equivalence is bounded by the judge's measured test-retest noise, and judges are accepted by Cohen's kappa (Landis–Koch substantial or better). Records tokens and seconds for every call. model_call.py gives Grok, Claude and Codex one interface (host:model@effort specs with pinned aliases grok, opus, sonnet, luna), each call in its own directory with reference files and read-only tools on request, and audits what each call touched outside it. Also adds a quote check and a value audit that weighs every item a review added or removed. Ships the architecture suites (up to 34 criteria and 23 scenarios across seven environments, including cross-runtime ones). SPEC.md is the reference for conditions, models, the ship rule, the change lifecycle and process hygiene for long runs.

## 2026-10-04

### skill-craft 1.21.0

- Skills: backchain 0.6.3, shiploop 0.53.0, shiploop-e2e-audit 0.6.1, shiploop-run-review 0.1.0

### backchain 0.6.3

- The review gate of a whole Backchain planning child is now selected by the caller. By default nothing changes: two consecutive distinct complete trivial/no-change dependency reviews, with both original qualifying review records kept. A caller that adds the line `Backchain passes: one` beside the binding marker in the child request gets one dependency review/fix/check cycle: `required_trivial_reviews: 0`, an exit condition naming the cycle, its repaired findings, the `Confirm by` rule on the steps the cycle may change (a weak clause on any other step stays advisory) and the `backchain-check` receipt, and the one review record plus that receipt as the terminal evidence set. `references/convergence.md`, `references/caller-contract.md`, the skill card and the evals say so, with a new eval for the marker path. Standalone Backchain keeps the default two reviews.

### shiploop 0.53.0

- The plan packet's Backchain text now follows the run's `backchain_passes` option. With the default `one` it tells the host to write the planning child's start contract with `required_trivial_reviews: 0` and a one-cycle exit condition (one review/fix/check cycle has run, every finding of it is repaired within the edit bounds, every `Confirm by` clause on a step this cycle may change meets the planning guide's Outcomes rule, the printed `backchain-check` is ok on the final candidate with its receipt cited, domain evidence saved), and to put the line `Backchain passes: one` beside the binding marker in the child request. A pass that completes that cycle reports `exit_assessment: satisfied` even when it repaired the candidate, and Until Loop then completes the child instead of asking for two more reviews. The audit stages (spec, step-plan, carry-forward, product-acceptance) tell the host that a repair/revise child runs one cycle and to put the same marker line beside the binding marker in the child request. `--backchain-passes converge` prints the previous two-review text unchanged. ShipLoop's skill guide and Backchain planning guide now point to the packet's printed gate instead of stating two consecutive reviews. Improve's loops, the quality and test loops and the vendored Until Loop are unchanged.
- New run option `--backchain-passes one|converge|none` at `init` and `workspace start`, recorded as `backchain_passes` in `state.md` like `--lint` (default `one`). It sets how many passes the Backchain planning child may take: one review/fix/check cycle, two consecutive trivial reviews, or no whole loop at `plan`. With `none` the `plan` packet prints the read-only audit route and the audit resource with the loop-resource status line, says no whole `plan`/`draft` is requested in this run, and omits the six-file Backchain and Until Loop resource block; the four audit stages say the same in place of "only at `plan`", and a `repair`/`revise` after a finding still runs one pass. `one` and `converge` print what they printed before. A retry of `init` or `workspace start` cannot change it and no verb changes it mid-run. A saved run without the key is refused with the fresh-run hint: start the request again in a fresh `--run-dir` or `--workspace-root`. Improve's review loops are not covered by the option.

### shiploop-e2e-audit 0.6.1

- The Run Review exporter, contract, defaults and page template moved to the new shiploop-run-review skill; this skill's after-every-run step now points to it.

### shiploop-run-review 0.1.0

- Adds the ShipLoop Run Review skill (`/skill-craft:shiploop-run-review`): it exports a ShipLoop E2E run's measured numbers, has Claude write findings, advice and options for the run into a review file that `export.py --check` validates (`advise`, `export`, `check`), and publishes both to the owner's Run Review page (`publish`). The exporter, data contract, starting defaults and page template move here from shiploop-e2e-audit. The export is now `run-review-export/v2`: a counter the host cannot measure (refusals and glue on a Claude run) is left out with its reason instead of reading 0, a `metrics.json` that predates that record is refused, and a stage with no accept time reads n/a instead of 0 min.

### skill-craft 1.20.0

- Skills: shiploop 0.52.0

### shiploop 0.52.0

- At system-test, a required case that only a person can run and that has no route on this host is recorded as an open item (owner a person, due at handoff or at the stage whose external effect it gates), and the stage reports done once every other due check and ShipLoop's rerun pass, instead of ending the run blocked. The handoff lists each open item as unverified with who reports what, and the stage-readiness reference says the same; prompt and reference text only.
- A ShipLoop test run that never reached a verdict about the product is no longer
  counted as a product failure.

  - A command that times out, cannot start (the process could not be spawned; a
    command the shell cannot find or execute exits 126 or 127 and is still a
    failure), or is skipped because the invocation's
    budget ran out is recorded `disposition: could-not-run`. It still refuses the
    stage — nothing is accepted on unrun tests — but it does not spend one of the 7
    refused runs, so an environment problem can no longer rewrite a work item's
    step plan. A real failing check beside a timeout is still a failure.
  - Fixed: a command that could not start (`OSError`) was recorded as `failed`.
    The `error` status was computed and then overwritten, so a spawn failure was
    indistinguishable from a failing test.
  - At the 7-refused-run gate the packet now names the outcome the stage actually
    allows: `revise` back to the step plan at an INNER stage, and `replan` with
    corrective work items at the outer `system-test` and `release-verify`, which
    have no step plan to revise and where the navigator rejects `revise`.
  - A timeout is reported as reaching no verdict rather than as a product failure,
    since it can mean a deadlock, a broken test, a suite too slow for the budget,
    or an external dependency.
  - Because those attempts no longer reach the gate, the refusal names the routes
    out explicitly: a hang in the item's own code, test or fixture is run-fixable
    and is not a blocker, a recorded command that is wrong or too slow to fit the
    run's budget takes the stage's remedy, and `blocked` is only for what the user,
    an access grant or an outside dependency must supply. A skipped command is
    named as such: it never started because the commands before it used the run's
    budget, and they run in the same order every time, so a retry skips it again.
  - That remedy is accepted. At `test-green`, `regression` and `static-checks` the
    navigator used to require a stopped Until Loop packet for `revise`, which a
    `could-not-run` attempt never produces, so the route the refusal named was
    refused (and at `static-checks`, `blocked` too). ShipLoop's own record now
    supports it: when its latest test run for the action is `could-not-run` (and,
    at `static-checks`, where it was never opened, after 7 refused runs too),
    `revise` (and `blocked` at `static-checks`) is accepted without a new loop
    packet; `replan` with corrective work items at the outer stages and `revise`
    at the other INNER stages were already accepted. An ordinary `done` still needs
    a complete loop packet, and a later failed run closes the route again.
  - The outer-stage rerun packet says which stage recorded its commands
    (`system-test-author`, `release-plan`) instead of the step plan, and the
    `test-red` text no longer asks for the item's own code to be fixed. The
    `end-of-work review` gate, which is not a graph stage and has no remedy outcome,
    no longer says that a failing run ends in `blocked`.
  - Keepalive's stuck release (14 continuations without an accepted result) keeps
    its value, which is no longer paired with the 7-run cap for a command that
    cannot run; its comment says so and its notice names the outcomes above.

  Known limits, kept on purpose: a timed-out command's partial output is not read,
  so a suite that prints failures and then hangs is `could-not-run`; and at the
  `end-of-work review` gate, which reruns every item's recorded commands for the
  Improve import, a recorded command that cannot run has no remedy outcome.

  The per-invocation command timeout (600s) and budget (1800s) are unchanged.

### skill-craft 1.19.2

- Skills: shiploop 0.51.2

### shiploop 0.51.2

- The chain guide's `finish` row and worked example no longer say finish needs every worker's worktree removed. Since 0.49.0 a retried or lost attempt's workspace is kept and listed under `retained_superseded`; the old wording could lead a model to remove it directly or to stop.

### skill-craft 1.19.1

- Skills: plan-dispatcher 0.6.2, shiploop 0.51.1

### plan-dispatcher 0.6.2

- The skill card no longer says to retry only after confirming the old worker stopped without exception: it names the lost-worker case (host session ended, handle unavailable) and points to the protocol's limits, matching the protocol since 0.6.0.

### shiploop 0.51.1

- On an Ask-Agent run, step-plan now asks for each change that does not need another to be its own step with `deps: []`, joined by a later step that needs them. Before, a request that did not ask for parallel work got a linear plan (two independent modules in one step), so the default parallel chain had nothing to run at the same time. Inline runs are unchanged.

### skill-craft 1.19.0

- Skills: shiploop 0.51.0, shiploop-e2e-audit 0.6.0

### shiploop 0.51.0

- New `shiploop backchain-check --candidate PATH`: checks a Backchain candidate plan against Backchain's seven structural invariants (a Python port of Backchain's reference validator, packaged first) and records a receipt and a snapshot under the run's `backchain/<action>/`. Backchain stages tell the host to run it after each candidate revision and to treat a failure as a loop finding; nothing is refused.
- Every stage that can start a Backchain Until Loop child now states the contract size budget (the plan stage and the repair/revise route at spec, step-plan, carry-forward and product-acceptance), and an `improve-start` refusal lists each opening section's own byte size beside the bytes the sections may use. A GPT-6 Luna run built an 11.9 KB step-plan Backchain contract because only the plan stage carried the budget, and the refusal had compared whole contract fields with a per-section allowance.
- The Backchain loop text and the Backchain and Until Loop resource list now print only at the plan stage, where a whole loop may start. Spec, step-plan, carry-forward and product-acceptance print the read-only audit route, the audit resource and one line saying whether the files a repair/revise request needs are all present or which are missing; the identity and digest instructions restated at plan and the Improve-owner text are shorter. Prompt text only: no command, state field or exit rule changes.

### shiploop-e2e-audit 0.6.0

- The Grok adapter credits ShipLoop's new `backchain-check` verb as a direct ShipLoop command.
- Adds the Run Review page: a static template with its data contract, starting defaults and an exporter, so every E2E iteration can add the run's data to the owner's page without redoing the template.

### skill-craft 1.18.0

- Skills: plan-dispatcher 0.6.1, shiploop 0.50.0

### plan-dispatcher 0.6.1

- The protocol states the limit of `retry` with `native_status: "unavailable"`: it keeps the step's accepted result correct, but relies on the lost worker having ended with its host session. A step sharing a checkout, port, database or other external resource with its replacement waits for proof that the old worker stopped.

### shiploop 0.50.0

- The final report lists what the run left in your repository — merged attempt branches, kept (rejected or lost) attempt worktrees, and the run's own branch and workspace — with the command to remove each, and the completion packet says how many there are. ShipLoop still never deletes them itself. Commands use `git branch -d` wherever the branch is merged (it refuses to lose work) and never `--force`; nothing is offered for removal before the run is returned.
- The chain guide states when retrying a lost worker without proof that it stopped is safe: when native workers end with their host session. A step holding something outside its worktree (a port, a database, a deployment) waits for proof instead.

### skill-craft 1.17.0

- Skills: plan-dispatcher 0.6.0, shiploop 0.49.0

### plan-dispatcher 0.6.0

- `retry` accepts a worker whose host session ended: `confirmed_stopped: false` with `native_status: "unavailable"`, for when the worker's handle can no longer be looked up and nobody can prove it stopped. The retry is recorded as unconfirmed; the old attempt's work is kept and its late report is refused, so the fresh attempt is safe.

### shiploop 0.49.0

- A run resumed after its host session was lost can recover its chain without a person. When a worker's handle can no longer be looked up, `chain retry` accepts `confirmed_stopped: false` with `native_status: "unavailable"`; the old workspace is kept as evidence, its late callbacks are refused, and the step gets a fresh worker. Previously the run paused to ask whether it could retry.
- A chain step that needed a retry no longer blocks the chain from finishing. The retried attempt's Ask-Agent workspace is still kept as evidence (never deleted); `chain finish` now completes and lists it under `retained_superseded` instead of refusing forever.

## 2026-10-03

### skill-craft 1.16.1

- Skills: shiploop 0.48.1

### shiploop 0.48.1

- The credential check no longer refuses a label followed by a plain description (`session token: opaque UUID`, `auth: none required`, `auth: oauth2`, `signature: n/a.`), including punctuation or markdown around it; real secrets after the same labels are still refused. A GPT-6 Luna discovery result was refused twice for text that held no credential.
- `improve-start` refuses an Improve contract over 9,216 bytes before anything is written, counting bytes the way the Until Loop does and telling the model how far over it is, which opening section to shorten and how many bytes the sections may use; the opening and Backchain packets state that budget, and a step plan whose test command list could not fit the test loop's contract is refused where it is submitted. The Until Loop saves its whole state in 16,384 bytes, so a larger contract can start yet fail to save its first review report. A GPT-6 Luna run wrote 12-16 KB contracts and its plan stage could not close.

### skill-craft 1.16.0

- Skills: backchain 0.6.2, improve 0.3.0-rc.11, shiploop 0.48.0, shiploop-e2e-audit 0.5.4

### backchain 0.6.2

- Honor a caller's explicitly selected bundled Until Loop adapter card and resolve its runtime relative to that card. This lets ShipLoop planning use its selected package without searching for a nonexistent separate skill card or substituting another installation.
- Clarify in the native procedure that an explicitly selected bundled Until Loop ADAPTER.md is the selected card, with its own package-relative reference and adapter.

### improve 0.3.0-rc.11

- Clarify that Improve's whole-skill subcall applies to the current ShipLoop packet regardless of navigator protocol label.

### shiploop 0.48.0

- Reaching the research investigation allowance stops exploration, never the run: the model records open gaps as assumptions or open items, submits the result and continues, instead of pausing an unattended run (a GPT-6 Luna run paused itself at the allowance).
- Backchain-stage packets print the resolved Backchain and Until Loop resources from ShipLoop's installed plugin, identify missing resources by path, and name Until Loop's `ADAPTER.md` card correctly.
- Per-step flow replies expose dispatcher control only through bridge navigation.
  Raw dispatcher actions and continuation instructions are removed from the public response.
- The execution-checkout locator in worktree packets says it is a working directory, never a `--result` value; a GPT-6 Luna run passed it as the result path.
- Rename the current prompt module and navigator contract suites to version-neutral names. Update active consumers and suite labels, and share duplicated design-basis guidance without changing rendered packets.
- Terminal handoffs retry knowledge commits and worktree follow-up returns before saving completion, leaving the handoff pending when either required operation fails.
- The Improve packet names the Until Loop root, where its card's relative links resolve; a GPT-6 Luna run resolved `references/runtime-ephemeral.md` under the Improve skill, found nothing and paused, believing the runtime missing.

### shiploop-e2e-audit 0.5.4

- Update the audit harness module list to load ShipLoop's version-neutral prompt module.

## 2026-09-28

### skill-craft 1.15.0

- Skills: shiploop 0.47.0, shiploop-e2e-audit 0.5.3

### shiploop 0.47.0

- Keep a self-contained progress.html current during each run using a read-only
  background observer. Visualize generated implementation steps, dependency edges,
  and recorded execution status. Show the accepted plan, recorded activity, and embedded
  specification and architecture drafts with source and freshness labels. Add
  explicit dependency lists to generated inline step plans while preserving saved
  plans that omit dependency metadata. Add
  view commands for snapshots, foreground watching, background start, stop and
  status; preserve the terminal report and Markdown workflow authority.
- Keep startup guidance compatible with package-reference validation by describing
  the link without a placeholder target. Preserve the actual progress-file path
  when run directories contain URL or Markdown delimiter characters.
- Introduce the progress HTML file in the first startup message with a clickable
  absolute link and an explanation that it tracks changes during the run. Keep the
  link available in action packets for later reference.

### shiploop-e2e-audit 0.5.3

- Recognize ShipLoop's progress-view CLI command in the Grok audit adapter's
  direct-command inventory, keeping it aligned with the current CLI help.
  Revalidate the retained host-command shapes against the updated parser while
  preserving their capture provenance and expected attribution.

## 2026-09-27

### skill-craft 1.14.0

- Skills: ask-agent 0.9.0, improve-agent 0.1.3, plan-dispatcher 0.5.1

### ask-agent 0.9.0

- The current workspace is now the default route. An ordinary delegation runs a fresh worker in your own checkout and branch, with no second worktree or repository: `in-place` within a write set declared from the request for file changes, `report-only` for questions, digests and reviews. A separate helper-managed worktree now needs an explicit selection (`workspace_route: helper-managed` or asking for a separate worktree).

### improve-agent 0.1.3

- A standalone request explicitly selects Ask Agent's helper-managed route, since Ask Agent's default is now the current checkout.

### plan-dispatcher 0.5.1

- Git tasks explicitly select Ask Agent's helper-managed route, since it is no longer Ask Agent's default.

### skill-craft 1.13.0

- Skills: shiploop 0.46.0

### shiploop 0.46.0

- `workspace start` now checks, before creating anything, that the host sandbox lets
  it write the `.shiploop-runs` parent and the repository's Git directory. When a
  sandbox refuses (Codex `workspace-write`, a Grok sandbox profile, Claude's Bash
  sandbox) it exits 3 with a `SHIPLOOP-GRANT-NEEDED` block naming the blocked
  paths, the repair intent, the grant for the detected host and the exact rerun
  command. Every later run-bound command rechecks, so a harness restarted without
  its grants stops before a commit fails. `--workspace-root` is now optional: the
  default is a new `<repo-parent>/.shiploop-runs/<repo>-<stamp>`, so one grant of
  that parent covers every later run.

### skill-craft 1.12.2

- Skills: shiploop 0.45.2

### shiploop 0.45.2

- A completion refused for naming the wrong result file now names the file to use.

### skill-craft 1.12.1

- Skills: shiploop 0.45.1

### shiploop 0.45.1

- On the Ask-Agent route, ShipLoop now writes the Improve child's contract and
  starts the child itself, as it already did on the inline route. The parent
  writes the opening and runs `improve-start`. The improve-agent worker then
  continues the started child from the receipt's `next_argv`; it no longer
  hand-builds the contract or copies the binding line.

  A stopped child restarts with `improve-start --restart-stopped` on both
  routes. The frozen contract lists the `host-owner.md` owner record for a
  delegated child.

### skill-craft 1.12.0

- Skills: improve 0.3.0-rc.10, improve-agent 0.1.2, shiploop 0.45.0

### improve 0.3.0-rc.10

- The ShipLoop subcall guidance describes the new completion: write `review-<n>.md` per pass and `checks.md`; ShipLoop imports them, with optional `--notes` and `--final-result`.

### improve-agent 0.1.2

- Names the child's reviews directory as the locator to return, matching ShipLoop's derived Improve completion.

### shiploop 0.45.0

- A ShipLoop record without exactly one `shiploop-state` JSON fence is refused with its path, the fence count and the expected shape, instead of a bare "exactly one fence" message.
- `improve-complete --action <id>` no longer takes a completion record. Each review pass writes `reviews/review-<n>.md` and the check output `reviews/checks.md`; ShipLoop imports the last two passes (the last one when the first pass changed nothing) and `checks.md`, and writes the summary itself. The model supplies only optional `--notes` (lessons), `--final-result` (when the review changed a decision) and `--no-commit`. `parent-return.md` is the one command. The `--result` flag of `improve-complete` is removed; stopped and reconcile receipts are unchanged.
- After a verified workspace return, ShipLoop returns its own later knowledge commit (for example at release-verify) by the same route when everything changed since that return is `docs/shiploop/` or `SHIPLOOP.md`, keeping the earlier reviewed dispositions; handoff no longer finds a stale receipt and asks the model for a manual follow-up. Anything else changed, or a moved source, leaves the follow-up to handoff as before.
- Every run has a scratch directory, `<run>/scratch/`, named in each packet's locators; the common rule and the Improve packet send temporary files there (including the report piped to the Until Loop runtime), because `/tmp` is shared with other runs and a fixed `/tmp` name can read another run's file.

### skill-craft 1.11.1

- Skills: shiploop 0.44.1

### shiploop 0.44.1

- ShipLoop now commits the repository knowledge index `SHIPLOOP.md` with `docs/shiploop/` after any accepted stage that changed it, screens it for credentials, and keeps it on the workspace return. The model no longer commits it by hand.
- `workspace plan-return` first commits product files still uncommitted in the candidate onto the run branch, so a reviewed return fast-forwards instead of falling back to uncommitted working-tree changes. Run evidence, protected paths, caller exclusions and files that look like credentials are never committed. A release plan whose `consumer_entry` sources are absolute paths is refused with a clear message instead of crashing.

### skill-craft 1.11.0

- Skills: shiploop 0.44.0

### shiploop 0.44.0

- Milestone packets now carry a script-rendered run narrative: the goal, a progress bar per phase, what has been achieved (each step's new one-line `headline`), what is happening now, what comes next, and the observed pace with a labelled forecast from `<run>/timeline.json`. Where the host shows hook messages (the Claude Code terminal CLI) the status hook shows it as plain text; everywhere else, including the Claude desktop app, the model pastes the Markdown narrative as written, once per milestone. Results accept an optional `headline` of at most 100 characters.

### skill-craft 1.10.0

- Skills: shiploop 0.43.0

### shiploop 0.43.0

- The lint gate now blocks only an item's last implement step. Earlier steps
  report their findings without auto-fix, since a later step may resolve them
  (for example, an import the next step uses).

  Once a loop's receipt exists, the loop packet says not to run Start again and
  to continue from the receipt's `next_argv`.

  Paused, halted and blocked packets longer than 16,000 characters now print a
  pointer to the full packet file and what fits, so they stay under hosts'
  shell-output limits.
- ShipLoop runs unattended by default. An open decision takes a recorded default
  (an assumption with its alternatives) and the run continues; a step only a
  person can do becomes an open item while every independent stage continues.
  The run prompts the user (`blocked` + `awaiting`) only when nothing further can
  proceed without them, and a new `awaiting` must carry `no_default`, the reason
  no default would do; ShipLoop refuses one without it. Saved runs that are
  already waiting load and resume as before. Stage duties, the release-plan and
  release-verify guidance, SKILL.md and the delivery references say so, and the
  release-verify example is platform-neutral.

### skill-craft 1.9.0

- Skills: ask-agent 0.8.0, plan-dispatcher 0.5.0, shiploop 0.42.0

### ask-agent 0.8.0

- New explicit route `workspace_route: current` ("in place", `--in-place`, "just use the current worktree"): a fresh worker runs in the caller's own checkout and branch, with no helper worktree, receipt or close. It defaults to `report-only`; `in-place` writes need a declared write set. The helper's new read-only `current-state` command records a baseline and reports `unchanged`, `changed-within-write-set` or `drift`. An explicitly requested cheaper model or read-only agent type is honored and disclosed. Plan Dispatcher, ShipLoop and improve-agent keep the helper-managed route.

### plan-dispatcher 0.5.0

- Every action now carries its exact `call`: the argv plus an input whose
  `"<...>"` placeholders the caller fills. The settle call pre-fills the receipt
  digest, and the claim and start responses carry the follow-up calls. A
  completed run returns no `next_argv`.

  `init` accepts an optional `capacity`. The claim action then offers only free
  slots, and an over-capacity claim fails with `ECAPACITY`.

  Planning-blocked steps are no longer offered for claim, and a claim for one is
  refused. Cleaning up a rejected attempt's workspace or evidence no longer
  breaks the run. Concurrent writers wait briefly for the lock instead of failing
  with `ELOCKED`.

### shiploop 0.42.0

- Inline Improve packets no longer restate steps ShipLoop now performs (binding
  inputs, the binding line, start inputs, the runtime start command, the planning
  repeat clause); each remaining obligation is stated once. The delegated route
  keeps its manual start instructions.
- One commit path for every ShipLoop commit (knowledge home, the integrate item
  commit, `improve-commit`, the empty-repository baseline): it stages exactly the
  named paths, leaves any text file that looks like it holds a credential
  uncommitted and names it (never its value), and uses the configured identity or
  else the workspace identity. The knowledge-home commit gains that fallback.
  ShipLoop now also commits `docs/shiploop/` after any accepted stage that changed
  it (not only at the four closes), with the same credential and requirement-ID
  checks; packets tell the model not to commit it itself.
- The test loop, quality loop and Improve child contracts are built and
  serialized by one module (the test and quality contracts are byte-identical to
  before). An Improve child's exit condition now also requires the reviewed
  stage's own done-when criteria, so a review loop ends on what that stage must
  achieve, not only on two quiet passes.

### skill-craft 1.8.0

- Skills: plan-dispatcher 0.4.0, shiploop 0.41.0

### plan-dispatcher 0.4.0

- A verified BLOCKED result now routes the run to replanning. Settle it with
  `verification.disposition: "replan"` (only with `passed: false`). The run then
  starts no new work:

  - `claim`, a fresh `start` and a retry of that attempt fail with `EREPLAN`;
  - `next` returns `replan` and `release` actions plus a `replan` summary (steps,
    accepted, unfinished);
  - work already in flight can still settle.

  Rejected steps get a `retry` action with an attempt count, the reason and an
  exact `call`. There is no retry limit.

  A lock left by a process that no longer exists on this host is recovered
  automatically; any other holder is refused with a message that names what to
  do. A lost state file or settled receipt fails with `ESTATELOST` and names the
  recovery.

### shiploop 0.41.0

- The status hook now shows a two-line summary (where the run is; what finished and what comes next) instead of the full 11-line block, and the model no longer reprints the status block: it tells the user at most one line per step and shows the whole block only when asked. `shiploop status` and `status.md` still carry the full block.

### skill-craft 1.7.0

- Skills: shiploop 0.40.0

### shiploop 0.40.0

- Planning now keeps safeguards when it simplifies. The interaction-design guidance asks for the simplest placement that meets the request (a single-user product runs entirely in the client), the lightest channel for the freshness the request states, and native caching with a matching expiry. It also says simplicity removes machinery, never safeguards: personal-data handling, server-side checks on callers the product does not control, abuse limits on anonymous input, and background failures that reach someone who can act. Across 19 scenarios on seven environments this raised plan quality (winning about twice as many scenarios as it lost against the previous wording) without the privacy loss an earlier draft caused. The Apps Script card now states that executions run concurrently, that properties need a LockService lock for read-modify-write, that google.script.run is asynchronous, and when Session.getActiveUser() returns a blank email. Evidence: docs/shiploop-architecture-rubric-results-2026-09-26.md.

### skill-craft 1.6.0

- Skills: improve 0.3.0-rc.9, shiploop 0.39.0, shiploop-e2e-audit 0.5.2

### improve 0.3.0-rc.9

- The ShipLoop whole-skill subcall commits a review's changes through ShipLoop's
  `improve-commit` when the packet prints it (message written with a file tool).

### shiploop 0.39.0

- New `improve-commit` command for the inline Improve route: the parent writes the
  review's commit message to `commit-message.md` beside the receipt with a file
  tool, and ShipLoop stages and commits exactly the files the review changed and
  has not committed (earlier uncommitted work is left alone). Inline Improve
  packets print the command.
- `improve-start` prints only the runtime's JSON packet on stdout (its status and
  archive lines go to stderr), so a host can parse the output as JSON, as it can
  the runtime's own `start`.

### shiploop-e2e-audit 0.5.2

- The Grok adapter recognizes ShipLoop's `improve-commit` verb.

### skill-craft 1.5.1

- Skills: shiploop-e2e-audit 0.5.1

### shiploop-e2e-audit 0.5.1

- The Grok adapter recognizes ShipLoop's new `improve-start` verb, and the host
  trace fixtures are rebound to the adapter's new source hash.

## 2026-09-26

### skill-craft 1.5.0

- Skills: improve 0.3.0-rc.8, shiploop 0.38.0

### improve 0.3.0-rc.8

- The ShipLoop whole-skill subcall uses ShipLoop's `improve-start` command when
  the packet prints one: write the named opening file and run it instead of
  writing the start contract and starting the runtime by hand.

### shiploop 0.38.0

- `workspace start` on an empty, non-Git directory initializes it as a Git
  repository on `main` with one empty baseline commit (the user's identity when
  configured, otherwise the workspace identity). The model no longer writes Git
  setup commands for a new product, which on Grok's auto permission mode were
  cancelled and ended the session three times in one run.
- ShipLoop commits a work item's changes itself when `integrate` is accepted: the
  files the item changed that its step plan's `paths` declare, plus
  `docs/shiploop/`, with the item title and integrate summary as the message
  (the configured identity, else the workspace identity). It prints the commit
  and names every other changed file for the model to commit or delete. The
  model no longer writes the item commit, which headless hosts refused, and a
  run no longer ends with its product uncommitted in the execution worktree.
- `workspace start` creates one missing parent level of the workspace root (the
  usual `<beside the repo>/.shiploop-runs/<name>` layout) instead of refusing it;
  a deeper missing tree is still refused.
- The execution worktree branch is `shiploop/run-<id>` on every host instead of
  `codex/shiploop-<id>`, which named Codex on Grok and Claude runs. Workspace
  records made with the old name are refused.
- New `improve-start` command for the default inline route. The parent writes a
  four-section opening file (current context and desired improvements, scope,
  authority, environment) beside the receipt; ShipLoop freezes the Until Loop
  child contract from it (binding line first, workspace, work, exit and repeat
  conditions, commit policy, exclusions, and locators for the receipt, evidence
  directory, parent state, completion evidence and a written `parent-return.md`),
  stores it as `start.json`, starts the bound runtime with `--receipt` and its
  state under the run directory's `until-loop/`, and prints the child's first
  packet. The model no longer hand-writes a ~6 KB JSON contract per child.

  `improve-start --restart-stopped` restarts a stopped child: ShipLoop archives its
  `packet.json` and `reviews/` with a UTC stamp itself and starts the new child,
  instead of the model renaming them by hand.
- Keepalive binds a session to a run from a packet marker only when the command
  that printed it drives the run (`workspace start`, `init`, `next`, `resume`,
  `complete`, Improve bind/complete/reconcile). A session that merely reads a
  packet file, log or transcript containing a live marker is no longer bound and
  kept alive for a run it does not drive. The `--run-dir` fallback also reads only the command that ran, never its
  output, so callback text printed in a log or event dump no longer binds.

### skill-craft 1.4.0

- Skills: shiploop 0.37.0

### shiploop 0.37.0

- Packets now live in files. For an active run, ShipLoop writes the complete packet to `<run>/packets/<action>.md` and prints only a short head: the callback, goal and done-when, the result contract, the packet file's path, recovery and pause commands, the keepalive marker and the status block (about 3 KB instead of 20-50 KB). The host reads the file on demand and consults only the reference sections a step needs, instead of printing whole packets that Grok cut at about 20 KB and reading whole reference files into context. Paused, blocked, awaiting, halted and done packets still print whole. `next` rewrites the file and reprints the head.

### skill-craft 1.3.0

- Skills: shiploop 0.36.0, shiploop-e2e-audit 0.5.0

### shiploop 0.36.0

- Planning now has platform cards for Cloudflare Workers, Vercel and Next.js, AWS serverless, Google Cloud, a self-hosted Node.js and Express server, and web UI frameworks (Bootstrap, Material Design 3, React, Next.js, Vue, Svelte, Tailwind, and fitting them to Apps Script and Salesforce hosts). Each card covers identity, state, concurrency, channels, caching, secrets, background work and limits, with dated current facts and claims to check, all linked to official sources. The coding guidance index lists them. The architecture rubric, scenario catalog and results are in docs/shiploop-architecture-rubric.md.

### shiploop-e2e-audit 0.5.0

- Every workflow review now reflects on the harness itself in a required `harness_reflection` block: should the harness retain key learnings or keep state differently, is there more to learn from on subsequent passes, and are more evaluation criteria needed to re-evaluate ShipLoop's efficacy. Each answer comes from the run's evidence with concrete proposals. The template carries the three questions, and the validator reports a review without them as unverified and one with empty answers as invalid.

### skill-craft 1.2.0

- Skills: shiploop 0.35.0

### shiploop 0.35.0

- Packets now ask for composable design and a state lifecycle. Code craft adds "compose before you build" (reuse, compose or augment an existing unit before writing a new one, with a guard against fusing different rules), and the quality loop treats duplicated logic as a material finding. Intake asks who the actors are, whether state is shared or must persist, and what must stay hidden. The interaction-design guidance asks each state's owner, readers, concurrency, end of life, quotas and personal-data handling. The planning review checks platform claims that a decision depends on. The Apps Script card describes the mcp-gas-deploy layer, including that its `srv`/`apiExec` bridge runs client-built code. Evidence: docs/shiploop-composition-state-experiments-2026-09-26.md.

### skill-craft 1.1.0

- Skills: improve 0.3.0-rc.7, shiploop 0.34.0

### improve 0.3.0-rc.7

- The bundled Until Loop runtime is 0.7.0: `start --receipt <absolute file>` makes the runtime write every packet it returns to that file (atomically, mode 0600) before printing it, including the terminal packet, which it writes before deleting its state. In a ShipLoop subcall, start the bound runtime with the printed host receipt path as `--receipt`; ShipLoop imports only a packet the runtime wrote there.

### shiploop 0.34.0

- A completion criterion is now confirmed only by a command ShipLoop runs and sees pass. A done
  `step-plan` lists its `criteria` and names, in each test command's `criteria`, the ones that command
  confirms; an uncovered criterion is refused. A new `check` command kind (judged by exit code) covers
  content with no test runner, such as a README that must document a flag. `verify` reruns every
  recorded command. `system-test-author` must record `system_commands` and `release-plan`
  `consumer_checks` (or an empty list with the reason); ShipLoop runs them when `system-test` and
  `release-verify` report done and refuses unless each passes.
- Every packet now tells the host never to end its turn while a ShipLoop command is still running: keep the command in the foreground, or wait for it in the same turn when the host backgrounds it. A test-stage `complete` reruns the recorded tests and can take minutes, and a headless Grok session ends when the turn ends, which lost a callback in a live run. The keepalive self-install notice now says the current session is not protected (headless sessions never are).
- `next` always prints the full packet. It is the recovery command, and the script cannot know whether the host kept the run rules through a clear, a compaction or a fresh `shiploop-drive` session, so recovery no longer returns the short form with the original request and delegation rule behind a pointer to `rules.md`. `next --full` is removed. Every producer packet now prints its result path, result template and allowed outcomes directly under the callback line instead of at the end, so a host that keeps only the head of long output still has the contract the callback checks; the tail keeps the callback, pause and halt lines.
- Every producer packet now opens with the stage's goal, the conditions that confirm it and its fixed
  considerations for developing, testing, delivering and the assistive tools, right after the
  callback. Guidance that cannot apply to a stage is no longer printed there: the work-item paragraph
  appears only at plan and carry-forward, interaction design only from discovery to step-plan, the
  Code craft rubric only where code or tests are written or reviewed, and "the Improve child" only at
  stages that have one. implement and release no longer mention an Improve checkpoint they do not
  have. Packets are about 3% shorter overall.
- A done `step-plan` must list `steps: [{"id": "S1", "task": "..."}]`, every implementation step in the order to do them (one step is fine). On the inline route ShipLoop then issues one `implement` packet per step: each names its step, the steps already accepted and the ones still to come, and the callback after the last step moves to the test stages. Which steps are done is read from the run's history, so recovery after a lost context reprints the current step. A revised step plan starts its steps over. The ask-agent route is unchanged: a chain runs every step inside its one `implement` action.
- There is one packet form. `next --brief`, the short repeat packet, the per-run `rules.md` and `last-packet.json` display records and the Claude `SessionStart` compaction hook (`shiploop-keepalive-compacted`) are removed: every packet, including every `next`, prints in full, so nothing depends on what a host kept from an earlier packet. The Improve change gate's check that a one-pass review really left the candidate unchanged now runs; it previously failed silently and never refused.
- A context lost in the middle of a stage can now pick up where it left off. Every packet names the
  action's pass log (`notes/<action>.md`), where each pass records what it checked and what is left,
  and the run context index gains an "In progress" section (the action, its pass log, loop packets,
  ShipLoop test runs so far and revisions used) and a "Script records" section listing ShipLoop's own
  test runs, loop packets, lint records and Improve receipts. A result that cites a local file that
  does not exist is refused. `verify` now reads the item's implement, test-green, regression and
  static-checks results, and `handoff` reads product-acceptance and operations.
- A fixable problem is no longer reported as `blocked`. When a work item's goal proves wrong or
  unachievable while it is being built (test-spec through integration-verify), the stage reports
  the new outcome `revise`: the item goes back to `step-plan` with that result as evidence, at most
  twice per item, and then the user decides. A script-run test or quality loop that uses all its
  iterations, or three refused test runs, now routes to `revise`; a loop cancelled before its limit
  is refused, because a user's stop is `pause`. `blocked` stays for what only the user, an access
  grant or an outside dependency can resolve. Saved runs from earlier versions are refused; start a
  fresh run.
- Until Loop packets no longer depend on the host copying stdout before a context loss. The test-loop and quality-loop start commands pass `--receipt tests|quality/<action>-terminal.json`, and Improve children start with `--receipt` set to the printed Child latest packet receipt, so the bundled runtime (Until Loop 0.7.0) writes every packet there itself and the terminal packet before it deletes its state. ShipLoop now accepts a loop or Improve terminal packet only when it is a complete runtime packet whose `receipt` names that exact path and whose state file is gone; a hand-written object copied from the contract, a packet from a run started without the printed `--receipt`, or a copy of a still-live run is refused. The complete-packet Improve import now also requires the child's state file to be deleted, as the stopped import already did.
- ShipLoop's 34 stages are now described in one table (`scripts/shiploop_stage_spec.py`): each
  stage's goal, the conditions that confirm it, and its fixed considerations for developing,
  testing, delivering and the assistive tools (linters, test runners) the script runs around it.
  The stage sets that decide Improve reviews, lint gates, test runs, prompt blocks and "Read first"
  lists are derived from that table. Packets and run behaviour are unchanged.
- Keepalive now lets a turn end after 14 continuations with no accepted result (twice the per-action test-run refusal budget), with a notice to submit `blocked` or `revise`; a refused callback still counts as progress until then, and an accepted result starts the count again. When `handoff` is refused for want of a current workspace return, the refusal now says whether no return was made or the recorded one is stale (for example after ShipLoop's own `docs/shiploop/` commit at `release-verify`) and prints the exact `workspace plan-return` and `workspace return` commands. `system_commands` and `consumer_checks` can no longer name `criteria`, which nothing checked.
- ShipLoop's quality and test loops no longer have an iteration limit: they run until their exit
  condition holds. The loop contracts no longer tell the model to cancel at iteration 3 (quality) or
  4 (tests), a complete loop is `done` however many iterations it took, and a cancelled loop is always
  refused (a user's stop is the packet's `pause` command). A loop that stops blocked reports `blocked`,
  or `revise` when the item's goal proved wrong as planned. ShipLoop's own test reruns now allow 7
  refused runs before `done` is no longer accepted (was 3).

### skill-craft 1.0.1

- Skills: backchain 0.6.1, review-coverage 0.3.3

### backchain 0.6.1

- The trigger evals drop the `coexistence-devloop` case: DevLoop was archived on 2026-09-26.

### review-coverage 0.3.3

- The clean/residual×2 rule no longer refers to DevLoop or `docs/LOOP-ENGINEERING.md`, which were archived on 2026-09-26.

### skill-craft 1.0.0

- Skills: review-coverage 0.3.2, shiploop 0.33.1, skill-interop 0.2.6

### review-coverage 0.3.2

- The retired `## Post-Implementation Residual Loop` heading is no longer read. A plan that has only that heading now reports a missing `## Review Coverage` section, matching plan-oversight, which refuses it too.
- Review Coverage now ships in the one skill-craft plugin: install skill-craft@whichguy and invoke /skill-craft:review-coverage.

### shiploop 0.33.1

- A saved run without a recorded `lint` option is now refused with the fresh-run hint instead of being read as `off`; new runs always record the option. Run records containing U+2028, U+2029 or U+0085 in any text now read back correctly (the reader split lines on those characters). An isolated workspace's source fingerprint now hashes the index's staged entries rather than the raw index file, so a timestamp-only index rewrite no longer looks like a source change. Workspace manifests written with the old fingerprint are refused with instructions. Git commands in workspace operations honour `SHIPLOOP_GIT_TIMEOUT` (seconds, default 45).
- On Claude, the plugin adds a `SessionStart` hook with the `compact` matcher. After the host compacts a bound session, the hook clears the run's last-packet record, so the next `next` prints the full packet with the run rules instead of the short repeat packet.
- ShipLoop now ships in the one skill-craft plugin: install skill-craft@whichguy and invoke /skill-craft:shiploop (Codex $skill-craft:shiploop). The host matrix names the new identities.

### skill-interop 0.2.6

- The marketplace section describes the one skill-craft plugin (skill-craft@whichguy, /skill-craft:<leaf>) that now carries every skill.

### improve 0.3.0-rc.6

- A review loop with a gate of two or more trivial reviews now completes after its first review when that review is trivial and satisfied, and the bundled Until Loop runtime sees from Git that the workspace content (tracked and untracked files, excluding ignored and runtime files) is unchanged since `start`. A second pass would only have reviewed the same tree. The complete packet reports `progress.unchanged_first_pass: true`. Any change, or a workspace outside Git, still needs two consecutive trivial reviews.

### shiploop 0.33.0

- Each run now ends with a learnings commit. The feature's `outcome.md` carries `## Learned`, `## Key considerations` and `## Open for the next run` sections, which the `release-verify` close requires to be filled in and uses as its commit message body. Intake and discovery packets quote the checkout's last three commit messages as inherited learnings to weigh before planning.
- A repeated `next` for the same action now prints a short packet: status, callback, keepalive marker, what changed since it was last printed, the stage references and the full stage prompt. The run-level rules (locators, recovery, delegation rule and the original request) become a reference to the run's `rules.md`. `next --full` prints everything, and a new action, a status change or a changed rules block prints the full packet. Packets now point at material instead of asking for a reread: "Read first" is now "Results this stage builds on", and the context index and bound Until Loop card are opened only when they are not already in context.
- A done `release-plan` now records `consumer_entry` (how a person reaches the result, and the repository files that create it), and ShipLoop refuses a release plan without one or whose files are missing. A Salesforce `lightning__Tab` target alone therefore no longer passes as a navigation entry. `release-check` runs the dry-run deploy and each post-release confirm command once, before the real deploy, so a confirm that cannot tell present from absent is fixed first. The Salesforce guide says to confirm tabs with `sf org list metadata --metadata-type CustomTab`. After a replan whose corrective items changed only non-code paths, each outer stage's packet names the delta and the result it accepted before the replan, so unchanged rows are cited rather than redone.
- Planning knowledge now outlives the run. Planning stages keep `docs/shiploop/` in the product repository up to date: `README.md` (index), the living `spec.md` with stable `R-<n>` requirement IDs, `environment.md`, `test-strategy.md`, and this run's `features/<slug>/` record (spec delta, plan, test spec, system tests, release plan, outcome). At `prepare`, each `test-spec`, `release-plan` and `release-verify`, ShipLoop refuses `done` until that close's files exist. It screens the files for credentials, refuses a living spec that drops an earlier committed requirement ID, and commits exactly `docs/shiploop/`. The workspace return always keeps `docs/shiploop/**`. Every packet names the knowledge home and the files its stage keeps current, so the next run starts from them.
- An Improve child whose first review is trivial and leaves the candidate unchanged now completes after that one pass. The import accepts a receipt with that single review when the terminal packet reports `unchanged_first_pass`, and cross-checks the claim against the tree ShipLoop recorded at `improve-bind`. Packets explain the one-pass case.
- A done `step-plan` now declares `paths`: the files or globs the item will change. When the item records no test command and every declared path is documentation, configuration or navigation metadata (package catalog `references/path-classes.json`; an unmatched path counts as code), ShipLoop records `test-spec` through `regression` as not applicable to that item instead of issuing seven empty stages and an Improve review. `implement` is refused if the real change reaches code or goes outside `paths`. An Improve review must commit the edits it makes: `improve-complete` refuses while files the review changed are uncommitted, unless the receipt's `no_commit` gives the user's or repository's instruction. The end-of-work review reruns every item's recorded test commands only when it changed files. An unchanged Improve result no longer needs a restated `final_result`.
- A recorded test command now passes only when it ran tests. ShipLoop reads the runner's summary (Jest, Vitest, pytest, unittest, Mocha, cargo, go, dotnet) and refuses a command that exits 0 after running no test, fewer than `min_tests`, or without showing each of its `ids`. A filter that matches nothing, such as `npm test -- -t <name>` printing "2 skipped", no longer counts as green. Step-plan test commands accept optional `ids` and `min_tests`. `test-red` is now script-checked too: the focused commands must fail inside a test, not before any test runs. Characterisation tests that already pass declare `red_na`.
- A stage that needs a person now reports `blocked` with `awaiting`: a question (`kind: answer`, with optional options) or steps only a person can take (`kind: present`, such as opening a page in a signed-in browser, with what to report back). The run stops quietly: the keepalive allows the stop, and `status` prints "Waiting on you". `resume` then requires the user's own reply with `--answer` or `--observed`. It refuses a bare "continue", records the reply in `decisions/<action>.md`, and shows it in the next packet. `release-verify` uses this for browser cases the host cannot sign in to, instead of looping. The deploy question is now one yes/no question whose yes covers this run only unless the user says "standing". The delivery authority accepts an optional `scope` (`run` or `standing`), and `standing` must be a repo policy.

### shiploop 0.32.2

- ShipLoop now says when its keepalive is not working: if a host session prints a
  second packet and the keepalive has never bound that session to the run, the
  command warns once on stderr and names the fix for that host (for example,
  restart Grok so its leader loads the plugin hooks).

### shiploop 0.32.1

- Core guidance no longer names a specific platform. SKILL.md points at the
  platform cards the coding guide lists instead of hard-coding them, and the i18n
  and delivery-authority examples use neutral wording. Platform detail stays in
  `references/platforms/`.

### shiploop 0.32.0

- A blocked result must now say who can unblock it: `blocked_by` is `user` (a
  decision only the user can make), `access` (a sign-in or permission the user must
  grant) or `external` (a service outside the run). Anything the run can fix itself
  (a missing tool, a failed install, a broken baseline, a failing test) is refused
  as blocked and repaired in the stage instead. The run's status reason and the
  keepalive log start with that category. Saved runs are unaffected.

  Discovery now checks access for every planned verification surface (the deploy
  target and each post-deploy browser, API or remote check), proves a route the run
  can use without the user, and asks for any missing sign-in once, up front. For
  Salesforce, browser checks open the page through `sf org open --url-only` from the
  org's existing CLI authentication instead of asking the user to log in.

  Also fixes 0.31.1 writing its callback-attempt counter into a saved run that is
  refused as retired.

### shiploop-e2e-audit 0.4.6

- Synthetic blocked results in the DAG replay now carry `blocked_by`, which
  ShipLoop requires on every new blocked result.

### shiploop 0.31.2

- The keepalive binds a session from a `shiploop` command only when that command
  drives the run (`init`, `next`, `resume`, `complete`, `improve-*`). A read-only
  query such as `hook-status`, `status` or `report` from another session no longer
  claims the run and keeps that other session looping on it.

### shiploop 0.31.1

- The keepalive no longer lets a busy run stop. Its progress check now counts
  refused callbacks (the model is fixing and resubmitting) and each pass of an
  active Improve review, not only accepted results, and a still-running host
  background task (a deploy, an install) keeps the turn going with "wait for it in
  this turn". Each stop counts the turn's continuations: near Grok's cap of 8 the
  reason asks harder not to stop, and the log records "continuation N/8". A
  refused callback now says the run is still active, and a second session gets a
  notice naming the owner instead of a silent stop.

## 2026-09-25

### shiploop 0.31.0

- New house-style guide. Discovery extracts the repository's coding conventions
  from tool configuration and busy files, each rule with `path:line` evidence,
  frequency and status, into a short repository-owned record. Step planning
  records a per-item match contract naming the nearest existing exemplars in its
  step-plan result; test authoring and implementation reread it, verification
  checks the diff against it, and carry-forward keeps the record current.
  Test authoring now also lists the item's step plan under Read first.
- A request that names where to deliver ("deploy it to my Salesforce developer
  org") is now the grant for this run: discovery resolves it to exactly one target,
  records it, and the run never stops to ask again or plans a work item just to
  record approval. ShipLoop asks only when the request leaves it open (no target,
  several or no matching targets, an unnamed production or shared target, or a
  destructive change), and then once, at intake or discovery, while independent
  work continues. Discovery and plan packets now link that guidance.

  The keepalive also binds a session from a `shiploop … --run-dir` command itself,
  so a model that filters the packet output (hiding the run marker) no longer
  loses the keepalive after a pause or block.

### shiploop 0.30.1

- The generated plugin hook commands are no longer wrapped in quotes. Grok runs
  the ShipLoop plugin's hooks once its leader restarts, but it does not strip
  quotes: it read `"…/shiploop-keepalive-observe"` as a file name inside the
  plugin's hooks folder and failed every hook with "command not found". Commands
  are now `${CLAUDE_PLUGIN_ROOT}/skills/shiploop/scripts/<script>` (and the Codex
  and Cursor equivalents).

### shiploop 0.30.0

- Every stage now gets the run's global picture. Each save writes
  `context-index.md`, a derived index of the request, every accepted planning
  result with its summary, notes and Improve lessons, the plan's assumptions, each
  work item's accepted results, the outer loop and superseded results. Every packet
  names it right after the callback line, and active packets add a script-owned
  "Read first" list of the accepted results that stage builds on (for example,
  `verify` reads the spec, test strategy and the item's step-plan and test-spec).
  `pause` now refuses context-housekeeping reasons (a clear, context boundary,
  compaction or fresh conversation), and the keepalive log records why a run paused.
- Tests now run on a script-enforced loop. `step-plan` must record the work
  item's test commands in its result (`test_commands`, each `focused` or
  `regression`; an empty list needs `test_commands_na` with the reason).
  `test-green` loops on the focused commands and `regression` on all of them, on
  the Until Loop bound to the selected Improve card: ShipLoop writes the loop
  contract with the exact commands, and each iteration runs every command, fixes
  the code (never a check) and reruns the whole list, for at most 4 iterations.
  Both stages accept only `done` or `blocked`. `done` needs the loop's terminal
  packet, checked against the contract, and then ShipLoop runs every command
  itself from the repository (10 minutes each, 30 per stage) and refuses unless
  each exits 0, printing the failures. The prompt-only pass-or-stop loop now
  covers `implement`, `test-refine` and `integration-verify`.

  The packet-size caps in the test suite are removed; complete prompts take
  priority over packet length.
- Tests stay green after every stage that can edit code. On done at
  `test-refine`, `static-checks` and `integration-verify`, ShipLoop reruns every
  test command the step plan recorded and refuses unless each exits 0; the packet
  lists the commands. Each action allows 3 refused test runs (at these stages and
  the test loops); after that only `blocked` is accepted, so a restarted loop can
  no longer retry forever. The lint gate now also runs on done at `test-green`
  and `regression`, before the test run, since the test loops edit code too;
  `lint_waivers` are accepted there as at `implement`.

### shiploop 0.29.0

- Lint now runs right after implementation and gates it. When `implement` is
  submitted as done, ShipLoop lints every file the work item changed and applies
  safe fixes on changed lines. It refuses the submission once after an auto-fix,
  so the step reruns its checks. It also refuses while a new finding on a line
  the item changed remains, unless the result lists it in the new `lint_waivers`
  field (`[{"id", "reason"}]`) with the ID the refusal prints. Findings from
  before the item, missing tools, tool errors and timeouts never block, and
  `lint: off` turns the gate off. The implement packet prints the `lint` command
  to run after each step.

  Linters are now discovered per changed file type. Besides ruff and shellcheck,
  ShipLoop runs the linters a repository configures (eslint, prettier, tsc, mypy,
  black, markdownlint-cli2, yamllint, gofmt), actionlint whenever it is on PATH,
  and `npm run lint` or `make lint` for changed files no other linter covers.
  Repository-configured linters run repository code by design; pre-commit is
  still never run, and nothing is ever installed. The lint time limit rises from
  20 to 120 seconds (60 per tool). `shiploop lint --show --gate N` reads a gate
  record.

  `test-green`, `test-refine`, `regression` and `integration-verify` now carry the
  same pass-or-stop loop as `implement`: fix the code and rerun until every check
  passes, and stop only as `blocked` when a check is proven unachievable or still
  fails after 3 genuine fix attempts. A red check never leaves these stages as
  done. The navigator guide gains a whole-run map of the prelude, inner and outer
  loops.
- The stages that turn the accepted plan into work now receive it. `step-plan`,
  `test-spec`, `system-test-author` and `release-plan` packets name the accepted
  `spec` and `plan` results under "Current planning sources", beside the test
  strategy source. Before, they carried only the previous stage's result and the
  test strategy, so the requirements and the plan reached step creation only if
  the model searched `state.md` for them. The step-plan and test-spec duties point
  at those sources.
  `system-test-author` and `release-plan` are now also told to register every
  planning file they produce in `evidence_refs`, like the other planning stages.

### shiploop 0.28.0

- Keepalive now works on Grok without an installer. Grok lists a plugin's hooks but
  never runs them, so the marketplace install left Grok runs with no keepalive. Any
  `shiploop` command that runs under Grok now writes
  `~/.grok/hooks/shiploop-keepalive.json` when it is missing, or repairs it when its
  script is gone, and says so once on stderr. New Grok sessions load it; an open
  session picks it up from `/hooks`, then `r`. `SHIPLOOP_KEEPALIVE=off` skips it.
- Planning now decides where new code and its data live, in every execution
  environment the change runs in or reaches: the local checkout, a remote runtime
  behind an MCP server, API or CLI, a hosted platform, and each service of a
  multi-service system. The `plan` stage maps each environment's library
  structure, how it resolves names, the libraries and services the code shares
  names with, and how it stores data (existing and destination schema with their
  owner, or a new schema with its storage policy), and records a Namespace and
  data map. `step-plan` names each new file, module, public symbol and stored
  field with its environment, home, visibility and collision or round-trip
  check. Code craft gains rule 8, "Put it where it belongs", which the quality
  loop reviews. New stack-neutral Namespaces and placement and Schema and storage
  practice cards; the platform cards give Apps Script, Python, Bash, Salesforce
  and UI examples.

  UI work now defaults to an ambitious, highly interactive interface: plans name
  the rich interactions they deliver and any they scale back with a reason, and
  KISS/YAGNI no longer justify trimming the planned UI.
- A run no longer stops at the start of each work item. The `select-work` packet
  used to ask for a context clear and, since no host lets a packet, script or hook
  clear the conversation, offered a "context-boundary" pause that left the user
  to type `/clear` and two recovery commands before every item. Every inline
  stage now continues in the same conversation and the host's own compaction
  manages context; an ask-agent producer without a usable fresh worker runs in
  the conversation too. No packet offers a pause for a clear, and serial chains
  no longer have a manual-handoff route.

### shiploop 0.27.0

- The plan result now carries an `assumptions` list, and the navigator enforces
  it. A done plan submitted through `complete` or `improve-complete` is refused
  unless every load-bearing assumption is listed as evidenced, probed or open.
  Every local evidence path must exist, a probed entry must cite a nonempty saved
  output file, and each open entry must name a work item in the plan's queue. The
  Plan Improve loop exits only when no open entry could be settled by a bounded
  probe now. Research lists its assumptions in its decision note as the plan's
  starting point, without a gate. The model still decides whether to experiment;
  the gate makes a decision not to probe visible.
- The status hook recognizes Grok's real PostToolUse payload (camelCase keys with snake_case aliases, output as a list of byte values), and the status-display guide records how to make Grok use the trusted plugin install.
- Keepalive: host hooks stop an agent from ending its turn while a run can still move, for Claude Code, Codex, Grok, Cursor and OpenCode. A marketplace install brings them (declared in `host-hooks.json`, generated per host); a skill-directory install adds them with `scripts/shiploop-hook install --host HOST`. See `references/keepalive.md`.
  Only one session per run is kept alive; parallel workers and second terminals on the same run are let go, and ownership passes on when the owner's turn ends.
  New `shiploop hook-status` (read-only JSON run status) and a `Keepalive marker:` line in every packet.
  New `scripts/shiploop-drive` runs or resumes host sessions until a run is done, paused, blocked or stuck; use it for unattended Cursor and OpenCode runs.
  A question about the loop no longer pauses the run, and the agent is told not to pause on its own to ask whether to continue; only an explicit stop or pause, or a real blocker, does.
- The status block shortens any absolute path in a title, summary or reason to its last segment, so it never repeats full file paths from host text.

### shiploop-e2e-audit 0.4.5

- Recognize ShipLoop's new read-only `hook-status` verb in the Grok adapter's direct-subcommand allowlist.

### shiploop 0.26.0

- Code craft gains rule 7, *Write text that can be translated*: user-facing
  messages go through the repository's message catalog when one exists, and
  otherwise stay whole sentences with named placeholders so they can be
  externalized later. Numbers, dates, currency and plurals use locale-aware
  APIs, and logs, error codes and identifiers stay untranslated. The quality
  loop reviews for concatenated or catalog-bypassing text, and a new
  Localization practice card in the coding decision guide covers catalogs,
  plurals, explicit locales, UI expansion and right-to-left layout, and tests.
- `static-checks` now runs a quality loop on the Until Loop bound to the selected
  Improve card. ShipLoop writes the loop contract. Each iteration traces every
  changed public entry point with a valid, a boundary and an invalid input, then
  reviews the change against the new *Code craft* rubric: argument checks,
  contract docstrings, and comments that are useful rather than token-wasting.
  The loop ends after an iteration with only trivial findings, and a third
  iteration that still finds a material issue stops it. The stage accepts `done`
  only with a terminal packet that matches the contract; `repeat` is no longer
  accepted there.
  - The *Code craft* rubric replaces the implementation constitution. Step plans
    gain an argument-check/docstring criterion, test specs gain rejection cases,
    `verify` checks the loop's entry-point inventory, and the end-of-work Improve
    reviews against the same rubric.
  - The change inventory (tracked and untracked files since the item base) is
    recorded in every lint mode; `lint: off` still stops linters and auto-fix.
  - Fixed: the lint snapshot failed when the run directory sat inside the
    checkout and was git-ignored.
- A product fix committed after the workspace return no longer strands the run.
  Run `workspace plan-return` and `workspace return` again: the follow-up starts
  from the source state the previous receipt recorded and uses the same route
  (working-tree update or another fast-forward). The new receipt keeps the old
  one as `previous_receipt`. A source that already holds exactly the follow-up
  result (a fix copied in by hand) is recorded without writing; any other source
  change made since that receipt still blocks.
- Installing the ShipLoop plugin from the marketplace now sets up the status hook: the package carries generated hook files for Claude Code, Codex, Grok and Cursor. Claude Code and Codex show the status block to you after each ShipLoop call (Codex asks you to trust the hook once in `/hooks`). Grok and Cursor run the hook but cannot display it, so the in-packet block stays the display there. The hook now recognizes each host's payload shape.
- Every packet now carries a script-rendered status block: where the run is (phase, work item and stage group), what was just accepted, what comes next, the item's plan sentence and the completed items. The host shows it unchanged instead of writing its own progress summary. Each saved transition also writes `status.md` in the run directory, and the new `shiploop status` verb prints the block. On Claude Code, the optional `scripts/shiploop-status-hook` PostToolUse hook shows the block to you directly from ShipLoop's own output; see `references/status-display.md` for the settings snippet.

### shiploop-e2e-audit 0.4.4

- The Grok adapter recognizes ShipLoop's new read-only `status` verb as a direct ShipLoop subcommand.

### skill-interop 0.2.5

- The marketplace-hosts reference records plugin-bundled hook support for Claude, Grok and Codex.

### backchain 0.6.0

- Plan Dispatcher leaves the `backchain` plugin and ships as its own `plan-dispatcher` plugin; `backchain:plan-dispatcher` no longer exists, so install `plan-dispatcher` instead. Backchain's source now lives in Skill Craft, and `./install.sh --skill backchain` installs it from a Skill Craft checkout. The card now says that the harness, schema, fixtures and samples it mentions live in the separate Backchain development checkout and are not shipped with the skill.

### plan-dispatcher 0.3.0

- First release as its own `plan-dispatcher` plugin (previously `backchain:plan-dispatcher`). Its source now lives in Skill Craft, and `./install.sh --skill plan-dispatcher` installs it from a Skill Craft checkout.

### backchain 0.5.1

- Vendored from upstream a6eeda0056af

### shiploop 0.25.1

- A saved run whose Improve child sits at a stage that never starts one (anything other than a planning stage or the final carry-forward), or whose Improve result belongs to such a step, is now refused on load with a message naming that stage. `workspace return` relies on this check instead of its own active-child guard.

## 2026-09-24

### backchain 0.5.0

- Vendored from upstream 0f09091a9c3b

### shiploop 0.25.0

- Each step's exit criteria now carry their confirmation. Step-plan duties write every completion criterion as `<condition>. Confirm by: <command, observation, or inspection>; pass when <expected result>`. This includes whether inspection is sufficient, and an explicit `unconfirmable here` marker instead of dropping the criterion.

  The implement duty and chain worker packets loop until each criterion is confirmed. They never download a tool to confirm a criterion. They stop BLOCKED only for a criterion that is proven unachievable, and FAILED after 3 genuine attempts. Workers write an `exit-criteria.json` receipt, verify checks each item, and a retried step carries its prior attempts and their rejection reasons.

  New script-owned lint, set by the `lint: fix|report|off` run option (`--lint` on `init` and `workspace start`, `lint-mode --set` mid-run; new runs default to `fix`). It runs on entry to static-checks and verify. The model receives each linter's exact command and complete output, an applied auto-fix diff, per-file coverage and install recommendations. Deletion-type and unsafe fixes, version-manager shims, repo-local binaries and linters that execute repo code are never applied or run. Lint output is supporting output, never exit-criteria evidence.

### shiploop-e2e-audit 0.4.3

- The Grok trace adapter recognizes ShipLoop's new `lint` and `lint-mode` direct subcommands. The host trace fixtures are re-pinned to the updated adapter.

### improve 0.3.0-rc.5

- Improve vendors Until Loop 0.5.1, whose packets now ask for clear, evidence-grounded status updates without changing control flow.

### review-coverage 0.3.1

- The host matrix installs from whichguy/skill-craft, explains moving an old Claude registration without uninstalling plugins, and replaces the plugin sync step with a change note.

### shiploop 0.24.2

- The README and navigator reference say a ShipLoop source edit adds a changes/shiploop note and checks a fresh package build; plugins/ and catalogs are release output that ordinary work items never regenerate or commit.

### shiploop-e2e-audit 0.4.2

- The freshness gate reads the released plugins/<leaf> and its entry in skill-craft's own marketplace catalog on the same main, instead of the retired skill-craft-market repository; a pending change note stops the gate until release.

### skill-interop 0.2.4

- Skill Interop now names skill-craft itself as the marketplace, with release-output catalogs and commit-pinned external plugins, and its checklist asks for a change note instead of a plugin view sync.
