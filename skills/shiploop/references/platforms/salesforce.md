# Salesforce development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when
the runtime or boundary changes. Identify the Apex/LWC boundary, transaction
entry point, API version, and permission context. Verify the selected API
version and supported access mode before relying on a default; do not copy an
obsolete assumption that all work is system mode. Record sharing, object
permissions, and field permissions as separate requirements. Use supported
user-mode operations or deliberate field-sanitization and error behavior as
appropriate; `with sharing`, a visible control, or a passing mock alone does
not establish CRUD/FLS enforcement. [Salesforce's secure Apex guidance](https://developer.salesforce.com/docs/platform/lwc/guide/apex-security.html)
is the version-sensitive starting point.

Design collection-based entry points. Inspect query/DML placement and
transaction-wide consumption under realistic bulk input, including existing
automation, ordering, duplicate handling, partial-success policy, and useful
errors. A single-record unit test cannot prove bulk safety.

In LWC, preserve public and wire-data ownership and use the actual cache-refresh
mechanism for the source. Check asynchronous success, failure, stale results,
and rendered states. When an LWC modal or child panel mounts before asynchronous
readiness or permission checks resolve, react to `@api` property transitions via
getter/setter pairs (or conditional mounting) so defaults and server records
hydrate automatically on open instead of relying solely on a one-shot
`connectedCallback()` check; sync native `<textarea>`/`<input>` DOM `.value`
explicitly when clearing controlled drafts after submit. JavaScript doubles do
not establish Apex execution, permission behavior, governor use, or org behavior;
exercise those boundaries in an identified disposable org when required.

Apex class, trigger and metadata API names are org-wide unless a package
namespace prefix qualifies them; check the org and installed packages for a
clash before choosing one. In a managed package, a `global` member is a
permanent contract once released, so prefer `public` until a subscriber needs
it. Without a package namespace, LWC components share the org's default `c`
namespace.

Model stored data in the org's schema: extend an existing standard or custom
object before creating one, and choose field types, required flags, uniqueness,
lookup or master-detail relationships and sharing deliberately; renaming a
custom field's API name breaks the code, reports and integrations that use it.
Keep configuration in custom metadata types, which deploy with the code, rather
than in records.

## Model-driven tools in Apex

When an assistant that calls an LLM runs inside the org and its tools execute
in Apex, apply [LLM and agentic systems](llm-and-agents.md) with these platform
facts:

- **One model call per transaction, callout first.** Apex refuses a callout
  after uncommitted DML, and one transaction has 120 seconds of callout time in
  all. Call the model, then run the tools it asked for, store, and return; the
  client starts the next step. Never retry a callout inside the same
  transaction.
- **Run every tool as the user.** Pass `AccessLevel.USER_MODE` to
  `Database.query`, `Database.countQuery`, `Search.query` and every DML
  statement. In user mode a query that names a field the user cannot read
  fails; report those field names rather than a generic error.
- **Run the model's SOQL as written.** An appended `LIMIT` makes the platform
  reject an aggregate without `GROUP BY`, such as
  `SELECT COUNT(Id) n FROM Account`. Cap rows while reading (a SOQL for-loop
  that keeps the first N and counts the rest) and report how many were
  returned, how many matched and whether the result was cut. Run a bare
  `SELECT COUNT() FROM ...` with `Database.countQuery`.
- **Arbitrary record writes need no generated Apex.** One fixed routine can
  turn each operation's JSON into a record with
  `JSON.deserialize(JSON.serialize(fieldMap), SObject.class)`, where the map
  carries `attributes.type`; the platform converts dates, numbers, booleans and
  Ids to each field's type. Run the list under a savepoint and roll back on any
  failure, or always for a dry run, in which validation rules and automation
  still fire. A platform event published immediately is not undone by the
  rollback.
- **A governor-limit exception cannot be caught.** Before selecting or
  changing rows by a condition the model supplied, count them with
  `Database.countQuery`, compare with what the transaction has left (`Limits`),
  and return a clear failure when they do not fit. Queries are limited per
  transaction as well, and a preview or a write by condition spends one or two
  per operation. An aggregate other than a bare `COUNT()` counts every row it
  reads against the query-row limit.
- **Keep the model's response out of the tools' transaction.** A limit
  exception rolls back everything the transaction stored. Store the response
  in one transaction and run its tools in the next, so a tool the platform
  aborts can still be answered with a failure result. Split one response's
  tool calls across transactions when a tool that calls out follows one that
  writes.
- **The conversation must fit the heap.** The stored messages and the request
  body built from them share one transaction's heap; compact before that
  bound, not only before the model's context limit.
- **Files stay in Salesforce Files; the conversation holds a reference.** One
  callout's request or response may be at most 6 MB in synchronous and 12 MB
  in asynchronous Apex, it counts toward the heap, and the whole conversation
  is sent again on every call. Keep an image or document as a
  `ContentVersion`, store its Id, media type, size and checksum on the
  message, and build the provider's block when the request is built. Apex has
  no image library, so size an image in the browser before it is uploaded.
- **A scheduled job cannot call out itself.** Synchronous callouts are not
  supported from scheduled Apex
  ([Apex Scheduler](https://developer.salesforce.com/docs/platform/apex-dev/references/apex-dev/apex-scheduler.html)).
  A `Schedulable` whose work needs a model or HTTP call only enqueues a
  `Queueable` that implements `Database.AllowsCallouts`, and that job makes
  the call. A test that calls the worker method directly does not prove the
  schedule works: observe one real scheduled firing and what its queued job
  did.
- **One step per test method.** A callout after DML fails inside a test too,
  so seed the stored conversation before `Test.startTest()` and run one step.
- **Text search.** In SOSL a trailing `*` switches spelling correction off, so
  run the typed form and the prefix form and merge the results by Id. Inside an
  Apex test SOSL returns nothing unless the test sets fixed search results.
- **Anonymous Apex cannot be started from Apex** except by a callout to the
  org's own API as the user. It needs the Author Apex permission and runs in
  another transaction, so it shares no savepoint and has no preview.

## Service discovery

Before choosing component, tab or app names, list what the target org already has
(`sf org list metadata --metadata-type LightningComponentBundle`, `CustomTab`,
`CustomApplication`). A Tooling query on `CustomTab.Name` returns INVALID_FIELD,
so use the metadata listing for tab evidence. Treat another ShipLoop run against
the same org as a naming constraint: pick names it does not use.
Separate the deploy from each visibility step (permission-set assignment, app or
tab access): each is its own command with its own authorization, planned by name
at release-plan.

A consumer entry is source metadata, not a side effect. `lightning__Tab` in a
component's `js-meta.xml` only makes the component eligible for a tab; it creates
no tab anyone can open. Plan the entry as files at step-plan: a `CustomTab`
(`tabs/<Name>.tab-meta.xml`) and, when the design needs one, an app
(`applications/<Name>.app-meta.xml`) that lists the tab, plus the permission set
or profile visibility that shows them. Confirm the tab with
`sf org list metadata --metadata-type CustomTab --target-org <alias>` and look
for its API name. The Tooling `CustomTab` query returns no rows for a Lightning
component tab and would stay red after a good deploy. Run that confirm once at
release-check, beside `sf project deploy validate` (the dry-run). Record actual org state,
not forced absence. The metadata query provides presence evidence only; obtain separate
identity evidence for the requested revision. Apply the
[shared release-state/check rule](../testing-and-documentation.md#release-entry-and-release-check).
At release-plan,
`consumer_entry.how` names the App Launcher entry and its URL path
(`/lightning/n/<TabApiName>` for a component tab), and `sources` lists the tab
and app files.

When Salesforce is an affected service boundary, apply the conditional
[service discovery guide](../service-discovery.md). Record the observed selected
tool or supported route, current org/role evidence, and the separate authority
needed for metadata/schema, configuration, and record CRUD. An MCP inventory or
developer deployment identity does not establish the runtime caller's access.
For incremental work, reconcile prior accepted intent, current local source or
metadata definition, observed org state, and the requested delta; preserve
unrelated fields and automation. A safe authorized metadata/state read is
discovery evidence, not authority to mutate the org.

For each runtime read, record sharing, object CRUD, and field-level security
(FLS) separately. `with sharing` alone does not establish CRUD/FLS enforcement.
If caching is selected, identify its actual native owner and refresh mechanism:
do not attach generic invalidation plumbing to Apex wire results or Lightning
Data Service without verifying the selected source's supported refresh path.
For an asynchronous metadata deployment or background operation, an accepted
request/ID is not final status; retain the terminal status and authorized
read-back.

Example: before adding `ReviewStatus__c`, inspect the selected object's current
metadata and preserve an observed `Consent__c` field and automation. Plan an
additive change, keep remote records authoritative through the current runtime
adapter, leave a cache conditional on authorization/invalidation evidence, and
verify the final metadata/status read-back for the intended role.

## Testing

Apply [target-native test selection](../repeatable-test-suites.md#select-target-native-tests)
to the affected repo/org metadata and actual deployment route. LWC Jest checks
components locally; Apex tests execute in the org; browser checks observe the
Lightning consumer. None substitutes for the others' required boundary.
Select Apex coverage for changed or affected Apex behavior, or when the actual
deployment/packaging/CI gate requires it. Check the payload, target environment,
effective test level and applicable coverage rule rather than inferring them
from an org label. A verified LWC-only development deployment with no affected
Apex and no Apex test gate may exclude Apex tests; do not add Apex or empty test
classes to fill an inventory. Reopen that exclusion when its basis changes. When
a target-native deployment validation (`RunSpecifiedTests` or `RunLocalTests`)
fails on Apex tests or code coverage, do not silently downgrade the deploy to
`--test-level NoTestRun` (or a weaker test level) and report release
verification as clean, and never close an open assumption about a failed
deployment/coverage gate via prose distinction alone: either add or fix tests
(exercising scheduled, queueable, and callout code through injectable test seams
rather than `Test.isRunningTest()` early-return skips) until the target-native
validation deploy passes, or carry an explicit pending `unverified` entry
through `handoff` (unless an explicit user waiver in the session authorizes
waiving the gate) citing the failing validation output and why `NoTestRun` was
used.
[LWC testing](https://developer.salesforce.com/docs/platform/lwc/guide/testing)
and the [deployment command's test-level contract](https://developer.salesforce.com/docs/platform/salesforce-cli-reference/guide/cli_reference_project_deploy_start.html)
are starting points; verify the rules for the operation actually selected. Local
LWC unit tests must exercise cold-mount `@api` prop transitions (such as
`isAdmin=false`, `isOpen=false` at `connectedCallback()` -> async readiness flips
`isAdmin=true` -> user opens modal) without pre-setting post-load props prior to
mount or manually calling internal loader methods from the test, verify that
combined Save/Test actions persist dirty endpoint/model edits even when write-only
key fields are empty, and assert that rendered composer/input DOM `.value` resets
cleanly after submit.

`Protected` visibility hides a Custom Setting only inside a managed package: in an unmanaged Salesforce DX project (`NamespacePrefix = null`) a `Protected` Custom Setting behaves like a `Public` one and protects nothing, even where the org accepts the deploy ([Salesforce's visibility rules](https://help.salesforce.com/s/articleView?id=platform.cs_schema_settings.htm&type=5)). Store write-only admin secrets in an OWD-Private encrypted Custom Object (`Text(Encrypted)` or AES256) with zero tabs or PermissionSet grants and server-side `WITH SYSTEM_MODE` custody (never returning raw secrets to clients, logs, or exports).

ShipLoop reads a focused Apex test's outcome from the runner's own pass or fail
mark on the line that names it, so record the command with a reporter it can
read and with coverage collection enabled:
`sf apex run test --target-org <alias> --class-names <TestClass> --synchronous
--code-coverage --result-format tap` prints an `ok` or `not ok` line per test, which ShipLoop
reads and counts, so a `not ok` test fails the command even when it exits 0, and
populates `ApexCodeCoverageAggregate` so aggregate and per-class coverage can be
re-checked after the final test additions rather than assumed from pass counts.
Note that `--synchronous` accepts only a single `--class-names` class; running
multiple Apex test classes requires
`sf apex run test --target-org <alias> --class-names <ClassA> <ClassB> --wait 10 --code-coverage --result-format tap`.
The default table and `--result-format human` put the outcome word after the
test name, which ShipLoop does not read. ShipLoop still accepts a focused
command that uses them when it exits 0 and its output names every listed test
ID: only the exit code then catches a failed test (a wrapper or pipe that hides
the exit code lets the failure pass), and no test count is read, so its
`min_tests` is not checked. An Apex test runs the code already in the org,
which holds the item's change, so it is a remote test (Remote tests below): the
test stage's base run does not run it, and the mutation check (it changes a
local copy the org never sees) records why it skipped it. The candidate run
carries the proof.

For a Lightning consumer, distinguish the org/instance identity from the
feature's authenticated entry: an app, custom tab, component or other supported
page. Use supported navigation (for example a generated `PageReference` URL)
and verify the destination after redirects, with the intended user's role,
visible feature and required interactions. Preserve a non-secret usable route
in the handoff; an instance home alone is not the app link. A custom tab in an
existing shell can be correct; verify a particular app/navigation identity when
the accepted design requires it, without inventing an org-wide branding rule.
Do not hard-code a Salesforce hostname as the universal consumer boundary.
[Salesforce navigation](https://developer.salesforce.com/docs/platform/lwc/guide/use-navigate-basic.html)
and [page types](https://developer.salesforce.com/docs/platform/lwc/guide/reference-page-reference-type.html)
define the supported navigation contract. This supplements the generic
[browser evidence guidance](../testing-and-documentation.md#lightweight-and-browser-checks).

Lightning Web Components hosted inside Salesforce Lightning Experience must compose
standard chrome, forms, tabs, modals, icons and tactile surface elevation from
Salesforce Lightning Base Components (`lightning-*`) and SLDS design tokens /
styling hooks (`--slds-g-*`) rather than flat raw HTML controls. Use CSS Container
Queries (`container-type: inline-size` / `@container`) instead of viewport `@media`
queries for narrow Utility Bar popovers and Record Page sidebars, because viewport
`@media` does not trigger on wide desktop monitors. Activate any custom `RecordPage`
`FlexiPage` via `<actionOverrides>` in the `CustomApplication` (or Org Default);
an unactivated `FlexiPage` file is invisible to users.

Attempt the intended UI entry first in the selected browser context. Always prefer
real browser-based Lightning UI verification whenever any browser route is
reachable: probe OS-standard browser install paths (such as
`/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` on macOS or
`/usr/bin/google-chrome*` / `chromium*`) paired with `npx playwright` or a small
headless CDP script and host-exposed browser tools rather than stopping after
`which playwright chromium google-chrome`. If sign-in is needed, discover whether
the authorized `sf` CLI already has authentication for that exact org and test
user. Its supported `org open` flow can reuse that session; record the alias and
non-secret page path and verify the resulting UI identity and role.
`sf org open --target-org <alias> --url-only --path /lightning/n/<TabApiName>`
returns a one-time front-door URL, which is a session credential: fetch it strictly
into memory or a private stdin/env handoff consumed directly by the headless browser
test script without printing, logging, or returning it in command output, browser
traces, or model-visible tool arguments. The ordinary `org open` browser handoff is
another option when the host supports and authorizes that route. Do not bypass a
run guard that denies either operation. If the CLI has no usable permitted session,
consider the discovered SSO or credential-provider route and ask only for the
necessary user action (naming the exact Org/Setup path, Login URL, or CLI command to
authenticate). After sign-in, retry the same feature entry and interaction; a
logged-in org home, static LWC regex scan, or successful CLI command is not rendered
UI acceptance.

For live external LLM/API integrations in a Salesforce org, proactively inspect
existing non-secret credential metadata before declaring credentials absent:
- Query `NamedCredential` and `ExternalCredential` (`sf data query -t -q "SELECT DeveloperName, Metadata FROM NamedCredential WHERE ..."` one row at a time for URL targets and `AuthHeader`/`NamedPrincipal` presence without ever printing secret values), `RemoteProxy`, and `PermissionSetAssignment` / `SetupEntityAccess` for the target user;
- Check relevant local environment variable names (`env | cut -d= -f1`, never printing values) and reuse or privately wire an authorized dev/test binding when already available;
- If an external key still must be supplied by the user, guide them to the exact destination (Setup -> Named Credentials / External Credentials or the app's Admin Settings Studio key entry, plus the provider console URL and required API scopes) and state what reply resumes verification.

See the official [org open command](https://github.com/salesforcecli/plugin-org#sf-org-open).

## CLI login

The CLI encrypts its org logins with a key that, on macOS, lives in the login keychain (service `sfdx`, account
`local`), so only the HOME that holds the login can use them. In any other HOME (an isolated host profile, a sandbox,
CI) the first org command makes a new key and asks the keychain to store it; with no keychain there, macOS shows a modal
"Keychain Not Found" dialog ("A keychain cannot be found to store "local"") and the command waits until someone answers.
An `sf` command that hangs in such a HOME is waiting on that dialog, not on the org. Run org commands where the login
lives. A HOME that must stay separate sets `SF_USE_GENERIC_UNIX_KEYCHAIN=true`: the key goes to `<HOME>/.sfdx/key.json`
and a command without a login fails at once. Never set it in the HOME that holds the login: the CLI would stop reading
the keychain key and could no longer decrypt the saved logins.

## Tool state

The `sf` CLI writes its own state inside the project: `.sf/` (org source tracking, caches) and `.sfdx/`. Both belong in
`.gitignore`, never in a commit. `sf project generate` writes a `.gitignore` that lists them; a project written by hand
adds the two lines itself. Unignored, they change whenever an `sf` command runs, and ShipLoop's checks read them as
product changes (a live run's Improve review was refused for `.sf/orgs/<id>/localSourceTracking` files).

## Remote tests

These commands test the code deployed to the org, not the checkout. ShipLoop's mutation check (which changes a copy
of the checkout) cannot judge them and records why it skipped, and the test stage's base run does not run them: the
org already holds the item's change, so a new test would pass there, and the run would deploy the base's files. Local
tests, such as Jest for Lightning web components, are still mutation-checked and base-run.

- `sf apex run test`
- `sf apex run`
- `sf project deploy validate`
- `sf project deploy start`

## Remote-only source extensions

Source files with these extensions execute only in the Salesforce org, never in a local checkout test runner: when remote test commands are skipped on a mixed local-and-org item, ShipLoop's mutation check samples local source files instead of these.

- `.cls`
- `.trigger`
- `.xml`

## Consumer entry access (read-only probe)

A deployed tab or app is hidden from a user whom no profile or permission set
grants it: the URL path answers "Page does not exist" and App Launcher lists
nothing, although the metadata is in the org. Probe it read-only and grant
nothing; a missing grant is a prerequisite with its owner, not a step to take.

At prepare, name the consumer user and what they hold:
`sf data query --target-org <alias> --query "SELECT Id, Username, Profile.Name FROM User WHERE Username = '<username>'"`
(the username `sf org list` shows for the alias; not `sf org display`, whose
output can carry a session token), then
`sf data query --target-org <alias> --query "SELECT PermissionSet.Name, PermissionSet.IsOwnedByProfile FROM PermissionSetAssignment WHERE AssigneeId = '<user id>'"`
(the profile appears as the permission set it owns). A new tab or app is
visible only through a profile or permission set that names it: record that
grant under ## Access and accounts, with who may create and assign it.

At release-check, rerun both and query the tab's visibility for those
permission sets:
`sf data query --target-org <alias> --query "SELECT Name, Visibility, Parent.Name FROM PermissionSetTabSetting WHERE Name = '<TabApiName>' AND ParentId IN (SELECT PermissionSetId FROM PermissionSetAssignment WHERE AssigneeId = '<user id>')"`.
`DefaultOn` or `DefaultOff` is visible; no row is hidden, so after the release
the user cannot open the tab unless the release itself grants it (a permission
set in the candidate and its assignment, each planned by name at release-plan).
Check the app and the Apex classes the page calls the same way, through
`SetupEntityAccess` rows (`SetupEntityType` `TabSet` for an app, `ApexClass`
for a class) for those permission sets. Field names move between API versions:
confirm them with `sf sobject describe --sobject <Object> --target-org <alias>`
before relying on a query. A gap the run may not fix stays open with its
owner, and release-verify's person ask starts there: step 1 is the App
Launcher entry and its URL path, and what to answer when the page does not
exist.

When an authorized release or setup step assigns a permission set, note that
`sf org assign permset` exits non-zero if the user already holds it
(`Duplicate PermissionSetAssignment`). Check `PermissionSetAssignment` first so
repeatable steps and proofs stay idempotent.
