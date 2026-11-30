# Conditional coding practices

Read only the section selected by [Coding guidance](coding-guidance.md#select-guidance).
The active packet, accepted requirements, and existing records remain the
source of authority. Each section asks for a decision only when it changes the
work; it does not require a new abstraction, dependency, or record for its own
sake.

## Existing behavior

Trace the requested change from its entry point to observable results and
identify adjacent callers and consumers. Run the authorized existing baseline
before feature edits, classify any failure, and retain it as a prerequisite.
Reuse the canonical path when it satisfies the requirement. If an apparent
precedent conflicts with the current contract, name the difference and make the
smallest justified correction. Preserve established behavior outside the scope;
incidental cleanup needs its own reason. A no-change outcome is valid when the
requested behavior already exists and is verified.

## Documentation

Use the [documentation contract](testing-and-documentation.md#documentation)
for the existing record shape. Document the information a caller or maintainer
needs to act correctly:
purpose, supported inputs and defaults, results and errors, material side
effects, ownership or lifetime, and recovery limits. Keep the detailed,
non-obvious explanation in one maintained location with exact links to relevant
checks or examples. Update it with the behavior and exercise any changed
example. Prefer a complete readable contract to repeated signatures, jargon,
or line-by-line narration. Evaluate reader success and retrieval cost, not word
count alone.

## Libraries

Inspect the installed or pinned version and supported API before selecting an
approach. Prefer an existing configuration or extension point when it fits. A
small adapter can isolate a real application/library mismatch while preserving
useful error semantics and library-owned behavior such as retries. Do not patch
vendored internals, fork, upgrade, or add a package without an evidenced need.
When a library is unsuitable, record the concrete contract gap, compatibility
and maintenance consequence, and the check for the alternative. Reuse is a
decision, not an absolute rule.

## Composition and layers

Give every changed responsibility a clear owner and a sensible dependency
direction. When both an API/service and UI (or CLI) are in scope, keep domain
decisions, calculations, and validation in pure, transport- and UI-independent
modules behind explicit, versioned/idempotent API or RPC contracts so external
callers, automations, UI controllers, and tests compose one authoritative seam.
Apply two-way structural hygiene (leaving small, already-cohesive files in place
with minimal diff): **consolidate** thin internal pass-through wrappers,
forwarding chains, or duplicate API/UI helpers into one clear owner (preserving
documented public entrypoints, supported consumer import paths, and
caller-observable behavior — characterizing edge behavior first); **modularize**
(split along single-owner seams) when a file, component, or function mixes
unrelated concerns or grows unwieldy to read cold. Prefer declarative
policy/dispatch tables over sprawling `if/elif` chains, and thin adapters around
external platforms with quota-aware batching and replay-safe idempotent retries. Use inheritance only where a framework contract demands it, and never
add empty factories or containers for a hypothetical future.

Which important structural constraint can an existing checker enforce? When
useful, calibrate a repository-scoped rule with prohibited and permitted examples,
including an approved boundary and misleading lookalikes. Include a case exposing
a known limited rule or documented blind spot; use a deficient comparator when
already available or cheap. State supported syntax and unresolved dynamic behavior
before enforcement; structural matches do not prove runtime behavior or
authorization. Do not add a checker merely to restate a preference.

## Namespaces and placement

Code runs in one or more execution environments, and each has its own name
space. The environment is often not the checkout you edit: a remote runtime
reached through an MCP server, API or CLI, a hosted platform, a container, a
browser, or several services of a multi-service system, each with its own
installed libraries, versions, globals and stored names. List every environment
the change runs in or reaches, and inspect each through its actual interface
(see [Platform discovery](platform-discovery.md#discover-before-choosing-a-mechanism));
the local tree does not show what a remote runtime already defines.

For each environment, map what exists before adding a file, module or public
name: the package or directory layout, naming prefixes, what each module
exports, where similar responsibilities already live, and how the runtime
resolves names. Examples of that last point: files that share one global scope,
an import path where a local module can shadow a library, a shell that sourced
files join, platform-wide class or metadata names, page-wide element and style
names. Names are also shared across environments and with other programs:
environment variables, CLI commands, config and storage keys, API routes,
tables, queues, topics and event types. Give each cross-service name one
owning service and a versioned contract.

List the libraries and services the new code imports, is called by, or shares
a space with, in each environment. Check their exported names, reserved
prefixes and conventions; do not shadow, redefine or monkeypatch their names.
Where the house already reaches an outside library or service through an
adapter, use it rather than calling around it.

Give each new name the narrowest visibility a present consumer needs: local or
module-private first, exported only for a named consumer. A public name is a
contract. Place code by responsibility and dependency direction, in the
environment where it must run, next to its nearest collaborators. Forecast
where the next planned siblings will go, from the queued work items and
accepted spec, so the first file does not set a layout the second must break;
do not create empty packages or directories for hypothetical futures. Follow
the house casing and prefixes, and avoid generic buckets (`utils`, `common`,
`misc`) unless the house already uses one with a clear rule. Confirm with each
environment's own check: an import or load test, a deploy validation, or a
search for the new name in that environment and its dependencies. The
[platform cards](coding-guidance.md#conditional-index) give runtime-specific
examples.

## Schema and storage

Start from where each environment actually stores this data and who owns its
shape. Examples: a spreadsheet's header row, a key-value property store, a
platform object and its fields, a database table and its migration tool,
browser origin storage, a document or file format, a message or event payload.
In a multi-service system, find which service owns each entity and which
services only read or copy it. Find any existing schema for the entity and the
destination schema the data must reach, including one that lives only in a
remote environment reached through an MCP server or API. Extend them through
their own change mechanism (migration, metadata deploy, header change, schema
registry), following their names, types, keys and relationships. Do not open a
parallel store or a second source of truth for data that already has a home.

For a new schema, choose the store from the access pattern, volume,
consistency, sharing and permission needs, and lifetime. Define the identity
key, each field's type and whether it is required, uniqueness and other
constraints, relationships, indexes for the planned queries, and a version
marker with a forward migration that readers of older data survive. When
services exchange the data, version the payload and keep old readers working
through the rollout. Stored names (tables, objects, fields, keys, topics) are
namespaces that outlive the code: follow the house prefixes, and treat a rename
as a migration.

Write the storage policy beside the schema: which copy is authoritative and
which are caches or replicas, retention and deletion, sensitive fields and who
may read them, size and quota limits, backup and recovery, and concurrent
writers. Confirm with a round trip through the real store in the environment
that owns it, a migration or deploy validation, and a read of existing data
after the change. The [State and data
assessment](requirements-definition.md#state-and-data-change-assessment) still
rules out persistence the change does not need.

## Flyweight and shared resources

Measure the repeated cost and expected workload before sharing anything.
Consider flyweight sharing when many runtime instances, UI rows/components,
rule definitions, catalog items, or parameterized test cases share identical
read-only **intrinsic** metadata (schemas, badge/column descriptors, compiled
patterns, tier definitions, or baseline test seed records). Freeze or make the
shared intrinsic representation strictly immutable, index it by a complete
deterministic key with bounded retention, and keep instance-specific, mutable,
or caller/tenant-scoped **extrinsic** state (including role or tenant
field-visibility masks) separate or explicitly inside the key. Check
cross-request/tenant isolation and deterministic teardown. Flyweight sharing is
not memoizing RPC results, pooling DB connections, or caching mutable state;
retain ordinary allocation whenever state is small or unique per instance.

## State

Identify the authoritative owner, scope, lifetime, and allowed transitions.
Where applicable, define atomicity, persistence, concurrency, retry or
idempotency, cancellation, and partial-failure recovery. Derived caches need a
validity and invalidation rule; consumers must not become competing authorities.
Validate before irreversible effects and preserve or repair invariants after a
partial failure. Recheck old/new representation compatibility when data
persists. Use the simplest sufficient mechanism: stateless behavior does not
need a store, event bus, or queue.

## Security

For repository changes, identify the affected asset, trust boundary, and
authorized actor. Enforce access on the trusted side for each relevant
operation; input validation and a hidden UI control do not establish
permission. Validate untrusted input, minimize privilege and data exposure, and
keep credentials or private payloads out of source, messages, and diagnostics.
Use established repository security mechanisms where they fit and exercise
allow, denial, and failure behavior with synthetic data. Do not invent custom
cryptography or a global security framework for a scoped code change. This
section guides that repository decision; it is not a substitute for a security
assessment.

## Notifications

Separate accepted work, committed state, external delivery, and user-visible
presentation. Define recipient, event, emission point, ordering or deduplication,
delivery failure, and recovery. Reuse existing channels. Make UI status
truthful, accessible, and proportionate; coalescing visual noise must not drop a
required business event. Logs are not a durable delivery channel. Select
persistence or retry machinery only when the delivery contract needs it, keep
preferences and authority intact, and use controlled recipients or sinks in
tests rather than real sends.

## Logging and debugging

Start from the discovered [observability coverage](service-discovery.md#observability-coverage):
reuse authoritative event owners, existing loggers and sinks, then close only
evidenced owned gaps. Include successful and failed logins where authentication
is in scope; recording an event does not automatically make it an incident.

Follow existing controls and structured conventions. Retain a bounded operation
identity, consequential decision, state transition, and failure cause while
excluding secrets and unnecessary personal data. Distinguish operational logs,
required security audit records, and optional debug detail. Avoid costly
diagnostic construction when debug is off, duplicated stack traces, and
unbounded labels or payloads. A diagnostic failure must not replace the
original error; honor a required fail-closed audit policy explicitly. Investigate
with a small discriminating observation, keep a regression for the cause, and
remove temporary unsafe instrumentation.

## Tool output as evidence

When using a shortened view, which facts and status must remain, and can omitted
required evidence from that exact invocation be recovered? Preserve the command,
exit/signal meaning, required counts/skips, material warnings and failure detail
under existing access, redaction and retention rules. A locator alone is not
recovery: verify it returns the needed evidence. If needed facts are missing and
safe recovery is unavailable, keep the affected claim unverified. Do not rerun an
effectful command to recreate lost output. Pilot filters on relevant failures and
unknown formats before relying on them; smaller output alone does not establish
correctness or net savings.

## Agent and experiment budgets

For affected agent execution or costly trials, which attempts consume budget,
and what happens when usage is missing or the limit is reached? Reuse available
usage records; include observed billed failures and retries, and distinguish
provider-specific or unknown charges after cancellation or delegation. Receipt
replay keeps the same operation identity; a new retry is a new attempt. Reconcile
duplicates and conflicts without inventing zero usage. Define whether the bound
is a post-call threshold or pre-call reservation, including in-flight work and
whether the selected policy stops new calls under uncertainty. Label partial totals
and unmeasured preparation or review costs. This is a scoped decision, not a new
accounting store or scheduler.

## Localization

Find the repository's existing message mechanism first (gettext, ICU
MessageFormat, resource bundles, `i18next`, or the platform's own label or
translation system) and put new user-facing text there with a stable key. Without one, do
not add a framework for a single message: keep messages whole sentences with
named placeholders in one place, so a later catalog is a move, not a rewrite.
Never build a sentence by concatenation or reuse one fragment across sentences;
word order, gender and plural rules differ by language. Select plural and
number, date, time and currency forms through locale-aware APIs, and pass the
locale explicitly rather than relying on the process default. In rendered UI,
allow for text expansion, right-to-left layout and non-Latin input. Keep
translation out of logs, audit records, error codes, identifiers and parsed or
persisted values; translate only at presentation. Test that a message renders
with its placeholders filled, and a pseudo-locale or second locale where the
repository has one.

## Feature flags

Use a flag for a concrete rollout, experiment, or operational-control need.
Define its owner, default, provider-failure and stale behavior, evaluation
scope and context, supported on/off paths, and removal condition. An ongoing
operational flag may instead have a review policy. Keep authorization
independent, avoid inconsistent evaluations within one operation unless the
contract requires them, and ensure both paths remain compatible with persisted
data and recovery. Test flag changes and provider failures. A flag can stop
future behavior; it cannot undo committed data or delivered effects. Prefer
ordinary configuration or code for permanent choices.
