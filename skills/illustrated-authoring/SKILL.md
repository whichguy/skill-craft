---
name: illustrated-authoring
description: >-
  Create or substantially revise human-facing Markdown and HTML explanations,
  guides, reports, and technical documentation with purposeful illustrations,
  medium routing, closed-loop visual critique, and economical prose. Use for
  document authoring or an explicit illustrated rewrite, not routine
  source-code edits or incidental Markdown corrections.
version: 0.8.1
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: mixed
  hermes:
    category: software-development
    tags:
      - documentation
      - diagrams
      - visual-explanation
      - portable-skill
      - multi-host
---

# Illustrated Authoring

Produce a document that helps the intended reader understand, decide, or act. Preserve explicit requirements and factual distinctions. Respect an existing template and the user's requested deliverable. Do not create extra formats or companion applications unless they serve the request.

## Route each visual to the right medium

Never force every idea into one-shot Mermaid or flat boxes-and-arrows SVG. Choose the medium before drafting:

| What you need to show | Default medium |
| --- | --- |
| Conceptual, editorial, metaphor, or cross-section illustration | **Host image-generation capability** when available (short, exact, verified labels); otherwise crisp layered HTML/SVG |
| Interactive architecture, trust boundary, request trace, or multi-step flow | **Standalone HTML + semantic SVG** when interaction earns its cost (step buttons, node inspection, toggles); otherwise a clear static SVG/diagram |
| Exact quantitative data or trends | **Code-generated charts / HTML plots** — never image generation or guessed SVG coordinates |
| Exact comparisons, thresholds, or rule matrices | **Tables** with concrete values and status labels |
| Compact Git/README-native inline flow where HTML is unavailable | **Fenced Mermaid** |

For each selected workflow, [invoke its required companions](prompts/main.prompt.md#invoke-the-companions-required-by-the-chosen-workflow) and verify their output. Before using a new external diagramming skill or MCP server, invoke the **skill-interop** remote audit and pin an exact commit or release SHA.

## Run a closed-loop workflow (Plan → Style → Visualize → Critic)

Avoid single-pass "blind drawing" where one prompt guesses layout, styling, and content simultaneously. Load [main prompt](prompts/main.prompt.md) when framing a substantial illustrated rewrite.

1. **Retrieve & frame:** Identify the reader's main question, 1–2 fitting visual conventions (split comparison, trust-boundary swimlane, fan-out, timeline, small multiples), and exact source facts that must appear.
2. **Plan the visual argument:** Encode meaning in shape and position, not uniform grids. Give each figure **one distinct claim** and a caption stating that takeaway. Put **verbs on transition or action arrows** (not mandatory for pure containment or association). Include **short identifiers or snippets inside nodes only when they clarify the claim**; move dense specs into inspection details. Keep decisive guards, prerequisites, and failure branches visible beside their decision.
3. **Style deliberately:** Use a calm, high-contrast palette and readable hierarchy (**effective rendered readability**, not just authored `>= 12px` after scaling on narrow/mobile screens — use `min-width` + horizontal scroll, zoom, or stacked views rather than shrinking labels). Avoid neon glows, glassmorphism, gradient blobs/text, decorative heroes, clip-art/emoji markers, and light-on-pastel or dark-on-dark contrast traps. Keep labels clear of container borders and dashed walls.
4. **Visualize:** Allocate each idea to its best representation from the table above. Connect visuals with economical prose; avoid repeating the same sequence in a diagram, table, long example, and recap. Use one compact worked example when it tests an important distinction; label invented values as hypothetical.
5. **Critic (render-in-the-loop):** Inspect **rendered pixels** before delivering:
   - View every generated image directly, and inspect every HTML/SVG page in the host's browser or rendering tool at desktop (`1440×900`) and narrow widths.
   - Check explicitly for **clipped labels, overlapping or piercing edges, floating unconnected boxes, detached labels, poor text-on-fill contrast, orphan grid cards, typos in generated imagery, console errors, and failed network requests**.
   - Patch concrete defects and re-check the patched output. If rendering cannot be inspected, state that explicitly rather than claiming visual verification.

## Markdown output

Use semantic headings, short connected paragraphs, fenced examples, and readable tables. Keep source links near the supported claim without repeating citations after each sentence. Put the main conclusion or action near the beginning; keep execution-critical conditions visible where needed. Use fenced Mermaid only when the destination supports it and the diagram stays compact; otherwise provide a rendered SVG/PNG/image with descriptive alt text and retain editable source where useful.

## HTML output

Use a semantic article layout, readable text measure, clear hierarchy, and figures adjacent to the text they explain. Render diagrams visibly as inline SVG or embedded images — a Mermaid code block alone is not a finished HTML illustration. Prefer standalone HTML files for multi-figure or interactive explainers over cramped inline boxes. Provide accessible figure captions and alt text; omit authoring metadata, internal scores, token counts, or tool details unless the document calls for them.

## Inspect or annotate an SVG in the current host

Before opening or resuming either Codex reviewer check the current Goal. If active or uncertain, skip both inline and full-workbench sends. Preserve drafts and pending submissions. Show the scene separately and use [live Question Cards](../question-cards/hosts.md#live-codex-goal) for new decisions.

Otherwise in **Codex Desktop**, respect pauses and holds. When the user wants to inspect an SVG or storyboard in the conversation, use the installed **Visualize** capability and the bundled [Codex reviewer](scripts/render_codex_review.py). Reuse the editable SVG, keep stable frame and element IDs, and carry over the goal, outcome, step labels, narrative, and meaningful blocked or failure frames. Reviewers can switch steps, click a named shape or use the keyboard-accessible selector, and save and send observation pins from a narrative storyboard. Follow the [companion instructions](prompts/main.prompt.md#invoke-the-companions-required-by-the-chosen-workflow) and the [Codex preview invocation](references/host-matrix.md#codex-desktop-inline-svg-preview). For PNG-backed packets, challenges or advanced markup, launch the [full workbench in Codex Desktop](references/host-matrix.md#codex-desktop-full-review-workbench).

In **Antigravity**, use the bundled **`diagrams`** MCP App server (`host-mcp.json`) as the default pin-review workbench for SVG architectures and multi-step storyboards:

- **`present_diagram`** (inline, `scrollable: false`) or **`open_diagram_pane`** (side pane): opens the Frame Card workbench (desktop: expandable `Goal & outcome` strip, Frame Card on left, numbered storyboard steps + `What / Why / Material consequence / Dissenting concern` narrative + review annotations on right; stacks vertically on narrow/mobile screens). `open_diagram_pane({})` opens standby without scanning rounds from other conversations; pass `{"roundId": "<id>"}` alone to reopen an existing round.
- **Review loop:** Switch frames with `‹`, the frame selector, and `›` (single-frame docs show the frame title instead). Use the frame-local **`Challenge ▾`** menu (**`With our context`** or **`Fresh eyes`**), one-click **`Save this frame as PNG`**, and **`⋯`** (**`Fit diagram to width`**, **`Snap pins to node corners`**, **`Show resolved marks on canvas`**, desktop **`Show sidebar`**). Pick **`Browse | Pin | Region | Arrow | Ink`** in the 5-icon dock above the canvas; region annotations match eligible nodes that are fully contained or have `>= 50%` bounding-box area covered. Manage open items with **`Clear open`** and **`Undo`** in the annotations header. Directly beneath the diagram card sits the non-sticky review footer with status/errors, **`Save a copy ▾`** (**`Whole review (JSON)`**, **`Copy feedback prompt`**, **`Open snapshot panel`**), and the single primary action (**`Send feedback`**, **`Prepare feedback`**, or Codex relay **`Finish & send to chat`**). Connected deliveries keep the export panel collapsed on success; undelivered local/relay challenges reveal the exact immutable packet for manual handoff.
- **Publish & unpack by reference (`scripts/storyboard_bridge.py`):** Run `check <dir-or-svg>` to preflight SVGs against the annotator allowlist, `publish <dir-or-svg> --round-id <id> --title <title> --data-dir <plugin-data-dir>` (adding `--resolve-packet-id <id> --resolve-pin <n>` per approved pin for Turn 2+ revisions) to write via `DiagramAnnotatorServer` so `present_diagram({"roundId": "<id>"})` reopens directly from disk without pasting inline SVG markup (use `--out <json>` as a fallback), and `unpack <packet.json> --out-dir <dir>` to normalize portable (`diagram-annotator-review/v1`) or hosted (`packets/<id>/packet.json`) packets into PNGs, PNG-free `feedback.json`, and an untrusted-data-delimited Turn N+1 `brief.md`.

Use the [portable review workflow and packet contract](references/annotation-contract.md) when review needs pinned observations, PNG evidence, or an owner-approved edit. See the [host matrix](references/host-matrix.md) for rendering capabilities across hosts.

## Check the delivered artifact

Check material facts, prerequisites, required inputs, and failure boundaries against the source. Fix omissions, unreadable labels, clipped content, literal escape sequences, and redundant explanation. Preserve machine-facing contracts and structured formats while improving explanatory material. Report the resulting file and any unverified rendering check concisely.

For an eligible Codex review after the Goal check, use the [bound storyboard editor](references/host-matrix.md#codex-desktop-task-specific-prompt-review). Copy the exact clause and name the existing acceptance case on its visible target. Validate the returned owner feedback against the active review before reconciling it with the same plan and case. An observation or proposal carries no approval to edit or execute. Keep the approval rules for the task.

For a demonstration or standalone comparison of spatial editing routes, use the [one-scene SVG pilot](references/host-matrix.md#codex-desktop-prompt-canvas-pilot). Add another scene when the author asks to compare arrangements. For a timing comparison, run the paired placement trial and report the observed scope and completion of each route.

When a diagram names a requirement, file or other project source, prelink it during authoring. Read the exact passage and attach a short excerpt and a distinct explanation of why it applies at this node. Use the [node reference contract](references/annotation-contract.md#explain-a-diagram-reference) for the source locator, accessible pop-up and unresolved references.
