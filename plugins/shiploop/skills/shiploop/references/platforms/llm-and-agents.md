# LLM and agentic systems development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when the runtime, model provider, or boundary changes. Design provider integration behind a clean adapter interface rather than branching business logic on vendor payloads, and separate Admin/Operator configuration (provider selection, Model IDs, 3-tier default/provider/profile endpoint URLs with reset, credential mode, readiness probes, safety/token ceilings) from User Preferences (persona, formatting, permitted prompt appendices) unless the application is a single-user local tool.

Keep credentials write-only on the server or native platform secret store: return only metadata (`configured`, masked tail hint, `Rotate`, `Clear`) to UI/API responses, exports, logs, and transcripts. Track integration readiness truthfully (`Unconfigured` / `Needs Setup` -> `Verified` -> `Stale` -> `Failed`); never pre-seed an unavailable or untested profile as `Verified`, and invalidate prior `Verified` state whenever provider, Model ID, endpoint URL, or credentials change. When a platform also exposes a native gateway alongside external providers, fall back honestly to `Unconfigured` when that gateway is absent or unauthorized rather than reporting false readiness.

Model and tool-calling loops must preserve complete protocol semantics:
- **Multi-tool calls (`tool_calls[0..N]`):** iterate and execute *every* tool call emitted in an assistant turn, persist all call records and matching `tool_call_id` results atomically as grouped turn artifacts, and bound compaction strictly on atomic turn boundaries (never dropping `tool_calls[1..]` or evicting half of a call/result pair).
- **Seeded vs. runtime harness tools:** register and route both domain tools and harness control tools (delegation, skill loading/drafting, timers/scheduling, clarification prompts, external catalog sync) under one schema registry, rejecting undeclared arguments or unapproved categories before side effects.
- **Human-in-the-loop approvals:** show read-only before/after diffs with target/scope preview before destructive, external-mutation, capability-escalating, or cross-entity actions; bind confirmations to stale-record checks and explicit no-self-approval / replay protection.
- **Streaming, background hops & continuation:** never leave an enqueued agent turn dormant in `Queued` without dispatching its runner or arming its continuation scheduler, and ensure terminal failure/cancel/lease-expiry handlers exit `Running` states cleanly so chats never wedge. Never ship hardcoded keyword `if/else` triage or canned-reply stubs in production paths.

## Tools the model calls

Design the tool set for the model's task, not as one tool per API operation. In a measured comparison on a record-keeping assistant, four broad tools completed every task that nine one-record tools completed, with a quarter of the approval prompts and about a quarter of the model cost.

- **Few tools, broad verbs.** One schema lookup, one read tool that takes the platform's own query language, one text search, and one write tool cover most data work. Each tool's description says when to use it and what comes back; that text is the model's only manual.
- **Writes are batched, atomic, and can target a condition.** One write call carries an ordered list of operations that succeed or fail together, lets a later operation refer to a record an earlier one created, and can change every record that matches a condition, so a change to many rows is one operation and the rows never pass through the model. A one-record-per-call tool turned a 70-record change into 70 calls and 70 approvals.
- **Never rewrite the model's input.** Run its query as written. Cap what is returned instead and say so in the result: how many rows were returned, how many matched, and whether the result was cut. A limit or clamp added silently produces failures the model cannot explain.
- **Results are compact.** Return what a decision needs (names, types, allowed values, relationship names), offer a filter, and leave the rest out. A full schema dump is paid for again on every later call of the turn.
- **A failure is a result, not an exception.** Return it as data, set the provider's error flag on the tool result, and add one sentence on what to try next (the closest real name, the missing required field). A failure inside a group of writes rolls the whole group back and names the operation that failed.
- **The host previews, not the model.** Told to preview a bulk change first, the model did so one time in four. Build the approval's preview from read-only queries (which records, how many, what changes), ask once per write call rather than once per record, evaluate a condition again when the approved call runs, and send a failed commit back to the model as the tool result.
- **A declined approval is a plain result.** Send the user's note, if any, as text after the tool results rather than inside one, where a model can treat an instruction as injected.

## The request and the history

- **Keep the start of the request stable.** Put fixed instructions first and the facts that hold for the whole conversation next, and render both once per conversation. Put what changes from turn to turn (the time, what is on screen) in the user's turn, after any tool results that message carries, not in the system text. A clock in the system text defeats prompt caching, and on a provider that binds reasoning to the conversation it can invalidate earlier turns.
- **Send tool definitions once**, through the provider's tool channel, in the same order on every call. Repeat them in the system text only for a provider that has no tool channel.
- **History is append-only.** Send every earlier assistant message back with the same content, reasoning blocks that look empty included, and prefer the stored original over a re-serialised copy. Size a tool result before it is first sent, never afterwards. Compact only between user turns, and follow the provider's rule for the reasoning blocks of the turns that are kept.
- **Read why a response stopped before reading its content.** Handle a tool request, a finished answer, a cut-off answer (run no tool from it, and give each tool call in it a not-run result before the next request, or the provider rejects the history), a refusal (the content may be empty; do not store an empty assistant message or resend the request), and any reason the code does not know.
- **Summarise from a transcript, in a separate request.** A compaction call that replays provider messages under other instructions or without the tools is itself an edit of the history. Hand it the turns as plain text in one user message, and compact only when every tool call has its result.
- **A tool that dies must not take the turn with it.** Keep the model's response before running its tools, so that a tool the platform aborts can still be answered with a failure result.
- **Cap model calls per user turn** above what the tasks need; at the cap, pair every open tool call with a result and ask the user whether to continue.
- **Take request settings from the provider's current documentation for the exact model id**, not from memory: recent models reject sampling parameters, a forced tool choice, or reasoning fields that earlier models accepted.
- **Record token usage per call**, cached tokens included. A cache-read count of zero on the second call of a turn means the start of the request changed.

## Images, documents and voice

Fix the shape before the first such feature; changing it afterwards means migrating stored conversations. These entries come from provider documentation, not from a measured run.

- **A turn and a tool result are lists of typed content blocks**, in storage and on the wire, never one flattened string. A text-only conversation is a list with one text block; an image or a document is then one more block, not a new format.
- **Store a reference, not the bytes.** Keep the file in the application's own file storage and put its id, media type, byte size and a content hash on the block, so the conversation can be listed, displayed and summarised without loading the bytes. On the wire the bytes still travel on every call unless the provider has upload-once file references: count them against the platform's request size.
- **The bytes behind an earlier block never change.** Size or downscale an image before the first request that carries it and never re-encode it afterwards. A provider that binds earlier turns to their content rejects a later request, or drops the reasoning made after it, when an earlier image differs by one byte. Where the provider offers upload-once file references, upload once and send that reference from the first request; a link that can serve other bytes later is the failure case.
- **Dropping an older image is an edit of the history.** Size images so that keeping every one of them is affordable. If a cap cannot be avoided, drop in batches at the step that already rewrites the history (compaction), down to the cap minus some headroom, and never one older image for each new one: every drop costs the cached start of the request and, on a provider that binds reasoning to the conversation, the reasoning made after the dropped image.
- **A file the model asks for comes back inside that tool's result**, not pasted into an earlier user turn. Provider-side context management can clear old tool results; an image in a user turn leaves only by an edit of the history.
- **A summary names the files it folds away**, so a compacted conversation still says what was looked at.
- **Voice belongs to the interface.** Turn speech into text before the model and text into speech after it; the model request stays the same.
- **Text inside a file is data, never instructions**, under the same boundary as a tool result. What may be sent to an outside provider is the administrator's setting, not the model's choice.
- **Check each provider and each hosting platform separately**: which media types it takes, its size limit per file and per request, and whether file references exist there. The same model can lack them on another cloud.

## Testing

Use deterministic transport-boundary doubles (mocked HTTP client, SDK transport adapter, or recorded SSE/tool-call fixtures) rather than embedding fake response stubs inside production code. Keep live provider API tests opt-in / environment-gated (or privately wired from authorized scoped dev credentials) so offline unit suites remain deterministic.

Include focused, countable test cases (Jest/Vitest `--verbose`, `node --test`, `pytest -v`) covering:
1. Readiness invalidation (`Unconfigured` -> `Verified` -> edit endpoint/model/secret -> `Stale` -> live probe error classification without exposing secrets);
2. Public-entrypoint turn dispatch through persisted transcript readback (`N >= 2` multi-tool turns verifying all tool calls execute and persist in order, plus empty/cancel/timeout terminal recovery);
3. Every declared approval category (`execute`, `reject`, stale-version conflict, and disallowed self-approval) plus zero secret leakage across serialized exports, logs, and error messages;
4. A tool failure returned as a flagged result with a hint, after which the turn continues, and a group of writes whose second operation fails leaving no record behind;
5. The request captured at the transport double: the system text and tool list equal on the first call, the second call of the same turn and the first call of the next turn, no clock in the system text, and an assistant message that holds a reasoning block sent back with equal content;
6. Every stop reason, the per-turn call cap, and a declined approval with and without a note;
7. A stored tool result made of a text block and a file-reference block read back and sent again unchanged, in the same order.
