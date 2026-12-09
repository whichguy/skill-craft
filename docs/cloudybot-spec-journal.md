# CloudyBot spec journal

The CloudyBot spec is the `cloudybot` case request in `test/shiploop_e2e/cases.json` (the text ShipLoop is given to
build from). Its pinning test is `test_case_loads_validates_and_renames_prefix_cleanly` in
`test/shiploop-e2e-cloudybot.test.py`. BreezyBot is the `breezybot` case in the same file.

## Round 1, 2026-12-08: does the spec need refactoring to work the way GrokBot does?

**Question (owner, 2026-12-08 about 20:00).** Does the CloudyBot spec need to be refactored? Consider BreezyBot's
definitions, but aim for "a much closer alignment to the way that GrokBot works": an endless chat; a bot made of
tools, things it can do and ways it expresses itself, instead of instructions; the same bot reachable through the
user interface and an API, so that bots can reach bots; BreezyBot's Salesforce tools; proactive behaviour with timers
and event hooks, set from a standing system-message rule, that re-issue a prompt to decide whether the matter is
solved; and a catalog of MCP servers if MCP is possible at all.

**What was read.** Both requests as they stand on local `main` at `ef6ec76c5` (the request last changed in
`f1877caa5`, 2026-12-08 19:39): CloudyBot 90,820 characters, BreezyBot 46,461. The pinning test. The commit messages
`9b5d77004`, `8ec488bab`, `a30d98131`, `81bbbf856`, `625c2da5e`, `09ad45ecc`, `08cf4433b`. Two research agents
(Opus, read-only) reported on GrokBot and on MCP from inside Salesforce: sections 2 and 5 below.

**No build, no org and no model run took part.** Everything here is reading and research.

### 1. Measured facts about the two requests (firm)

Measured with ShipLoop's own sentence splitter (`shiploop_request.sentences`):

| | CloudyBot | BreezyBot |
|---|---|---|
| Characters | 90,820 | 46,461 |
| Sentences | 265 | 125 |
| Longest sentence | 5,400 characters | 1,732 |
| Sentences over 1,000 characters | 7 | 1 |
| Case timeout | 8 hours | 4 hours |

- The CloudyBot request was 56,323 characters with a longest sentence of 640 when it was reorganised (`81bbbf856`),
  and 69,597 with a longest of 707 after `625c2da5e`. It has grown by 21,000 characters since, almost all of it
  workspace detail added to both requests on 2026-12-08, and its section 8 now opens with one 5,400-character
  sentence.
- The Salesforce tools are already the same. CloudyBot names all 14 of BreezyBot's tools (`sf_describe`, `sf_query`,
  `sf_search`, `sf_write`, `sf_get_environment`, `sf_upsert_record`, the six `sf_tooling_*` tools, `sf_modify_schema`,
  `sf_tooling_execute_apex`) and adds `sf_org_limits`, `sf_invoke_flow` and the harness tools (`08cf4433b`,
  `b4af453a3`). What CloudyBot does not have is BreezyBot's two appendices: the exact tool schemas (Appendix A) and
  the measured operating instructions (Appendix B, from `docs/sf-tooling-spec.md`).
- "MCP" appears in neither request.
- "Timer" appears eight times in the CloudyBot request and is never defined. Routines are defined (section 6.2);
  timers are only named beside them.
- The request contradicts itself on the system message. Layer 1 "injects ... exact current date, day of week, and
  local time ... on every turn" and, in the same paragraph, requires "moving volatile per-turn wall-clock time ...
  into a dedicated `<context>` text block". BreezyBot settled this: a fixed system block, a per-conversation block,
  and the clock in `<context>`.
- The two requests disagree on where tool definitions go. CloudyBot requires the full tool manifest as the last layer
  of the system message on all six providers and again in the provider's `tools[]` (`a30d98131`, pinned by the
  test). BreezyBot requires the opposite: "never duplicating verbose tool JSON schemas inside the wire `system`
  prompt", with the text manifest only for the provider that has no `tools[]`. In CloudyBot the layer before the
  manifest (Layer 4: memory, the record on screen) changes from turn to turn, so on a caching provider the manifest
  after it is not served from cache.
- BreezyBot opens with personas and explicit non-goals. CloudyBot has neither.
- The spec is brand-neutral by an earlier decision (`625c2da5e`); the test refuses "Grok Bot" and "Grokbot" in the
  request. Proposed text below names no product.

### 2. What GrokBot is and does (interim: one agent's reading of the public pages, not re-read by me)

Grok Bot is a real product (beta 2026-08-11, Team Bots 2026-09-28, version 1.0 2026-11-11). Sources the agent read:
`docs.grok.com/grok-bot/` (pages `bots`, `chat-and-collaboration`, `how-grok-bot-works`,
`skills-routines-and-automations`, `routine-triggers`, `mcp`, `computer-and-apps`,
`approvals-security-and-privacy`), `grok.com/news/designing-grok-bot`, `grok.com/news/grok-bot-1-0`, and a vendor
forum thread on the missing API (`forum.cursor.com/t/.../170985`).

| Area | What the product does | Against the owner's description |
|---|---|---|
| Conversation | One chat per bot, with "working context that develops over time". Group chats of 2 to 6 bots and threads tied to one result or approval also exist. A different long-running job is meant to be a new bot. Retention and compaction are not documented. | Matches "an infinite chat". The CloudyBot request's many named conversations per bot do not. |
| What defines a bot | A name, an avatar, a title. Personal bots have no description and no settings page: the job, sources and approval limits are given in the first message, and lasting rules go to memory. Memory and routines belong to the bot. | Matches "instead of instructions". |
| Tools | Tools, skills and connected apps belong to the account and are shared by all its bots; a private skill can be switched on per bot. No voice or personality setting is documented. | "A bot is its tools and how it expresses itself" goes beyond the product: per-bot abilities and a voice are the owner's additions. |
| MCP | Users add remote servers (URL, headers, OAuth) or local command servers; a bot "can also add a server for you"; team policy can block a server; there is a plugins and MCP dashboard. | A catalog of MCP servers is parity. |
| Acting unasked | Routines are made by asking the bot, and the bot picks the trigger: a schedule or interval, an app event, an email to the bot, an inbound webhook ("the Bot receives the body with the routine's instruction"), or a watched page. Limits: 50 routines a bot, 8 triggers a routine, 5 minutes between scheduled runs, 300 runs an hour, 20 run records kept. Results land in the bot's chat. The primary bot "checks in on its own" and follows up on unfinished work; how is not documented. | "Hook up an event, then re-issue a prompt" is how routines work. A one-off timer a bot sets for itself is not documented: the owner's addition. |
| API | None. Staff said on 2026-10-12 and 2026-10-26 that there is "no official public API or SDK". Ways in from outside: webhook wakes, the bot's email address, chat apps, MCP. | The UI plus API surface is the owner's own design, not the product's (it is in this repository's Codybot brief, below). |
| Approvals | An approval card per action (allow once, always allow, deny). Cards raised by background work expire after about 30 minutes; cards from chat wait. Text from an email or page is not the user's request. | Already in the request, except "always allow" rules and the automatic review pass, both cut on purpose in `625c2da5e`. |

**"Personal agent protocol"** is the Personal Agent Protocol 1.0 ("Poppy", `personalagentprotocol.org/docs/1.0/spec`):
a discovery file, then start a conversation, add messages, read events after a cursor, close; each request carries a
caller-chosen ID and a reused ID with a different body is a conflict. It is built for a customer's personal agent
talking to a company's agent, not for a company's own bots talking to each other.

**The owner's earlier design already holds three of the four additions.** The manual Codybot brief
(`test/shiploop_e2e/manual/codybot/Codybot-design-prompt.md`) specifies five timer tools (`timer_create`,
`timer_read`, `timer_list`, `timer_update`, `timer_delete`) with one-shot and recurring schedules and the rule "a
timer ... cannot approve its own proposal"; an authenticated REST contract that carries the same operations as
Lightning; MCP servers with pinned tool definitions and per-bot discovery; and a follow-on section on the Personal
Agent Protocol. That brief is a managed-package engineering document that names platform parts. The CloudyBot
request states behaviour only and its test refuses platform recipes, so the ideas carry over and the wording does
not.

**One conflict with earlier material here.** The Grokbot-local scenario
(`docs/experiments/ratchet-pilot-20261120/scenarios/grokbot-local/REQUEST.md`) asked for "multiple saved
conversations" per bot. The product has one.

### 3. Where the request stands against the owner's description (interim)

| The owner's description | In the request today | Gap |
|---|---|---|
| An endless chat | Compaction that makes a conversation "feel infinite" (4.1), on top of many named conversations per user and bot | No single thread that is the bot. Nothing says where wakes, routine results and API messages land. |
| A bot is its tools, what it can do, how it expresses itself | A Bot Definition is "Role & Persona Instructions", skill bindings, default routines and scope ceilings (2.1); Layer 2 is its "upstream prompt" | The bot is an instruction text with settings around it. Voice and abilities are not parts a person fills in. |
| Reachable by UI and by API; bots reach bots that way | REST and Flow entry with the same gates (6.1); bot to bot only by `@handle` inside the product (6.5) | No stated API contract (read a thread, decide a card, manage follow-ups), no bot card, no outside caller. |
| BreezyBot's tools | Present (section 1) | The two appendices; the standard and admin tool sets. |
| Proactive, with timers and event hooks, from a standing rule | Routines a person sets up (6.2); unprompted offers only from the entry bot, offer first (6.4) | No follow-up the bot sets for itself, no rule in the system message, no wake that re-asks whether the matter is solved. "Timer" is undefined. |
| A catalog of MCP servers | Nothing | See section 5. |

### 4. Verdict (interim: my judgment from the reading above)

Yes, the request needs a refactor, of three kinds.

1. **Re-centre it on the bot.** Today the request is organised around the framework (governance, prompt layers,
   providers, marketplaces) and a bot is an instruction text with settings around it. Working the GrokBot way means
   a bot is a named teammate with one job, one endless thread, its own memory and routines, and no instruction field
   to write. That changes section 2.1, Layer 2, Bot Studio and the conversation model.
2. **Add four things the request does not have.** Follow-ups and event hooks a bot arms for itself, driven by a
   standing rule in the system message (the request has only routines a person sets up); a stated API contract that
   people, programs and bots all use; a connector catalog for MCP servers; and BreezyBot's two appendices.
3. **Repair what reading found.** "Timer" is used and never defined; the system message both includes and excludes
   the clock; the tool manifest rule contradicts BreezyBot's; one sentence is 5,400 characters; there are no personas
   or non-goals.

What does not need changing: the Salesforce tools (already BreezyBot's), approvals, memory, compaction, the
principal rule for unattended work, and the brand-neutral wording.

Three of the owner's points go beyond GrokBot and are additions, not parity: abilities and a voice per bot, a timer a
bot sets for itself, and the API with the Personal Agent Protocol.

### 5. MCP from inside Salesforce (interim: one agent's reading; the Salesforce pages refused automated reading)

MCP is possible. There are two ways, and they differ in who makes the call.

| | The model provider calls the MCP server | CloudyBot calls the MCP server |
|---|---|---|
| How | The provider's API takes a server URL and token with the request (Anthropic `mcp_servers`, beta; OpenAI and xAI `type: "mcp"`) and runs the tools inside its own reply | The harness lists the server's tools and makes each call itself over HTTPS |
| Providers | Three of the request's six | All six |
| Approval before a call | OpenAI only (`require_approval`). On Anthropic and xAI the tool has already run when the reply arrives | The request's own approval cards |
| Execution-time authorization, Activity Log | Not possible: the harness sees the call afterwards | Same as built-in tools |
| Admin work per server | URL, token, allowed tools | The same, plus authorizing the host for outbound calls |
| Cannot work | Local servers; servers not on the public internet; anything but tool calls | Local servers; servers Salesforce cannot reach; sign-ins that need a client nobody registered; calls longer than the platform's 120-second callout limit; streamed progress |

- The current MCP revision (2026-07-28, `modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http`)
  allows a client that sends one request and reads one reply, with no session. That is what makes the second way
  workable from a platform that cannot hold a stream open.
- The request's safety rule is "models only propose; deterministic harness gates enforce", with every tool call
  re-authorized when it runs. Only the second way keeps that rule, so the proposal below specifies it. The research
  agent recommended the first way for its lower setup cost; I did not follow that, because a tool that runs before
  anyone can refuse it breaks the request's own rule.
- A catalog is practical as an admin-kept list in the org. The official registry
  (`registry.modelcontextprotocol.io`) is in preview and says it is "not intended to be directly consumed by host
  applications", so the catalog imports entries rather than browsing it live. Public servers with HTTPS endpoints
  exist for GitHub, Notion, Linear, Atlassian and Stripe; most need OAuth.
- Not checked: whether a bot could be offered to outside MCP clients through Salesforce's own hosted MCP servers
  (reported as generally available since 2026-04-29 and free in Developer Edition). The request already requires a
  Flow entry point, which is what those servers publish. Worth one look in the org before specifying anything.

### 6. Proposed spec updates (proposed: none applied)

Draft text is written the way the request is: behaviour and operating conditions, no platform recipes, no product
names, `CloudyBot` as the prefix. Section numbers are the request's current ones.

#### U1. The bot: profile, made by conversation, one endless thread (replaces the Bot Definition and Bot Instance bullets of 2.1 and Layer 2)

> - **Bot (what a person meets)**: A bot is a named teammate with one job. It is defined by a short structured
>   **Bot Profile**, never by a hand-written prompt:
>   1. **Identity**: unique `@handle`, display name, avatar/accent, and a one-line job statement shown in pickers,
>      in the bot directory and to other bots.
>   2. **Voice (how it expresses itself)**: tone, length, formatting habits (tables, lists, citations), greeting and
>      sign-off, and language, chosen from structured options with a live sample reply before saving.
>   3. **Abilities (what it can do)**: the tools, connectors (Section 5.3), Flows and skills it may use, each marked
>      `Use freely`, `Ask first` or `Off`, always within Org/Group/User policy.
>   4. **Initiative (when it acts unasked)**: whether it may arm routines and follow-ups (Section 6.2), which events
>      it may wait on, and its check-in level.
>
>   The framework compiles the profile into the system message. A bounded optional **Notes** field carries what the
>   four parts cannot, and is the smallest part of a bot.
> - **Made by conversation**: A person creates a bot by telling the entry bot what they need. It proposes a
>   filled-in Bot Profile card to approve, and the new bot's first message asks for its job, its sources and its
>   approval limits. Bot Studio edits the same profile as forms. Standing rules a person gives a bot later are kept
>   as pinned rules the person can see and remove (Section 7.1), never folded into a prompt nobody can read.
> - **One endless thread per `(User, Bot)`**: Opening a bot always continues the same conversation. It never needs
>   a new chat to stay useful: automatic compaction (Section 4.1) and memory keep months of history workable while
>   the full transcript stays scrollable. Everything about that bot arrives there: replies, routine and follow-up
>   wakes, results of background work, messages sent through the API, and other bots' handoffs. `Reset` restarts the
>   thread's working history and keeps memory, rules and routines. A different long-running job is a different bot.
>   Several bots run at once, each in its own thread, as **multiple independent concurrent chat sessions**.
> - **Shared bots**: On an Org or Group bot the profile is common, while each member's thread, memory and pinned
>   rules stay private. A member's proposed profile edit needs owner or admin approval.

Marketplace Bot Definitions become shared Bot Profiles (same four parts). Layer 2 becomes "the compiled Bot
Profile". This removes named conversations per bot (`Create`, `Rename`, `Delete`) from CloudyBot: decision D1.

#### U2. Routines and follow-ups as one mechanism (replaces the First-Class Routines bullet of 6.2; defines "timer")

> - **One mechanism, three ways to wake**: A **Routine** is a stored instruction plus what wakes it, owned by one
>   user and one bot. It wakes (a) **once**, at a time or after a delay; (b) **repeatedly**, on a schedule with an
>   explicit time zone, until a stated end; or (c) **on an event**: a Salesforce record change matching a stated
>   condition, a platform event, an approval being decided, a background task finishing, or an authenticated inbound
>   API call, with an optional deadline that wakes it if the event never comes.
> - **A wake re-issues the instruction**: When a routine wakes, the harness starts a turn in the bot's thread with
>   the stored instruction, marked as a wake (never as a user message and never as consent to anything), together
>   with what woke it, the event's content as untrusted data, and the routine's history. The bot then reads live
>   state and decides what to do.
> - **Follow-ups (routines a bot arms for itself)**: When a bot does something whose result arrives later (it asked
>   for an approval, messaged a person, started a job, made a change that should be confirmed, or promised to report
>   back), or the user says "check again", "remind me" or "let me know when", the bot arms a **follow-up**: a
>   routine tied to that one piece of work, stating what to check and what counts as resolved. Every follow-up wake
>   ends in exactly one of **Resolved** (report the result and close the follow-up), **Not yet** (stay armed or back
>   off, saying when it will look next, without notifying the user), **Needs You**, or **Gave up** (its deadline or
>   wake limit was reached; say what is still open).
> - **Choosing the kind**: The bot picks each time: an event when the platform can announce the change, a single
>   later look when one is enough, repetition only when the state can change more than once, and nothing when the
>   work is complete. It prefers an event with a deadline over repeated checking.
> - **Seen and controlled**: Arming shows a **`Follow-up set`** chip saying what will be checked and when. Each bot
>   has one **Routines & Follow-ups** list (next wake, last result, bounded Run History) where the owner can edit,
>   snooze, `Run Now`, pause or cancel, and "stop checking on that" works in chat. A person setting up a standing
>   routine still confirms schedule, time zone, scope, where output lands and approval boundaries before it is armed.
>   A bot arming a follow-up inside the user's request needs no extra confirmation, but only within its Initiative
>   setting and the org's caps (armed routines per user and per bot, minimum interval, maximum lifetime, maximum
>   wakes, wakes per hour). An arming request over a cap fails back to the model with the reason.
> - **No new authority**: A wake carries the owning user's rights and nothing more. A write found necessary during a
>   wake raises the usual approval card, which expires under the background rule. A wake cannot approve any
>   proposal. Nothing fires at creation. Missed wakes are reported and coalesced into one, never replayed in a
>   burst. A wake for a paused or archived bot, a deactivated owner or a deleted record ends with a visible reason.

The Principal Safety bullet of 6.2 stays and covers follow-ups by the same words. The idle rule of 1.5 stays: zero
jobs when nothing is armed. Replace each bare "timer" in the request with "follow-up" or "routine wake".

#### U3. The standing rule in the system message (added to Layer 1)

> a **follow-through directive** instructing every bot, after any action whose outcome arrives later, to decide
> whether a follow-up is warranted and which wake fits (once, repeating, or on an event with a deadline), to arm it
> and say so in the reply, and on every wake to check first whether the matter is already resolved

In the same edit, take the live clock out of Layer 1 and leave it only in the per-turn `<context>` block, as the
paragraph's second half and BreezyBot already require.

#### U4. One contract for people, programs and bots (replaces the REST half of the ingress bullet in 6.1; one sentence added to 6.5)

> - **One contract for people, programs and bots**: Whatever a person can do with a bot in Lightning, an
>   authenticated caller can do through a versioned REST contract under the same gates. A caller can list the bots
>   it may talk to, each with a machine-readable **bot card** (`@handle`, job statement, abilities summary, accepted
>   inputs), send a message to a bot's thread and receive an accepted receipt with the run's location, read run
>   status, and read the thread's ordered events after a cursor (replies, tool activity, cards, wakes). A caller can
>   also answer a clarification, read, approve or reject its own pending proposals, list, arm, pause and cancel
>   routines and follow-ups, stop a run, and export a transcript. Every write takes a caller-chosen request key, the
>   same key with a different body is a conflict, and reads page with an opaque cursor.
> - **Bots use the same door**: An `@handle` delegation is that contract used from inside, so the interface, the API
>   and bot-to-bot work share one path, one transcript format and one policy check. An outside agent or program
>   always acts as a real, authenticated Salesforce user and receives no more than that user would see. No caller
>   can approve a proposal it raised.
> - **Open agent protocol shape**: Keep the conversation exchange (start a conversation, add a message, read events
>   after a cursor with an optional wait, close) compatible in shape with the Personal Agent Protocol 1.0
>   conversation contract, so that publishing a bot to outside personal agents later is a mapping and not a redesign.
>   Publishing such an endpoint is outside this build.

Naming the protocol and leaving publication out: decision D4.

#### U5. Connector Catalog (new section 5.3)

> ### 5.3 · Connector Catalog (Remote MCP Servers)
> - **Catalog**: Admins keep an org **Connector Catalog** of remote MCP servers. Each entry holds the server's
>   `https://` URL, how it authenticates (none, a shared org credential, or each user's own sign-in), its trust tier,
>   a data policy stating what may be sent to it, and the tools it offered when last checked. Ship a short starter
>   list of well-known public servers, all `Off` until an admin enables one and supplies its credential, and let an
>   admin add a server by URL or import entries from a registry listing. **Test Connection** lists the server's tools
>   live and stores a verification receipt. A changed URL, credential or tool definition marks the entry `Stale`.
> - **Tools join the one registry**: Each enabled MCP tool becomes an Org Tool Registry entry with a stable alias (so
>   two servers' same-named tools never collide), its pinned description and schema, a `read` or `write`
>   classification set by the admin (unclassified means `write`), and an approval policy. A bot may use it only when
>   its Abilities include that connector, and it then appears in the exposed tools exactly as a built-in tool does.
> - **Same gates as built-in tools**: Every MCP tool call is authorized when it runs, recorded in the Activity Log,
>   returned to the model as untrusted data, and, for anything classified `write`, staged as an approval card that
>   names the server and whose identity the call runs under. CloudyBot makes the call itself, never the model
>   provider, so these gates hold on every provider. A tool whose definition changed after approval is held for
>   admin review before it can run again.
> - **Honest limits**: Say plainly, in the catalog and in errors, what cannot work: servers that run only on a
>   local machine, servers Salesforce cannot reach, sign-ins that need a client the admin has not registered,
>   anything beyond tool calls, and calls that outlast the platform's callout window. Adding a new server host
>   always takes an admin step. A bot may propose a catalog entry and can never enable one.

#### U6. From BreezyBot

- Add a **Personas & Explicit Non-Goals** block after the opening paragraphs. Personas: administrator, bot author,
  standard user, outside caller. Non-goals: no bot that answers unauthenticated or customer callers; no publishing to
  outside personal agents in this build; no tool run by the model provider; no local MCP servers; no standing
  auto-approve rules (cut in `625c2da5e`, and the test refuses the old name for them); no unattended work under any principal but the owning user's.
- Add BreezyBot's **Appendix A** (the four tool schemas) and **Appendix B** (the measured operating instructions,
  placed in Layer 1), unchanged.
- State the standard-user and admin tool sets, as BreezyBot does.
- Tool manifest placement: decision D2.

#### U7. Acting unasked (6.4)

Keep unprompted check-ins on the user's entry bot, offer first. Add: any bot may follow up on work it did itself,
within its Initiative setting. "Since You Were Away" gains two groups: follow-ups resolved, and follow-ups that gave
up.

#### U8. Shape and size

- Reorder around the bot: 1 operating envelope; 2 the bot (profile, thread, memory); 3 abilities (tools, connectors,
  skills, approvals); 4 initiative (routines, follow-ups, check-ins, since you were away); 5 reaching a bot
  (interface, API, bot to bot); 6 the framework (providers, system message, governance); 7 workspace; 8
  verification; 9 scenarios; appendices.
- Split the 5,400-character sentence of section 8 into one bullet per control, and state each workspace control once
  instead of three times (section 8, 9.1 and the scenarios).
- The drafted text above is 9,500 characters, with no sentence over 700 and none of the words the test refuses
  (checked by script on 2026-12-08). Paying for it: decision D3.

#### U9. Verification

- Scenario 21, routines and follow-ups: once, repeating and event-with-deadline wakes; the four follow-up outcomes;
  caps; cancel in chat and in the list; nothing fires at creation; zero jobs when nothing is armed.
- Scenario 22, one contract: every listed operation through REST with the same gates as Lightning; bot card;
  request-key conflict; a delegation and an API call producing the same transcript shape.
- Scenario 23, connector catalog, against a controllable MCP server double: tool listing, alias collision between
  two servers, a `read` call, a `write` call staged as a card, a changed tool definition held, an unreachable
  server, a missing per-user sign-in.
- Fault injection: an event that never comes (the deadline wakes it), an event delivered twice (one wake), a wake
  while the user's turn is open (held and coalesced), a wake for a deleted record.
- Pinning test: add `Bot Profile`, `Follow-up set`, `follow-through directive`, `One contract for people, programs
  and bots`, `bot card`, `Connector Catalog`, `Personas & Explicit Non-Goals`; drop the phrases the chosen
  decisions remove.

### 7. Decisions that were the owner's (decided 2026-12-08 about 20:40, "Yes, apply"; D3 superseded, see Round 2)

| | Decision | My recommendation |
|---|---|---|
| D1 | One endless thread per user and bot, removing named conversations per bot from CloudyBot. This undoes part of `e69f423bf` (2026-12-08) for CloudyBot only; BreezyBot keeps many conversations. | Yes. It is the GrokBot model, and every wake and API message then has one place to land. |
| D2 | Tool definitions: keep the text manifest as the last layer of the system message on every provider (`a30d98131`), or send them only through each provider's `tools[]` as BreezyBot does, keeping the text manifest for the provider without `tools[]` and for the Inspector. | BreezyBot's way. Not measured for CloudyBot; the argument is the duplicate text and the lost cache. |
| D3 | What to remove so the request does not pass 100,000 characters: the two-way Git push of 7.3 (pull stays), and the Gemini and Bedrock adapters. | Remove the two-way push. Keep the adapters unless build time is the concern. |
| D4 | Personal Agent Protocol: name it and keep the API compatible in shape, with publishing to outside agents left out of this build. | Yes, as written in U4. Publishing needs a public domain and sign-in for outside users, which a Developer Edition test org does not give. |
| D5 | MCP calls made by CloudyBot itself, not by the model provider. | Yes, for the reason in section 5. |
| D6 | Who applies the changes. Another session edits both requests in the shared checkout, and the request is one line of JSON, so two sessions editing it cannot be merged by Git. | One session applies U1 to U9 in one pass, in a worktree, with the pinning test. |

### 8. Not done, and limits

- (Superseded 2026-12-08 21:40 by Round 2: the updates are applied.) Nothing is applied to `test/shiploop_e2e/cases.json` or its test. Nothing is committed.
- No build has run from any of this text, so its effect on a ShipLoop delivery is unknown.
- The GrokBot and MCP facts are one research agent's reading each, with sources listed; pages after my own training
  were not re-read by me, and the Salesforce developer pages were read from search snippets only.
- The Codybot brief was read in parts (timers, REST and protocol headings, MCP mentions), not whole.

## Round 2, 2026-12-08: the rewrite applied

**Owner's words.**
- About 20:40, to "Apply updates U1 to U9 to the CloudyBot request with my recommended choices?": "Yes, apply".
- 20:44: "Do I really need to keep this under 100,000 characters, or can we exceed that?"
- In the session "MCP tooling spec for Salesforce integration", about 21:10: "keeping in mind that at some point I want
  to support multimodal interfaces as well"; asked "Reserve the multimodal data shape in both requests now?", he
  answered "Yes, reserve it". Both phrases were found in that session's transcript by search at 21:20; that session
  sent the wording and asked this one to place it in the CloudyBot request.

### R2.1 Decisions as applied

| | Decision | Applied |
|---|---|---|
| D1 | One endless thread per user and bot | Yes. Named conversations per bot (`Create`, `Rename`, `Delete`) are gone from CloudyBot; `Reset` stays; concurrency is across bots. BreezyBot is untouched and keeps many conversations. Undoes part of `e69f423bf` for CloudyBot only. |
| D2 | Tool definitions only through native `tools[]` | Yes. The terminal "Layer 5" manifest of `a30d98131` is gone on providers with native tools; a text manifest stays for the `Native` provider and the Inspector. The system message is 4 layers. Not measured for CloudyBot. |
| D3 | Remove the two-way Git push to stay under 100,000 characters | **Not applied (superseded).** The 100,000 line was this session's own round number and nothing enforces it (finding F-size). The two-way push and both extra adapters stay. |
| D4 | Name Personal Agent Protocol 1.0, compatible in shape, publishing left out | Yes. |
| D5 | MCP calls made by CloudyBot itself | Yes. |
| D6 | One session, one pass, in a worktree | Yes, with one unplanned cost: see R2.5. |

### R2.2 Finding F-size (firm for what enforces; interim for what a build can take)

- No test asserts a size, and ShipLoop has no cap. `shiploop_navigator._request_block` prints `prompt[:6000]` and
  points to the whole request, numbered by sentence, in a file.
- Launch ceilings: `getconf ARG_MAX` on this Mac is 1,048,576 bytes for arguments plus environment. Linux allows
  131,072 bytes for one argument. `test/shiploop_e2e/hosts.py` passes the request as one argument on the Claude host
  (`-p prompt`) and on the Codex host (written to a file and also passed inline); the Grok host uses
  `--prompt-file`. A request over about 128 KB would need the harness to hand it over by file on Linux.
- The request was already 105,028 characters before this change (`dd3962120`, the measured appendices) and 107,692
  at `ff117ea69`.
- Not verified here, reported by the session "Harness specs for Salesforce" (its
  `check-2026-12-08-reference-delivery.md`): the largest request any run has built from was about 70,000 characters.
  So a build from a request of this size is untried; that is a reason to run one, and was not taken as a reason to
  cut text.

### R2.3 What changed in the request

New order (old section numbers in brackets): 1 operating envelope [1] with a new Personas & Explicit Non-Goals
block; 2 the bot: profile, one endless thread, primitives [2.1], memory [7.1]; 3 abilities: tool registry [5.1],
Connector Catalog (new), skills [7.2], marketplaces [7.3], approvals [5.2]; 4 initiative: routines and follow-ups
[6.2], Since You Were Away [6.4]; 5 reaching a bot: turn controls and the one contract [6.1], `@botName` [6.5],
backlog [6.3]; 6 framework: onboarding [2.2], dialogue and compaction [4.1], system message [4.2], providers [4.3],
governance [3.1, 3.2]; 7 workspace [8]; 8 verification [9]; 9 scenarios [10]; Appendix A and B unchanged and last.

By update: U1 Bot Profile (Identity, Voice, Abilities marked `Use freely` / `Ask first` / `Off`, Initiative, bounded
Notes), made by conversation, one endless thread, shared bots. U2 routines and follow-ups as one mechanism with
three ways to wake, a wake re-issuing the stored instruction, the four follow-up outcomes, caps, no new authority.
U3 the follow-through directive in Layer 1; the clock and the on-screen record only in the per-turn `<context>`.
U4 one contract for people, programs and bots, the bot card, the request key, the protocol shape. U5 the Connector
Catalog. U6 personas and non-goals; Appendix A and B were already added by `dd3962120` and are kept byte for byte.
U7 check-ins stay with the entry bot and offer first; any bot follows up on its own work. U8 the reorder and the
split of the long workspace sentence. U9 scenarios 14 (routines and follow-ups, merged into the existing routine
scenario), 21 (one contract), 22 (Connector Catalog), 23 (Bot Profile made by conversation), a controllable MCP
server double with a clock and event source, and four new faults. The scenario numbers differ from U9's draft
(21 to 23 there) because the routine scenario already existed as 14.

### R2.4 Changes outside U1 to U9, each with its reason

1. **Tool snapshot stability.** One sentence: the exposed-tools snapshot is ordered deterministically and stays
   byte-identical from turn to turn unless policy, the bot's Abilities or tool discovery changes it. Reason: the
   text filtered the tool list per turn beside a cache mark on the last tool (pointed out by the session that added
   the appendices; its F12 measured 43 of 46 calls reading the cached prefix only when nothing before it changed).
2. **A bot narrower than its user.** One sentence in Layer 2: where the bot's Abilities are narrower than its user's
   rights, Layer 2 says so and governs over Layer 1's general wording. Reason: Appendix B, which must stay word for
   word, says "You see and can change exactly what they can".
3. **Reasoning blocks.** "(never storing raw private chain-of-thought)" became "(never showing raw private
   chain-of-thought or copying it into activity records, while provider reasoning blocks stay in the canonical
   dialogue exactly as received)". Reason: Layer 1 and the provider contract require byte-exact `thinking` blocks
   and the Stop-Reason paragraph handles a mismatched one; read literally, the old words tell a build to drop them.
4. **Non-Text Content Reservation.** The owner's "Yes, reserve it": typed content blocks in stored turns, tool
   results and the REST contract; file references with media type, size and hash, never inline bytes; bytes fixed
   before first use; a record's file only inside the fetching tool's result; summaries name their files; voice at
   the interface; file text as untrusted data and an administrator's setting for sending files out. Nothing is
   built or shown; one storage check is the proof. The same content as BreezyBot's paragraph
   (`docs/sf-tooling-evidence/prompt-patch-v3-20261208.md` on that session's branch), written as a numbered list so
   that no sentence passes 1,000 characters, and extended to the REST contract's messages and events.

5. **Review fixes R1 to R10** (`docs/cloudybot-spec-evidence/review-fixes.md`), from this session's read of every
   rewritten line and from the worker's own list of what its edit no longer stated. Restored: per-bot skill
   bindings and scope restrictions in a bot's configuration; creating, editing and deleting routines in plain
   language in chat and in the UI; that no exposed tool is truncated or dropped to fit a budget; and each tool's
   category, target surface, approval behaviour and executing identity, now stated in its native description
   (the old Layer 5 manifest carried them). Settled: the four follow-up results are the follow-up's own state, and
   the wake's turn still ends in one of the five turn outcomes (`Done` when Resolved or Gave up, `Waiting` when Not
   yet, `Needs You`); a check-in level exists only for an entry bot; the worked trace no longer previews a bot
   before it is created. Repaired: the lead-in to the tool list in 3.1 and a list's grammar.
6. **A wake must be seen firing.** 8.2 and scenario 14 now ask for one once-wake and one record-change wake fired by
   the platform itself in `de` and observed landing in the bot's thread; a test that calls the wake handler directly
   is not that proof. Reason: "Harness specs for Salesforce" read run-07's code (its
   `check-2026-12-08-pitfall-recurrence.md`): the scheduled entry point called the turn engine inside the scheduled
   transaction, the tests called the handler directly, and the run passed without a real firing ever being
   observed. A reading of code, not an observed failure.

Carried in from the other author's commits by the port (their words, moved to where that text now lives):
auto-scroll, `Jump to latest` and collapsed-by-default tool-call groups (`8fcafad3c`); the left-hand sidebar footer
and the unified tabbed Settings screen (`8b45cba65`, `991930a34`); Layer 1 without preloaded personal identity,
fetched on demand (`ff117ea69`). Where `ff117ea69` touched the Layer 1 text this rewrite had replaced, their words
won.

What the rewrite no longer states, on purpose: the tool manifest as the last layer of the system message on
providers with native tools (D2); the date and time inside Layer 1 (now only in `<context>`); named conversations
per bot (D1).

### R2.5 How it was applied, and the moving line

One Opus worker at xhigh effort, in the worktree `.claude/worktrees/cloudybot-thread-45447e`, from the brief
`docs/cloudybot-spec-evidence/edit-brief.md`: scripted exact-anchor replacements that stop when an anchor does not
occur exactly once.

The request is one line of JSON, so Git cannot merge two edits to it. Between this session's reading of the
request and the worker's start, `dd3962120` (20:42) changed it; the brief was written on that text. While the rewrite
was in progress another author committed to the same line four more times on local `main` (`8fcafad3c` 20:52,
`8b45cba65` 21:04, `991930a34` 21:08, `ff117ea69` 21:24). Each was carried into the reordered text by
`docs/cloudybot-spec-evidence/port_delta.py.txt`: it computes the changed spans between two versions of the base
request and applies each to the transformed request as an exact replacement, stopping when a span's context is
missing or ambiguous. Section numbers inside ported text were remapped to the new numbering.

**Learning (firm).** A request kept as one JSON string cannot be edited by two sessions at once; every concurrent
commit costs a hand port. `test/shiploop_e2e/run.py` already reads a case's `prompt_file`; moving both requests into
markdown files, one sentence or bullet per line, would let Git merge such edits. Not done here: it would itself
collide with the other author's work in progress, and is the owner's call.
(Superseded 2026-12-08 22:28, Round 3: the claim that `prompt_file` could carry the requests was wrong as stated; it
is a pinned literal, see R3.1. The move was done with a new key.)

### R2.6 Measurements and checks

Final text on `78a27e2c2` (local `main` at 21:36), measured in the worktree at 21:36 on 2026-12-08:

| | Before (main) | After |
|---|---|---|
| Characters | 107,692 | 127,070 |
| Bytes | 107,926 | 127,300 |
| Markdown lines | 291 | 343 |
| Sentences (ShipLoop's `sentences()`) | 375 | 478 |
| Sentences over 1,000 characters | 11 | 4 |
| Longest sentence | 6,086 | 1,534 |

- The four sentences still over 1,000 characters (1,534, 1,331, 1,057, 1,040) are text this rewrite did not write.
- The first 6,000 characters hold the three required phrases (first at 259, 2,370 and 3,705).
- `python3 -B test/shiploop-e2e-cloudybot.test.py`: 8 tests OK in 21.2 s (this session's own run, 21:36), including
  `test_measured_tool_contract_is_word_for_word_in_both_cases`.
- 147 required clauses present; 18 stale, 8 spoiler and 8 forbidden strings at 0 (`metrics.txt`).
- Lost-line proof: 291 lines of main's request, 99 not verbatim in the new one, each accounted for by a brief item
  or a port step, 0 unaccounted (`lost-line-proof.txt`).
- `ruff check --select E9,F` on the test file and `git diff --check`: clean (the worker's run).
- The `breezybot` case and every other case equal main's (checked by `write_case.py` and again by this session).
- On an earlier base of the same rewrite (`f667475a2` plus the reservation block): test-groups 79 OK,
  shiploop-e2e-sail 51 OK, shiploop-e2e-analysis 314 OK, shiploop-e2e-resources 155 OK. Not rerun on the final text.
  shiploop-test-loop does not read the case catalog and never finished inside the 10-minute cap.
- Linux headroom: 131,072 minus 127,300 leaves 3,772 bytes before the one-argument limit (R2.2). No hermetic test
  launches a host with this request (checked by search), so only a real run on Linux would meet it.
- Evidence files are in `docs/cloudybot-spec-evidence/`: `edit-brief.md`, `port-brief.md`, `nontext-block.md`,
  `review-fixes.md`, `port_delta.py.txt`, `write_case.py.txt`, `apply_review.py.txt`, `section_map.json`,
  `metrics.txt`, `lost-line-proof.txt`.

### R2.7 Not done, and limits

- No build has run from the new text. Its effect on a ShipLoop delivery is unknown, and the request is longer than
  any request a run has built from (R2.2).
- Not pushed, not released.
- "Harness specs for Salesforce" sent, at about 21:22, a re-check of its November review against the request at
  `c23c9738d`: 16 areas still open (its reports `check-2026-12-08-*.md`, kept in that session's own repository). This rewrite closes two of them ("timer" is defined as routine and follow-up wakes; the
  clock is out of Layer 1) and partly covers the API-caller questions (the one contract lists its operations, and a
  caller can decide only its own proposals). The rest are not applied: who a paused background chain resumes as, an
  approver who is not the requester, the Tooling connection's identity, about 20 limits without a default, the
  75% coverage wording (Salesforce enforces it per class when a deploy names its tests) and others are product
  decisions.
- Open wording point left to its author: the UI test tier says "sticky incoming message scroll" and the request does
  not otherwise say whether replies are streamed.
- The GrokBot, MCP and protocol facts of Round 1 keep their limits (one research agent's reading each).

## Round 3, 2026-12-08: both requests moved into their own files

The owner's words. At 21:48, to "Move both requests into prompt files so two sessions can edit them without
colliding?": "Yes, move them". At about 22:25, to "Let the other author's version land and drop mine?": "No, land mine".

### R3.1 Finding F-file (firm): the catalog's existing `prompt_file` does not fit

My closing message of Round 2 said the harness already supports a request stored in its own file. Read in the code,
that support is something narrower. `boundary.load_case_prompt` reads a `prompt_file` only together with
`prompt_sha256`, the full hash of the file, kept in `cases.json`; `run.case_opening` then requires the file's first
line to be the host's own invocation, and `--seed-at` and `--planning-review none` are refused with it. Commit
`ed1b57ab4` added it for one pinned literal opening, and no case uses it today (`2cd119d12` retired that case).

Used for these two requests it would not end the collisions: every edit of the text would also change the hash line
in `cases.json`, the one line both authors would then change. It would also bypass `host.invoke`.

### R3.2 What was built (firm; an Opus worker wrote it, this session read the diff)

- A new catalog key, `request_file`: a path relative to the catalog's folder, naming a UTF-8 text file. The request is
  the file's text exactly; nothing is stripped or reflowed.
- One reader, `boundary.read_catalog(path)`. For each entry with `request_file` it refuses an entry that also has
  `prompt`, `prompt_file` or `prompt_sha256`; resolves the path with `boundary.source_file` (inside the folder, a real
  file); decodes strict UTF-8; refuses blank text or a NUL; puts the text in the entry's `prompt` and keeps
  `request_file`. A refusal is `boundary.RequestRefused`, whose message names the case and the file.
- Every harness module reads the catalog through it: `run.written_catalog` (new; it turns a refusal into a
  `SystemExit` before any setup) behind `run.catalog` and nine other reads in `run.py`; `iterate.improve`;
  `scorecard.requires_acceptance`; `cycle._load_calibration` and `cycle._require_non_incremental_cases`;
  `spread.calibrate`; `delta._may_change`; `ladder.load_cases`; `packet_anatomy.walk`;
  `sail_lib/fixer._run_improver_session`; `boundary.qualification_snapshot`, which also hashes each named case's
  request file. So a consumer sees `prompt` on every case as before: `run.load_case`, `run.with_prefix` (the prefix
  rename), seeding, grading and `boundary.fingerprint` did not change.
- `prompt_file` is untouched.

Choice made here (routine, between equivalent forms): one reader that fills `prompt` at read time, instead of
resolving the file at each place that uses a prompt. Reason: about twenty places read the catalog, and a place that
was missed would fail only for these two cases.

### R3.3 The move and its proof (firm)

`move_requests.py` (kept as `docs/cloudybot-spec-evidence/move_requests.py.txt`) writes each request's UTF-8 bytes
to `test/shiploop_e2e/requests/<case>.md` and replaces that case's one `"prompt": ...` line in `cases.json` with
`"request_file": "requests/<case>.md",`; every other byte of the catalog stays. It checks its own result and can be
run again on a newer catalog. It was run twice: on `2327fbe8e`, and again on `52c253f96` after the other author's
commit of 22:11 changed both requests.

On `52c253f96`:

| | Characters | Bytes | Lines | Final newline |
|---|---|---|---|---|
| `requests/cloudybot.md` | 129,227 | 129,458 | 343 | no |
| `requests/breezybot.md` | 66,360 | 66,469 | 184 | yes |

A separate script compared against `git show 52c253f96:test/shiploop_e2e/cases.json`: each request equals its file as
a string and as bytes; each moved entry equals the old one with `prompt` swapped for `request_file`; the other 32
cases are equal; `cases.json` changed by two lines and went from 434,017 to 236,506 bytes.

### R3.4 Checks

- The quick tier the way CI runs it, on `2327fbe8e` (the worker's run): 80 suites in 787.6 s, PASS.
- On `52c253f96` (this session's runs, 22:23): `test/shiploop-e2e-cloudybot.test.py` 9 tests OK;
  `test/shiploop-e2e-qualification.test.py` 47 tests OK. The full tier was not rerun on `52c253f96`: that commit
  changed the two request texts and six test lines.
- `test/test-groups.test.py`: 79 tests OK (worker). A changed `requests/<case>.md` selects 66 suites through the
  `test/shiploop_e2e/` prefix, `shiploop-e2e-cloudybot` and `shiploop-e2e-qualification` among them; no change to
  `test/suite_catalog.py` was needed.
- `ruff check --select E9,F`: two unused imports in `run.py` that are on the base too; nothing from this change.
  `git diff --check`: clean.
- New tests: `RequestFileTest` in the qualification suite (byte-exact reading with and without a final newline and
  with non-ASCII text; eleven refusals; refusal before setup for a new run, `--preflight-only`, `--resume-run`,
  `--suite` and the packet walk; an edit of the file changes the `case` digest and the qualification inputs) and
  `test_requests_live_in_their_own_files` in the CloudyBot suite (both cases name their file and hold no inline
  prompt; every file in `requests/` is named by exactly one case).
- Result lines: `docs/cloudybot-spec-evidence/request-files-checks.txt`. The worker's brief:
  `docs/cloudybot-spec-evidence/request-files-brief.md`.

### R3.5 Finding F-twice (firm for what was seen): the same move was being made twice

At 22:20, while this version waited for its last check, the other author had the same move uncommitted in the main
checkout: key `spec_file`, folder `test/shiploop_e2e/specs/`, resolved inside `boundary.load_case_prompt`,
`run.with_prefix` and `boundary.fingerprint`, together with a separate change that sends the prompt to the host on
stdin (`hosts.py`, `run.launch`, the seed's `--prompt-file`). `cmp` showed its two files equal to this version's,
byte for byte. That author is not a Claude session (no session transcript mentions its work), so it could not be
messaged; it had cited the one-argument ceiling from commit `3ab9c18db` in its own commit message of 21:45.

Only one key should exist. I recommended letting that version land, because it was already in the shared checkout
and carried the stdin change; the owner chose this one. Git refuses a merge over that author's uncommitted edits, and
this session does not overwrite another author's unsaved work, so this version was committed on its own branch first.
How it reached `main` is in the commit that brought it there.

Learning (firm): before starting a harness change, read the main checkout's uncommitted diff. An author who works
there directly, and who acts on what a commit message flags, can be doing the same job.

### R3.6 Limits, and what is not done

- The `case` digest of these two cases changes with the move, because the entry gains `request_file` (the worker's
  measurement on `2327fbe8e`: cloudybot `0719ff7f250b` to `48cb4104baee`, breezybot `e942c03d09ba` to
  `7a160ac453d4`; `hello` unchanged). Their requests change several times an hour, so no earlier run of them was
  comparable with a later one anyway.
- A request file that is refused stops every catalog read, not only runs of its own case, as a broken `cases.json`
  does today.
- `sail_lib/fixer._run_improver_session` reads the catalog once and reuses the entry for the fingerprint before and
  after, so it does not see an improver's edit to a request; that was already so for an inline prompt.
- Three scripts wrote an inline prompt into `cases.json`: `test/experiments/sf_tooling/apply_prompt_patch_v3.py` and,
  in this record, `port_delta.py.txt` and `write_case.py.txt`. They describe the request as one JSON line and must
  now edit the markdown file instead. Writing a prompt back beside `request_file` makes every read refuse; replacing
  `request_file` fails `test_requests_live_in_their_own_files`.
- A file with unresolved merge markers is still text and would be read as the request; `git diff --check` flags them.
- The launchers still pass the request as one command-line argument in this change. The CloudyBot request is 129,458
  bytes, 1,614 short of the Linux limit of 131,072 (R2.2). The other author's stdin change addresses that.
- No build has run from either request file. Not pushed, not released.

### R3.7 How it reached `main` (firm)

The other author committed its version first, as `e9ceb4766` at 22:37: `spec_file`, `specs/`, and the stdin
transport (`ClaudeHost.prepare`, `AntigravityHost.prepare`, `hosts.prepare_host`, `run.launch` with a stdin payload,
`run.seed_run` preferring `--prompt-file`). This version had been committed on its branch as `0f9a1951c` at 22:29.
`e9ceb4766` was then merged into it, so that one mechanism remains and the stdin transport is kept whole:

- Conflicts were in `cases.json` and `boundary.py` only. Both cases keep `request_file`. `boundary.spec_file` and its
  branches in `boundary.load_case_prompt`, `boundary.qualification_snapshot` and `boundary.fingerprint` are gone, and
  so is the `spec_file` branch of `run.with_prefix`.
- `specs/cloudybot.md` and `specs/breezybot.md` were removed after `cmp` showed each equal to its `requests/` file;
  Git records the pair as a rename with no change.
- The other author's `spec_file` pins were dropped (`test_requests_live_in_their_own_files` covers them). Its combined
  test was split: the half that sends a request of over 250,000 bytes to the four hosts and finds no argument over 512
  bytes is kept as `test_a_request_far_larger_than_one_argument_reaches_each_host_off_the_command_line` (with one added
  assertion, that Grok's prompt file holds the request's bytes); `RequestFileTest` now reads a request of that size
  too. `test_requests_live_in_their_own_files` also asserts that `test/shiploop_e2e/specs` does not exist, because a
  request edited there would not be read.
- `SPEC.md`: two passages that said a prompt rides on the host's command line now say that since 2026-12-08 it is
  read on standard input (Grok from its prompt file).

Checks on the merged tree (the worker's runs): the byte proof against `e9ceb4766`'s `specs/` files; the CloudyBot
suite 10 tests OK, qualification 47, hosts 138, roles 11, test-groups 79; the quick tier against `e9ceb4766`, 80
suites in 736.5 s, 78 OK and 2 failing.

The two failing suites fail the same way on `e9ceb4766` unchanged (run in a second worktree): two tests in
`shiploop-e2e-discovery` and one in `shiploop-e2e-learning-records` assert that an Antigravity reviewer, judge or
purpose launch has no stdin payload, and the stdin transport now gives it one. They came with `e9ceb4766`, are not
touched here, and were reported to the owner. `SPEC.md` S-14 still says hosts run with standard input closed; that is
no longer accurate and is likewise left to the stdin transport's author.

## Round 4, 2026-12-09: a check of the request edit `35ceda532`

Question (owner, 2026-12-09 05:55): "I've done a couple of key updates. Can you check and verify what's going on?
Keep in mind that I moved the prompts out of the file into a file." This session's reading of the second sentence:
the author Round 3 calls "the other author" is the owner's own work through another tool, so its commits carry the
owner's decisions.

Instrument: reading the diff `77210902e..35ceda532`, reading the catalog through `boundary.read_catalog`, searching
both request files, and five test suites run on the main checkout at `35ceda532`. No model was involved and no build
was run. Evidence: `docs/cloudybot-spec-evidence/verify-2026-12-09.txt`.

### R4.1 What changed (firm)

One commit landed after the merge of Round 3: `35ceda532` (2026-12-08 23:31), three files.

- It edits both requests where they now live, `test/shiploop_e2e/requests/breezybot.md` (66,469 to 73,585 bytes) and
  `requests/cloudybot.md` (129,458 to 132,473 bytes). `specs/` was not recreated and `cases.json` was not touched.
- It adds lazy-loaded skills (`sf_list_skills`, `sf_get_skill`), a Git write-back with an immediate refetch, and
  event, condition and timer wakes to both requests. Its message says BreezyBot's text follows a build that ran in
  org `de`; CloudyBot's text is the same content carried over, and no CloudyBot build has it.
- It extends `test/shiploop-e2e-cloudybot.test.py` with six required phrases for `cloudybot` and thirteen for
  `breezybot`.

### R4.2 Checks (firm)

- `boundary.read_catalog` gives each case a `prompt` equal to its file's bytes; neither entry holds an inline
  `prompt`; neither file has merge markers, a NUL or trailing spaces; `requests/` holds exactly the two files.
- Appendix A and Appendix B of both files are unchanged since `77210902e`.
- `shiploop-e2e-cloudybot` 10 tests OK, `shiploop-e2e-qualification` 47 OK, `shiploop-e2e-baseline` 165 OK;
  `git diff --check` clean; `scripts/check-release-boundary.py --base origin/main --head HEAD` OK.
- `shiploop-e2e-discovery` (2 failures) and `shiploop-e2e-learning-records` (1 failure) fail exactly as in R3.7.
  Nothing in `35ceda532` touches them.
- CloudyBot's request is now over the 131,072 bytes Linux allows for one argument. It reaches a host only because
  `e9ceb4766` moved the prompt to standard input;
  `test_a_request_far_larger_than_one_argument_reaches_each_host_off_the_command_line` covers that and passes.
- Local `main` is 21 commits ahead of `origin/main` and 3 behind (the ShipLoop 2.30.1 release and a slice-stop fix).

### R4.3 Findings in the new text

F-deadline (firm). CloudyBot Section 4.1's first bullet was rewritten around event, condition and timer wakes and
lost two definitions the rest of the request still uses: an event wake's "optional deadline that wakes it if the
event never comes", and a repeating routine running "until a stated end". The words "event with a deadline" remain
in the "Choosing the Kind" bullet, Layer 1's follow-through directive, Section 8.2's clock double, Scenario 14 and
the worked trace's follow-up ("wake when the approval is decided, or tomorrow at 9:00 if it is not"), now with
nothing that says what the deadline is.

F-tools-twice (firm as a reading; whether a build trips on it is unknown). CloudyBot now names six tools
(`sf_list_skills`, `sf_get_skill`, `sf_save_skill`, `sf_delete_skill`, `sf_list_automations`,
`sf_manage_automation`) in Sections 3.3 and 4.1, Layer 1 and Scenarios 11 and 14. Section 3.1, the tool registry,
does not list them: its "Harness Tools" bullet already covers the same abilities without names ("progressive
`SKILL.md` loading, human-approved skill drafting", "routine and follow-up management (arm, list, read, update,
pause, cancel)"). The two automation tools manage what every other part of the request calls a Routine. A builder
can read this as two sets of tools.

F-modes (firm). CloudyBot Section 3.4 gives the write-back modes as `PullOnly` | `PullRequest` | `DirectCommit` /
`Bidirectional`, which does not say whether `Bidirectional` is a fourth mode or another name for `DirectCommit`.
Section 3.5's approval list and the worked trace still say `Bidirectional`. BreezyBot names the direct mode
`DirectCommitAndRefetch`.

F-standard (firm that the request says it only by a count; whether it is meant is the owner's). BreezyBot Section 4
now says "`21` active Admin tools / `16` Standard User tools". Section 4 does name 21 tools. Sixteen for a Standard
User means all seven new tools, among them `sf_save_skill`, `sf_delete_skill` and `sf_sync_skills`, which write to
the Git repository an admin configured, and `sf_manage_automation`. Items 1 to 9 each say who gets the tool; items 10
and 11 do not.

Small: BreezyBot's Scenario 10 no longer names the Day-0 `ModelsAPI` status; Sections 2.2 and 6.3 still require it.

### R4.4 Not checked

The BreezyBot build the commit cites (`run-01/work`, `248c2d4`) was not found under the folders searched and was not
read. No build has run from either request file as it now stands. None of the findings above has been tested on a
build: each is a reading of the text.

### R4.5 Added at 06:05 the same morning: the gap R4.3 missed, and the check of `9aad2af7f`

F-nongoal (firm). BreezyBot's "Explicit Non-Goals" bullet still reads "no `SKILL.md` or Git marketplaces, and no
scheduled routines or polling daemons". `35ceda532` did not touch that line, and the same commit's Section 4 items 10
and 11 require `SKILL.md` skills kept in Git repositories, a timer wake on a schedule, and a condition wake that can
poll (`OnSchedulePoll`). The request now asks for these and rules them out. This is the most serious of the five
findings: a builder, a planning reviewer or a judge can follow either sentence. The "Standard CRM User" persona bullet
also says nothing of skills or automations, which bears on F-standard.

R4.3 missed it because that pass read the lines the commit changed and searched for the new names; a contradiction
with a line the commit left alone cannot be found that way. It was found on reading the personas and non-goals whole
while checking the next commit.

The second update, `9aad2af7f` (2026-12-09 06:03), landed 25 seconds after this round's first commit `0f946c9d1` and
on top of it. It takes BreezyBot from three model providers to six (adding Google Gemini, Amazon Bedrock in its
Commercial and GovCloud regions, and the optional Salesforce Native interface), and gives both requests default model
names and the Gemini and Bedrock wire details. Checked the same way (firm):

- `boundary.read_catalog` gives each case its file's bytes (`breezybot.md` 78,261, `cloudybot.md` 134,113); no inline
  `prompt`, no `specs/`, no merge markers or trailing spaces; Appendix A and B of both unchanged since `77210902e`.
- No string shaped like a provider key, an AWS access key or a GitHub token is in any line the two commits added to
  the three files. The commit's message says live keys were used in org `de`.
- `shiploop-e2e-cloudybot` 10 tests OK, `shiploop-e2e-qualification` 47 OK, `shiploop-e2e-baseline` 165 OK;
  `git diff --check` clean; `check-release-boundary` OK.
- BreezyBot's wording was carried through: its Section 2 heading, personas, allowed hosts, Sections 2.2, 3, 6.2 and
  7 all name six interfaces, and no count of three providers is left. Nothing was found to report in this commit.
- It changes none of the lines the five findings are about, so all five stand at `9aad2af7f`.

### R4.6 The five gaps fixed (owner, 2026-12-09 about 06:45: "Yes, fix them")

Base `738fe19d6`. Two more commits from the owner's other tool had landed since R4.5: `e223448c7` (06:08, OpenAI
`/v1/responses` routing) and `738fe19d6` (06:23, a reasoning effort level per provider). The message of `738fe19d6`
cites `5a529c1b6` "(preserving Section 1.5/Non-Goals consistency)"; an exact-substring search still found all five
gaps in the text at `738fe19d6`.

Grounding for F-standard (firm). The build the BreezyBot request is synced from
(`/Users/dadleet/e2e-runs/breezybot-campaign-20261207/run-01/work`, `6583150`) declares 21 tools in
`BreezyBotToolRegistry.cls`. Five are admin-only: the three Tooling writes, `sf_modify_schema` and
`sf_tooling_execute_apex`. None of the seven skill and automation tools is, and `sf_save_skill`, `sf_delete_skill` and
`sf_manage_automation` require approval. So the request's "`21` active Admin tools / `16` Standard User tools" is
right, and the fix is to say who gets items 10 and 11, not to change the count.

What changed in the requests: eight exact substring replacements, each of whose old text occurred exactly once.

| Finding | Place | Change |
|---|---|---|
| F-nongoal | `breezybot.md`, Explicit Non-Goals | ", no `SKILL.md` or Git marketplaces, and no scheduled routines or polling daemons" removed; nothing added |
| F-standard | `breezybot.md`, Section 4, heads of items 10 and 11 | now end "(Standard + Admin; connecting or changing a Git repository is Admin-only)" and "(Standard + Admin)" |
| F-deadline | `cloudybot.md`, Section 4.1, first bullet | "with an optional deadline that wakes it if the event never comes" and "until a stated end" restored |
| F-tools-twice | `cloudybot.md`, Section 3.1, Harness Tools | names the six tools beside the abilities it already listed; says an "automation" in two tool names is a Routine |
| F-tools-twice | `cloudybot.md`, Section 4.1, first bullet | "approval-gated tool lifecycle" replaced: the two automation tools are Section 3.1's routine and follow-up tools; a person's standing routine is confirmed before it is armed, a bot's own follow-up is armed without extra confirmation |
| F-modes | `cloudybot.md`, Section 3.4, first bullet | "`PullOnly` \| `Bidirectional` sync direction (a `Bidirectional` source writes back by `PullRequest` or `DirectCommit`)" |

One choice was made here (this session's, routine, and told to the owner). F-tools-twice could not be closed by
naming the tools alone: `35ceda532` called the lifecycle of `sf_manage_automation` "approval-gated", while "Seen and
Controlled" says "A bot arming a follow-up inside the user's request needs no extra confirmation". With one set of
tools, one of the two sentences had to give. The rule of the Round 2 rewrite (`3ab9c18db`, owner "Yes, apply") was
kept.

F-excerpt (firm; found because the first attempt failed a test). `test_breezybot_case_catalog_and_prefix_isolation`
requires "zero active scheduled or queued" within the first 6,000 characters of the BreezyBot request, because, as
that test's comment says, the 6,000-character inline packet excerpt must cover the Section 1 operating envelope. At
`738fe19d6` the phrase ended at character 5,927: 73 characters of room. The first wording of the non-goals fix
replaced the ruled-out clause with a sentence (91 characters more) and added a sentence to the Standard CRM User
persona (177 more); the phrase moved past 6,000 and the test failed. The fix became a plain deletion and the persona
sentence was dropped. The phrase now ends at character 5,846, leaving 154. Any sentence added to BreezyBot before
Section 1 item 5 has that much room and no more.

Left alone on purpose: BreezyBot's `DirectCommitAndRefetch` (the build's own value; the two requests are separate
builds), the tool count sentence, and the three failing stdin tests of R3.7.

Test added: `test_requests_do_not_rule_out_or_leave_undefined_what_they_require` in
`test/shiploop-e2e-cloudybot.test.py` holds each restored or corrected sentence. It was shown failing on the old text
twice: with the non-goals clause put back ("'no `SKILL.md`' unexpectedly found") and with the deadline clause removed
("'with an optional deadline that wakes it if the event never comes' not found").

Checks in the worktree on base `738fe19d6` (an Opus worker made the edits and ran them; this session read the word
diff): `shiploop-e2e-cloudybot` 11 tests OK, `shiploop-e2e-qualification` 47 OK, `shiploop-e2e-baseline` 165 OK;
`git diff --check` clean; `ruff check` on the test file reports the same five findings as on the base and none new.
`breezybot.md` is 80,784 bytes and `cloudybot.md` 136,419.

Limits. Every finding and fix here is a reading of the text; none was tested on a build, and no build has run from
either request file as it now stands. The new test holds exact sentences, so a later re-sync that rewords one of them
fails it and has to decide on purpose.

Evidence: `docs/cloudybot-spec-evidence/request-gaps-brief.md` (every old and new string; its B1 and B2 are marked
superseded) and the third part of `docs/cloudybot-spec-evidence/verify-2026-12-09.txt`.

### R4.7 How the fix reached `main` (firm)

The fix was committed on its branch as `3930ecb0a` at 06:59 and could not be fast-forwarded. The owner's other tool
had unsaved edits to the same three files in the main checkout from 06:58 until it committed `365f8c807` (PAP 1.0
Interaction and Admin REST APIs) at 07:19. Those edits were left alone and a background loop waited for the commit.

`365f8c807` had acted on this round: it moved BreezyBot's "Personas & Explicit Non-Goals" block to after Section 1
and rewrote the non-goals line without the contradicted clause ("... no unauthenticated or anonymous public endpoints
lacking a real Salesforce user principal, no local-machine MCP servers, and no standing auto-approve rules"). The
merge had one conflict, that block, and main's side was taken. So F-nongoal is closed by `365f8c807`'s wording, not
by this branch's deletion; the new test's three excluded phrases hold either way. After the merge `breezybot.md`
differs from `365f8c807` only in the two role tags, and `cloudybot.md` only in the three bullets of R4.6. With the
block moved, the excerpt phrase of F-excerpt ends at character 4,865, leaving 1,135; the 154 of R4.6 no longer
applies.

Checks on the merged tree: `shiploop-e2e-cloudybot` 11 tests OK, `shiploop-e2e-qualification` 47 OK,
`shiploop-e2e-baseline` 165 OK; `git diff --check` clean.
