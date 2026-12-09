# Edit brief: re-centre the CloudyBot request on the bot

You are applying an approved set of spec edits to one E2E case request and its pinning test. The spec wording below
is decided: apply it as written. Where the brief leaves wording to you (section 2.E and "adjust" notes), change as
little as the instruction needs. Report every deviation.

## 0. Rules
- Work only inside the worktree you create in step 1. Never edit `/Users/dadleet/src/skill-craft` itself (another
  session works there). Do not commit, push, merge, or delete anything. Leave the result uncommitted in the worktree.
- The request is `cases["cloudybot"]["prompt"]` in `test/shiploop_e2e/cases.json`. Change nothing else in that file
  except `cases["cloudybot"]["platform"]["source"]` (section 4). The `breezybot` entry must stay byte-identical.
- Before changing anything, find the `json.dumps` settings that reproduce `cases.json` byte for byte from
  `json.load` (indent, `ensure_ascii`, trailing newline). Write the file back with those settings. If none
  reproduces it, replace the two strings in the raw text instead. `git diff --stat` must show only the files named in
  this brief, and the `cases.json` diff only the `cloudybot` prompt and source lines.
- The request is a product spec: behaviour and operating conditions only. Add no platform recipes (no Apex class or
  object names, no scheduler or queue mechanics) and no product or vendor names beyond those already in it and
  "Personal Agent Protocol 1.0". Never write the prefix in lower case as one word (the test renames `CloudyBot` /
  `cloudyBot` and refuses the all-lower-case form).
- Headings keep the request's form: `## N · Title`, `### N.M · Title` (a middle dot, never `N.`). No `---` lines.
- No sentence you write or re-join may exceed 1,000 characters.

## 1. Setup
```sh
git -C /Users/dadleet/src/skill-craft worktree add /Users/dadleet/src/skill-craft/.claude/worktrees/cloudybot-thread-45447e -b cloudybot-thread-45447e c23c9738d
```
If `git -C /Users/dadleet/src/skill-craft rev-parse HEAD` no longer starts with `c23c9738d`, branch from the new
HEAD instead and tell me. The request at the branch point is 105,028 characters and 291 lines; if it differs, stop
and report. Extract the prompt to a scratch file and work on that, then write it back.

Read first: the commit messages of `dd3962120`, `625c2da5e`, `a30d98131`, `e69f423bf` (`git log -1 --format=%B`),
and the test `test_case_loads_validates_and_renames_prefix_cleanly` in `test/shiploop-e2e-cloudybot.test.py`.

## 2. The transformation

### 2.A New section order
Move existing blocks; "old" numbers are today's headings. Appendices A and B stay last, unchanged.

| New | Heading | Content |
|---|---|---|
| (top) | title and the three opening paragraphs | unchanged |
| 1 | `## 1 · Target Environment & Developer Edition Operating Envelope (\`de\`)` | old 1, then the new `### Personas & Explicit Non-Goals` block (2.C1) |
| 2 | `## 2 · The Bot: Profile, One Endless Thread, Memory & Supporting Primitives` | 2.1 = old 2.1 rewritten (2.B1), heading `### 2.1 · Bot Profile, One Endless Thread & Teammate Primitives`; 2.2 = old 7.1, heading `### 2.2 · Per-User, Per-Bot Durable Memory, Pinned Rules & Automatic Memory Compaction` |
| 3 | `## 3 · Abilities: Org & Tooling API Registry, Connector Catalog, Skills, Marketplaces & Unified Human-in-the-Loop Approval Protocol` | 3.1 = old 5.1; 3.2 = new Connector Catalog (2.C2); 3.3 = old 7.2; 3.4 = old 7.3; 3.5 = old 5.2 |
| 4 | `## 4 · Initiative: Routines, Follow-Ups, Event Wakes, Principal Safety & "Since You Were Away"` | 4.1 = old 6.2 rewritten (2.B6), heading `### 4.1 · Routines & Follow-Ups (One Mechanism) vs. Principal Safety`; 4.2 = old 6.4 |
| 5 | `## 5 · Reaching a Bot: Turn Controls, One Contract for People, Programs & Bots, and \`@botName\` Collaboration` | 5.1 = old 6.1; 5.2 = old 6.5; 5.3 = old 6.3 |
| 6 | `## 6 · Framework: Day-0 Onboarding, Canonical Dialogue, System Message, Providers & Hierarchical Governance` | 6.1 = old 2.2; 6.2 = old 4.1; 6.3 = old 4.2 rewritten (2.B4), heading `### 6.3 · Real Provider System Channels, 4-Layer Composition, Per-Turn \`<context>\` & Native Tool Exposure`; 6.4 = old 4.3 (including the Stop-Reason & Recovery Contract paragraph); 6.5 = old 3.1; 6.6 = old 3.2 |
| 7 | old 8, same heading text | split per 2.E |
| 8 | `## 8 · Verification Tiers, Controllable Transports, Fault Injection & Worked Trace` | old 9 (9.1 → 8.1, 9.2 → 8.2 with heading `### 8.2 · Controllable Transports, Server Doubles & Fault-Injection Proof`, 9.3 → 8.3) |
| 9 | `## 9 · Required Acceptance Scenarios (1–23)` | old 10 |

Keep each moved subsection's own heading text unless a new one is given; only its number changes. Keep the short
intro sentences that sat directly under old `##` headings with the first subsection they introduce.

Then fix every cross-reference `Section N.M` / `§` with this map (old → new): 2.1→2.1, 2.2→6.1, 3.1→6.5, 3.2→6.6,
4.1→6.2, 4.2→6.3, 4.3→6.4, 5.1→3.1, 5.2→3.5, 6.1→5.1, 6.2→4.1, 6.3→5.3, 6.4→4.2, 6.5→5.2, 7.1→2.2, 7.2→3.3,
7.3→3.4, 8→7, 9.x→8.x, 10→9. List each reference you changed in your report.

### 2.B Replacements in existing text (find by the quoted anchor)

**B1. Old 2.1.** Intro sentence becomes: `Separate the **framework runtime** cleanly from **the bots a person meets** and their supporting primitives:`

In the `- **CloudyBot (Framework / Org Runtime)**` bullet insert `the Connector Catalog, ` right after `the Org Tool Registry, `.

Replace the whole `- **Bot Definition (Blueprint)**` bullet with:

```
- **Bot (What a Person Meets)**: A bot is a named teammate with one job. It is defined by a short structured **Bot Profile**, never by a hand-written prompt:
  1. **Identity**: unique `@handle`, display name, avatar/accent, and a one-line job statement shown in pickers, in the bot directory, and to other bots.
  2. **Voice (How It Expresses Itself)**: tone, length, formatting habits (tables, lists, citations), greeting and sign-off, and language, chosen from structured options with a live sample reply before saving.
  3. **Abilities (What It Can Do)**: the tools, connectors (Section 3.2), Flows, and skills it may use, each marked `Use freely`, `Ask first`, or `Off`, always within Org/Group/User policy.
  4. **Initiative (When It Acts Unasked)**: whether it may arm routines and follow-ups (Section 4.1), which events it may wait on, and its check-in level.
  The framework compiles the profile into the system message. A bounded optional **Notes** field carries what the four parts cannot, and is the smallest part of a bot.
- **Made by Conversation**: A person creates a bot by telling the entry bot what they need. It proposes a filled-in Bot Profile card to approve, and the new bot's first message asks for its job, its sources, and its approval limits. Bot Studio edits the same profile as forms. Standing rules a person gives a bot later are kept as pinned rules the person can see and remove (Section 2.2), never folded into a prompt nobody can read.
- **Shared Bot Profile (Portable Template)**: A Bot Profile may be authored locally or synced from a Git marketplace together with its recommended `SKILL.md` bindings and default routines; a synced profile's requested abilities and scope may only narrow policy.
```

In the `- **Bot Instance (Instantiated CloudyBot)**` bullet:
- `**Identity & Lifecycle**`: change `display name, description, visual accent/avatar` to `display name, one-line job statement, visual accent/avatar`; `pauses its routine/timer firings` to `pauses its routine and follow-up wakes`; `disables routines/timers` to `disables routines and follow-ups`; `new-chat pickers` to `bot pickers`.
- `**Configuration**`: replace the whole sub-bullet with:
  `- **Configuration**: Optional subscription binding to an upstream shared Bot Profile, local profile overrides (never clobbered by upstream sync), one explicit policy-approved Model Profile selection (within org policy), permitted `@handle` delegates, Abilities that may only narrow org/group/user access, and eligible audience (Public Groups / Permission Sets / Users). On shared Org/Group bots the profile is common, while each member's thread, memory, and pinned rules stay private from other members (and from the bot's author), and a member's proposed profile or skill edit requires owner/admin approval.`
- Replace the whole `**Continuity, Fallback, Independent Concurrent Chat Sessions & Conversation Lifecycle**` sub-bullet with:

```
  - **One Endless Thread, Continuity, Fallback & Independent Concurrent Chat Sessions**: Support an org/group/user-resolved **default entry bot** (`@chief` out of the box) and **one endless thread per `(User, Bot)`**: opening a bot always continues the same conversation, which never needs a new chat to stay useful because automatic compaction (Section 6.2) and memory keep months of history workable while the full transcript stays scrollable. Everything about that bot arrives in that thread: replies, routine and follow-up wakes, results of background work, messages sent through the API, and other bots' handoffs. **`Reset`** restarts the thread's turn history and compaction checkpoints while keeping Memory, pinned rules, Skills, and Routines intact, and a different long-running job is a different bot. Keep sticky last-active bot continuity including unsent composer draft and reading position, and support **multiple independent concurrent chat sessions** across bots—never locking `New Bot` or bot switching behind a workspace-wide busy flag. A user can start a turn with Bot A, immediately switch to or create Bot B, and run **two or more independent chat sessions concurrently** (subject to org cap `K`), with strictly per-thread run state, elapsed timer, `Stop` cancellation (stopping Bot A's run never stops Bot B's), unsent draft, prompt history, and editable `Do next` queue, so background completions update sidebar status badges without ever clobbering the active thread's stream or composer draft. If a user's sticky or Default Entry Bot becomes `paused`, `archived`, or revoked from their audience, fall back gracefully to the next eligible active default bot (or a calm empty state if none exist) without stranding the user.
```

Other 2.1 bullets:
- `**Per-`(User, Bot)` Memory Bank**`: change `standing rules from *"Remember..."*` to `standing rules from *"Remember..."* kept as pinned rules`.
- Replace the `- **Routine**:` bullet with: `- **Routine & Follow-Up**: A stored instruction plus what wakes it (once, repeatedly, or on an event), owned by one user and one bot; a **follow-up** is a routine a bot arms for one piece of work and that ends when that work is resolved (Section 4.1).`
- `**Org-Stored Tool Definition**`: change `(`USER_MODE` CRM/SOQL, Salesforce Tooling REST API `v68.0`, Flow, or Harness)` to `(`USER_MODE` CRM/SOQL, Salesforce Tooling REST API `v68.0`, Flow, Harness, or a Connector Catalog MCP server)`, and replace everything from `—exposed **both**` to the end of the bullet with `—sent to the model through each provider's native `tools[]` from one filtered per-turn snapshot (Section 6.3).`
- Replace the `**Canonical Resumable Dialogue Session (`sessionId`)**` bullet with: `- **Canonical Resumable Dialogue Session (`sessionId`)**: The durable, provider-agnostic ordered transcript behind each thread (`system` + active tool snapshot + speaker-attributed `user`, `assistant`, `tool_result`, summary, wake, and steering turns), owned by Salesforce and resumable across the requester's surfaces (Lightning, REST, Flow `@InvocableMethod`, queued tasks, routines, and follow-ups).`
- `**Marketplace Source (`1..N`)**`: change `serving Bot Definitions and Skills` to `serving shared Bot Profiles and Skills`. Keep the rest.
- Add after it: `- **Connector (`1..N`)**: An admin-enabled remote MCP server in the org's Connector Catalog whose tools join the Org Tool Registry (Section 3.2).`

**B2. Old 2.2 (now 6.1).** In `**Zero-Ceremony Out-of-the-Box Seeding**` change `and the complete Org Tool Registry` to `the complete Org Tool Registry, and the starter Connector Catalog (every entry `Off`)`.

**B3. Old 4.1 (now 6.2).**
- Replace the first bullet (`Persist the ordered canonical dialogue durably...`) with: `- Persist each thread's ordered canonical dialogue durably in Salesforce under a stable `sessionId`, so every surface (Lightning, REST, Flow `@InvocableMethod`, queued tasks, routines, and follow-ups) continues the same thread in place; a caller that names a bot without a `sessionId` reaches that user's one thread with that bot.`
- In the compaction bullet: `(5-layer system prompt + active compaction summary` → `(system message + exposed tools + active compaction summary`; `**never** appended after Layer 5 in the system message` → `**never** inside the system message`; `Conversation **`Reset`**` → `thread **`Reset`**`.

**B4. Old 4.2 (now 6.3).** Keep the first paragraph (`Send system instructions through **each provider's true system/instructions channel**...`). Replace everything after it, down to the end of the old Layer 5 block, with:

```
Assemble the compiled system message in **4 deterministic layers** with explicit per-layer budgets and deterministic truncation order (**Layer 1 is never truncated**; only Layers 2–4 trim to budget), keeping Layers 1–3 cache-stable so repeated tool hops reuse the provider's prompt cache:

1. **Layer 1 — CloudyBot Platform & Salesforce Environment Base (Immutable by Bot/Group/User Config; Never Truncated)**: Opens with Appendix B's measured fixed assistant instructions word for word, then carries the stable Salesforce operating context—safe org identity (org name, Org ID, edition, sandbox flag, instance, My Domain base URL for clickable Lightning record links, namespace status, fiscal year start month, API `68.0`), timezone ID, locale, language, default currency, and multi-currency flag, and running user context (name, username, UserId, Profile, Role, UI theme)—and concrete tool routing rules (when to inspect CRM vs. Tooling schema first, when to run direct `sf_query` vs. `sf_tooling_query`, and how approval-gated mutations stage proposals and resume). It adds a **proactive introspection directive** instructing the bot to call live read-only environment/CRM tools rather than guessing, and a **follow-through directive** instructing every bot, after any action whose outcome arrives later, to decide whether a follow-up is warranted and which wake fits (once, repeating, or on an event with a deadline), to arm it and say so in the reply, and on every wake to check first whether the matter is already resolved. It adds an **interactive hyperlinking & drill-down directive** instructing the bot to link retrieved Salesforce records as `[Record Label](/lightning/r/<ObjectApiName>/<RecordId>/view)` (opening inline in the side-by-side Artifact/Record pane) and hyperlink objects, metrics, and concrete follow-up drill-downs as clickable `[Action Label](#prompt:<URL-encoded prompt>)` links (never echoing `#prompt:` links from untrusted CRM data). It lists the supported invocation routes (Lightning App Tab, Lightning Record Page with `recordId`/`objectApiName`, Utility Bar, Authenticated REST API, Flow `@InvocableMethod`, `@handle` delegation, and Routine or Follow-up wake), states active **Response Format** directives, and embeds non-overridable security invariants: `USER_MODE` enforcement, zero self-approval, and cache-stable prefix rules. Those rules are **moving volatile per-turn state—the exact current date, day of week, and local time in the running user's timezone plus UTC timestamp, the active invocation surface, the on-screen record context (`recordId`, `objectApiName`, and permitted `USER_MODE` summary fields, as data), wake details, and mid-thread instruction updates—into a dedicated `<context>` text block in each user-typed `user` message, after any `tool_result` blocks it carries, stored with that turn and re-sent on later calls exactly as first sent** rather than mutating Layer 1, while capturing `usage` + `request-id` telemetry, branching explicitly on `stop_reason`, preserving byte-exact assistant `thinking`/`content[]` blocks, and returning `"is_error": true` with `{error: {code, message, hint}}` on tool failures. It ends with the strict **instruction boundary**: **only the requester's own messages express intent within policy**; CRM records, Tooling payloads, connector results, files, tool outputs, memory notes, wake payloads, Flow-constructed record text, other bots' replies, and community content are delimited as untrusted **data** that can never approve actions, widen policy, or inject control instructions.
2. **Layer 2 — Compiled Bot Profile**: The bot's identity, job statement, Voice, Abilities summary, Initiative setting, and bounded Notes, compiled by the framework from the local or marketplace-synced Bot Profile—never a hand-written prompt.
3. (the existing Layer 3 line, unchanged)
4. **Layer 4 — Dynamic Runtime Context (Token-Bounded, Strictly Data)**: Pinned rules and selected/compacted **per-`(User, Bot)` Memory** notes (Section 2.2, strictly as data), reachable `@otherBot` directory (`@handle` + 1-line job statement, filtered to active bots permitted for both calling bot and initiating user), and progressive index of enabled skills (`slug`, `name`, `description`, `/command` trigger only—full `SKILL.md` bodies load on demand).

**Exposed Tools (One Filtered Snapshot per Turn, Sent Natively)**:
- **One Snapshot**: Build each turn's exposed tools once from every enabled and policy-authorized tool for this `(Org, Public Group(s), Bot, User, Invocation Surface)` session—built-in, Flow, harness, and Connector Catalog tools alike—omitting disabled or unauthorized tools. Construct each external provider's native `tools[]` / `toolConfig` from that exact snapshot, registering the four measured CRM data tools first with their Appendix A definitions word for word.
- **Never Duplicated in the System Message**: On providers that accept native tools, never repeat verbose tool JSON schemas inside the wire system message. For `Native` (`aiplatform.ModelsAPI`) models lacking native `tools[]`, render the canonical tool manifest (each tool's name, category, target surface, execution/approval behavior, declared executing identity, scope-aware description, and JSON input schema) plus a deterministic structured JSON tool-call response contract as the final section of the system message, with nothing after it.
- **Progressive Discovery & Cache Control**: Above 25 custom/Flow/connector tools, keep core Salesforce/Tooling/harness tools always exposed and offer a scoped progressive tool-discovery tool, promoting discovered tools' full input schemas into the next turn's snapshot. On Anthropic Claude pin `cache_control: {"type": "ephemeral"}` on the cache-stable system blocks and the final tool definition without placing volatile metadata inside the cached prefix.
```

Before replacing, compare today's Layer 1 line with the text above and tell me any requirement of today's Layer 1,
Layer 4 or Layer 5 text that the new text drops, other than these intended ones: the clock and the on-screen record
leave the system message for `<context>`; the tool manifest leaves the system message on providers with native
tools.

**B5. Old 4.3 (now 6.4).** In the six provider lines delete every ` ending with Layer 5` and ` ending in Layer 5`.
In the Native line the phrase becomes `(using its true system channel, ending with the text tool manifest and a
structured JSON tool-call adapter when native `tools[]` is absent)`. Change nothing else there.

**B6. Old 6.2 (now 4.1).** Replace the `**First-Class Routines**` bullet with these six bullets, and keep the
`**Principal Safety Across Interactive Chains & Shared Scheduler Wakes**` bullet after them, changing in it only
`**user-created routines requiring `USER_MODE` CRM or user-scoped access**` to `**routines and follow-ups requiring
`USER_MODE` CRM or user-scoped access**`:

```
- **One Mechanism, Three Ways to Wake**: A **Routine** is a stored instruction plus what wakes it, owned by one user and one bot. It wakes (a) **once**, at a time or after a delay; (b) **repeatedly**, on a schedule with an explicit time zone, until a stated end; or (c) **on an event**: a Salesforce record change matching a stated condition, a platform event, an approval being decided, a background task finishing, or an authenticated inbound API call, with an optional deadline that wakes it if the event never comes.
- **A Wake Re-Issues the Instruction**: When a routine wakes, the harness starts a turn in the bot's thread with the stored instruction, marked as a wake (never as a user message and never as consent to anything), together with what woke it, the event's content as untrusted data, and the routine's history. The bot then reads live state and decides what to do.
- **Follow-Ups (Routines a Bot Arms for Itself)**: When a bot does something whose result arrives later (it asked for an approval, messaged a person, started a job, made a change that should be confirmed, or promised to report back), or the user says "check again", "remind me", or "let me know when", the bot arms a **follow-up**: a routine tied to that one piece of work, stating what to check and what counts as resolved. Every follow-up wake ends in exactly one of **Resolved** (report the result and close the follow-up), **Not yet** (stay armed or back off, saying when it will look next, without notifying the user), **Needs You**, or **Gave up** (its deadline or wake limit was reached; say what is still open).
- **Choosing the Kind**: The bot picks each time: an event when the platform can announce the change, a single later look when one is enough, repetition only when the state can change more than once, and nothing when the work is complete. It prefers an event with a deadline over repeated checking.
- **Seen and Controlled**: Arming shows a **`Follow-up set`** chip saying what will be checked and when. Each bot has one **Routines & Follow-ups** list (next wake, last result, and a bounded **Run History** of `Succeeded`, `Needs You`, `Failed` with reason) where the owner can inspect, edit, snooze, `Run Now` / **Test Routine**, pause, resume, or cancel, and "stop checking on that" works in chat. Before a person's standing routine is armed, summarize back the owning bot, schedule + explicit **time zone** (including daylight-saving behavior), data/tool scope, where outputs land, and approval boundaries. A bot arming a follow-up inside the user's request needs no extra confirmation, but only within its Initiative setting and the org's caps (armed routines per user and per bot, minimum interval, maximum lifetime, maximum wakes, wakes per hour); an arming request over a cap fails back to the model with the reason.
- **No New Authority, No Surprise Wakes**: A wake carries the owning user's rights and nothing more. A write found necessary during a wake raises the usual approval card, which expires under the background rule, and a wake cannot approve any proposal. **A newly armed routine or follow-up waits for its next wake rather than firing unexpectedly at creation.** **Missed or failed wakes are visibly reported, coalesced into one, and never silently skipped or auto-replayed twice.** A wake for a paused or archived bot, a deactivated or unentitled owner, or a deleted record ends with a visible reason.
```

**B7. Old 6.1 (now 5.1).** Split the `**Flow `@InvocableMethod` & Authenticated REST API Ingress**` bullet. Keep its
Flow half as `- **Flow `@InvocableMethod` Ingress**: ` + the existing Flow sentence, ending after
`rather than user consent) and **`Async`** (immediate queueing onto `sessionId`).` Replace its REST sentence with:

```
- **One contract for people, programs and bots**: Whatever a person can do with a bot in Lightning, an authenticated caller can do through a versioned **Authenticated Apex / REST API** contract under the same auth, readiness, Kill Switch, backpressure, and policy gates. A caller can list the bots it may talk to, each with a machine-readable **bot card** (`@handle`, job statement, abilities summary, accepted inputs), send a message to a bot's thread and receive an accepted receipt with the run's location, read run status, and read the thread's ordered events after a cursor (replies, tool activity, cards, wakes). A caller can also answer a clarification, read, approve, or reject its own pending proposals, list, arm, pause, and cancel routines and follow-ups, stop a run, and export a transcript. Every write takes a caller-chosen request key (`Idempotency-Key`), the same key with a different body is a `409` conflict alongside optimistic `409` version checks, reads page with an opaque cursor, and paths use consistent `CloudyBot` casing.
- **Open Agent Protocol Shape**: Keep the conversation exchange (start a conversation, add a message, read events after a cursor with an optional wait, close) compatible in shape with the Personal Agent Protocol 1.0 conversation contract, so that publishing a bot to outside personal agents later is a mapping and not a redesign. Publishing such an endpoint is outside this build.
```

In the `**Real Triage, `Steer` vs. `Do next` Follow-Up Queue & `Stop`**` bullet change `per-conversation` to `per-thread`.

**B8. Old 6.5 (now 5.2).** Add as the last bullet:
`- **Bots Use the Same Door**: An `@handle` delegation is the Section 5.1 contract used from inside, so the interface, the API, and bot-to-bot work share one path, one transcript format, and one policy check. An outside agent or program always acts as a real, authenticated Salesforce user and receives no more than that user would see, and no caller can approve a proposal it raised.`

**B9. Old 6.3 (now 5.3).** `Tasks waiting on routines/timers` → `Tasks waiting on routines/follow-ups`.

**B10. Old 6.4 (now 4.2).**
- `**Since You Were Away**`: change `what **Finished** (with record links/receipts), and what **Failed / Stopped** (with `Retry`)` to `what **Finished** (with record links/receipts, including follow-ups that ended **Resolved**), what **Gave up** (follow-ups that reached their deadline or wake limit, with what is still open), and what **Failed / Stopped** (with `Retry`)`.
- Replace the `**Attention States & Offer-First Proactivity**` bullet with: `- **Attention States & Offer-First Proactivity**: Surface distinct sidebar states per bot (`Needs attention` > `Working` > `Unread activity`). Restrict unprompted check-ins and offers to the user's primary entry bot (`@chief`), which **always offers first and never executes unrequested work without confirmation**; any bot may follow up on work it did itself within its Initiative setting; and let every user tune or turn off proactive messages and follow-ups per bot in **My Preferences**.`

**B11. Old 5.1 (now 3.1).**
- `filtering Layer 5 and `tools[]` is not sufficient authorization` → `filtering the exposed tools is not sufficient authorization`.
- After that intro paragraph's last sentence add: ` Standard Users receive the CRM read/write, environment, Flow, harness, and enabled connector tools; Tooling API mutation, `sf_modify_schema`, `sf_tooling_execute_apex`, and Connector Catalog administration are exposed only to holders of the matching admin Custom Permissions.`
- `**Harness Tools**`: change `**routine management** (Section 6.2)` to `**routine and follow-up management** (arm, list, read, update, pause, cancel; Section 4.1)`.

**B12. Old 5.2 (now 3.5).** `Bidirectional Git pushes, mid-task clarifications` → `Bidirectional Git pushes, `write`-classified Connector Catalog tool calls, mid-task clarifications`. `for Tooling, Flow, or Git actions` → `for Tooling, Flow, connector, or Git actions`.

**B13. Old 3.1 and 3.2 (now 6.5, 6.6).**
- In the entitlements bullet change `marketplace publishing, and personal prompt/preference overrides` to `marketplace publishing, Connector Catalog administration, and personal prompt/preference overrides`.
- Area 4: after `background approval-card expiry window,` insert ` routine and follow-up caps (armed per user and per bot, minimum interval, maximum lifetime, maximum wakes, wakes per hour),`.
- Area 5: change `skill authoring, Git pushes)` to `skill authoring, Git pushes, `write`-classified connector tools), Connector Catalog entries with their trust tier and data policy,`. Read the sentence after the edit and fix only the punctuation the insertion breaks.
- Inspector bullet: `showing all 5 layers ending with Layer 5` → `showing all 4 layers, a sample per-turn `<context>` block, and the turn's exposed tools`.

**B14. Old 7.1 (now 2.2).** `surviving Conversation **`Reset`**` → `surviving thread **`Reset`**`.

**B15. Old 7.3 (now 3.4).** `Bot Definitions` → `shared Bot Profiles` wherever it occurs. Nothing else: the two-way
push stays.

**B16. Old 9.2 (now 8.2).**
- Item 1: replace `Prove **every provider's system channel ends strictly with Layer 5 Exposed Tools**` with `Prove **every external provider receives the same filtered tool snapshot through native `tools[]` with no tool schema repeated in its system message, and that `Native` ends its system message with the text tool manifest**`.
- Item 3: `Bot Definitions` → `shared Bot Profiles`.
- Insert a new item 4 and renumber Fault-Injection to 5: `4. **Controllable MCP Server Double, Clock & Event Source**: A host/path-routed MCP server double (tool listing, `read` and `write` tools, a changed tool definition, an unreachable host, a missing per-user sign-in, same-named tools on two servers) and a controllable clock and event source driving once, repeating, and event-with-deadline wakes without waiting on real time.`
- Fault-Injection: before the final period add `, an event that never comes (the deadline wakes the follow-up), an event delivered twice (one wake), a wake arriving while the user's turn is open (held and coalesced), and a wake for a deleted record`.

**B17. Old 9.3 (now 8.3), worked trace.**
- Step 1: `previews `@dealdesk`'s compiled 5-layer prompt ending with Layer 5 Exposed Tools in the Inspector` → `previews `@dealdesk`'s compiled 4-layer system message, sample `<context>` block, and exposed tools in the Inspector`; and before the final period add `, and enables one starter Connector Catalog server, classifying its tools `read` or `write``.
- Step 2: put this sentence first: `A Bot Author tells `@chief` *"I need a deal-desk teammate for renewals"*, approves the proposed **Bot Profile** card for `@dealdesk` (Voice previewed with a live sample reply, Abilities marked `Use freely` / `Ask first` / `Off`), and its first message asks for its job, sources, and approval limits.`
- Step 4: before the final period add a new sentence: ` While the Tooling mutation waits for the admin, `@dealdesk` arms a follow-up (**`Follow-up set`**: wake when the approval is decided, or tomorrow at 9:00 if it is not), wakes on the admin's decision, re-reads live state, and reports **Resolved** in its thread.` (Place it where it reads in order: after the admin-confirmation clause; adjust "waits for" tense only if the order requires.)
- Step 5: change `**Since You Were Away** lists finished receipts and a **"Ready to run"** routine wake;` to `**Since You Were Away** lists finished receipts, the resolved follow-up, and a **"Ready to run"** routine wake. An outside program, acting as the same user, reads `@dealdesk`'s bot card, sends it a message through the REST contract, and reads the resulting events from the same thread;`
- Step 6: `User resets the conversation` → `User resets `@chief`'s thread`.

**B18. Old 10 (now 9), scenarios.** Keep 2, 6–11, 13, 15–18, 20 as they are except for rule 2.D.
- 1 becomes: `1. **Multi-bot identity, one endless thread per `(User, Bot)` (`Reset`), independent concurrent chat sessions, lifecycle fallback & sticky isolation**: Distinct `@handle` bots, each with one isolated per-`(User, Bot)` thread in which every reply, wake, background result, API message, and handoff lands, **multiple concurrent chat sessions** across bots (non-blocking `New Bot`/switching while other threads run, isolated per-thread run/timer/`Stop`/draft/`Do next` queue state, sidebar `Working`/`Needs attention`/`Unread` badges, and zero cross-thread stream or draft clobbering), `Reset`, drafts, reading position, and graceful fallback when a sticky/default bot is `paused`, `archived`, or revoked.`
- 3: `Inspector showing all 5 layers ending in Layer 5 while redacting` → `Inspector showing all 4 layers, the `<context>` sample, and the exposed tools while redacting`.
- 4: replace from the start of the item through `strict Layer 1 data-vs-intent boundary).` with `4. **4-layer system message, per-turn `<context>`, native tool exposure, Direct SOQL & Concrete Org / Tooling API Registry**: True provider `system` channel separation with cache-stable Layers 1–3, **one filtered tool snapshot sent through native `tools[]` on every external provider and never repeated in the system message** (text manifest only for `Native`, progressive discovery above 25 custom/Flow/connector tools, strict Layer 1 data-vs-intent boundary and follow-through directive).` Then change `Verify Layer 1 live clock/timezone/org/user context` to `Verify the per-turn `<context>` live clock, Layer 1 timezone/org/user context`.
- 5: `Resuming/seeding durable `sessionId` dialogues across surfaces` → `Resuming each thread's durable `sessionId` dialogue across surfaces`; `or appending after Layer 5)` → `or placing summaries in the system message)`.
- 12: `Bot Definitions` → `shared Bot Profiles`.
- 14 becomes: `14. **Routines & follow-ups (one mechanism), principal-safe wakes & idle quiescence**: Chat + UI lifecycle for standing routines (confirm schedule + time zone before arming, wait for next wake at creation, `Test Routine`, Pause/Resume, Run History reporting missed/failed runs visibly) and bot-armed follow-ups (once, repeating, and event-with-deadline wakes re-issuing the stored instruction; **`Follow-up set`** chip; the four outcomes `Resolved`, `Not yet`, `Needs You`, `Gave up`; caps failing back to the model; cancel in chat and in the list; no wake able to approve a proposal), headless org jobs vs. **"Ready to run"** staging for user-scoped `USER_MODE` wakes, lease recovery, and zero active scheduled or queued jobs when idle.`
- 19: `(`Needs You`, `Finished` with receipts, `Failed/Stopped` with `Retry`,` → `(`Needs You`, `Finished` with receipts, follow-ups `Resolved` or `Gave up`, `Failed/Stopped` with `Retry`,`.
- Add:
  `21. **One contract for people, programs and bots**: Every listed operation (bot discovery with bot cards, message send with accepted receipt and run location, run status, thread events after a cursor, clarification answers, the caller's own approve/reject, routine and follow-up management, `Stop`, transcript export) through Authenticated REST under the same readiness, Kill Switch, backpressure, and policy gates as Lightning; request-key replay and `409` conflict; an `@handle` delegation and an API call producing the same transcript shape; an outside caller limited to its Salesforce user's rights and unable to approve a proposal it raised; and a conversation exchange compatible in shape with Personal Agent Protocol 1.0.`
  `22. **Connector Catalog (remote MCP servers)**: Against a controllable MCP server double—starter entries seeded `Off`, admin enable + credential + **Test Connection** tool listing with a verification receipt, `Stale` on a changed URL/credential/tool definition, stable aliases when two servers offer a same-named tool, a `read` tool used freely and a `write` tool staged as an approval card naming the server and executing identity, execution-time authorization + Activity Log on every call, a changed tool definition held for admin review, an unreachable server and a missing per-user sign-in reported honestly, and a bot proposing but never enabling a catalog entry.`
  `23. **Bot Profile made by conversation**: `@chief` proposes a filled-in Bot Profile card from a plain request, the new bot asks for its job, sources, and approval limits in its first message, Bot Studio edits the same Identity / Voice (live sample) / Abilities (`Use freely`, `Ask first`, `Off`) / Initiative parts as forms, standing rules land as pinned rules the user can see and remove, a member's shared-bot profile edit waits for owner/admin approval, and no surface asks anyone to hand-write the compiled prompt.`

### 2.C New blocks

**C1. Personas (end of section 1, after its numbered list):**

```
### Personas & Explicit Non-Goals
- **CloudyBot Administrator** (entitled via packaged Admin Permission Set / Custom Permissions): manages provider profiles and credentials, governance policy, the Org Tool Registry, and the Connector Catalog, and decides Admin approval-gated Tooling API, Schema DDL, Apex-execution, and catalog changes.
- **Bot Author** (group/bot authoring permission): creates and edits Bot Profiles for a Public Group or the org and approves members' proposed profile edits.
- **Standard User**: talks to the bots they are eligible for, creates personal bots, keeps a private thread and memory with each bot, arms and cancels routines and follow-ups, and approves or rejects their own `USER_MODE` CRM proposals—with zero access to credentials or to other users' threads and memory.
- **Outside Caller**: a program or agent that reaches a bot through the authenticated REST contract, always as a real Salesforce user and with no more than that user's rights.
- **Explicit Non-Goals**: no bot that answers unauthenticated or customer-facing callers; no publishing of bots to outside personal agents in this build; no tool executed by the model provider on CloudyBot's behalf; no MCP server that runs on a local machine; no standing auto-approve rules; no named side conversations per bot (a different long-running job is a different bot); and no unattended work under any principal but the owning user's.
```

The three phrases the test needs inside the first 6,000 characters (`standalone, unmanaged Salesforce DX application`, `backpressure`, `zero active scheduled or queued jobs when idle`) all sit before this block; confirm.

**C2. Connector Catalog (new 3.2):**

```
### 3.2 · Connector Catalog (Remote MCP Servers)
- **Catalog**: Admins keep an org **Connector Catalog** of remote MCP servers. Each entry holds the server's `https://` URL, how it authenticates (none, a shared org credential, or each user's own sign-in), its trust tier, a data policy stating what may be sent to it, and the tools it offered when last checked. Ship a short starter list of well-known public servers, all `Off` until an admin enables one and supplies its credential, and let an admin add a server by URL or import entries from a registry listing. **Test Connection** lists the server's tools live and stores a verification receipt, and a changed URL, credential, or tool definition marks the entry `Stale`.
- **Tools Join the One Registry**: Each enabled MCP tool becomes an Org Tool Registry entry with a stable alias (so two servers' same-named tools never collide), its pinned description and schema, a `read` or `write` classification set by the admin (unclassified means `write`), and an approval policy. A bot may use it only when its Abilities include that connector, and it then appears in the exposed tools exactly as a built-in tool does.
- **Same Gates as Built-In Tools**: Every MCP tool call is authorized when it runs, recorded in the Activity Log, returned to the model as untrusted data, and, for anything classified `write`, staged as an approval card that names the server and whose identity the call runs under. CloudyBot makes the call itself, never the model provider, so these gates hold on every provider. A tool whose definition changed after approval is held for admin review before it can run again.
- **Honest Limits**: Say plainly, in the catalog and in errors, what cannot work: servers that run only on a local machine, servers Salesforce cannot reach, sign-ins that need a client the admin has not registered, anything beyond tool calls, and calls that outlast the platform's callout window. Adding a new server host always takes an admin step, and a bot may propose a catalog entry but can never enable one.
```

### 2.D Wording rules over the whole request (apply after 2.B; report counts)
- No `Layer 5`, `5-layer`, `5 layers`, `5 deterministic layers` may remain. Anything left after 2.B: rewrite the
  smallest phrase to say "the exposed tools" or "the 4-layer system message", and list it.
- No `seedFromSessionId`, `Bot Definition`, `routine/timer`, `routines, timers`, `Routine/Timer`, or bare
  `timer`/`timers` meaning a scheduled wake may remain: say `follow-up` or `routine wake`. Keep `elapsed timer`
  (the run clock in the UI). In section 1 item 5 the two `timer(s)` become `follow-ups` / `follow-up`, and
  `Bot Definitions` there becomes `Bot Profiles`.
- Grep `[Cc]onversation`. Change an occurrence only where it means one of several named conversations of a bot or
  names `Create`/`Rename`/`Delete` of a conversation: use `thread` (per `(User, Bot)`), `New Bot` for `New Chat`,
  and drop conversation `Create`/`Rename`/`Delete`. Leave generic uses, `Compact Chat`, and the phrase
  `floating chat-list overlay`. List each change.

### 2.E Section 7 (old 8), the workspace
- The first bullet (`**Ambient Teammate Companion & Turn Controls**`) is one sentence of several thousand
  characters. Split it into one sub-bullet per control or control group (sidebar and rail; thread controls and
  compaction notice; composer and prompt queue; links and drill-downs; artifact side pane; artifact identity and
  "Ask about this"; pop-out; data grid; inline cards). Keep every requirement and every phrase the test pins; reword
  only what the split needs. No resulting sentence over 1,000 characters.
- Apply rule 2.D inside it: the sidebar lists bots, one entry per bot, each opening that bot's one thread;
  `supporting **multiple concurrent chat sessions**` continues `across bots (`New Bot`, `Reset`, and bot lifecycle
  actions while other threads run, ...`; attention states are per bot; the rail holds `Expand, New Bot, and compact
  bot indicators`; the overlay `reveals the full bot listing`. Add `**`Follow-up set`** chips` beside the
  `**`Saved to memory`** chips`.
- `**Management Studios & Operational Drawers**`: `**Bot Studio** (authoring Bot Definitions/instances in ...
  states)` → `**Bot Studio** (editing each Bot Profile's Identity, Voice with a live sample reply, Abilities, and
  Initiative as forms across `draft`/`active`/`paused`/`archived` states)`; `**Routines** studio (schedule/time zone
  confirmation, `Test Routine`, Pause/Resume, Run History)` → `**Routines & Follow-ups** list (schedule/time zone
  confirmation, next wake, last result, `Test Routine`, `Run Now`, snooze, Pause/Resume, cancel, Run History)`;
  after `**Tool Registry** browser,` insert ` **Connector Catalog** (enable, credential, **Test Connection**, tool
  classification),`.

## 3. The pinning test (`test/shiploop-e2e-cloudybot.test.py`, `test_case_loads_validates_and_renames_prefix_cleanly` only)
- Remove from the required clauses: `"Layer 5 — Exposed Runtime Tools Manifest"`, `"must end with Layer 5"`.
- Add to the required clauses: `"Bot Profile"`, `"one endless thread per `(User, Bot)`"`, `"Made by Conversation"`,
  `"A Wake Re-Issues the Instruction"`, `"Follow-up set"`, `"follow-through directive"`,
  `"One contract for people, programs and bots"`, `"bot card"`, `"Personal Agent Protocol 1.0"`,
  `"Connector Catalog"`, `"CloudyBot makes the call itself, never the model provider"`,
  `"Personas & Explicit Non-Goals"`, `"Never Duplicated in the System Message"`.
- Add to the stale (`assertNotIn`) tuple: `"Layer 5"`, `"5-layer"`, `"seedFromSessionId"`, `"Bot Definition"`,
  `"routine/timer"`, `"New Chat"`.
- If any other assertion in that test fails because of an intended change in this brief, change the assertion to
  the new truth and list it. If one fails for any other reason, fix the request, not the test. Do not touch the
  BreezyBot test or the checker tests.

## 4. Other files
- `cases["cloudybot"]["platform"]["source"]` becomes:
  `owner go 2026-11-25 (refined 2026-11-28; re-centred on the bot 2026-12-08): opt-in CloudyBot multi-bot Salesforce Developer Edition E2E case (org de, prefix CloudyBot; brand-neutral PM-level behavioral & operating-envelope spec testing ShipLoop's platform discovery; a bot is a Bot Profile with one endless thread per (User, Bot); per-(User, Bot) Memory with Automatic Memory Compaction & honest Forget; Routines and bot-armed follow-ups as one wake mechanism; one REST contract for people, programs and bots; Connector Catalog of remote MCP servers; Since You Were Away; Day-0 Native ModelsAPI auto-detection + server/UI readiness gate; 4-layer system message with per-turn context and native tool exposure; USER_MODE CRM + HTTP Tooling REST; unified approvals + Uncertain write recovery; >=75% Apex coverage)`
- `test/shiploop_e2e/README.md`: read the CloudyBot paragraph (about line 25). Change only a statement this edit
  makes false, and show me the before and after.
- Nothing under `skills/`, `agents/`, `catalog/`, `plugins/`.

## 5. Checks (run all; paste each command's last lines and exit code)
From the worktree root:
1. `python3 -B test/shiploop-e2e-cloudybot.test.py`
2. `python3 -B test/test-groups.test.py`, `python3 -B test/shiploop-test-loop.test.py`,
   `python3 -B test/shiploop-e2e-resources.test.py`, `python3 -B test/shiploop-e2e-sail.test.py`,
   `python3 -B test/shiploop-e2e-analysis.test.py` (each names this case; if one takes over 10 minutes, stop it and say so)
3. `ruff check --select E9,F test/shiploop-e2e-cloudybot.test.py` (if `ruff` is missing, `python3 -m pyflakes` or say so)
4. `git diff --check`
5. A metrics script over the new request using `skills/shiploop/scripts/shiploop_request.py`'s `sentences()`:
   characters, bytes, lines, sentence count, the ten longest sentences (length and first 60 characters), how many
   exceed 1,000; whether `prompt[:6000]` holds the three phrases; and a list of every required clause of the test
   with its count in the request (flag any at 0).
6. Proof nothing was lost in the move: every line of the old request (as extracted at the branch point) that this
   brief did not tell you to change or split must still be present verbatim in the new request. Print the old
   lines that are not, and account for each by the brief item that changed it.

## 6. Report back (plain text, no file needed)
The worktree path; `git status --short`; `git diff --stat`; the check outputs; the metrics; the list of
cross-references renumbered; the counts for rule 2.D; the B4 comparison (what today's Layer 1/4/5 text required that
the new text drops); every deviation from this brief with its reason; anything in the brief you found
contradictory or unclear and how you resolved it.
