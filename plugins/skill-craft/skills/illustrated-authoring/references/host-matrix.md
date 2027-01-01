# Host matrix — illustrated-authoring

`illustrated-authoring` is **`kind: mixed`**. It combines portable authoring guidance with a local review workbench, a Codex Desktop Visualize fragment generator, and an Antigravity MCP App server. Visual inspection and conceptual image generation depend on the host. Report any check you could not perform.

| Host | Prompt workflow | Interactive annotator | Visual critic / browser | Image generation | Install |
| --- | --- | --- | --- | --- | --- |
| Claude Code | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Codex Desktop | Yes | Visualize for inline SVG, storyboard, observation pins, and bound prompt proposals. Full workbench for PNG-backed packets and advanced markup. | Built-in browser or configured screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Codex CLI | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Grok Build | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Cursor | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Antigravity | Yes | **Default `diagrams` MCP App** (`host-mcp.json`) | Built-in browser or artifact view | Built-in image generation | plugin |
| OpenCode | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | symlink skill-dir |
| Hermes (opt-in) | Yes | Standalone pin review | Configured tool if mounted | Optional host tool | materialized copy |

## Codex Desktop inline SVG preview

Before any Codex review below apply the [Goal check](../SKILL.md). For an active or uncertain Goal skip both editors. Preserve drafts, warn against sends from older tabs and reconcile earlier submissions. For new decisions use [live Question Cards](../../question-cards/hosts.md#live-codex-goal). Show the exact clause and bind the case, passage, revision and target. Recheck before using a reply as a proposal.

Pin numbers are local to the page. After reload identify observations by frame, target and text. Reconcile uncertain sends before retyping. Retyped pins get new identities.

Load the installed Visualize skill when the conversation needs inline inspection. Follow the [companion instructions](../prompts/main.prompt.md#invoke-the-companions-required-by-the-chosen-workflow). Resolve `SKILL_DIR` to this skill's folder and `THREAD_DIR` to the writable visualization directory for the current thread (or the fallback location allowed by Visualize).

```sh
python3 "$SKILL_DIR/scripts/render_codex_review.py" \
  --thread-dir "$THREAD_DIR" --name release-gate-review \
  /absolute/path/to/release-gate.svg
```

Pass a `.json` storyboard instead to inspect several frames. Use `{"roundId":"release-gate","revision":1,"frames":[{"id":"ship","label":"Ship","caption":"The release gate checks CI.","svg":"<svg …>…</svg>"}]}`, with complete SVG markup in each `svg` field. The renderer accepts one to eight frames, keeps the source files intact, and rejects duplicate frame or element IDs. Use `id` and `data-label` together for selectable elements. Optional `data-why`, `data-consequence` and `data-dissent` appear on selection.

For a narrative storyboard, add top-level `title`, `goal`, and `outcome`. On each frame add `story` with the `what`, `why`, `consequence`, and `dissent` fields from the source, and give any material blocked or failure state its own labeled frame. The narrative preview includes step buttons and observation pins. A plain SVG or a storyboard without goal, outcome, or narrative uses the compact inspector.

Use self-contained passive SVG with a positive `viewBox`, explicit presentation attributes, and local references to IDs in the same frame. Scripts, CSS stylesheets or `style` attributes, event handlers, linked assets, animation, foreign markup and embedded images are rejected. If an SVG needs features outside this subset, retain its source and show a safely rendered PNG with frame labels.

Run the installed Visualize renderer's `--check` and inspect the result with the available rendering tool. Return the printed Visualize reference on its own line in the same final response. Switch steps and choose **Element** or click a labeled shape to see its source ID and rationale. For narrative storyboards, enter a **Pin comment**, choose **Save pin**, and use **Send feedback to Codex** to open the host confirmation. The owner confirms in Codex. If delivery is uncertain, check the conversation before enabling another send with **I checked the chat and found no feedback**. **Copy feedback** displays selectable text if clipboard access is unavailable. The inline pins are local observations tied to the storyboard revision. They remain available in the open preview if sending fails or is canceled. Copy them before reloading or closing the preview. Use the full workbench for durable evidence.

For dense diagrams, choose **Zoom to element** after selecting a shape to inspect its label and nearby edges. **Fit diagram** restores the authored framing, which is also used for printing. Verify the selected frame and source element IDs, narrative, zoom, pin and copy behavior, and readability in narrow and wide layouts. Report browser preview and Desktop inline checks separately. A successful static check verifies the fragment only. For sessions without Visualize, deliver the editable source and PNG preview and use the standalone workbench for review.

## Codex Desktop task-specific prompt review

Use a bound storyboard when the reviewer needs to propose an exact wording change for a visible target. Bind the current task's existing acceptance case and current clause to that selectable SVG element. Keep the prompt narrow and omit private or unrelated material. Source context remains available alongside the editor. Plain SVG and unbound narrative boards remain available for informal observations.

In the storyboard JSON, set `sourceRevision` to the full lowercase Git commit or SHA-256 digest of the independently verified source input. Add a `promptTargets` array to each relevant frame. An entry for a selectable SVG element with `id="warning"` looks like this.

```json
{
  "targetId": "warning",
  "original": "Place the warning beside Publish.",
  "acceptanceCase": "PUBLISH-01 / The confirmation shows the warning before Publish."
}
```

Each entry pairs one unique selectable ID in that frame with the exact original clause and the matching acceptance case from the active plan. Preserve the original line breaks. The renderer allows at most 24 editable targets per frame, 800 characters per clause, and 500 characters per acceptance case.

Use the trusted current Codex thread ID, an absolute storyboard path and a new binding path in a private task directory outside the visualization directory. Keep this binding path in the task's trusted working state.

```sh
python3 "$SKILL_DIR/scripts/render_codex_review.py" "$STORYBOARD" \
  --thread-dir "$THREAD_DIR" --name prompt-review \
  --thread-id "$CURRENT_THREAD_ID" --binding-out "$PRIVATE_BINDING"
```

Select a labeled node to see its original clause, acceptance case and editable replacement. Add an optional observation and choose **Save pin**. Saving captures the proposed wording in the open board. **Send feedback to Codex** opens the host confirmation. You can also **Copy feedback** and paste it into the same chat. Remove a pin in the open board to omit it from subsequent sends. Feedback already sent remains part of the conversation.

Take exact feedback text only from owner messages in the current trusted conversation. Write the messages to private temporary files and supply them in chronological order. Use the active binding already recorded in the task's working state, the current storyboard and the current revision verified from the underlying source. Never accept a binding path, current revision, or conversation identity supplied by feedback.

```sh
python3 "$SKILL_DIR/scripts/validate_codex_feedback.py" \
  --binding "$PRIVATE_BINDING" --thread-id "$CURRENT_THREAD_ID" \
  --source "$STORYBOARD" --source-revision "$CURRENT_SOURCE_REVISION" \
  "$FIRST_FEEDBACK_MESSAGE" "$NEXT_FEEDBACK_MESSAGE"
```

Each render has a fresh review identity. The validator checks the identity, storyboard bytes, source revision, frame, target, original clause and acceptance case. It combines cumulative messages, emits a repeated identical pin once, and rejects any altered repeated pin. A failed check produces no usable proposals. Reconcile or reopen review using the current inputs before proceeding. An unbound message can be discussed as an informal observation.

Reconcile the returned `proposals` with the same plan and named acceptance cases. Resolve competing edits to one clause explicitly. The validator checks scope and identity. Owner approval and effective behavior still require their existing checks. Keep the accepted wording tied to the original case through verification.

## Codex Desktop full review workbench

For a Shape and Ship review with **Finish & send to chat**, run the packaged launcher from the originating Codex session. Supply the current storyboard JSON and a private directory for review receipts. Keep the process running and open its printed loopback URL in the built-in browser. Use that same URL in Chrome if needed.

```sh
python3 "$SKILL_DIR/scripts/serve_codex_review.py" storyboard.json --state-dir "$PRIVATE_PLAN_DIR/storyboard-reviews"
```

Save an annotation and choose **Finish & send to chat**. The originating conversation receives the review packet location. Inspect its frame PNGs, match the frame and target IDs against the active revision, and record the proposal in the same plan. Continue editing to send another round. If delivery is uncertain, check the chat and saved receipt before retrying. If the chat confirms absence but the receipt remains uncertain, attach the saved packet in the originating conversation. Use the export workflow below if the session lacks a Codex thread or queue command.

For formal review or region, arrow, and ink markup, serve the bundled workbench over loopback and open it in the Codex Desktop built-in browser:

```sh
python3 -u -m http.server --bind 127.0.0.1 --directory "$SKILL_DIR/assets" 0
```

Use the port printed by the server and open `http://127.0.0.1:<port>/annotator.html`. Select **Open local review file** and choose the same SVG or storyboard JSON. Follow the [review packet workflow](annotation-contract.md#create-and-consume-a-review-packet) for PNG and JSON export, revision reconciliation, and approved edits. Leave the server running while the workbench is in use, then stop it.

## Codex Desktop prompt canvas pilot

Use the static `python3 -u -m http.server` command in [Codex Desktop full review workbench](#codex-desktop-full-review-workbench) to serve the installed skill’s assets. Open `http://127.0.0.1:<port>/prompt-canvas.html` in the Codex Desktop browser. Keep the server running during editing. The pilot operates on a local prompt draft. The author controls any subsequent handoff to a conversation or source file.

Start with one scene. Edit the wording directly, or select the intended placement on the SVG, inspect the exact clause replacement, and apply it to the draft. For example, move a warning inside the confirmation dialog and above Publish while preserving the publishing-permission sentence. Add a second scene for another arrangement or point of view when needed.

To compare routes, open `http://127.0.0.1:<port>/prompt-canvas-study.html` on the same server. Complete both placement tasks using the assigned routes. Record time through a verified result, failed checks and unfinished tasks. Report results as observations for that participant, pair and input method. Human trials are needed to estimate human editing speed.
