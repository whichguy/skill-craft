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
