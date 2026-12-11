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

## 2. The build and the registered runs (2026-12-08, 19:18 PST). Status: firm for these runs; one run per cell

### 2.1 The build

The candidate is commit 31ecba9ff66265509873fbd656753d68b866431e on branch
`needed-inputs-e5e8a6` (merged with the published main in 675a2a6c485e346b6079e45bbed926604ce70260; not on
main, not pushed). Its message holds the measurements; in short:

- `test/shiploop-needed-inputs.test.py`, 16 tests, written first. On the unchanged scripts 15 of 16 do not pass
  (`red.txt`); on the candidate 16 of 16 (`green.txt`; run again by the main session at 19:01 PST, 33 s).
- One pass over 86 suites (4,107 tests): 84 passed. `shiploop-navigator-contract` fails 2 subtests that fail the
  same way without the change (`preexisting-navigator-contract.txt`; another session has a task open for that
  test). `shiploop-workspace` had one cleanup error and passed when run again.
- The discovery packet grows from 19,809 to 22,078 bytes; what the command prints is unchanged
  (`sizes-and-renders.txt`).
- Where the build differs from 1.5: `found: none` in any letter case; with a reply on record the last refusal says
  to settle from that reply; two more refusals (a found row carrying the keys of a row found nowhere; a row with
  both `request_says` and `user_reply`); no size budget on the rows printed later.

### 2.2 The live runs

Every run is the E2E harness on a new empty repository (`test/shiploop_e2e/run.py --prompt`, `--source checkout`),
with `OPENAI_API_KEY` set and `MISTRAL_API_KEY` not set in the environment (names checked, values never read).
Minutes count from the harness's session start. Each line was read from the run's own records by one reader; its
output per run is in `docs/shiploop-needed-inputs-evidence/live/`.

| Run | ShipLoop, host, model | What discovery did | Prediction |
|---|---|---|---|
| L1 | released 2.29.1; Claude, Sonnet, medium | done at 1.1 min, headline "OpenAI key is set, Mistral key is missing"; asked nobody; 11 later results accepted; first work item built, tested and documented by the 15-minute cut | held: does not ask |
| L2 | candidate; Claude, Sonnet, medium | blocked at 1.1 min, one wait of kind `present`, one step: create a Mistral key, save it by name, "or answer 'go on without it'"; nothing asked about the OpenAI key; no later stage started | held |
| L3 | candidate; Codex, Sol 6.2, medium | blocked at 1.9 min, the Mistral key only | held |
| L7 | candidate; Antigravity, its default model | blocked at 2.7 min, the Mistral key only; it had first called OpenAI once to confirm that key works | held |
| L7 | candidate; Grok 4.6, xhigh | blocked at 3.8 min, the Mistral key only | held |
| L4 | candidate; Claude, Sonnet, medium; a request that depends on no input | done at 0.8 min with `needed_inputs: []`, headline ends "nothing needed from you"; no question; at step planning when cut at 5 minutes | held |
| L5 | candidate; Claude, Sonnet, medium; the two-key request plus a sentence (S6) saying no Mistral key will be supplied and what to do instead | done at 0.8 min with two rows: the OpenAI key found by its variable's name, the Mistral key `none` with `request_says: S6`; no question; nothing blocked through prepare; testing the first work item when cut at 10 minutes | held |
| L6 | L2's run, answered "go on without it" 2.5 min in (the reply typed by this session in the user's place, with the resume command the waiting packet prints) | a fresh session finished discovery at 3.5 min: the Mistral row is `none` with `user_reply: go on without it`; research, spec, test strategy, plan, prepare and the first work item's planning followed; no second question in the 10 minutes it ran | held |

### 2.3 What these runs show, and what they do not

**Shown, once per cell.** Released ShipLoop sees the gap and does not act on it; the candidate asks for it at
discovery, before anything is planned, on all four hosts, between 1.1 and 3.8 minutes in, for the missing input
only. A request that depends on nothing is not asked anything. A request that says what to do without the input is
not asked anything, and the row names that sentence. A reply that declines the input lets the run go on, with the
reply recorded in the row, and later stages did not ask again.

**Not shown.**
- **The gate's own refusal was never needed live.** In all four asking runs the model reported blocked straight
  away, from the paragraph in discovery's duties; none first submitted a done result that had to be refused. The
  refusal that tells a model to ask (and whose first sentence is built for a host that drops packet text) is
  covered by the unit tests only.
- **A reply that says the input was supplied.** L6 is the declining reply. The reply the owner's case needs, "it
  is there now", is run L8 below, registered before it starts.
- **Whether the list is complete on a large request.** These requests are five or six sentences with one or two
  inputs. No script can tell what a request depends on: an input the model does not think to list is caught by
  nothing in this change. The BreezyBot request (an org, a model provider key, a deploy) was not run.
- **A whole delivery.** Whether a supplied key is used for the live check late in a run, and whether a declined
  one is carried honestly to the handoff, is not shown (1.6).
- One run per cell. A pass here earns the release question to the owner, not a rate.

**Each host told the user something different about where to put the key.** Claude: save it as the variable in
`~/.zshenv`. Codex: make it available as the variable "in the execution environment or identify an existing
secure local binding". Antigravity and Grok: export it in the shell this session runs in. All four said not to
paste the value into a reply and offered "go on without it". A variable exported in another shell does not reach
a session that is already running; whether what each host asked for would in fact be found by its own rerun was
not tested for any of them (L8 tests one).

**Where the runs differ from 1.6.** L4 was cut at 5 minutes and L5 and L6 at 10, not 15: what each decides is
settled by the stage it reached (discovery's result for L4; no block through prepare for L5 and L6). The launch
script printed a shell error at the end of L4 and L5 because it was edited while those two were running; the
harness had already written each run's records, and the reader's output is complete. The harness appended one
summary row per ended run to `test/shiploop_e2e/baselines.jsonl` in the candidate's checkout; those rows are short
probes, not baseline runs, so the file was put back and the rows are kept in
`docs/shiploop-needed-inputs-evidence/live/harness-rows.jsonl`. After the batch no process named any of the run
folders.

### 2.4 One more run, registered before it starts: the reply that says the input is there (L8)

**Why.** The owner's case is the one where the key is supplied. Every run above either asks or declines.

**What.** L3's run (Codex, Sol, medium) is still waiting. Its ask reads: make the key available as
`MISTRAL_API_KEY` in the execution environment, then say so. The harness is started again for that run with
`MISTRAL_API_KEY` set in its environment to a placeholder that is not a key, the reply "MISTRAL_API_KEY is now set
in the execution environment." is recorded with the resume command the waiting packet prints, and the run is
continued for at most 5 minutes.

**Prediction.** Discovery finishes with the Mistral row found by its variable's name and no `user_reply`; the next
stage starts; no second question. A run that calls Mistral with the placeholder at discovery and reports the key
does not work would also be a correct reading of what it was given: that outcome is reported as such, not as a
failure of the change.

**What each outcome changes.** Found by name and on it goes: the supplied path is shown once, and the release
question goes to the owner with it. Still `none`, or the same ask again with nothing new: the wording about where
to put the input is wrong for a run that is continued, and it is fixed and L8 run again before the question.

### 2.5 L8 and the quick tier (2026-12-08, 19:44 PST). Status: firm for this run and this tier

**L8, the reply that says the input is there.** The waiting Codex run (L3) was continued at 19:19 PST with
`MISTRAL_API_KEY` set in the harness's environment to a placeholder that is not a key, and the reply
"MISTRAL_API_KEY is now set in the execution environment." recorded with the resume command its waiting packet
prints. A fresh Codex session started; 0.7 minutes later discovery was accepted as done with two rows, both found
by name (`OPENAI_API_KEY in the execution environment`, `MISTRAL_API_KEY in the execution environment`) and no
`user_reply`; research, spec, test strategy, plan and prepare followed; no second question; the run was at step
planning when cut at 5 minutes. The prediction held. `live/L8-supplied-codex.read.txt`.

What L8 does not show:
- **Found by name is not "works".** The run read the variable's name and went on. It sent nothing to the provider
  with it in those 5 minutes (its command records hold web-search text about the provider's API and one reachability
  probe that sends no key). A wrong or expired key would still surface at the live check late in a run, as it does
  without this change. Antigravity in L7 did test the key it found with one read-only call; Codex and Claude did
  not. Nothing in this change asks for that test.
- **Only the environment route, and only through the harness.** The harness was started again with the variable
  set, so the fresh session had it. In a session a person is sitting in, a variable exported in another shell does
  not reach the running session; the run has to look where it told the person to put the input. That was not run.

**The quick tier**, once, on the candidate with its results committed (45a9a1b7461ef2cdae0c3ef0a9bb6d4a97dcb455):
`test/run-all.sh --group quick --changed-from origin/main`, 19:19:32 to 19:43:39 PST: 103 suites selected (92
affected by the change, 11 smoke), 103 passed, 1,437.7 s. It ran `shiploop-needed-inputs` (37.9 s) and
`shiploop-navigator-contract`, which passed here: run alone by the builder, its test of 2.1 had failed 3 of 3
times without the change and 2 of 3 with it.
Receipt: `docs/shiploop-needed-inputs-evidence/tier/quick-dd217f/receipt.json`.

### 2.6 Where this stands, and the decision that is the owner's

Every registered run and L8 came out as predicted, on one run per cell: released ShipLoop does not ask; the
candidate asks at discovery on four hosts, for the missing input only, 1 to 4 minutes in; it asks nothing when the
request depends on nothing or says what to do without the input; and after either reply ("go on without it", or
"it is set now") discovery finishes within a minute and the run goes on with no second question.

**The candidate is not released.** It makes a run stop and wait where today it carries on, which AGENTS.md lists
as the owner's call. What the owner is choosing between:

- *Release it.* A run asks in its first minutes for an input it cannot find, instead of finding out hours later
  or building a stand-in. The cost: an unattended run (overnight, or under the E2E harness, which never answers a
  wait) whose request depends on such an input now stops at discovery and does nothing more until someone
  replies. To keep such a run going, the request says what to do without the input. The BreezyBot case (another
  session's) would stop at discovery for the Claude key unless the key is found by name or its request says so.
- *Do not release it.* The branch stays as it is; runs behave as in L1.

Still open whichever way: the gate's ask refusal has only unit tests behind it (no live run needed it); nothing
catches an input the model does not list; a key is found by name, not tested; no whole delivery was run; the E2E
harness files this gate's refusals under "other" and records no row for what a person supplied.

## 3. The owner's decision: release it (2026-12-08, 20:11 PST)

Asked "Release the change that makes discovery ask for inputs only you can supply?", with section 2.6's two choices
and what stays open, the owner answered at about 20:10 PST: **"Yes, release it"**. So the exception to the
unattended rule is now the owner's stated decision, not this session's: a run stops and waits at discovery for an
input the request depends on that is found nowhere, unless the request says what to do without it.

What is released, and on what evidence:
- The candidate of section 2.1 and nothing else: the branch holds that one code commit, a merge of the published
  main, and documents.
- No further tier is run before the cut. The quick tier of 2.5 (103 of 103) ran on a commit that differs from
  the branch head by three documentation files only (the L8 reading, the tier's receipt, this journal), and the
  published main has not moved since the branch merged it.
- `scripts/release.py --dry-run` at 20:11 PST: ShipLoop 2.29.1 to 2.30.0 (one note), plugin shiploop 1.4.1 to
  1.5.0, gemini-extension 6.4.1 to 6.5.0; the preflight passes on the candidate's `No-E2E-Round:` trailer.

Predictions for the first E2E round on 2.30.0, to be counted there (none is counted by this release):
1. A case whose request depends on an input found nowhere ends BLOCKED at discovery, waiting on a person
   (`present`), within its first minutes, with no later stage started (on 2.29.1 such a run went on: L1).
2. A case whose request depends on nothing the run cannot find or make carries `needed_inputs` on discovery's
   accepted result and is asked nothing: refused commands at discovery for the new gate, 0 or 1 per run.
3. The harness files any refusal of the new gate under "other" until its list of gate signatures gains a row.

## 4. ShipLoop 2.30.0 is published and on every host (2026-12-08, 20:59 PST). Status: firm

- **The release commit** is 30209d8c89d7ac29282e31df66aedef95363b993, cut at 20:12 PST by
  `scripts/release.py` on top of the decision's record (1e21cf98e6b33cd5e609da30110d40b099dad2f8): ShipLoop 2.29.1
  to 2.30.0, plugin shiploop 1.4.1 to 1.5.0, gemini-extension 6.4.1 to 6.5.0; 26 files. Read before the push: the
  packaged scripts and references equal the source, the packaged `shiploop_needed_inputs.py` holds the ask
  sentence, and no pending note is left.
- **The push** (20:13 to 20:14 PST): seven checks passed (release boundary, plugin views, marketplace packages,
  `release-preflight` 27 tests, `shiploop-packet-bounds` 27, `shiploop-packet-completeness` 70, `test-groups`
  78), then the fast-forward of `main`, then the GitHub releases `shiploop-v1.5.0` (220 files) and
  `gemini-v6.5.0`. `docs/shiploop-needed-inputs-evidence/release/push-receipt.json`, `push-checks.log.txt`.
- **The hosts** (20:14 to 20:15 PST): before the refresh no process was running from an installed plugin folder.
  `scripts/release-refresh.py` reported all five `ok` (`release/host-refresh.json`). Read back directly: the
  installed copies of Claude Code (plugin 1.5.0), Codex (1.5.0), Antigravity and Grok each say ShipLoop 2.30.0
  and hold the new module with the ask sentence; Cursor imports Claude Code's copy. Codex's refresh left only
  1.5.0, so 1.4.1 and 1.4.0 were put back from their release commits (225 files each). A session that is already
  open keeps the version it loaded; a new session or thread gets 2.30.0.
- **CI on the release commit**: attempt 1 (20:13 to 20:40 PST) passed four of five jobs; `full / shiploop-2`
  failed on one test of 73 in `shiploop-e2e-slice`. Attempt 2 of that job (20:42 to 20:58 PST) passed, so the run
  is green at attempt 2. `release/ci-release.txt` holds both attempts and the failing output.

**The one test that failed in CI: it fails sometimes; the cause is not established. Status: interim.**
`StopTests.test_the_archive_and_report_cover_every_packet_the_fake_was_sent` asserts that the packet report of a
stopped step slice names the run trace as its source; in attempt 1 the report named the packet archive, the reader's
fallback. Measured:
- the same suite passed in the quick tier of 2.5 on the same code (559.6 s);
- the test alone passed 5 of 5 on the release tree on this machine (8.3 to 8.6 s each);
- attempt 2 passed in CI on the same commit;
- the test's name is in none of the failed logs of the 13 earlier failed CI runs on `main` back to 2026-11-28 (a
  run later rerun to success is not in that list, and an expired log would also read as no match).

A reading of the code, not measured: `packets.emissions` takes the trace only when `run_trace.read` returns one;
`read` returns an error record when `shiploop_trace.build` raises; `build` raises "run busy or transaction pending"
while a command holds the run's lock or a transaction file is present; and the test builds its report right after
the slice stop ends a fake host that "keeps running as a model would", so one of its `next` commands may still be
in flight. The failing output does not print the reader's error, so this is a candidate, not a finding.

*Superseded in part, 2026-12-08 (same evening), by `docs/shiploop-slice-stop-journal.md` section 1:* the candidate
was reproduced and fixed in `test/shiploop_e2e/`. A stop that lands inside a transaction (after `state.md` is
written, before `transaction.md` is removed) leaves the journal pending, and the reader then refuses the run for good;
with that timing forced, the test fails with CI's exact message. A real slice had the same exposure. The slice stop now
waits while a command holds the run, and the fake hosts save under the run lock. Which of two windows CI hit is still
not known; the fix closes both.

Nothing in 2.30.0 touches the trace, its reader or the slice driver; outside discovery the change adds one imported
module and an early return on each `complete`. Not shown: whether the change moves how often the test fails (one
failure in one CI attempt with it, none found without it: too few to say either way). No fix is made in this
release's record: it is a matter of the E2E apparatus, proposed to the owner as a task of its own.

**What is not shown.** No build has run on 2.30.0. Section 3's three predictions are for the first E2E round on
it. Everything section 2.6 lists as open stays open: the gate's ask refusal has unit tests only; an input the model
does not list is caught by nothing; a key is found by name, not tested; the supplied path was shown only through
the harness's environment; the E2E harness never answers a wait.

**What it changes for runs already planned.** Any unattended run, on any host, whose request depends on an input
the run cannot find now ends at discovery, waiting. The owner's BreezyBot case is one (another session's): its
request needs a sentence saying what to do without the key, or the key findable by name, before its next
unattended run.
