# Illustrated Authoring — Planning & Critic Prompt

Audience: `{{AUDIENCE}}`  
Main question: `{{MAIN_QUESTION}}`  
Source facts / constraints: `{{SOURCE_FACTS}}`  
Destination format: `{{FORMAT}}` (Markdown, standalone HTML, or both)

## Pass 1 — Plan the visual argument
1. List the distinct claims the reader must grasp in under 30 seconds.
2. Assign each claim to the single best medium:
   - Conceptual / editorial / cross-section → image generation (when available) or layered SVG
   - Interactive architecture / trust boundary / flow → standalone HTML + semantic SVG
   - Exact numbers / trends → code-generated chart
   - Exact comparisons / rules → table
   - Compact README-native flow → fenced Mermaid
3. For each diagram, name the spatial pattern (split comparison, boundary wall, fan-out, timeline, small multiples), arrow verbs, and concrete artifact embedded in key nodes.

## Pass 2 — Style guardrails
- High contrast (`>= 12px` text, legible text on every fill)
- Calm editorial palette — no neon glows, glassmorphism, gradient text/blobs, or decorative heroes
- One claim per figure, one takeaway caption per figure

## Pass 3 — Render-in-the-loop critic
Inspect the rendered pixels at desktop and narrow widths and report any defect:
- Clipped text or overflowing badges
- Overlapping or piercing edges
- Floating unconnected boxes or detached labels
- Poor text-on-fill contrast
- Orphan cards in grids
- Typos in generated imagery
- Console errors or failed network requests

Patch every confirmed defect and re-check before claiming visual verification.

## Invoke the companions required by the chosen workflow

Resolve the companion through the host's installed skill catalog and follow its
entry point. Record which skill or tool actually ran and what it returned.
A catalog listing, a copied checklist, or an intention to call a tool is
insufficient evidence of invocation.

| When the reader needs | Required action and evidence |
| --- | --- |
| An interactive diagram inside Codex chat | Apply the [Codex Goal check](../references/host-matrix.md#codex-desktop-inline-svg-preview) first. If eligible, load the installed **Visualize** skill. Generate the scoped fragment with the bundled Codex renderer, validate it with Visualize and return its content reference. Use the original editable SVG or storyboard. |
| A durable annotated review | Open the bundled workbench with the same source. Use the Antigravity diagram-annotator App when available there, or open the local workbench in the desktop browser. Verify the downloaded or saved packet and its frame-specific PNGs. |
| A comparison between substantively different layouts | Invoke **compare-ui** on the same frozen brief. Retain both renders and the blind verdict. |
| An owner choice after a diagram challenge | Invoke **question-cards** on the unresolved decision and wait for the owner's explicit disposition before applying edits. Honor the selected reviewer route for the challenge. |
| An external diagramming skill, provider, or executable | Invoke **skill-interop**'s remote audit on the selected source and exact revision before adoption. Load and use the selected skill for that arm. Record the pinned source and resulting artifact. |
| Visual qualification | Exercise the actual rendered diagram with the configured browser or renderer. Check a representative interaction at desktop and narrow widths and inspect the pixels. |

If a required companion is missing, name the blocked operation and how the
reader can continue with an available surface. Mark that operation unverified.
An editable SVG and a rendered preview remain valid deliverables when the task
calls for them. For a multi-step review, carry the goal, intended outcome,
step labels, consequences and dissent into the chosen surface.
