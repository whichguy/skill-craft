# What in ShipLoop and in its E2E looks at the built product, 2026-12-07
Report of a read-only survey agent (Opus), asked by the reviewing session on 2026-12-07. Kept whole. It read the canonical checkout's local `main` at 9ef9d7655d6702a0a30bd942fd34b6346044b8d4 and the run folders under ~/e2e-runs; the journal marks which claims the reviewing session read again in the code.

## Answer in five lines
1. ShipLoop does tell the builder how the product should look. Spec duty 6 in `shiploop_prompts.py` (`DUTIES["spec"]`) carries the 2026-10-28 UI rule almost word for word. Test-spec, product-acceptance and the step plan say a UI criterion closes only "on the rendered interface, captured in both themes and at both widths".
2. No script checks any of it. No ShipLoop script renders a page, takes an image or measures contrast. The only gate is a structural `ui`/`accessibility` row in `shiploop_concerns.CONCERNS`, and its docstring says "ShipLoop checks the structure only".
3. Nothing in the E2E grades the product's look or its technology choices. The reviewer gets `work/` as a path, but its only product lens is code against Code craft. SPEC.md's Purpose says "A product defect matters only as evidence about ShipLoop."
4. Of 16 discoveries in the 4 valid Sail reviews and the 40 learning records, none is about the product's look or technology. Every one is about ShipLoop's process or CLI, or about the harness.
5. The 2026-10-28 rule landed in 5a65d62cf (2026-10-29) and was never removed or weakened. 72e1b8269 (2026-11-05) added a "Google Gemini look and feel using Material 3 Expressive" profile, but in the guide `platforms/ui.md`, outside the stage text that the "no toolkit named" test checks.

## Q1. What ShipLoop tells the builder about product quality
Force: (a) a script check enforces it, (b) the model must fill or obey it but no script verifies, (c) advice.

| Where it is | Stage | Quote | Force |
|---|---|---|---|
| `DUTIES["spec"]` duty 6 | spec | "gets a non-functional requirement for a deliberately designed, polished interface … light and a dark theme … WCAG AA contrast … one icon set" | b |
| `_PLAN_RECORD_INTERACTIONS` | step-plan | "records or reuses an AD-<n> for the authorized art direction … design system, tokens, components and theme" | b |
| `_PLAN_UI_CRITERIA` | step-plan | "rendered checks at required widths/themes. Pass when those choices render" | b |
| `DUTIES["test-spec"]` duty 2 | test-spec | "observes the rendered interface in both themes and at both widths (a contrast measurement, an overflow check, a focus-state capture)" | b |
| `DUTIES["product-acceptance"]` duty 5 | product-acceptance | "A UI criterion closes only on the rendered interface, captured in both themes and at both widths" | b |
| `DUTIES["plan"]` duty 8 | plan | "one that states none defaults to an ambitious, highly interactive design" | b |
| `shiploop_concerns.CONCERNS` | plan / step-plan | `("accessibility", "names, keyboard use, contrast and screen readers")` | a, structure only |
| `platforms/ui.md` (`STAGE_REFERENCES` gives it as a path to spec, plan and step-plan) | — | "Target the light Google Gemini look and feel using Material 3 Expressive"; "Check light and dark themes … WCAG AA contrast … directly on rendered output" | c, the packet carries a path only |
| `behavioral-requirements.md` | — | "Push hard for the most polished, elegant and richly interactive experience" | c |
| `CODE_CRAFT` | implement (`code-craft` block) and per-step Improve | "1. Match the house … No dependency, option or fallback without present need" | b |
| `house-style.md`, as a path at discovery, step-plan, implement and reflect | — | match contract for repository conventions | c |
| `DUTIES["research"]` duty 5 | research | "reuse unchanged, compose, augment, build new … a discovered capability is no authority to install it" | b |
| `platforms/ui-frameworks.md` | — | "## Current facts (as of 2026-09-26)", e.g. "React 19.3" | c |

- **Technology currency:** no instruction to prefer current, latest or idiomatic versions. A grep for `latest (stable|version)|modern|idiomatic|deprecated|LTS` in the references and in `shiploop_prompts.py` found none that applies.
- **Rule trace:** "one icon set", "deliberately designed, polished interface" and "captured in both themes and at both" each appear only in 5a65d62cf. That commit says "P4's criteria are prompt text and no gate checks them, by design (B7)", and it notes the plan-stage AD sentence moved to step-plan because of the 19,500-character head bound.
- **Later commits on this text:** 72e1b8269 (Gemini profile) and 1f646d0ac (2026-11-28, `ui.md` testing line) only added text. A diff grep of 19c718213 and 1f646d0ac found no removed rule line.
- **The rule did reach the product:** all three battleship specs carry an NFR-1 for visual craft and accessibility (e.g. `battleship-c2/work/docs/shiploop/spec.md:69`).

## Q2. What the closing stages look at
- **document:** "Run each changed behaviour, then update the README, API, user, operator, error and design docs from what you observe". It is about behaviour; no appearance and no list of choices.
- **reflect-and-revise:** knowledge-home upkeep, the work queue and the skill decision. Nothing about the product's look.
- **system-test:** runs the recorded cases. "source, HTTP or DOM structure alone cannot close a rendered interaction"; no capture is named.
- **product-acceptance:** "Assess the product against the original outcome, not only the spec". It also asks for entrypoint reachability and architecture-to-disk reconciliation, plus the both-themes, both-widths capture sentence.
- **handoff:** evidence one line per area, `follow_on` classes, and whether the knowledge files survive. Nothing about appearance.
- **Choices list:** that is the spec stage's `defaults` (`shiploop_defaults.py`). It is shown to the requester, not re-checked at the close.
- **Rendered captures:** asked for in packet text (test-spec, acceptance) but never checked. A grep for `capture|screenshot|png|playwright` in the result gates found no such check, and `shiploop_capture.py` is pipe I/O.

## Q3. What the E2E looks at after a run
**a. Reviewer (`review.py`):**
- **Instruction structure:** `PREMISE` (the whole of SPEC.md), then prior commit messages and learning records, the run file list, and `QUESTIONS`. QUESTIONS has three categories (learnings, missing_considerations, optimizations), inspection lenses, and harness questions 4–6. Then v2 discoveries and the `SCHEMA` block.
- **Lenses:** intent, planning, interchanges, stages and gates, Quality, recovery, efficiency, breadth.
- **Files given:** prompt.txt, result.json, transcript.md, events.jsonl, stderr.txt, `work`, metrics.json, the engine's trace.jsonl, packets, inbox and tests, and the dossier table.
- **Product questions:** only the Quality lens, "Inspect the delivered code against ShipLoop's Code craft guidance". There is nothing on the interface, technology choices, or whether NFR-1 was met.
- **Running the product:** it is not asked to run the product or look at a rendered page.

**b. Judge (`judge.py`):** checks each discovery against "prompt.txt, result.json … and files under work/". It cannot add findings ("Do not add or drop discoveries"), so it never brings up product quality.

**c. SPEC.md clauses:**
- S-1 scripts own state; S-2 one step a packet; S-3 scripts are authoritative; S-4 small interface; S-5 mechanical work in scripts.
- S-6 each packet stands alone; S-7 the full body is printed; S-8 the engine names no technology; S-9 a script check is the evidence.
- S-10 loops run to their condition; S-11 knowledge kept in the repo; S-12 one implementation of each mechanism; S-13 everything generic.
- S-14 unattended; S-15 script-rendered status; S-16 one term per concept.
- None is about how good the product is. The unnumbered "New graphical UI direction, owner decision 2026-11-05" names the visual starting point but adds "no script, floor, baseline".

**d. Scripted grading:**
- **cases.json checks:** battleship and checkers each run node --test plus curl/greps for the page title and API, battleship's full-sweep `battleship_game.py` and checkers' API move checks.
- **quality.py:** test mutation ratio, held-out API acceptance checks, memory writes.
- **fidelity.py:** what evidence each stage rested on, edits, validation records.
- **audit_probes.py:** packet and card sizes in characters.
- **purpose_check.py:** whether a fix serves its learning record and names no probe.
- **dossier.py:** SIG-* process anomalies such as trace crash, truncation, low mutation.
- None of these renders a page, takes an image, measures accessibility, or reads code for style or technology.

## Q4. What the reviewers found
- **Discoveries (16):** 11 about ShipLoop's process or CLI, 4 about the harness, 0 about the product.
- **Borderline (2):**
  - "Returned environment.md and spec.md retain stale step-S2 'open due system-test' notes after system-test and release-verify pass" (delivered docs)
  - "W2 test-stage mutation gate silently skipped all 23 changed lines in server.js because client JS sits in a template literal" (product structure, framed as a gate fault)
- **Learning records (40 distinct):** 33 ShipLoop process, 7 harness, 0 about the look or technology.
- **Borderline records, about the product's tests or requirement coverage:**
  - "Planning review missed an explicit failure-reporting requirement"
  - "ShipLoop testing guidance omits fixed-port isolation, allowing a port-3000 probe test that broke mutation grading"
  - "Ungated test/browser.e2e.js runs headless Chrome on every default `node --test`, timing out mutation grading at 608.2s"

## Q5. What already exists for judging an outcome
- **ratchet-vs-shiploop:**
  - `deep_judge.py` lists stated and unstated requirements from the request (Opus and Grok). An Opus auditor then runs each product item by item, a cross-probe tries every defect on every product, and two judges give blind verdicts. The audits took about 06:50–08:00 for 12 products.
  - It excludes "visual taste" (step 3 of its inventory instruction).
  - `look.py`: one Sol session, about 1.6–4 minutes. It uses Playwright on cases with a page, but says "A shortfall is not … a matter of taste."
  - `code_judge.py`: a blind code-quality reading. `static.py`: script measures of code and docs.
  - Sail calls none of them.
- **Journal conclusion:**
  - Nothing stated in the request was left unbuilt.
  - ShipLoop is behind on "what it tells the customer".
  - ShipLoop plus one look and an Opus xhigh fix is level with Ratchet.
  - "The gain of 'look and fix' was mostly the strong fixer … not the look".
  - Next step, not built: the document stage writes the choices made into a user document.
- **shiploop-run-review:** the owner's page; it shows the `quality` numbers and nothing visual. Sail's VOYAGE.md says publishing to it is optional.
- **rubric-eval:** grades plan text (suite architecture-v4), not built products.
- **`jev_calibration/ui_page_review.py` (untracked):** builds screenshot-judgement questions from `stage_suite/ui_browser_observer.cjs` captures to calibrate a model as a judge of rendered pages. It is an experiment only, "decides no pass".

## Surprises
- `test/shiploop_e2e/stage_suite/ui_browser_observer.cjs` (88a218d89) exists. It drives Chromium over 4 views (light and dark, down to 320 px wide), measures geometry and saves screenshots. It is optional, documented only in `stage_cases/UI.md`, and no part of `run.py`, Sail or grading calls it.
- The `CODE_CRAFT` comment says implement, test and document carry it. `stage_spec.BLOCKS` says "implement only (owner, 2026-10-11)".
- The test `test_no_ui_toolkit_or_stack_is_named_in_the_criteria` checks the stage text only. The guide those stages point to names Gemini and Material 3.
- The memory record says a page that is only named is "not delivered (0 of 3)". Yet the visual profile reaches the model only as a guide path.
- The battleship-c1 review quotes spec.md:48 leaving "viewport pixel overflow" open. No reviewer followed it up as a product gap.

Temp file: /private/tmp/claude-501/s/574173668006/scratchpad/agentE/records.txt
