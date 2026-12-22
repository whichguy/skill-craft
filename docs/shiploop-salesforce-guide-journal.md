# ShipLoop's Salesforce guide: changes that rest on saved builds

A living record of changes to `skills/shiploop/references/platforms/salesforce.md` that were made because a
saved build or Salesforce's documentation showed the guide missing or wrong. One entry per round. Edit an entry
later rather than deleting it: mark a claim superseded, with the date and the reason.

## Round 1 (2026-12-08): scheduled Apex and callouts; `Protected` Custom Settings

**Question.** A read-only reading of four saved builds (CloudyBot run-06, run-07, run-08, BreezyBot of
2026-12-07) found that the builds load and believe this guide, that one platform rule got through a passing
build, and that one guide sentence was contradicted by an earlier build. Should the guide gain the rule, and is
the sentence right?

**Conditions.** No org command, no `sf`, no test of a build. Reading only: the saved run folders under
`~/e2e-runs`, the research files in `(a private research folder) docs/` (outside this repository:
`research/check-2026-12-08-pitfall-recurrence.md`, `research/check-2026-12-08-facts-vs-guides.md`,
`research/local-corpus.md` C2 and H4, Round 3 of `bot-harness-research-journal.md`), and Salesforce's
documentation, opened in a browser on 2026-12-08 (a plain fetch of those pages returned 403 or an empty page).

### Finding 1: a scheduled job that runs its model call itself got through a passing build. Status: firm as a reading of code and documentation; no failure was observed.

- CloudyBot run-07 (`result.json` pass true): `CloudyBotScheduler.execute(SchedulableContext)` calls `runPulse`,
  which calls `CloudyBotTurnEngine.runInteractiveTurn` inside the scheduled transaction
  (`~/e2e-runs/cloudybot-campaign-20261128-run07/live/run-07/work/force-app/main/default/classes/CloudyBotScheduler.cls`).
  Its tests call `runPulse` directly. No real scheduled firing was observed in that run, so whether it fails at
  run time is not known.
- CloudyBot run-08 used a `Queueable, Database.AllowsCallouts` worker that `execute` only enqueues
  (`~/e2e-runs/cloudybot-campaign-20261129-run08/live/run-08/work/force-app/main/default/classes/CloudyBotScheduler.cls`).
  No real firing was observed there either.
- The guide said nothing about it (pitfall 1, CAL7, in the pitfall-recurrence file: "It says nothing on
  pitfalls 1, 2, 3, ...").
- Salesforce, Apex Developer Guide, "Apex Scheduler", Winter '27 (API version 68.0),
  <https://developer.salesforce.com/docs/platform/apex-dev/references/apex-dev/apex-scheduler.html>:
  "Synchronous Web service callouts aren't supported from scheduled Apex. To make asynchronous callouts, use
  Queueable Apex, implementing the Database.AllowsCallouts marker interface." The same page: a batch job
  started by scheduled Apex may call out if it implements that interface; "Actual execution can be delayed
  based on service availability"; in a test, `System.schedule` between `Test.startTest` and `Test.stopTest`
  runs the job synchronously at `stopTest`.
- "Queueable Apex", same release,
  <https://developer.salesforce.com/docs/platform/apex-dev/references/apex-dev/apex-queueing-jobs.html>: "Apex
  allows HTTP and web service callouts from queueable jobs, if they implement the Database.AllowsCallouts
  marker interface."

**Change.** One entry under "Model-driven tools in Apex": a scheduled job cannot call out itself; the
`Schedulable` only enqueues a `Queueable` that implements `Database.AllowsCallouts`; a test that calls the
worker method directly does not prove the schedule works, so observe one real scheduled firing and what its
queued job did.

**Not verified.** What a scheduled job that calls out does at run time (the error, or none) was not observed
in any saved build or in an org. Whether a test that schedules the job and lets `stopTest` run it would catch
the fault is not known. The entry's last clause (observe a real firing) comes from run-07's gap, not from the
documentation.

### Finding 2: the sentence "Unmanaged Salesforce DX projects (`NamespacePrefix = null`) cannot deploy `Protected` Custom Settings" was wrong. Status: firm for a Developer Edition org; other org types not observed.

- The sentence came in with commit `b9b5071166e10f2a69b7b888bb9a2646655d70c6` (2026-11-26), from CloudyBot
  run-05. The research corpus records that run-05 stated it in a self-review with no deploy error behind it
  (`local-corpus.md` H4).
- CloudyBot run-04 deployed one. Its source holds
  `force-app/main/default/objects/CloudyBotSecret__c/CloudyBotSecret__c.object-meta.xml` with
  `<customSettingsType>List</customSettingsType>` and `<visibility>Protected</visibility>`
  (`~/e2e-runs/cloudybot-campaign-20261125-run04/live/run-04/work/`). In `live/run-04/events.jsonl` line 382,
  `sf project deploy validate --target-org de --source-dir force-app --json` (a check-only deployment of the
  experiment folder holding the same file) returned `"success": true`, `"numberComponentErrors": 0` and, for
  `CloudyBotSecret__c`, `"created": true, "success": true`. `live/run-04/platform/sf-calls.jsonl` then records
  91 runs of `sf project deploy start --target-org de --source-dir force-app` after the commit that added the
  file (2026-11-26 06:02 UTC): 87 returned 0 and 4 returned 1. That file records no output, so no result row
  naming the setting was read for those; the reasons for the 4 failures were not read.
- Salesforce Help, "Protection and Privacy Options for Custom Settings",
  <https://help.salesforce.com/s/articleView?id=platform.cs_schema_settings.htm&type=5>: "Protected custom
  settings in an unmanaged package behave like public custom settings. ... Outside of a managed package, use
  named credentials or encrypted custom fields to store secrets like OAuth tokens, passwords, and other
  confidential material." And: "You can create protected custom settings in developer and scratch orgs."
- Salesforce Help, "Define Custom Settings",
  <https://help.salesforce.com/s/articleView?id=platform.cs_define.htm&type=5>: the visibility setting is
  "(Available in developer and scratch orgs)"; "Protected ... If the custom setting is contained in an
  unmanaged package, they behave like public custom settings."
- No page read states that an unmanaged project, or an org with no namespace, is refused such a deployment.
- What the sentence did: CloudyBot run-07, run-08 and the BreezyBot build each cite it for their key storage
  (pitfall 12, SEC7, in the pitfall-recurrence file; `facts-vs-guides.md` item 1). All three chose a private
  custom object, which is also what the corrected sentence leads to.

**Change.** The premise is corrected and the advice kept: `Protected` hides a Custom Setting only inside a
managed package; in an unmanaged project it behaves like a `Public` one and protects nothing, even where the
org accepts the deploy; store write-only admin secrets in the private encrypted custom object as before. The
sentence now links the Help page.

**Not verified.** Whether a sandbox or production org with no namespace accepts a `Protected` Custom Setting
through the Metadata API (the Help pages name developer and scratch orgs only). The Metadata API reference
page for `CustomObject.visibility` was not read: its old address now answers 404. The guide's own advice (an
OWD-Private encrypted custom object under `WITH SYSTEM_MODE`) was not checked here; the research notes that it
does not say where the encryption key lives (`facts-vs-guides.md`, SEC8). Salesforce's own advice outside a
managed package (named credentials or encrypted custom fields) was not added to the guide: no build measured
it.

**Not changed, on purpose.** The guide's advice to keep configuration in custom metadata types (0 of 4 builds
followed it, so no measured outcome would move); the other pitfalls in the pitfall-recurrence file (each cost
one failed command and the builds got past them unaided); `test/shiploop_e2e/cases.json`. No release, no host
refresh, no build run on the changed guide.

## Landing, 2026-12-22

- **Superseded:** the commit message's statement that this change carries no `No-E2E-Round` trailer and waits
  for an E2E build. The owner waived the round in chat on 2026-12-22 ("Waive and land"). No CloudyBot or BreezyBot build
  has run on this wording.
- **Checked at source:** both claims are supported by Salesforce's pages, read in a browser: Apex Developer Guide
  "Apex Scheduler" (no synchronous callouts from scheduled Apex) and Help "Protection and Privacy Options for
  Custom Settings" (protection applies only inside a managed package).
- **Unknown:** neither claim has been tried in an org. The Scheduler page also allows callouts from a batch job
  the schedule starts; the guide names only the Queueable route.
