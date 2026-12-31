# Test runners

Use `bash test/run-all.sh --group quick --changed-from origin/main` for fast,
targeted feedback and `bash test/run-all.sh` for complete hermetic regression. Local runs and GitHub CI
use the same [suite catalog](suite_catalog.py). A pass means the selected checks
passed; offline fixtures do not establish live model or host behavior. Use Python
3.15 or newer for local checks, installing it locally and putting its `python3`
first on PATH if needed; no particular Python manager or new dependency is required.

The hermetic runner sets `SHIPLOOP_PROGRESS=off` for ordinary suites so disposable
run fixtures do not leave background HTML observers. The progress integration
suite explicitly enables the default observer and stops its own processes.
For a focused non-progress suite, the same environment variable can suppress
automatic observation without changing workflow behavior.

Each suite also runs with a private `XDG_STATE_HOME`, and without an inherited
`UNTIL_LOOP_STATE_DIR` or `SHIPLOOP_KEEPALIVE_HOME`. A suite that leaves
anything in that home fails, and the failure names the files. Two stores live
there, keyed to the host session the suite runs in. Until Loop keeps session
stacks there, and a SessionStart hook offers an active one to the next real
session as saved work. ShipLoop's keepalive keeps per-session health records
there. A suite run inside a Claude Code or Grok session inherits that session's
markers. Without isolation, its records would land in the developer's
`~/.local/state` under the live session's key.

A suite that runs ShipLoop or Until Loop calls `state_home.isolate()` once at
module level, before anything copies `os.environ`. That gives the suite's
process, and every process it starts, a private `XDG_STATE_HOME`, so a focused
`python3 -B test/<name>.test.py` run is protected too. A private `HOME` alone is
not enough, because `XDG_STATE_HOME` takes precedence over it.

| Selection | Command | Scope |
|---|---|---|
| Focused | `python3 -B test/<name>.test.py` | One module; useful while changing its contract |
| Quick | `bash test/run-all.sh --group quick [--changed-from REF]` | A fixed light baseline (3 core, the mock replay, 10 ShipLoop boundary suites) plus light suites matching files changed since REF and directly changed heavy suites, uncommitted and untracked included |
| Short | `bash test/run-all.sh --group fast` | Every suite recorded at 15 s or less, plus `head-order`; CI runs it beside ordinary quick and full checks |
| Quick shard | `bash test/run-all.sh --group quick-1 --changed-from REF` (or `quick-2`) | Deterministic balanced half of the same quick selection; together exhaustive and disjoint, in catalog order |
| Smoke | `bash test/run-all.sh --group smoke` | The fixed quick baseline, independent of changed paths |
| Affected | `bash test/run-all.sh --group affected --changed-from REF` | Quick minus smoke; disjoint from smoke and their union equals quick |
| Prompt | `bash test/run-all.sh --group prompt [--changed-from REF]` | The four packet-rendering suites (`packet-completeness`, `step-packets`, `packet-recut`, `head-order`) and the packet obligation ledger (`packet-obligations`, whose anchors are literal prompt phrases), about 25 s, plus the light suites whose own files changed since REF: the loop while editing a ShipLoop prompt or packet source; quick is still the gate before a push |
| Ask-Agent component | `bash test/run-all.sh --group ask-agent` | Supported helper tests and ShipLoop consumers |
| Composition component | `bash test/run-all.sh --group shiploop-composition` | Chain and Improve integration boundaries |
| Release | `bash test/run-all.sh --group release` (`release-1` to `release-8` in CI) | Every suite but the 26 long ones in `_NIGHTLY_IDS`; what a release waits for |
| Full hermetic | `bash test/run-all.sh` | Core, all ShipLoop suites and the source E2E apparatus |
| Installed or live | `bash test/run-integration.sh --help` | Selected real host, engine, installed package or credentials; opt-in |

```mermaid
flowchart TD
    Change[Change under test] --> Local[Focused or quick checks locally]
    Local --> Push[Pull request or main push]
    Push --> Card[One prompt-only card with optional notes]
    Card --> Focus[Frontmatter, packaging, invocation and direct readers]
    Push --> Quick[Other ordinary changes run fast and quick]
    Quick --> Release[scripts/release.py release commit]
    Release --> Gate[Release tier: every suite but the long ones]
    Daily[Daily schedule] --> Full[Full hermetic regression]
    External[Current dependency or live boundary] --> Explicit[Separate explicit qualification]
```

**One prompt-only skill.** An edit to an existing `skills/<leaf>/SKILL.md`
with optional `changes/<leaf>/*.md` notes uses one `quick / card` job.
For example, a Shape and Ship edit runs `skill-frontmatter`, `marketplace-package`
and `installed-skill-invocation`. The package suite checks its delivery boundaries.
Every additional directly targeted suite runs too, even a nightly one. Register
direct readers in `_PATH_SUITE_IDS` because the generic filename `SKILL.md`
cannot identify them. To reproduce the selection for a qualifying edit, use
`bash test/run-all.sh --group card --changed-from origin/main`.

Both revisions must declare a regular prompt-only card. New, deleted, mixed,
ambiguous and script-backed changes retain the broader route. The release
boundary and full escalation precede this decision.

Other ordinary pull requests and `main` pushes run the short suites (the `fast` group,
about 3 minutes in CI) and, beside them, the quick tier: the fixed baseline
plus the suites that match the changed files (a changed suite runs itself; a
changed file selects the suites named after it, so `shiploop_lint.py` selects
the `shiploop-lint` suite; a change under `skills/<leaf>/` selects the core
suites named after the leaf; a changed file under `skills/`, `agents/`,
`scripts/` or `test/` also selects the suites whose source, or a test helper
they import, names it, so `shiploop_navigator.py` and
`test/shiploop_*_support.py` reach their consumers; ShipLoop's `SKILL.md`,
`references/` and `commands/` select its packet, guidance and package-integrity
suites; its packet sources (`shiploop_prompts.py`, `shiploop_navigator.py`,
`shiploop_stage_spec.py`, `shiploop_loops.py`, `shiploop_narrative.py`) select the
packet-size suites and the packet obligation ledger beside their hub consumers;
and the `scripts/shiploop` entrypoint and `shiploop_protocol.py` select
the fixed hub consumers). Quick eligibility is explicit in `_FULL_ONLY_IDS`:
the seven existing full-only suites remain excluded from indirect targeting;
an exact edit of a cataloged suite runner selects that suite, including the full
apparatus runner. Prompt selections keep their existing light-only policy. Refreshed durations do not
remove coverage. Previously eligible suites now measured above two minutes are
listed in `_QUICK_OVER_BUDGET_IDS`; new over-budget costs require an explicit
coverage decision. A pull request diffs from its merge base and a push
from the previous `main` head. An unknown or non-ancestor range selects full;
manual quick without a parent also selects full. Exact CI infrastructure paths
listed in `ci_policy.INFRASTRUCTURE_PATHS` select full, without broad runtime or
protocol matching. A push that contains a release commit (its
`Skill-Craft-Release:` trailer), even under later ordinary commits, runs the
release tier, unless the same push also changes CI infrastructure, a hub or
anything that selects a long suite, which runs full. The daily schedule runs full. Manual dispatch offers `quick` (the last commit's
changes, promoted to full for unknown ranges or CI infrastructure edits), `release` or `full`. For release pushes, [verified candidate evidence](../docs/skill-release-checklist.md#guarded-publication)
can satisfy the same release matrix after the boundary passes. The plan summary
links that run. All selected jobs must pass.
Ordinary quick runs stay one job unless the catalog-order FIFO estimate for four workers
exceeds 600 seconds. That scheduling threshold is neither a timeout nor a test cap.
Above it, `quick-1` and `quick-2` partition exactly the same selection using
committed duration estimates (60 seconds for missing costs), with no duplicates
at the same runtime. Both receive the planned change base and run concurrently;
the ordinary full groups retain their membership. This is a scheduling pilot;
projected times do not establish a measured CI speedup. The local `python-floor`
selector retains all 76 legacy component suites using the caller's `python3`;
it does not select a separate interpreter or establish minimum-version qualification.

**What a release does not run.** The release tier leaves out the suites listed
in `_NIGHTLY_IDS`: each took over two minutes, among them the keepalive, test
loop, callback contract, navigator contract, several E2E apparatus suites and
the Plan Dispatcher mutants. The owner chose this on 2026-12-22 to shorten
releases, knowing a release can ship a break only those suites would catch; the
next daily full run reports it. GitHub starts that run up to a day late. A red one
opens the issue "Daily full run is red", which a later green one closes;
`release-push.py` also prints the latest result. Before releasing a change to
what a long suite covers, run its file locally. A suite whose recorded duration
is over two minutes needs an explicit entry ([measurements](../docs/release-ci-journal.md)).

Planning checks the release boundary before starting the matrix.
GitHub runner isolation owns each job’s process lifecycle. Source guards run
after the work they verify, and artifacts are retained even on failure.

Server-side merge protection is a separate repository setting; this workflow
does not enable it.

CI uses `ubuntu-latest`, latest stable Python 3 and latest stable Node, resolving
fresh versions through setup actions. Every Python setup uses
`python-version: '3.x'` with `check-latest: true`. ShipLoop itself requires
Python 3.9+, and the source E2E harness requires 3.13+ on macOS (`os.waitid`)
and 3.9+ on Linux; CI exercises latest stable Python on Linux rather than an
older floor. Node uses `node-version: '*'` with `check-latest: true`; a
source-owned guard after every setup rejects prereleases.
Receipts record the versions actually used. Summary counts distinguish selected affected targets, policy-deferred targets and suites assigned to the other quick shard. The summary CLI independently verifies the planned base and change paths before catalog selection. Full runs discard the change base, so their affected change scope is UNAVAILABLE.
Chain and integration suites use the repository's own Plan Dispatcher package
(`skills/plan-dispatcher`), so a dispatcher change is exercised by them at once. Older
package versions are not kept: refusal cases mutate copies of current fixtures.

## Inventory, union and evidence

```sh
bash test/run-all.sh --list
bash test/run-all.sh --group ask-agent --group shiploop-composition --list
bash test/run-all.sh --group quick --changed-from origin/main --output /tmp/skill-craft-quick-unique
bash test/run-all.sh --group shiploop --list
bash test/run-all.sh --group shiploop-1 --list
```

`test/run-all.sh` is the only runner command; it has no ShipLoop-specific
flags. Repeated groups form a union: shared entries run once, in catalog order.
`--jobs N` runs up to N suites at once (default: the CPU count, capped at 8);
each suite is its own hermetic process, and its output, `OK`/`FAIL` line and
receipt record still appear in catalog order, so a parallel run prints what a
serial one prints and exits the same way. `--jobs 1` runs one suite at a time,
each started after the previous one is in the receipt. The closing line gives the
wall time and the three slowest suites, the floor no job count goes under.
Ctrl-C stops the suites already started. `--list` and help execute no suites. Listing prints one row per constituent
entry, with family, ID and command. `core`, `shiploop` and `e2e-apparatus` can
also run separately. The three `shiploop-1`/`2`/`3` groups partition ShipLoop using
checked-in `suite_durations.json` costs and their receipt provenance. Every
ShipLoop suite needs an explicit cost; the deterministic fallback remains for
other scheduling inputs. These are scheduling slices of the same full inventory.

The original `python3 test/shiploop-e2e.test.py` command still runs all 598 harness
tests. The catalog schedules its `analysis`, `hosts`, and `resources` components
once each, so they can run concurrently. Shared fixtures live in
`shiploop-e2e-support.py`; the aggregate preserves imports used by other suites.
Changing any of these files selects the E2E family. The three components count
as one logical consumer when deciding whether a shared source is a hub.

The quick baseline is three core suites (`test-groups`, `ci-policy`,
`skill-frontmatter`) and ten ShipLoop suites
(`no-model-launch`, `navigator-contract`, `navigator-v4`, `stopped-improve`,
`packet-bounds`, `navigator-dry-run`, `status-display`, `narrative`,
`stage-spec` and `planning-handoff`).
The Ask-Agent workspace, delivery and managed-harness checks run in core.

An optional `--output` directory must be new and outside the checkout. It retains
source identity, runtime versions, selected/completed suites, outcomes, durations
and per-suite logs. The runner continues remaining selected suites after a
failure and returns failure overall. CI always renders receipt summaries with
selected/completed counts, selected smoke and affected scopes, other selected
work, deferred targets, failures, unfinished work, slowest suites, runtimes,
source SHA and wall duration. Missing, malformed, stale or incomplete receipts
cannot report success. These are hermetic scopes, not live acceptance; smoke
and affected remain local groups rather than separate CI jobs.
CI uploads these artifacts even on failure
and rejects source drift or new checkout artifacts except Python bytecode under
`__pycache__`. The release boundary step in `plan` requires an exact candidate
and verified ancestor push base, refusing absent, zero, invalid, missing or
unrelated history without a tip-only fallback. PR checks use the validated merge
candidate's first parent; manual and scheduled checks are explicitly not
applicable. It runs
`scripts/check-release-boundary.py --base` over the pushed range. Running the
local suite alone does not perform these additional CI checkout and boundary
checks.

The `e2e-apparatus` family covers the source planning-boundary and
planning-comparison suites (`test/shiploop-e2e-planning-boundary.test.py` and
`test/shiploop-e2e-planning-comparison.test.py`) using synthetic fixtures, with
no model calls. The bundled Grok/GAS audit harness and its `check_suite.py`
runner were retired when `shiploop-e2e-audit` (now `sail-shiploop`) unified around `test/shiploop_e2e/`.

`shiploop-package-integrity` statically checks the ShipLoop package: every
relative Markdown link resolves, every reference is reachable by name from the
card, README, a command, script or hook, `host-hooks.json` names executable
scripts for known events, Python scripts compile and the OpenCode hook parses.
It runs in well under a second and reads files only.

## Check ShipLoop progress-view changes

Run these commands from the selected checkout, in order. Before editing, freeze
the comparison base below (or use the branch's agreed base commit). Keep that
SHA through delivery: resolving `origin/main` again after a push can omit the
changes being checked.

```sh
SHIPLOOP_TEST_BASE="$(git -C . rev-parse origin/main)"

SHIPLOOP_PROGRESS=off PYTHONDONTWRITEBYTECODE=1 \
  python3 -B test/shiploop-progress.test.py
bash test/run-all.sh --group quick --changed-from "$SHIPLOOP_TEST_BASE"
python3 -B scripts/check-release-boundary.py --base "$SHIPLOOP_TEST_BASE"
```

The first command validates and fingerprints the selected package's references;
`--list` executes no tests. Run it before the focused tests so malformed package
links fail early. The focused suite checks startup-link generation and the
observer/HTML contract. The quick tier checks affected consumers before pushing;
the final command checks the release boundary across the same range. A failed
check needs investigation before delivery.

These checks do not establish how a browser reloads an ordinary local file.
Use the [local-file browser checklist](../docs/plans/shiploop-progress-view.md#local-file-browser-check)
for that boundary and retain its results separately from automated test results.

## Fixture ownership and intentional overlap

| Boundary | Why its tests remain separate |
|---|---|
| Ask-Agent workspace / delivery / managed harness | Helper preservation, caller integration and synthetic host-event validation have different assertions |
| ShipLoop chain / lifecycle / async / planning context | Binding, worker lifecycle, concurrent callbacks and planning provenance fail in different ways |
| Navigator / action walk / full runtime | Synthetic state transitions, protocol traversal and copied-package public CLI execution are distinct checks |
| Improve standalone / actual CLI / stopped completion | Direct import, process transport and incomplete-settlement rejection need independent evidence |

Reusable lifecycle and consumer-contract setup lives in
`test/shiploop_*_support.py` modules. Navigator consumers import these
helpers directly; the dedicated actual-Improve-CLI fixture adapter remains in its
integration test. Each case still owns its disposable repositories and cleanup; expensive
setup is not shared across cases whose mutations could interfere. Pure convergence
predicates belong in the cheap contract suite. The audit found fixture coupling,
not accidental nested execution of whole suites; assertions were retained.

Every inner ShipLoop stage's `complete` checks an Until Loop receipt against the
contract rebuilt from run state (the 8-stage inner loop, 2026-10-10). A test that
drives an inner stage through the CLI finishes that stage's loop with
`test/shiploop_loop_support.finish_loop`, which runs the bundled runtime from
ShipLoop's own contract file; never write a receipt by hand. The loop contracts
and receipt checks themselves are covered by `test/shiploop-loops.test.py`.

A test that reads a packet's first lines (header, the `next` pointer, the `Full packet:` pointer, callback, owner rule,
goal, done-when) finds them with `test/shiploop_packet_view.assert_top_block`, by the constant or label that defines each
part, and asserts their order; never address one as `lines[header + 2]`. Where the callback sits (the third line after the
header, within 1,500 characters) is asserted by `assert_callback_after_pointers`, which one test calls over every stage.
A test that needs the packet file a print names uses `packet_file_named` (the path on the `Full packet:` line, which
every producer print carries) or `head_packet_path` (the file only when the print is a head of it). A test that reads the Until Loop block (its argument, exit
conditions or start command) uses `test/shiploop_loop_support.LoopBlock`. When a unit moves a part of the top block
it edits `TOP_ORDER` or a label in the helper once; the helper's negative self-test is
`TopBlockHelperTests` in `test/shiploop-packet-recut.test.py`. `unaccepted_outcomes` checks that every outcome a
packet or refusal tells the model to report is one its stage accepts.

## Local composition checks

`python3 test/shiploop-probe-decisions.test.py` checks the separate decision-driven
probe corpus and its thin frozen-study adapter without launching a model. It
calibrates evidence reuse, runtime drift, native/skill reuse, denied access, and
indeterminate outcomes; verifies candidate/arm identity and source integrity;
and checks blind evidence collection. Live prompt comparisons are explicit
experiments, not CI dependencies. See the
[probe-decision study](experiments/shiploop_probe_decisions/README.md).

`python3 test/shiploop-full-runtime.test.py` composes public ShipLoop and selected
bundled Until Loop CLIs across the protocol 4 graph, including cold recovery and
corrective outcomes. Its review judgments are synthetic: it proves local runtime
composition, not semantic Improve quality, live host execution, or deployment.
Copied-package cases exercise portable payloads from an unrelated CWD without a
marketplace installation. The guidance and packet-bounds suites check relevant
reference routing and recovery of large context from complete durable records.

`python3 -B test/shiploop-local-skills.test.py` is in the ordinary ShipLoop/CI
inventory. It regrades the ten archived local-skill observations from disposable
relocated copies, including the preserved ambiguous incident result, then checks
negative controls for wrong decisions or JSON scalar types, changed skill resources,
compatibility, index/authority links and contract relocation. It also verifies
that preparing a fresh trial retains skills but strips prior task outputs. This
tests the experiment apparatus; saved-output replay is not a new model evaluation.
The actual-Improve CLI suite separately protects both the cold handoff instructions
and child-resource durability. Fresh model trials remain
[explicit experiments](experiments/shiploop_local_skills/README.md).

The ShipLoop group includes opt-in consumer-delivery declaration checks, public
CLI compatibility/relocation tests, synthetic prompt/fake-boundary fixtures, and
temporary loopback HTTP checks of the browser fixture's distinct served cases.
The guard tests check retained requirements and declared observations, not the
truth of remote evidence. Fresh-context interpretation responses are a separate
bounded study, not a deterministic LLM gate or proof of Improve convergence.
See [consumer-delivery experiments](experiments/shiploop_delivery/README.md).

`python3 test/shiploop-auth-readiness.test.py` exercises the shared access-policy
locator and cold authentication-blocker recovery using synthetic host reports.
The navigator dry-run suite also checks that the policy remains reachable across
the real graph and pause/blocked routes. These tests prove packet wiring and
state continuity, not that an LLM asks promptly or that a live account is usable.
The [bounded interpretation check](experiments/shiploop_auth/README.md) records
ten fictional access scenarios and the stage-skipping ambiguity they exposed.

`test/shiploop-auth-readiness.test.py` also checks that navigator packets carry the
selected package's Environment lifecycle policy and this run's lifecycle note
locator. It uses synthetic declarations: it does not prove that a host selected
all prerequisites, created a sandbox, or promoted a live candidate.
The [environment interpretation study](experiments/shiploop_environment/README.md)
records three fictional topology cases and the planning-versus-execution
ambiguity corrected through a fresh-reader follow-up.

`python3 test/experiments/shiploop_ui_allocation/test_evidence.py` checks the
UI-planning study's evidence reader with hermetic corruption controls. It
distinguishes explicitly synthetic predecessors from archived Improve imports,
validates archive identities, and reports the current inner action. These checks
do not run a model/browser or establish the truth of review judgments. See the
[UI allocation study](../docs/shiploop-ui-planning-allocation-2026-09-18.md).

`python3 test/shiploop-cross-run.test.py` checks new-request versus repeated-init
identity across protocols, terminal-run preservation, fresh-run isolation, and
cold packets' persistent knowledge locators. The navigator dry-run suite covers
those locators across stage/recovery routes. These are routing tests, not proof
that an LLM read or correctly reused a historical environment document.
The [cross-run interpretation check](experiments/shiploop_cross_run/README.md)
records four fresh-reader scenarios and the boundaries actually observed.

`python3 test/shiploop-workspace.test.py` uses disposable real-Git repositories
to check dirty-baseline capture, source-index preservation, candidate-bound path
review, transient-history rejection, guarded clean/dirty return, and the
workspace-mode handoff gate. It never merges the source checkout running the
test. [Workspace experiments](experiments/shiploop_workspace/README.md) explain
why starting at HEAD and deleting transient files at the tip were insufficient.

`python3 test/shiploop-return-review.test.py` drives the real CLI through how a
model reviews and returns an isolated run: the blocked return names its undecided
paths and the `review-return` verb on its first line, one verb records the
decisions (no hand edit of `return-plan.md`), a fresh plan keeps them, and each
return kind is predicted before it happens and undone by the rollback recipe the
packet prints (the recipes are run through `sh` against real Git). It is a
separate suite because the workspace suite is above `QUICK_MAX_SECONDS`; its
Git calls ignore the machine's Git configuration, as a CI runner's carries
git-lfs filters that the workspace refuses.

`python3 test/shiploop-handoff.test.py` checks the consumer contract's engine
data: the whole-file quotes, the entries, the run baseline and its spec diff,
the lessons commit and its quote at the next intake, the hand-off fields and
their gates, the open items and `CONSUMES`. Its `LessonsReturnTests` drive the
real CLI through an isolated run: the empty lessons commit returns to the
source branch (X1), handoff makes no retire commit and leaves an older
version's feature folder untouched. The handoff retire and its suite were
removed with the feature folder (consumer contract, slice 4c).

## Skill and script execution boundary

`shiploop-no-model-launch.test.py` exercises the packaged CLI with model-binary
tripwires. Ordinary initialization and recovery stay in the invoking conversation,
and the removed `drive` command must fail without launching a model. The package
must not contain the retired controller or host transports. This boundary test
belongs to the required ShipLoop aggregate.

The retained context-reset experiment records describe historical trials of the
removed controller; they are not current invocation instructions. Real model
launches for ShipLoop evaluation belong to the external E2E harness.

## Explicit integration targets

### Offline experiment apparatus versus live product verification

The [generalized-discovery study](experiments/shiploop_generalized_discovery/README.md)
has a hermetic wrapper, `python3 test/shiploop-generalized-discovery.test.py`,
registered once in the ShipLoop inventory. Its synthetic tests check apparatus
contracts; they do not reproduce the original model trials. Private raw study
evidence is not part of the published fixture set.

The [ShipLoop E2E harness](shiploop_e2e/README.md) is the single harness driven
by `skills/sail-shiploop/`. Live host/browser/MCP tests remain explicit
authorized experiments, not default CI dependencies.

### Host and environment targets

Integration checks never run as a default dependency of the hermetic aggregate.
Discover their names and requirements before selecting one:

```sh
bash test/run-integration.sh --help
bash test/run-integration.sh --list
bash test/run-integration.sh weather-offline
bash test/run-integration.sh weather-live
bash test/run-integration.sh cursor-imports
```

Do not put secret values in commands, CI configuration, output, or fixtures.

## Recorded Plan comparisons

For a planning-only slice, request `--stop-after plan` and start before Plan,
for example with `--seed-at test-strategy`. A new slice records
`planning_boundary` and `planning_evidence` in `slice-result.json`. Its
legacy grade still checks the accepted-stage history. The comparison adapter
checks the recorded host and engine boundary separately.

| Recorded boundary | Comparison admission |
| --- | --- |
| `established` | Check the specified initial quote for the registered Plan. |
| `overshoot` | Refuse when later work is observed, even at the same rounded timestamp. |
| `incomplete` | Refuse when a callback, launch, trace, or other required evidence is missing or ambiguous. |

Exact boundary proof supports the repository's normalized Codex stream and the
recorded ShipLoop and Until Loop callback forms. The accepting callback can
emit the Prepare packet. A later tool call counts as overshoot. The receipt
covers recorded work and gives no OS fence. Corrected tool ownership is a
repository metric. Wall time, turns, context, and tokens keep their existing
measurement windows.

Run the adapter after the subject stops. Use the original absolute recording,
run, and installed CLI paths. Put `run_id`, `plan_action`, `improve_action`,
`producer_revision` (the revision entering Improve), `seed_sha256`, `repo`,
`repo_prefix` and `phase: "initial"` in the caller's registration JSON. Use
the registered run's saved state and trace or the slice's independently derived
`planning_evidence.expected` record. The repository prefix is relative to the
Git toplevel, or `.` for the entire checkout. Keep the manifest hash from the
capture receipt separately.

```sh
python3 -B test/shiploop_e2e/planning_comparison.py \
  --recording "$recording" --run-dir "$run_dir" --cli "$installed_shiploop" \
  --expected "$registration" --output "$new_receipt_dir" \
  --locator "$declared_locator" --quote "$quote"
```

This writes `planning-comparison.json` and, for a fresh linked capture, a
portable bundle. To use a previously captured bundle, add
`--bundle-dir "$bundle" --manifest-sha256 "$manifest_sha256"`. To check an
initial result field, use `--field summary` or `--field headline` in place of
`--locator` and omit the bundle flags. The Python entry point is
`planning_comparison.evaluate(recording, run_dir, cli, expected=..., output=...,
quote=..., field=...)` or the same call with `locator=...`. Use a new output
directory under an existing parent, outside the source recording, run, and
checkout. Exit 0 means an established stop and a matched quote, 1 means
refused with a receipt, and 2 means invalid invocation or destination. For a
historical replay, use this read-only route and keep the original grades.

### Portable audit evidence

Bind `HARNESS` to the selected audit package's bundled `harness/` directory.
The installed command can collect and verify independently of the repository
adapter. Set `artifact_root` to a caller-owned directory outside the run and
Git checkout. The linked receipt retains raw Git blob content from an
established automatic producer bind. Missing objects, uncertain or replaced
bindings, and unsupported locators leave explicit evidence gaps.

```sh
python3 -B "$HARNESS/planning_evidence.py" capture \
  --run-dir "$run_dir" --output-dir "$artifact_root/planning-evidence" \
  --run-id "$run_id" --plan-action "$plan_action" --improve-action "$improve_action" \
  --phase initial --producer-revision "$producer_revision" --seed-sha256 "$seed_sha256" \
  --repo "$repo" --repo-prefix "$repo_prefix"

# Use manifest_sha256 from the successful capture response, retained by the caller.
(set -C; printf '%s\n' "$manifest_sha256" > "$artifact_root/planning-evidence.sha256")

python3 -B "$HARNESS/planning_evidence.py" verify \
  --bundle-dir "$bundle" --manifest-sha256 "$manifest_sha256" \
  --run-id "$run_id" --plan-action "$plan_action" --improve-action "$improve_action" \
  --phase initial --producer-revision "$producer_revision" --seed-sha256 "$seed_sha256" \
  --repo "$repo" --repo-prefix "$repo_prefix" --locator "$declared_locator" --quote "$quote"
```

Pass the directory holding the bundle and pin as an explicit audit
`--artifact-root`. The archive's `planning-evidence` row points to
`planning-evidence/<manifest-sha256>/planning-evidence.json`. Use its parent
as `bundle` for offline verification after the original run and Git objects
are gone. Only manifest-referenced sidecars travel with the bundle. The
sanitizer can refuse a bundle to preserve the captured bytes. A locator
selects one declared blob, with any anchor or line suffix retained as part of
its identity. The verifier folds whitespace in the selected text and quote.
A match establishes textual presence. Use `verify --help` for the named-field
form, which reads the retained state and needs no Git snapshot. Installed CLI
exit codes are 0 for captured or matched, 1 for not-found, 2 for invalid, 3
for unsupported, and 4 for unavailable.

## Evidence boundaries and CI

Self-contained mocked install tests establish installer behavior only. They
do not provide an actual host runtime, engine availability, live-host execution,
or certification. A green hermetic aggregate has the same boundary. Hermes is
not part of any test tier: no suite installs into or asserts on Hermes, even
though `install.sh` still supports it.

CI selects its tier with `test/ci_policy.py`, as described at the top of this
guide: known ordinary PR/main ranges run `quick`; release-containing pushes run
`release`; unknown ranges, exact CI infrastructure changes and the daily schedule run full. It ignores tag and feature-branch pushes. A manual dispatch accepts
`tier=quick` (the default, promoted to full for unknown ranges or CI infrastructure edits), `tier=release` or `tier=full`. Full runs
`core` (including `e2e-apparatus`) and three ShipLoop shards for complete
coverage, with a separate `fast` job for early feedback.
The 76-suite local `python-floor` component selector is not a repeated CI group.
Select qualification by changed behavior and dependencies:
runtime, state, graph, callback and recovery changes need their affected suites.
Use full dispatch only when a concrete cross-subsystem risk cannot be covered by
narrower checks, and record that reason. Start it against the candidate branch with:

```sh
gh workflow run ci.yml --ref <candidate-branch> -f tier=full
```

Before treating that run as qualification evidence, check that its tested SHA
and tree still match the final candidate. A manual full run is qualification
evidence; it does not replace the required pull-request quick check. Delegate
established-suite execution through **test-runner**, supplying exact source/run
identity, commands, expected evidence, deadline and retry policy; the parent owns
selection and diagnosis. Do not repeat local full, PR full, and post-merge full
runs for an identical tested tree. Preserve the tested SHA/tree and select checks
for changed bytes instead of invalidating unrelated evidence.

`release-push.test.py` uses disposable Git repositories and a bare remote to
prove that failed preconditions, changed candidates, dirty files and remote races
cannot publish a divergent release through the guarded push command. These are
publication-control tests; they do not establish GitHub branch-policy compliance.

`release-preflight.test.py` (core) runs `release.py` in disposable repositories
to prove that a release shipping ShipLoop is refused, as a dry run and for real,
unless a commit since the last release touches the E2E `LEARNINGS.md` or carries a
`No-E2E-Round: <reason>` trailer.

`release-flow.test.sh` and `release-boundary.test.sh` (core) cut releases and
run the release guard in disposable repositories. The guard checks each release
commit out in a temporary worktree and requires its
`sync-plugin-views.sh --check` to pass there; ordinary commits need a
`changes/<leaf>/` note for each skill or agent card they change, may not delete
a note pending at the base, and at HEAD must leave notes that `release.py`
accepts. `plugins/` is release output and lags source between releases, so
package tests read a fresh `scripts/build-packages.py` build through
`test/package_build.py` (reuse one with `SKILL_CRAFT_PACKAGES`).

A newer run for the same pull request cancels the superseded run; main-push and
manual runs use unique concurrency keys and are never cancelled by this policy.
CI resolves the latest stable Python 3 and Node through its setup actions
(`check-latest`). A failed boundary stops planning. Failed, cancelled or skipped
required groups cannot establish complete coverage.
Each selected test job runs `test/ci_policy.py guard` after its suites, even after
a suite failure. It rejects a moved HEAD, staged or unstaged
tracked-file changes, and untracked or ignored files other than Python bytecode
under `__pycache__`. The worktree and index are checked separately so restoring
a working file cannot hide its staged changes. Checkout-local bootstrap pins are
generated in temporary directories, not rewritten into source fixtures. The guard
is not a sandbox: it inspects only the checkout, after the suites finish.
CI does not inject secret values or make any integration target mandatory.
The small Linux-only CI footprint is intentional; it is not macOS or live-host
certification. Local checks may use other supported Python versions (3.15 or newer)
and other Node versions; record the actual runtimes used.

Explicit runtime setup follows [GitHub's Python guidance](https://docs.github.com/en/actions/tutorials/build-and-test-code/python#specifying-a-python-version)
and [setup-node's version guidance](https://github.com/actions/setup-node#usage).
This repository needs no pip/npm application dependencies for these tests.

The ShipLoop group also runs the capability-study fixture, runtime/collector and
local async-client regressions. They use synthetic data, temporary files and
loopback services without credentials or installed MCP servers. The actual
macOS sandbox/CLI preflight is an explicit experiment check; a hermetic pass does
not establish that host-specific boundary. See the
[capability apparatus](experiments/shiploop_capabilities/README.md).

## Marketplace package and consumer gates

The core group runs `marketplace-package`, `installed-skill-invocation` and
`prompt-marketplace-contract`. These check all generated native payloads, execute
bundled helpers from copied read-only package trees (including paths with spaces),
and check prompt dependency/capability contracts. They do not run model benchmarks.

`installed-skill-invocation` also runs Plan Dispatcher
(`plugins/shiploop/skills/plan-dispatcher`) from a read-only copy. The
core `plan-dispatcher-state`, `-cli`, `-progress`, `-planning-context` and
`-compound` suites exercise `skills/plan-dispatcher` directly or from a cold
copy, with a deterministic fake host (`test/fixtures/plan-dispatcher/`); they
launch no native agent or model. The current-Dispatcher qualification below is
unchanged: it still takes an explicit external checkout.

`bash test/run-integration.sh marketplace-claude|marketplace-codex`
means choose **one** named target. Each requires that real CLI and uses a temporary
local catalog and disposable profile with an allowlisted environment. The test
installs `skill-craft` and `shiploop`, exercises `skill-interop` and `rubric-eval`
from an unrelated project, and removes the target. No ambient provider credentials are inherited,
no model call is made, and no personal plugin state should change. These checks
prove local installed behavior only, not that a published release serves these
bytes, nor public review.

`bash test/run-integration.sh marketplace-codex-ask-agent` exercises the complete
local Ask Agent plugin in a disposable Codex profile. It compares every package
file, verifies the selected card/helper identity, captures staged, unstaged and
untracked inputs from a linked caller worktree, archives a report, closes and
replays cleanup, and verifies that caller HEAD, index bytes and files survive
unchanged. Helper calls retain the disposable profile while removing Git-context
overrides that the workspace helper correctly rejects. The plugin is then removed
and its installed inventory checked; cache deletion is not required.

The core `marketplace-host-isolation` suite covers that same consumer flow with
a fake Codex CLI that materializes a real package copy. It is hermetic coverage of
the test apparatus and installed helper boundary. The opt-in target uses the real
CLI; neither target invokes a model or proves native task return or published
marketplace catalogs. Verify the published release commit, and each
plugin in `catalog/external-plugins.json` (commit-pinned, or following a branch), separately.

### Navigator protocol 4 and actual Improve

`shiploop-navigator-contract.test.py` and `graph-dry-run` exercise the current
protocol 4 contract, including universal child handoffs and correction routes with synthetic receipts.
`shiploop-standalone-improve.test.py` and `shiploop-actual-improve-cli.test.py`
exercise the real bundled Until Loop runtime and parent import/recovery boundary.
Their review judgments are fixtures; they do not prove a live model followed
Improve. The implementation validation report records separate live skill trials.

The consumer-owned regression also checks that real child completion leaves the
parent pending and the candidate edits in place until parent import. Its
judgments remain synthetic. The opt-in
[`ask_agent_improve_native` fixture](experiments/ask_agent_improve_native/README.md)
requires an actual fresh worker, real reviews/checks, native stop/collection and
guarded final caller delivery; it does not launch models from a shell.

## Ask Agent live handoff experiments

The [parallel worktree experiment](experiments/ask_agent_parallel_worktrees/README.md)
provides reusable offline controls and explicit live suites for a Grok parent
delegating known work to three or five native workers. Its compact treatment
exercises the production task interface, including worker-side scripts, dirty
parent snapshots, isolation and contribution integration. Run its offline
facade with `python3 -B test/ask-agent-parallel.test.py`; it is also in the
`ask-agent` group. Live runs retain native and filesystem evidence separately.
The [script contract](experiments/ask_agent_parallel_worktrees/CONTRACT.md)
defines portability, diagnostics and evidence-preserving retry rules.

The managed-workspace helper and delivery contract have focused hermetic suites:

```sh
python3 -B test/ask-agent-workspace.test.py
python3 -B test/ask-agent-delivery.test.py
python3 -B test/ask-agent-managed-harness.test.py
python3 -B test/ask-agent-parallel.test.py
python3 -B test/ask-agent-task.test.py
```

These run in `core`. They exercise real Git preservation and contribution
delivery, plus synthetic adversarial native-event records. A synthetic callback
does not establish live host behavior. The
[managed-workspace apparatus](experiments/ask_agent_managed_workspaces/README.md)
qualifies current native hosts separately with frozen packages, actual worker
identities, helper receipts, operation roots, terminal outcomes, parent work,
acceptance, and retained artifacts. OpenCode's persistent TUI, one-shot lifecycle,
and process-local experimental flag are distinct qualification cases.
The [cross-harness conformance cases](experiments/ask_agent_managed_workspaces/CONFORMANCE.md)
specify shared outcomes, host-specific negative controls, activation/profile
boundaries, cancellation, live parent steering, and setup/teardown. The managed
suite parameterizes normalized lifecycle and rejection cases across all five
hosts, executes the generated inspection arguments against the real helper,
and reports parent final-response evidence separately from Task completion.
Raw native dispatch/freshness and actual child-tool provenance remain live
qualification responsibilities; synthetic events do not validate those APIs.

The [compact task interface](../skills/ask-agent/references/task-interface.md)
is the normal standalone parent/worker path around the existing helper. Its
`ask-agent-task` suite is also in the `ask-agent` group. It checks real current
and managed workspace behavior without launching a model. The wrapper prepares
assignments and checks filesystem evidence; native collection, integration and
semantic acceptance remain parent responsibilities.

The [W1 worktree fixture](experiments/portable_delegation/usability/worktree-handoff/README.md)
is a record of the retired caller-prepared worktree contract. Its operator helper
and offline regression suite were removed; the redaction, ordering and archival
checks that still apply now live in `test/ask-agent-managed-harness.test.py`. The
[U18 results](experiments/portable_delegation/usability/WORKTREE-RESULTS.md) retain
native successes, behavior failures and invalid/interrupted attempts separately.

The [Git integration plan](experiments/portable_delegation/usability/INTEGRATION-PLAN.md)
and [native integration fixtures](experiments/portable_delegation/usability/integration/README.md)
exercise parent-owned integration, worker synchronization/conflict repair,
fresh-parent recovery from a self-contained handoff, and shared-checkout
preservation. They are opt-in prompt/fixture recipes, not a custom dispatcher
or deterministic claim that every host follows the skill.
The [monitoring case](experiments/portable_delegation/usability/monitoring/README.md)
checks multiple pending jobs, visible launch/return notices, waiting status and
broad general-purpose worker selection. Timing is measured only when it occurs
naturally; full parent-child tool parity is a separate, host-dependent claim.
The [follow-up case](experiments/portable_delegation/usability/monitoring-followup/README.md)
checks the explicit pre-idle native status choice and unsupported-route disclosure.

The [Ask Agent protocol - native handoff: cases and candidate-specific criteria](experiments/portable_delegation/usability/HANDOFF-CASES.md)
covers background continuation, parallel success/blocker returns, inline results
when writes are forbidden, and simulated report failures. The
[replay fixtures - exact prompts: opt-in native harness runs](experiments/portable_delegation/usability/handoff/README.md)
need no custom dispatcher. These live experiments are separate from hermetic CI;
the [results - host evidence: outcomes and retained limitations](experiments/portable_delegation/usability/HANDOFF-RESULTS.md)
distinguish native behavior, correctness, context volume and cleanup.

### Diagram review in a browser

Run the portable annotation scenario against a freshly built package when changing diagram markup, packet import or export, or draft recovery. It uses an installed Playwright browser in an offline context.

```sh
review_build=$(mktemp -d)/package
python3 -B scripts/build-packages.py "$review_build"
node test/diagram-annotator-browser.mjs \
  "$review_build/plugins/skill-craft/skills/illustrated-authoring/assets/annotator.html"
```

If Playwright is installed outside Node's search path, set `PLAYWRIGHT_MODULE` to its module entry. Set `CHROMIUM_PATH` to an existing Chrome executable when using system Chrome. The scenario exercises the packaged page, simulated host recovery, and the Codex loopback relay with a fixture queue. Verify native Codex or Antigravity handoffs in the corresponding desktop host when making a claim about that host.

For the Codex Desktop prompt canvas, use the same package build and browser settings with `node test/prompt-canvas-browser.mjs "$review_build/plugins/skill-craft/skills/illustrated-authoring/assets" "$review_build/canvas-evidence"`. Use a fresh evidence directory. Browser automation checks editing and the study harness. Collect human timing separately in the paired trial.
