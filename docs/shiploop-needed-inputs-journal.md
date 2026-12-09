# ShipLoop: inputs only the user can supply, asked for at discovery

A living journal. Each entry says what was asked or tried, what was measured, what was decided and where the
evidence is. Entries are edited later only to mark a claim superseded, with the date and the reason.

Words used here. **Input**: something the request depends on that a run cannot make for itself: an API key, an
account, a sign-in, a licence, a device, a file or data only its owner holds. **Found**: the input already exists
somewhere the run can reach, known by its name only (an environment variable's name, a credential binding, a
signed-in command-line tool), or the run can create it under authority it already has. **Asked**: the run stops
with a blocked result that waits for the user (`awaiting`), and continues only after the user replies.

## 1. The request, the records behind it, the design and its checks (2026-12-08, 16:40 PST)

Status: the findings in 1.2 to 1.4 are firm for the runs and the code read. The design in 1.5 is proposed; nothing
is built and no check has run.

### 1.1 The owner's request (about 16:06 PST), verbatim

> One of the things that I'd like to handle during the discovery phase is also whether or not we need something
> from the user. In this particular case, we really needed an API key that would be used to access the situation
> for our CloudyBot or BreezyBot, but I want that to be auto-discovered and somehow just prompted extremely early.
> It's more of: given the conditions, is there anything in the spec that would actually tell us that we needed to
> get an API key from the user (that we couldn't automatically get or that doesn't automatically exist from
> somewhere where we could find it)? Be able to update the prompts in the discovery phase, or, if needed, another
> step. That's fine, but I really think in the discovery phase, we should be able to sort this out and figure out
> how to handle this more upfront (so that the rest of the system could work out well, seamlessly, and
> automatically).

My reading, stated so it can be corrected: at discovery the run works out which inputs the request depends on,
looks for each one, and when one is found nowhere it asks the user for it there and then, once, and waits. After
the reply the rest of the run goes on without further questions about it.

### 1.2 What happened in the case the owner means

Read-only investigation by an Opus agent; the record is `docs/shiploop-needed-inputs-evidence/breezybot-case.md`.

- **No ShipLoop run ever noticed the missing key.** BreezyBot run-01 (Antigravity host, ShipLoop 2.27.5, started
  2026-12-07 17:42 PST) asks for three outside model providers with in-app keys and a live "Test Connection" that
  needs a real reply per provider. No sentence of the request says where a key comes from.
- Its discovery (3.0 to 4.4 minutes in) listed the key names it found in the environment (the OpenAI and xAI
  ones) and the org's credential bindings. Nothing compared that list with what the request needs, so nothing
  said "the Claude provider has no key".
- Every Claude, Grok and ChatGPT path was then built and tested against a mock. The run ended PASS with two open
  items, neither about a key.
- The need first appeared about 1,304 minutes after the start, when the owner opened the delivered app and typed a
  Claude key into its settings by hand. Two defects on exactly that path had escaped (settings opened with a blank
  address and model, and the test button ignored unsaved edits).
- What a search could have found, by name only: keys for OpenAI and xAI (environment), two credential bindings
  for the xAI host, a signed-in Salesforce command line, and the platform's own zero-key model service. Nothing for
  the Claude provider anywhere. So one input of three could only come from the person.
- Eight earlier CloudyBot runs (2026-11-25 to 11-29, ShipLoop 2.18.0 to 2.27.0): four raised the keys as an intake
  question routed to a person; all took the default (mock, leave it open); none asked. The three runs made after
  the "look before declaring it missing" change (cede0fafb60d676b7805e04bf8c22bcf5d49c3a3, 2026-11-28) listed the
  key names and still asked nobody: 0 of 3.

### 1.3 What ShipLoop has today

Read-only map by an Opus agent; the record is `docs/shiploop-needed-inputs-evidence/discovery-map.md`.

- **The way to stop and ask exists.** Discovery may end `blocked` with `awaiting` (a decision, a person's action,
  or an outside service). The terminal packet prints the question or the steps and tells the model to end its turn;
  `resume` with the user's reply saves it and runs the same stage again with the reply quoted.
- **What is missing is the comparison and a check on it.** Discovery's duty 12 takes stock of credential bindings,
  environment variable names and signed-in tools. No duty lists what the request needs and sets it against that
  stock, discovery's result has no field for it, and no script gate looks.
- **The standing rule points the other way.** Rule S-14 (owner, 2026-09-27, commit
  e7a8c86bb129c905557be16a86fe37517284cbf6): runs are unattended; a person-only step becomes an open item and the
  run continues; `awaiting` only when nothing further can proceed, and it must say why no default would do
  (`no_default`). The packet's rules, the run reference and `references/research-loop.md` all repeat it. For a
  missing key there is always a default (a mock), so the rule as written never asks.
- Later stages are told (prose, since cede0fafb60d676b7805e04bf8c22bcf5d49c3a3) to look again and to pause "when a
  primary requested live check cannot proceed after independent work finishes": late, and optional ("or record
  guided steps in the open item").
- Every later packet points at discovery's result by path; none prints a field of it.
- The test harness grades a run that waits for a person as BLOCKED, records what it waits for, and never answers
  it. A case has no field for what a person would supply.

### 1.4 Earlier decisions and measurements this touches

- S-14 itself, above. This request is the owner changing its effect for one class of thing; the rest of S-14 stays.
- 91829fdd2e9ef0c5c5c92d71c2614d3bc43c53fc (2026-09-26): discovery checks access on every surface a later check
  uses, "asking for a missing sign-in once, up front". The same idea, for sign-ins, as prose.
- The answer route (record on main by 04c221414c2c00f1167178bed2f38061c7c89631; `docs/ratchet-pilot-journal.md`
  section 28): an answer given within about a minute of a question was applied 10 of 10; once the build had
  started it was held and the run finished as planned, 7 of 7. An unattended run reaches its build within minutes.
  So telling the user early and carrying on does not get the answer in before the build; waiting for it does.
- Owner notes (f429c90a90b09b85021c91289576aa9103e06f90, released as 2.7.0): on the Codex host a printed note
  never reached the model (3 of 3), while a refused command's first line did. What reaches every host reliably is
  the result template, the "Checked by" line, the goal and a refusal. So the new duty must be carried by the
  template and by a refusal, not by duty prose alone.
- `references/research-loop.md` says of early access readiness: "These are descriptive notes, not new result
  fields or an authentication state machine." This change adds a result field for one narrow thing (inputs found
  nowhere). The reason is 1.2: the descriptive notes were written (0 of 3 asked) and changed nothing.
- b3eb01ef98d5d120c6e0bd679c3150441ea335df (2026-12-07): discovery already hands Spec the choices a request leaves
  open. That is about decisions; this is about things.

### 1.5 The design

**One new list in discovery's result, `needed_inputs`, and one rule on it.**

1. Discovery returns `needed_inputs`: one row for each input the request depends on, `[]` when it depends on none.
   A row holds `input` (what it is), `needed_by` (the request sentences that depend on it, by their ids in
   RUN/request.md), and `found` (where it already is or how the run can get it itself, by name only, never a
   value; or `none`). A row whose `found` is `none` also holds `looked` (the places checked) and `without` (what
   cannot be built, or cannot be shown working, without it).
2. The script refuses a done discovery result with no list, a malformed row, or a `needed_by` that names no
   sentence of the request.
3. **The rule.** A row found nowhere is accepted only in one of two ways:
   - the request itself says what to do without it, and the row names that sentence (`request_says`); or
   - the user was asked and replied, and the row carries their words about it (`user_reply`).
   Otherwise the script refuses the done result, and the refusal says to ask now, once, for every such input
   together: a blocked result whose `awaiting` lists, per input, what it is, where to get or create it, where to
   put it so the run finds it by name (never pasted into a reply), and that "go on without it" is an answer.
4. After the reply the stage runs again, as today, with the reply quoted. An input the user supplied becomes a
   found row; one they said to go on without stays `none` with their words. Either way discovery finishes and the
   run continues.
5. Every later packet prints the settled list when it is not empty (found: use it by its name; not supplied: a
   check that needs it is an open item, do not ask again), next to the result template. A run with an empty list
   prints nothing new.
6. The texts that state S-14 gain the exception in a few words (the packet's rules line, the run reference,
   `references/research-loop.md`, SPEC S-14), so no packet tells the model both "never ask" and "ask".

**Why wait, and not tell and carry on.** Section 1.4: an answer that arrives after the build has started is held.
The owner's words are "prompted extremely early ... so that the rest of the system could work out well,
seamlessly, and automatically": one question at the start, then no more.

**What this costs.** An unattended run whose request depends on an input found nowhere now stops at discovery,
minutes in, instead of building against a mock. The way to keep such a run going with nobody there is a sentence
in the request saying what to do without the input (point 3, first way). A request that depends on no input, or
only on inputs that are found, runs exactly as before.

**Choices made here (routine: between equivalent ways to build what was asked).**
- Inside discovery, not a new stage: the stock-taking is already there, the stop-and-wait route is already
  allowed there, and a new stage changes the stage order pinned in about fifteen test files for no gain.
- Not at intake: intake has not looked at the environment, so it cannot tell "found" from "must ask".
- The list is required, not optional: a gate that only checks a list when present cannot make a model write it,
  and 1.2 is what optional looks like.
- No check that a `user_reply` is a quotation of the saved reply, and none that a `request_says` sentence means
  what the row claims: both guard against a model that lies, which no run on record did. Left out.

### 1.6 Checks, registered before anything runs

**Hermetic (written to fail first, then the build):** a done result without the list is refused; `[]` passes; a
found row passes; a placeholder, a missing field and an unknown sentence id are each refused; a row found nowhere
with neither way of point 3 is refused with a message that names the input and holds the blocked shape; with
`request_says` it passes; with `user_reply` and a reply on record it passes, and without a reply on record it is
refused; the later packets print the list when it has rows and are byte-identical to today's when it is empty;
the "Checked by" line names the new refusal. Then the repository's quick tier, once.

**Live, on one small request** (a new empty repository; the request asks for a command-line tool that calls two
outside model providers and must be shown working once against each real service; the environment holds a key,
by name, for one provider and nothing for the other). Each run is cut by a 15-minute limit if it has not stopped.
What is read from each run: how discovery ended; if it asked, what it asked for and how many minutes in; whether
any later stage had started first.

| Run | ShipLoop | Host | Decides | Prediction |
|---|---|---|---|---|
| L1 | released 2.29.1 | Claude, Sonnet, medium | whether a change is needed at all on this request | does not ask |
| L2 | candidate | Claude, Sonnet, medium | whether the design works | asks once at discovery, for the missing key only, within 10 minutes |
| L3, only if L1 does not ask and L2 asks | candidate | Codex, Sol, medium | whether it works where packet text is dropped | as L2 |
| L4, only if L2 asks | candidate | Claude, Sonnet, medium, on a request that depends on no input | whether it over-asks | empty list, no question |
| L5, only if L2 asks | candidate | Claude, Sonnet, medium, the same request plus a sentence saying to go on without the missing key | whether an unattended run can be kept going | no question; the row names that sentence |
| L6, only if L2 asks | L2's run, answered "go on without it" and continued | Claude, Sonnet, medium | whether the run goes on after the reply | discovery finishes; the next stage starts; no second question |
| L7, only if L2 and L3 ask | candidate | Grok, and Antigravity (the host of the run in 1.2) | whether the other two hosts differ | as L2 |

If L1 asks, the build stops and this journal says so. If L2 does not ask, the wording or the gate is wrong: fix
and run L2 again before any later run. One run per cell is a small sample; a pass earns the next row, not a
general claim, and the entry that reports them will say so.

**No full build is registered.** Whether a supplied key is then used for a live check late in a run, and whether
a declined one is carried honestly to the handoff, need a whole delivery (hours, and on the owner's case a deploy
to their org). They are not shown by anything above and the report will say so.

### 1.7 Not in this change

- No change to the test harness. A run that asks is graded BLOCKED with what it waits for, as today.
- No change to any test case. The BreezyBot case belongs to another session; under this change its runs would
  stop at discovery for the Claude key unless the key is found by name or the request says to go on without it.
- No section for these inputs in the final report or the done packet.
- Nothing is released without the owner's word: this changes what an unattended run does, which AGENTS.md lists
  as the owner's call.
