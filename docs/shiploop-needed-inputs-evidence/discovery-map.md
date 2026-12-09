> Read-only map by an Opus agent on 2026-12-08, of the tree at ShipLoop 2.29.0 plus the two-defect fix (the
> scripts it reads are unchanged in 2.29.1). Kept as the agent wrote it, with scratch paths shortened. `$W` is
> the repository root. Line numbers are as of that tree; the symbols are the durable reference.

# Map: where ShipLoop would notice "only the person can supply this", and what already exists

Checkout read: $W (HEAD f502e2fcc, ShipLoop 2.29.0 + small fix).
Paths below are relative to that checkout. Discovery's full duty text, stage row and template are in
`discovery-packet-source.txt` next to this file.

## 1. Stages (skills/shiploop/scripts/shiploop_stage_spec.py, `_ROWS`, `PRELUDE` / `INNER` / `OUTER`)

| phase | stages in order |
| --- | --- |
| prelude | intake, discovery, research, spec, test-strategy, plan, prepare |
| inner (per work item) | step-plan, test-spec, validate-existing, implement, test, document, reflect-and-revise |
| outer | system-test-author, system-test, product-acceptance, release-plan, release-check, release, release-verify, operations, handoff |

- Before Discovery: only `intake` reads the request. Intake row: goal "Map the request to outcomes, boundaries and open
  questions"; done_when "each open question names who answers it (discovery, or a recorded default) and what it blocks".
- Discovery row: `reads=("intake",)`, `improve=None` (no Improve review), `outcomes=("done","blocked")`,
  `blocks={"environment-discovery","interaction-design"}`, `complete_runs=()`. done_when includes "every open question
  from intake is answered with a source or kept as an unknown with an owner".
- After Discovery: `research` (reads intake, discovery), then `spec` (reads intake, discovery, research).
- Discovery's result template has no stage key of its own: `{"outcome","headline","summary","evidence_refs"}` (+ `notes`
  only when an owner note is owed). Placeholder summary is the generic `SUMMARY_PLACEHOLDER`.
- Gates at Discovery: only `_COMMON_GATES` ("no outcome or summary, or an absolute evidence_refs path that does not
  exist") and the owner-note gate when notes are owed; `_check_intake_questions` refuses `questions` /
  `question_categories` at any stage other than intake. `_check_submitted_awaiting` (shiploop_results.py) applies if
  it reports blocked. No gate reads duty 12 or 14 content.
- How later stages use Discovery: `_builds_on_lines` prints only a pointer "discovery stage result:
  RUN/results/<action>.md" in research, spec, test-strategy, plan, prepare packets (stage `reads`); no field is printed
  by value. Later duties cite "Discovery's `evidence_refs`" (the selected baseline) in research 8, spec 1,
  test-strategy 2, plan, prepare. Facts go to KNOWLEDGE/environment.md (`STAGE_FILES["discovery"] = ("environment.md",)`),
  sections from `SECTIONS["environment.md"]`, including "Access and accounts". First close that refuses a missing
  environment.md is `prepare` (`CLOSES`).

## 2. Where a person-only need is noticed today

| where (symbol) | stage | exact words (short) | enforced? | told to do when absent |
| --- | --- | --- | --- | --- |
| `DUTIES["intake"]` item 9, `QUESTION_ROUTES` | intake | route "person: only a person can decide it"; K6 "configuration (ports, environment variables, files)" | `_check_intake_questions`: shape only, ledger optional | nothing acts on route=person; test-strategy packet lists all intake questions ("Intake questions & open risks") |
| `DUTIES["intake"]` item 6 | intake | "setup prerequisites, what exact error condition signals missing setup ... who can perform setup versus who must escalate" | prose | about the product's setup UX, routed to inspect/research/experiment or a default |
| `DUTIES["intake"]` item 3 | intake | "Ask no questionnaire for what evidence can resolve." | prose | look first |
| `DUTIES["discovery"]` item 4 | discovery | "per-environment settings/config/secrets wiring" | prose | record route under ## Targets and runtimes |
| `DUTIES["discovery"]` item 12 | discovery | "Inventory safe non-secret integration and UI verification readiness under ## Access and accounts ...: existing platform credential bindings, active grants, relevant environment variable names (never read or report secret values), authenticated CLIs" | prose | record; no instruction to compare against what the request needs, no ask |
| `DUTIES["discovery"]` item 14 | discovery | "Answer each open intake question in `summary` with a source or leave it open with an owner." | prose (done_when echo) | leave open with owner |
| stage row `research.done_when` | research | "each proven access need is recorded as an open item with who can grant it and the gate it blocks" | prose | open item, continue |
| `DUTIES["research"]` item 4 | research | "Before marking an external credential or live test tool missing, inspect existing platform credential bindings ... Record any still-missing need under KNOWLEDGE/environment.md ## Access and accounts as an open item: who can grant it, the gate it blocks, and guided navigation" | prose | open item, continue |
| `DUTIES["prepare"]` item 6 | prepare | "record each prerequisite under ... ## Access and accounts; one still unresolved stays open there with its owner ... Create no grant; it does not block this stage." Item 7: "Missing required access or setup is blocked, not not-applicable." | prose | open item (6) vs blocked (7) |
| `COMMON` (run reference #rules, not the packet) | all | "Whenever a primary requested live check still lacks a key, sign-in, or human step after rummaging and authorized setup ... pause with `awaiting` (or record guided steps in the open item) naming what is needed, which check it unblocks, where to go to obtain or create it ..." | `_check_submitted_awaiting` requires `no_default` | awaiting only when nothing else can proceed |
| `STAGE_RULES` (printed in every producer packet) | all | "Unattended: take the best default ...; a person-only step is an open item; report blocked only when nothing can proceed without a person." and "if a required live key/input still needs a person, say what is needed, where to get/create it, and how to supply it safely." | prose | open item |
| `case_end_states` (stage_spec) | test stages | "report blocked, awaiting a person's grant, only when nothing else can proceed" | outcome lists | blocked late |
| `DUTIES["handoff"]` item 8, `follow_on.CLASSES` | handoff | class `person` "(a person must supply a key, grant, or confirmation; put what is needed, exact console/settings navigation or command ...)" | `follow_on.check_submitted`: shape | recorded for a later run; only gap/decision write a follow-on request |
| references/research-loop.md "### Early access readiness" | (host policy, cited as "Access-readiness policy") | "Start once a system, target/environment role, and task-relevant need are concrete, normally during `discovery` ..."; "prompt the user for it only when nothing further can proceed without it, once, together with any other open question"; "These are descriptive notes, not new result fields or an authentication state machine." | none ("This is host-executed policy") | open item; plan must disclose |
| references/delivery-authority.md "## Ask at the first concrete boundary" | intake/discovery | "ask once, at intake or discovery, together with any other open question, and keep going" | none | only the dependent write waits |
| `CONCERNS` "setup-interception" (shiploop_concerns.py) | plan | product's own setup-error interception | structure gate | product behaviour, not run inputs |

The CloudyBot run lesson that produced the credential wording is in commit cede0fafb (2026-11-28): two runs marked
live-LLM checks manual/unverified although a browser, the platform CLI, pre-existing org credential bindings and local
LLM-provider API-key environment variables were present. The fix was "rummage before declaring missing", in duties
from discovery to handoff, not an up-front check of what the request needs.

## 3. Ways to get something from the person during a run

| mechanism | raised by | shown where | stops? | answer comes back how | read by |
| --- | --- | --- | --- | --- | --- |
| `blocked` + `awaiting` (`AWAITING_KINDS = answer/present/service`, `AWAITING_SHAPE`, `BLOCKED_RULE`) | any stage whose row allows blocked (all, incl. discovery) | the next packet/terminal: "Blocked, waiting on the user: ...", "Question for the user: ...", options, or "Steps for the user:" + "Ask them to report"; "End your turn with this, written to the user, and wait"; status "Waiting on you" (shiploop_narrative, keepalive, hub) | yes: `status="blocked"`, action pending | `shiploop resume --answer "<their words>"` or `--observed` (`control`, refuses "continue"); recorded in `RUN/decisions/<action>.md` | the same stage reruns and its packet prints "The user's reply ... Act on this reply" (`shiploop_results._answered_lines`) |
| `no_default` requirement (`_check_submitted_awaiting`) | any blocked result | refusal: "ShipLoop runs unattended: take a stated default ... Prompt the user (awaiting) only when nothing further can proceed" | n/a | n/a | n/a |
| owner notes (shiploop_owner_notes.py; `shiploop note --run-dir --text`) | the person, any time | quoted in the next packets ("Owner notes this stage must account for"); done packet and report list them | no ("Nothing asks and nothing waits") | `RUN/owner-notes/N<k>.md` | every later done result owes a `notes` row (applied/already/carried/declined); refused until present |
| `defaults` (shiploop_defaults.py, `STAGES={"spec"}`, `SHOWN_AT="test-strategy"`) | spec | test-strategy packet (host told to name them), done packet, report after the request | no ("Nothing here asks a question, waits for an answer") | no route in main; "a new run on the delivered project" | n/a |
| intake `questions` ledger (route `person`) | intake | test-strategy packet list only | no | none | none acts on `person` |
| Discovery duty 14 "consequential choices" (b3eb01ef9) | discovery | discovery summary (pointer only) | no | none | spec reads it |
| open items / `assumptions` with `owner` (shiploop_assumptions.py; OPEN_ITEM_STAGES from test-strategy on) | plan and later | packets of due stages, report | no | none | due stage |
| `follow_on` class `person` (handoff) | handoff | done packet, report | run ends | a later run | later run |
| `SHIPLOOP-GRANT-NEEDED` (SKILL.md) | CLI, sandbox path grants | terminal block, exit 3 | yes | host grant + rerun | n/a |

## 4. History and earlier decisions (hashes copied from git output)

| commit | date | what |
| --- | --- | --- |
| d880a47a29b77eccf53d62693df63b3220e18e95 | 2026-09-17 | "Early access readiness": "Notify early; block only work that needs the missing access", "normally during `discovery`"; "descriptive notes, not new result fields or an authentication state machine" |
| c5ac103f98e2ab0d93659bfe8cec07a1be167dac | 2026-09-25 | delivery-authority: named target is the grant; "Ask only when the request does not settle it ... ask once, at intake or discovery" |
| 91829fdd2e9ef0c5c5c92d71c2614d3bc43c53fc | 2026-09-26 | blocked must say who can unblock; discovery checks access for every verification surface, "asking for a missing sign-in once, up front" |
| e7a8c86bb129c905557be16a86fe37517284cbf6 | 2026-09-27 | owner decision: unattended default; open item, continue; awaiting only when nothing can proceed; `no_default` required (SPEC S-14) |
| 567ff72e92d6042b92a0756ffd7e20d30cb56f30 | 2026-10-26 | owner notes reach the model at its next step |
| ffea29563ecab5415de88e68f9cb9b3e2f0b555f | 2026-10-31 | intake key-question ledger, route `person`; ledger optional; Terra recall 49% -> 91% |
| 826c951ccfdecb8f48e406f8fbdacb6a69daabbc | 2026-11-01 | handoff `follow_on`, class `person` |
| 31e53d718113fb517c2939ea014a6850925a8950 | 2026-11-21 | spec `defaults` list shown to requester; asks nothing, waits for nothing |
| bbb4ccf7c5bcacdff447f170dc948c49b5086381, f429c90a90b09b85021c91289576aa9103e06f90 | 2026-11-22 | owner notes settled by a row (released 2.7.0) |
| 04c221414c2c00f1167178bed2f38061c7c89631 | 2026-11-22 | record of the answer route carried to main WITHOUT its engine; branch `shiploop-answers-603aa8` (head 0e2e279281db8dd19386aeffb659c09a8d921727, not in HEAD, local) |
| 119ff74f01612b54c23ceb2ca0c45476665af128 | 2026-11-25 | intake duty 6 Day-0 readiness, setup prerequisites (product) |
| f7f7bf2021ca4a2b7eb2b8df28a9e3288878c72a | 2026-11-28 | setup-interception concern |
| cede0fafb60d676b7805e04bf8c22bcf5d49c3a3 | 2026-11-28 | credential rummaging + guided escalation across stages; added the COMMON "still lacks a key ... pause with `awaiting`" sentence and discovery duty 12 inventory; No-E2E-Round |
| b3eb01ef98d5d120c6e0bd679c3150441ea335df | 2026-12-07 | Discovery duty 14 hands consequential consumer choices to Spec; only Discovery text changed (12 of 276 renders differ); wider Spec rewording shelved |

docs/ratchet-pilot-journal.md:
- section 27, F61: "The list tells the requester. It does not make the requester's answer take effect: two of four
  replies changed the build, one was confirmed, one was ignored and recorded as delivered."
- section 28 (answer route, `shiploop note --default <row>@<hex>`, module `shiploop_answers`, gate at
  test-strategy): F74 "In time, within about a minute of the list: applied with proof, 10 of 10 ... Late once the
  build has begun ...: held, and the run finishes as planned, 7 of 7 ... An unattended run reaches its build within
  minutes, so a person's answer lands in the third window." F75 a new run repairs a wrong delivery 5 of 5. F76 on Sol
  a plain note during the build never reached the model 2 of 2. F78 "On Codex a text ShipLoop prints is not a text
  the model reads; a refused command is." Owner 13:16: "Not yet"; then section 29 built accounted owner notes
  instead. The answer route never asked or waited ("Nothing asks, waits or pauses").
docs/spec-elaboration-journal.md section 36: "The answers have to be on record before the build, not only reported
after it." Section 63: second reader mixed, no proposal.
test/shiploop_e2e/SPEC.md S-14 (owner 2026-09-27): "It never blocks on standard input and never asks as a first
resort." S-13: fixes generic, never the probe's product.

## 5. E2E harness

- cases.json has no field for inputs a person supplies. Fields: cloudybot/breezybot `prompt, checks, checks_source,
  platform, style, timeout`; hive adds `needs: ["browser"]` (`run.declared_needs`) and `quality`.
- Platform hooks (run.py comment above `PLATFORM_COMMANDS`): preflight, before, cleanup, purge, home_links,
  model_bin (guarded `sf` via `cloudybot_sf_guard.py`), resume_note(_kept), keep_checks, check_timeout.
  `cloudybot_salesforce.py cmd_preflight` checks only that org `de` is connected and clean of the prefix.
  The guard forbids reading credential/session objects via REST ("forbids reading credential/session object").
- Environment: hosts pass the launching shell's environment through, minus host prefixes (`_isolated_env`;
  antigravity drops CLAUDE/CODEX/GROK prefixes). So a provider key env var set in the launching shell reaches the
  subject implicitly; nothing declares or checks it.
- Answers: `--owner-note-at STAGE` (owner_note.py) writes one neutral note. No harness route answers `awaiting`:
  SPEC table "a run ending blocked or awaiting a person is reported as such, never resumed as if answered";
  `outcome_class` BLOCKED. Stand-in requester lives only in docs/experiments/ratchet-pilot-20261120/shiploop-defaults/requester.py.
- BreezyBot prompt: Claude/Grok/ChatGPT adapters, "zero-detour write-only key setup + Test Connection", "Optional
  Day-0 Native `aiplatform.ModelsAPI` Auto-Detection ... activate it as a zero-key option only when a real live
  inference reply succeeds", Named Credentials or write-only in-app keys; Apex tests via callout mock.
- CloudyBot prompt: six providers, "chats live out of the box with zero external API keys" when Native is provisioned,
  "recording unprovisioned external credentials honestly as open prerequisites"; checks use a mock.
- Hive: no external LLM; `HIVE_AGENT_COMMAND`, "unset uses deterministic built-in agent"; zero external packages/clouds.

## 6. Test constraints

- test/shiploop-guidance.test.py `test_discovery_selects_a_reopenable_baseline_and_consumers_follow_it` splits
  DUTIES["discovery"] on "10. " and "11. " (renumbering moves duty 10).
- test/shiploop-navigator-contract.test.py pins phrases of DUTIES["discovery"] (e.g. "Locate existing specs and
  quality policies", "Baseline first (Initial repository baseline guide)", "the platform guide each target follows")
  and `EXPECTED_PRELUDE`; test/shiploop-full-runtime.test.py pins `EXPECTED_PRELUDE` too. A new prelude stage breaks
  these and ~15 files that list the prelude order (stage-spec, callback-contract, handoff, planning-handoff,
  seed-seam, model-routing, navigator-v4, run-review, e2e owner-page/status-card/experiments).
- test/shiploop-guidance.test.py `test_browser_first_testing_proactive_credential_rummaging_and_guided_user_escalation`
  pins COMMON/STAGE_RULES credential sentences and discovery's "including OS-standard application install paths
  beyond shell PATH".
- test/shiploop-callback-contract.test.py pairs every Checked-by phrase with its real refusal: a new gate needs a phrase
  and a route test.
- Sizes: `HEAD_LIMIT = 30_000`, `HEAD_REQUIRED_END = 29_500`, `ENVELOPE_LIMIT = 8_000` (stdout envelope);
  test/shiploop-head-order.test.py (HOST_CUT 30,000), shiploop-packet-bounds.test.py (ENVELOPE_LIMIT, LIMIT_KINDS
  registry: a new limit constant must be registered). head_table.json journals inner stages only.
- `_DONE_ONLY_FIELDS` must list any new done-only field; `_check_intake_questions` refuses `questions` outside intake.
- Release rules: change note in changes/shiploop/; release preflight wants an E2E round (LEARNINGS.md) after a
  shiploop change or a `No-E2E-Round:` trailer.
