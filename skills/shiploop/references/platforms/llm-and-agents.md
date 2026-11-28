# LLM and agentic systems development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when the runtime, model provider, or boundary changes. Design provider integration behind a clean adapter interface rather than branching business logic on vendor payloads, and separate Admin/Operator configuration (provider selection, Model IDs, 3-tier default/provider/profile endpoint URLs with reset, credential mode, readiness probes, safety/token ceilings) from User Preferences (persona, formatting, permitted prompt appendices) unless the application is a single-user local tool.

Keep credentials write-only on the server or native platform secret store: return only metadata (`configured`, masked tail hint, `Rotate`, `Clear`) to UI/API responses, exports, logs, and transcripts. Track integration readiness truthfully (`Unconfigured` / `Needs Setup` -> `Verified` -> `Stale` -> `Failed`); never pre-seed an unavailable or untested profile as `Verified`, and invalidate prior `Verified` state whenever provider, Model ID, endpoint URL, or credentials change. When a platform also exposes a native gateway alongside external providers, fall back honestly to `Unconfigured` when that gateway is absent or unauthorized rather than reporting false readiness.

Model and tool-calling loops must preserve complete protocol semantics:
- **Multi-tool calls (`tool_calls[0..N]`):** iterate and execute *every* tool call emitted in an assistant turn, persist all call records and matching `tool_call_id` results atomically as grouped turn artifacts, and bound compaction strictly on atomic turn boundaries (never dropping `tool_calls[1..]` or evicting half of a call/result pair).
- **Seeded vs. runtime harness tools:** register and route both domain tools and harness control tools (delegation, skill loading/drafting, timers/scheduling, clarification prompts, external catalog sync) under one schema registry, rejecting undeclared arguments or unapproved categories before side effects.
- **Human-in-the-loop approvals:** show read-only before/after diffs with target/scope preview before destructive, external-mutation, capability-escalating, or cross-entity actions; bind confirmations to stale-record checks and explicit no-self-approval / replay protection.
- **Streaming, background hops & continuation:** never leave an enqueued agent turn dormant in `Queued` without dispatching its runner or arming its continuation scheduler, and ensure terminal failure/cancel/lease-expiry handlers exit `Running` states cleanly so chats never wedge. Never ship hardcoded keyword `if/else` triage or canned-reply stubs in production paths.

## Testing

Use deterministic transport-boundary doubles (mocked HTTP client, SDK transport adapter, or recorded SSE/tool-call fixtures) rather than embedding fake response stubs inside production code. Keep live provider API tests opt-in / environment-gated (or privately wired from authorized scoped dev credentials) so offline unit suites remain deterministic.

Include focused, countable test cases (Jest/Vitest `--verbose`, `node --test`, `pytest -v`) covering:
1. Readiness invalidation (`Unconfigured` -> `Verified` -> edit endpoint/model/secret -> `Stale` -> live probe error classification without exposing secrets);
2. Public-entrypoint turn dispatch through persisted transcript readback (`N >= 2` multi-tool turns verifying all tool calls execute and persist in order, plus empty/cancel/timeout terminal recovery);
3. Every declared approval category (`execute`, `reject`, stale-version conflict, and disallowed self-approval) plus zero secret leakage across serialized exports, logs, and error messages.
