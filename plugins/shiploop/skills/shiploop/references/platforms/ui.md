# UI development

Use the [guidance selector](../coding-guidance.md#select-guidance) for a UI
runtime or boundary. Aim high: a plain, static, form-and-button screen is an
unfinished interface, not a safe default. Build a distinctive, highly
interactive experience: direct manipulation, inline editing, live previews, drag
and drop where it fits the task, keyboard paths for frequent actions, optimistic
feedback reconciled with the confirmed result, and expressive animated
transitions between states. Design every loading, empty, error and success
state. Calibrate experience intensity to target scale and remote host quotas: deliver
the richest, fastest, most tactile interactions (instant client filtering, live
inline previews, keyboard paths, expressive transitions) for small-user, local,
or team workloads, and deliberately dial down DOM churn and remote RPC chatter
for high-volume, multi-tenant, or quota-constrained targets (virtualized or
windowed views, cursor pagination, debounced queries, batched/coarse updates)
while keeping visual craft, accessibility (keyboard paths, focus restoration, and
screen-reader row/count semantics), and safeguards intact. Scale back
only for a stated user constraint, target workload/scale, host quota or
runtime limit, or accessibility, and record which one. Preserve accepted component, interaction,
and visual premises. Separate editable drafts, request state, and accepted
server state (including rollback or conflict-merge UX on `409` or network failure); name which response may update each surface. With overlapping
requests or changed identity, prevent superseded results and errors from
replacing the latest accepted state. Cancellation does not undo a server effect.

Prefer native controls or maintained accessible primitives before custom
interaction code. Verify accessible names, keyboard behavior, focus ownership
and return, pending/error status, and applicable reduced-motion behavior in the
composed UI. Supply concise contextual tooltips (static or dynamically derived
from live entity/control state) on icon-only controls, compact status or
governance badges, truncated labels and table cells, domain entity chips/rows,
and disabled actions (stating why an action is unavailable and any modifier
shortcut), without relying on hover-only tooltips as the sole accessible name or
hiding essential touch/keyboard information. Exercise rendered outcomes through stable semantic queries and
controlled response completion; avoid arbitrary sleeps and implementation
selectors where a user-facing contract exists. [Playwright's guidance](https://playwright.dev/docs/best-practices)
supports isolated, user-visible checks, but DOM or ARIA assertions alone are
not a complete accessibility audit.

Keep UI cleanly decoupled from API/domain logic: views bind through an explicit
API/controller contract and hold zero duplicated pricing, validation, or access
rules. Compose screens from small, single-purpose UI primitives (`data/props`
in, semantic events out, slots/children composition) rather than monolithic
page components driven by boolean mode flags. Lift static repeated descriptors
to module-level constants outside render loops, and clean up timers, listeners,
observers, and async subscriptions deterministically on unmount
(`disconnectedCallback`, cleanup return, or `AbortController`). Keep feature
ownership explicit; start with browser/UI state where it fits and introduce a
shared store, memoization, or virtualization when state, scale, or host quotas
warrant it. When the target runtime serves static or module assets (rather than requiring a single self-contained HTML artifact or a host-restricted template service such as Apps Script `HtmlService`), place non-trivial browser state, API-client, and DOM-controller logic in dedicated importable `.js`/`.ts` modules loaded via `<script src="...">` or `<script type="module">` instead of large inline HTML `<script>` blocks or server string-literal templates so unit tests and mutation checks can exercise client behavior directly alongside rendered browser checks.
When delivery matters, verify production assets, routing, and host restrictions:
a development server is not deployment evidence.

Custom element names, `window` globals, unscoped CSS classes and storage keys
are shared across the whole page or origin, including third-party scripts. Use
the house scoping (CSS modules, shadow DOM, a class prefix) and a prefix for
storage keys, and do not add globals to pass data between modules.

## Light expressive starting point

For a new graphical UI, fill unspecified visual choices from this profile.
Explicit visual constraints, established product identity and platform conventions
take precedence. Inspect
existing interfaces and tokens before choosing: missing design documents do
not erase an accepted identity, and a new screen within an existing product
inherits it. Treat a template as an unstyled starter only when the request or
repository evidence establishes that it is new; plain styling alone does not
justify a redesign. Respect authorized scope. Terminal interfaces and static
rendered documents keep their own medium's conventions. For a new web UI without
an appearance requirement, present light first and retain the required dark
option; native interfaces follow their platform's appearance policy. Retain
accessibility obligations.

Target the light Google Gemini look and feel using Material 3 Expressive
principles: airy composition, tonal rounded surfaces, friendly precise type,
confident primary actions, subtle luminous accents and purposeful transitions.
Adapt this reference to the product's own name, content and identity; it mandates
no toolkit, exact palette or layout. Record concrete choices through the existing
[UI design procedure](../plan-record.md#concrete-ui-direction). Implementation
applies the choices selected by the step's criteria, not a new concept.

Use a luminous light canvas, subtly tinted layered surfaces, generous but disciplined space, confident typographic hierarchy, precise alignment, and a restrained saturated accent. Place tonal surfaces across the working composition where they distinguish navigation, activity and supporting material; a palette list alone does not determine their visible effect. Combine softly rounded containers with smaller controls in a deliberate shape hierarchy; depth should distinguish layers. Use gradients only where they direct attention or explain state. Choose a clear, humanist or geometric sans-serif using available local fonts, with readable fallbacks.
Give the user's primary activity the strongest position and visual weight. For example, a game centers the board, resolved pieces, player/turn state and compact controls; a chat app centers readable message groups, threads, artifacts and a reachable composer; a work app centers its content and next action. Make supporting information quieter while preserving required text and control contrast. Let the product's content determine the layout.
Create one memorable, useful visual signature: for example a crafted board frame, integrated turn indicator, or unusually clear selection treatment. Resolve selected, disabled, hover, keyboard focus and completion states as part of the same system. Include the Day-0 unconfigured guided setup walkthrough state alongside loading, empty, error and success states when setup is required. For optimistic-action setup-error interception, surface prescriptive step-by-step setup controls (with live verify and automatic retry/resume) for authorized actors or a calm who/where/how escalation card (with a copyable pre-filled admin handoff message) for unauthorized actors, without assuming prior setup knowledge. Where the UI separates Admin/Operator Settings from User Preferences, keep those surfaces distinct with interactive controls (never conflated or dumped as raw configuration JSON). Inside host-embedded environments, compose cleanly from the host shell's native component library, styling tokens, iconography and tactile surface elevation rather than flat raw HTML controls, raw borders or unwrapped boxes. Use short, responsive motion only to clarify change. The mobile composition must feel intentionally designed, with the primary task and next action prominent.
When planning acceptance for the selected choices, describe the visible focal point, typography hierarchy, balanced density, consistent details and task-specific character. Check the rendered result against those choices; use the existing correction route if they need revision. Record concrete decisions in the AD, not only adjectives like modern or premium.

## Testing

Exercise rendered UI through both real browser checks (where an authorized browser or local server route exists) and committed local DOM/component unit tests (`node --test --test-timeout=30000`, Jest/Vitest with `--verbose`). Always clean up mounted components, intervals, timers, event listeners, sockets, and local HTTP servers (`disconnectedCallback()`, `unmount()`, `clearInterval`/`clearTimeout`, `AbortController`, `.unref()`, `server.close()`) inside both suite teardown hooks (`afterEach` / `t.after`) and `try { ... } finally { ... }` blocks in one-off inline `node -e` or step `Proof` scripts so active handles never pin the Node event loop after assertions pass, and bound test runners explicitly so a leaked handle fails fast instead of stalling the session. Even when a live remote/authenticated browser is gated, mount components locally with representative state to verify interactive form controls exist for editable settings (never passing a raw `JSON.stringify` or `<pre>` dump for configuration), event handlers invoke controller/API client bindings, initial open and context switches load persisted history rather than clearing to empty, loading/empty/error states render distinctly, and responsive rules (CSS container queries `@container` for embedded panels, viewport checks for pages) avoid horizontal overflow at narrow widths. Check light and dark themes, visible focus indicators, keyboard navigation, WCAG AA contrast, and `prefers-reduced-motion` semantics directly on rendered output.

Do not accept bare-stub component tests that strip framework lifecycle decorators/hooks (`@api`/`@track`/`@wire`, reactive props, or mount/effect hooks), pre-populate post-load state before mount, or invoke internal loader methods manually from the test in place of real parent-to-child prop transitions. Every interactive modal, drawer, or setup/settings surface that mounts before asynchronous readiness or role/permission checks resolve must be tested through its real cold-mount lifecycle (`unready/closed` mount -> async readiness resolves -> user opens panel -> default endpoint/model/form fields are immediately pre-populated without manual reset -> user edits fields and submits). Whenever a combined action persists and verifies configuration (such as *Save & Test* or *Test Connection & Activate*), verify that it persists dirty non-secret fields (endpoint URL, model ID, auth mode) before probing even when write-only secret inputs are left blank. For controlled form inputs and composers (especially native `<input>`/`<textarea>` elements bound via JS state), assert that clearing or resetting after submit updates the live rendered DOM `.value` property rather than only an in-memory field, and exercise the full cold-start unconfigured -> configure -> use flow rather than only pre-configured states.

## Tool state

Local UI bundlers and browser harnesses write `playwright-report/`, `test-results/`, `.vite/`, and `storybook-static/` inside the project; all belong in `.gitignore`, never in commits, so local rendered-DOM and visual test runs do not leave untracked directories that read as product changes to ShipLoop's checks.
