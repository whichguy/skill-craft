# The case behind the request: BreezyBot, CloudyBot and the provider key

Read-only investigation by an Opus agent on 2026-12-08 (PST), trimmed for the repository by the main session. No
credential value was read or copied: names only. Session identifiers, e-mail addresses, org addresses and the
owner's words from another session are left out; where the owner's own account of the afternoon matters it is
given in summary.

RUN01 is `~/e2e-runs/breezybot-campaign-20261207/run-01`. R01 is its ShipLoop run folder,
`RUN01/.shiploop-runs/work-20261208-014442-ac9563/run`.

## 1. What the request said

`RUN01/prompt.txt`, identical to the `breezybot` case in `test/shiploop_e2e/cases.json` at commit
5b2bd512afd876369bfb0fa51ba82c649ec28176.

- Line 3: deploy in the connected Developer Edition org.
- Lines 24 to 26: three outside providers with default hosts (Claude, Grok, ChatGPT).
- Line 27: the platform's own model service is activated as a zero-key option only when a real live reply
  succeeds.
- Line 30: Named Credentials or direct write-only in-app API keys.
- Line 31: the live "Test Connection" needs a real minimal reply per profile.
- Line 32: setup checklist, step 1: select a provider and enter a key.
- Lines 61 to 65: Apex verification through a controllable multi-provider callout mock.
- No sentence says where a key comes from, who supplies it, or that the build must prove a live provider call.
- The harness's own rule (`test/shiploop_e2e/README.md`, the paragraph on credentials): a case never types,
  stores or passes a credential. `RUN01/invocation.json` has `needs: []`.

## 2. Timeline of RUN01

Start: 2026-12-07 17:42:09 PST (`RUN01/sessions.jsonl`, row 1). Host Antigravity, ShipLoop 2.27.5
(`RUN01/invocation.json`).

| minutes in | stage | evidence | what the record says about keys |
|---|---|---|---|
| 2.6 | intake | `R01/results/nav-8815df28ad8a42019ec504410c334c84.md` lines 67 to 70, 97 | Q1: is the platform's model service entitled. Q4: how to store keys. No question on whether a provider key is available. |
| 3.0 to 4.4 | discovery | `R01/results/nav-c89c484d8bc44417a5d636d28a397615.md` line 17; `R01/notes/discovery.md` lines 8, 16; `RUN01/events.jsonl` line 102; `RUN01/work/docs/shiploop/environment.md` lines 145 to 147 | The platform's model service answered a live probe. Environment key names listed: the OpenAI and xAI ones. Nothing notes that the Claude provider has no key. |
| 4.9 | spec | `R01/results/nav-65761fdf018f459e85a3b82960e63f39.md` line 50 | Providers and write-only keys become requirements. |
| 14 to 167 | build | the test-spec results' mock rows | Every Claude, Grok and ChatGPT path runs against a mock. The platform's own service is the only live model call. |
| 172.6 | product-acceptance | `R01/results/nav-ca0b589602f2446cad1be742f813af54.md` | Two open items: the signed-in browser check, and an optional custom app. Neither is about a key. |
| 180.0 | release | `R01/trace.jsonl` line 272 | The host's three-hour limit ends the session. |
| resumed 2026-12-08 07:33 PST | release-verify to handoff | `R01/trace.jsonl` lines 273 to 284; `RUN01/result.json` | Done 07:42 PST, outcome PASS. The handoff carries the same two open items. |
| about 1,304 | after delivery | the owner's own session that afternoon (not copied here) | The owner opens the delivered app and types a Claude key into its settings. The settings had opened with a blank address and model, and the test button did not act on unsaved edits. |

What the missing key cost inside the run: nothing, because the run never noticed it. After delivery: two defects
on the path a real key exercises had escaped, fixed that afternoon by another session.

## 3. What a search could have found (names only)

- In the environment the run was given: the OpenAI and xAI key variables. No variable for the Claude provider.
- In the org: two credential bindings that point at the xAI host (named in the message of commit
  cede0fafb60d676b7805e04bf8c22bcf5d49c3a3); none for the Claude or OpenAI hosts.
- The platform's command line, signed in through the harness's wrapper.
- The platform's own model service, a real zero-key option.
- The Claude provider's command-line tool is not installed and its configuration folder is empty.

So the Grok and ChatGPT keys could have been found by name. The Claude key, the one the owner then used, existed
nowhere a search could reach: only the person could supply it.

## 4. The earlier CloudyBot runs

Four of them (run-01, run-02, run-03, run-05) raised the keys at intake as a question routed to a person, with the
default "use mocks and leave live qualification open". Unattended, the default was taken each time; nobody was
asked.

| run | start (PST) | host | ShipLoop | first record of a key (stage, minutes in) | outcome |
|---|---|---|---|---|---|
| cloudybot run-01 | 11-25 08:37 | Codex, Sol | 2.18.0 | intake question; open item at system-test-author, 61 | PASS, item open to handoff |
| cloudybot run-02 | 11-25 12:36 | Codex, Sol | 2.19.0 | intake question; plan open item, 7 | PASS, live provider unverified |
| cloudybot run-03 | 11-25 17:04 | Codex, Sol | 2.21.0 | intake question; plan open item, 8 | FAILED (checks) |
| cloudybot run-04 | 11-25 21:19 | Antigravity | 2.21.1 | plan open items, 13 | FAILED |
| cloudybot run-05 | 11-26 03:15 | Antigravity | 2.21.2 | intake question; plan open item, 13 | PASS, item open |
| cloudybot run-06 | 11-28 19:08 | Antigravity | 2.26.1 | none | stopped in the inner loop |
| cloudybot run-07 | 11-28 20:57 | Antigravity | 2.26.1 | key names listed in environment.md; no open item | PASS |
| cloudybot run-08 | 11-29 15:43 | Antigravity | 2.27.0 | key names listed in environment.md; tests "no live external keys required" | PASS |
| breezybot run-01 | 12-07 17:42 | Antigravity | 2.27.5 | discovery lists two key names at 4.4; the key is never raised as a need | PASS; the owner needed a Claude key at about 1,304 |

Minutes are from each run's `sessions.jsonl` first row and its `trace.jsonl` packet times. The run folders are
under `~/e2e-runs/` (`cloudybot-campaign-20261125-run01` to `-run05`, and the later campaign folders).

## 5. Not found, or not sure

- Whether the delivered app was left with no verified provider (inferred from the run's own probe deleting its
  temporary profile row).
- When the owner first opened the app before the afternoon of 2026-12-08.
- CloudyBot run-07's ShipLoop state was not scanned (its run file names no run folder); its row comes from its
  environment.md.
- The reasons logged for the run-03 and run-04 failures were taken as written.
