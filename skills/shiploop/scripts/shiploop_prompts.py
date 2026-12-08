"""Prompt catalog for the navigator's script-owned SDLC traversal (protocol 4).

The navigator selects one producer stage at a time.  After that producer has a
result, the runtime renders :func:`improve_prompt` and parks the parent action
while the selected Improve skill follows its own bound Until Loop runtime.
Neither prompt contains a copied Improve algorithm or a second review counter.
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

import shiploop_stage_spec as stage_spec


SERIAL_INNER_CONTEXT = """\
Execute the prompt in a fresh context.

For a serial INNER assignment where delegation is permitted, begin
in a fresh context. Retain the
CLI, repository, run-directory locators and exact Recovery command below in
durable host handoff material. Prefer a native fresh worker with no inherited
conversation, the required tools, and a return route to the live parent. Give it
this packet, selected skill locators and necessary durable references in the
existing workspace. Run one assignment worker at a time; the parent waits for
its result, verifies it and alone submits the ShipLoop callback. Keep one writer;
collect or confirm an existing owner stopped before replacement. Once fresh for
this assignment, do not delegate it again when this prefix repeats. If no fresh
worker is usable, execute the assignment in this conversation. Never pause for a
context clear: no packet, script or hook output can clear a host conversation,
and the host's own compaction manages its context.
"""


IMPROVE_INNER_CONTEXT = """\
Keep the invoking parent alive and follow Improve's selected context ownership.

The fresh-context boundary belongs to the whole Improve
executor invocation, not the invoking parent and not individual review iterations.
Prefer the selected fresh native executor route; the parent retains collection,
verification and the exact parent-only continuation. Do not clear, replace or
wrap the live parent to satisfy the executor's freshness requirement. A generic
parent reset or manual handoff is not that fresh executor boundary.
Recover an existing child from its receipt and ownership record; collect or
confirm its owner stopped before any replacement. Once fresh for this invocation,
do not clear again or delegate the whole invocation again. If the selected route
is unavailable, use same-context execution only when its ownership policy allows
it and separate context was not explicitly required; otherwise keep this action
pending and report the missing capability. Retain the exact Recovery command
and child receipt locators for interruption recovery.
"""


# Run-level delegation (state key ``delegation``).  ``inline`` is the default
# for new CLI-created runs; ``agents`` keeps the core build loop inline while
# running reviews via direct native workers (hybrid: forked planning reviews,
# fresh code/end-of-work reviews) and optional in-stage read-only fan-out;
# ``ask-agent`` is the legacy opt-in delegated route rendered by
# SERIAL_INNER_CONTEXT/IMPROVE_INNER_CONTEXT above and by the unmodified DUTIES
# text.  A run without the key keeps its recorded ask-agent behaviour, so
# catalog calls default to it.
INLINE = "inline"
AGENTS = "agents"
ASK_AGENT = "ask-agent"
DELEGATIONS = (INLINE, AGENTS, ASK_AGENT)


def is_inline_producer(delegation: str) -> bool:
    """True when producer stages run inline in the parent conversation (inline and agents)."""
    return delegation in (INLINE, AGENTS)


# Surface 2: stages whose producer work may optionally fan out read-only questions
# to fresh parallel native subagents under ``delegation: agents``.
READ_ONLY_FANOUT_STAGES = frozenset({"discovery", "research", "product-acceptance"})
READ_ONLY_FANOUT_NOTE = (
    "**Optional read-only fan-out (`delegation: agents`).** When 2 or more independent read-only questions each need "
    "substantial investigation (at least ~20-30 s of model work), you may launch up to host capacity fresh "
    "general-purpose read-only native subagents in one turn (prefer blocking/foreground calls; if async, wait with a "
    "120 s timeout and retry the same handle on timeout or non-terminal wake-up until the terminal result arrives; "
    "never create a second git worktree or cloud VM; fall back inline if unavailable). Give every reader five "
    "isolation rules: (1) write nothing inside WORKTREE or RUN "
    "(`PYTHONDONTWRITEBYTECODE=1`); (2) put any scratch or writable probe copy in a private `mktemp -d` `TMPDIR` and "
    "delete it before returning; (3) bind local probe servers to `127.0.0.1:0` only; (4) stop only exact PIDs you "
    "started (never `pkill -f` or `killall`); (5) leaf worker only (spawn no subagents, run no ShipLoop callbacks) and "
    "return concise factual findings with `path:line` locators. After all workers return, collect every native return, "
    "synthesize/reconcile findings, then write the stage result and run `complete`."
)

# Surface 2b: producer stages that may optionally fork one read-only investigator
# on an ambiguous or noisy lint/test failure under ``delegation: agents``.
FAILURE_DIAGNOSIS_FORK_STAGES = frozenset({"implement", "test"})
FAILURE_DIAGNOSIS_FORK_NOTE = (
    "**Optional read-only failure diagnosis (`delegation: agents`).** Routine builds, clean lint passes, and "
    "obvious failures stay inline. Only when a lint or test failure is ambiguous or noisy and prior conversation "
    "decisions matter may you fork this conversation directly into ONE read-only native subagent (never Ask Agent) to investigate the recorded "
    "failure in the current worktree. Inherit this session's model, effort, tools and permissions (prefer "
    "blocking/foreground; if async, one observation wait of at least 120 s and retry the same handle on timeout or non-terminal wake-up until the terminal result arrives; "
    "never create a second git worktree or cloud VM). Give it the recorded failure output and relevant diff, and "
    "ask for the likely cause, exact `path:line` evidence, and one check that could disprove it. Keep it strictly "
    "read-only (write nothing inside WORKTREE or RUN; spawn no subagents; run no ShipLoop callbacks; remove any "
    "private `mktemp -d` probe scratch and stop only exact PIDs you started). Wait for its actual native return "
    "(never read files alone), verify the diagnosis here, apply any fix yourself, and submit the ShipLoop "
    "callback yourself. If this host cannot inherit this conversation, investigate inline."
)

# Improve runs after every result of a planning/contract stage and once after
# the reflect-and-revise that leaves no work item pending (the navigator's pending-queue
# check).  Planning stages write the contracts later work is built on: a sentence,
# example or expected result there can look done and still be wrong.  Each accepted
# work item's implement steps have their own rule ("item": one review after the last), whatever the planning review
# option says.
PLANNING_REVIEW_STAGES = stage_spec.with_improve("always") | stage_spec.with_improve("first-item")

INLINE_STAGE_CONTEXT = """\
Continue in this context and execute the prompt. Delegation: inline: do this stage here and submit its callback
yourself; never clear or hand it off. After lost context, run the Recovery command.
"""

AGENTS_STAGE_CONTEXT = """\
Continue in this context and execute the prompt. Delegation: agents: run this producer stage inline and submit its
callback yourself; never clear or hand it off. After lost context, run the Recovery command.
"""

INLINE_IMPROVE_CONTEXT = """\
Keep the invoking parent alive and run this Improve invocation inline.

Delegation: inline. Run the selected Improve skill's whole invocation in this
conversation, in the exact Child workspace; its review iterations share this
context. Do not clear, hand off, or hand the invocation to Ask Agent or a native
worker. Run its reviews and checks in this conversation too; start no reviewer,
test-runner or executor agent unless the user asked for independent review.
This conversation is both executor and parent: the only candidate
writer until the runtime writes its final receipt, then the sole submitter of
ShipLoop callbacks. Recover an existing child through its runtime's recovery route
(for the ephemeral runtime, the saved receipt's exact next_argv); start another
runtime only through the packet's stopped-child restart route. Retain the exact
Recovery command and child receipt locator for interruption recovery.
"""

AGENTS_IMPROVE_CONTEXT = """\
Keep the invoking parent alive and run this Improve invocation in one native review worker.

Delegation: agents (hybrid reviews). Run planning and outer reviews in one forked
coding-capable native subagent where the host supports native forking (fresh worker
plus a 2-line Conversation context note when fork is absent or after cold recovery),
and run code and end-of-work reviews (`document`, `reflect-and-revise`) in one strictly
fresh coding-capable native subagent with no inherited conversation history. Point
the worker at CHILD/worker-brief.md (do not copy the full handoff into its prompt),
inherit full model, effort, tools and permissions, prefer blocking/foreground execution (if
async, one observation wait of at least 120 s; on timeout or non-terminal wake-up wait again on the same
handle until the terminal result arrives; never launch a second concurrent writer while the first is alive), and never
create a second worktree or cloud VM. After collecting the worker's actual native
return (never from files alone), review returned findings/changes/checks, confirm
CHILD/packet.json is complete and the worker finished writing, then alone submit the
parent ShipLoop callback with the packet's `--review-mode` (fork or fresh). If the
host forced a fresh fallback on a fork stage, pass `--review-mode=fresh`; if no
native subagent tool is available, run the review inline and pass
`--review-mode=inline-fallback`.
"""


def inner_context(delegation: str, *, improve: bool) -> str:
    """Return the context prefix for an active INNER producer or Improve packet."""
    _require_delegation(delegation)
    if delegation == ASK_AGENT:
        return IMPROVE_INNER_CONTEXT if improve else SERIAL_INNER_CONTEXT
    if delegation == AGENTS:
        return AGENTS_IMPROVE_CONTEXT if improve else AGENTS_STAGE_CONTEXT
    return INLINE_IMPROVE_CONTEXT if improve else INLINE_STAGE_CONTEXT


# The lines under every packet's first line (owner, 2026-10-16: "the first line of each packet should say something like:
# read this file if you don't have context about prior paths and what you're doing, or if you're uncertain in any way ...
# point to the file and let the model inspect it and open subfiles from there").  Each text is defined here once; the
# navigator prints them in the producer packets' top block (the head, the whole print and the packet file alike) and
# nothing else in a packet says either again.  The first line is a command, which a model follows; the second names the
# packet file, which is the stage-complete master and whose References block lists the other references and what each
# holds (efficiency plan 6.2).  A model that lost its context meets them before the callback, so both are literal.
OWNER_RULE = "Owner rule: concise and exact; no restating. Keep every command, path, ID and expected value."
RECOVERY_POINTER_PREFIX = "Lost context, or unsure? Run "
RECOVERY_POINTER_SUFFIX = " (it reprints this step)."
PACKET_POINTER_PREFIX = "Full packet: "


def recovery_pointer(command: str) -> str:
    """The first pointer line: the literal ``next`` command, which reprints the step from saved state."""
    return RECOVERY_POINTER_PREFIX + command + RECOVERY_POINTER_SUFFIX


def packet_pointer(path: object, head_end: str) -> str:
    """The second pointer line: the packet file, when to open it, what it holds, and how to use its References block.

    ``head_end`` detects a cut tail; a host can preserve it while eliding the middle. The pointer names both cases. The lookup
    rule (open only the section a step needs, never a whole reference file, do not re-read the skill card) is said here once.
    """
    return (PACKET_POINTER_PREFIX + str(path) + " - open it with a file tool, not the shell, before acting if output is "
            "truncated, elided or missing the closing line " + head_end + ". The closing line does not rule out a middle cut. "
            "The file also holds the "
            "hand-offs, the knowledge files' contents and the request or its file. Its References block lists the other "
            "references and what each holds; open only the section a step needs, never a whole reference file, and do not "
            "re-read the ShipLoop skill card.")


# The label of a producer packet's one legal callback.  The reason is the point: a model that pipes, redirects or builds
# the command from a shell variable (20 of 20 calls in the recorded run, efficiency plan SP-2) gets the packet cut by its
# own `head`, and the status display, which reads the command, never fires.  The label names the absolute result path
# because `complete` reads that one path by default and the command carries no --result flag.
CALLBACK_LABEL_PREFIX = "Callback for this stage (run once after its work, with the result written to "
CALLBACK_REASON = ("run it exactly as printed, with no pipe, redirect, \";\", \"&&\", \"||\", newline or shell "
                   "variable, always standalone: its output is the next stage's instructions and the status display "
                   "reads the command")
# How an inner stage asks whether ShipLoop would accept its draft (phases B and C plan, decision D3): the callback's own
# command with the verb `check`, which runs the same gates and changes nothing.  Not a second printed command: the
# separate "Check (" line cost 329 characters in every inner head and pushed a step-plan head with test layers at their
# limit past the host cut.  An outer stage's callback is its own check, so its packet does not mention one.
CHECK_HOW = "the callback with `check` in place of `complete`"


def callback_label(result_path: object) -> str:
    """The producer callback's label, up to and including the ``": "`` before the command."""
    return CALLBACK_LABEL_PREFIX + str(result_path) + "; " + CALLBACK_REASON + "): "


# The graph and each stage's fixed considerations live in shiploop_stage_spec.
PRELUDE = stage_spec.PRELUDE
INNER = stage_spec.INNER
OUTER = stage_spec.OUTER

STAGES = PRELUDE + INNER + OUTER

# User-facing status display only: one plain purpose per stage and the INNER
# stages grouped for the item map.  Neither is a prompt, graph, or state.
# The status and narrative lines show the short goal; the packet's GOAL line prints the full one once (re-cut, 2026-10-11).
STAGE_PURPOSE = {name: row.short_goal for name, row in stage_spec.STAGE_SPEC.items()}

INNER_GROUPS = (
    ("Plan", ("step-plan", "test-spec")),
    ("Validate existing", ("validate-existing",)),
    ("Build", ("implement", "test", "document")),
    ("Reflect and revise", ("reflect-and-revise",)),
)

if set(STAGE_PURPOSE) != set(STAGES):
    raise RuntimeError("STAGE_PURPOSE must describe exactly the navigator stages")
if tuple(stage for _, group in INNER_GROUPS for stage in group) != INNER:
    raise RuntimeError("INNER_GROUPS must cover INNER exactly, in order")

# Rendered at these producer stages with the recursive-discovery locators.
ENVIRONMENT_DISCOVERY_REQUIREMENTS = {
    "discovery": "Mandatory for this stage's relevant environment reads.",
    "research": "Mandatory while resolving relevant environment unknowns in this stage.",
}
if set(ENVIRONMENT_DISCOVERY_REQUIREMENTS) != stage_spec.with_block("environment-discovery"):
    raise RuntimeError("ENVIRONMENT_DISCOVERY_REQUIREMENTS must match the stage table")

TEST_FACILITY_STAGES = stage_spec.with_block("test-facility")


# Keep stage routing declarative and package-relative.  The navigator renders
# these selected locators with the package reference directory; this catalog
# does not persist a second graph, decision ledger, or prompt copy.
STAGE_REFERENCES: dict[str, tuple[tuple[str, str], ...]] = {
    "intake": (
        ("Prior-run and recovery guidance", "project-knowledge.md#new-work-versus-recovery"),
        ("Delivery authority guidance", "delivery-authority.md#ask-at-the-first-concrete-boundary"),
    ),
    "discovery": (
        ("Discovery investigation guidance", "research-loop.md#plan-the-investigation"),
        ("Connected knowledge discovery", "project-knowledge.md#connected-knowledge-discovery"),
        ("Current-system baseline guide", "current-system-baseline.md#establish-or-refresh"),
        ("Service discovery guidance", "service-discovery.md#select-scope"),
        ("Repository-local skill guidance", "testing-and-documentation.md#reusable-product-skills"),
        ("Discovery evidence handoff", "project-knowledge.md#discovery-evidence-handoff"),
        ("Environment and source-return discovery", "environment-lifecycle.md#discover-before-planning-code"),
        ("Delivery authority guidance", "delivery-authority.md#ask-at-the-first-concrete-boundary"),
        ("House-style guidance", "house-style.md#extract-the-house-style"),
        ("Lint catalog", "lint-catalog.md#preparing-and-evaluating-linters"),
        ("Coding decision guide", "coding-guidance.md#conditional-index"),
    ),
    "research": (
        ("Access-readiness policy", "research-loop.md#early-access-readiness"),
        ("Connected knowledge discovery", "project-knowledge.md#connected-knowledge-discovery"),
        ("Discovery evidence handoff", "project-knowledge.md#discovery-evidence-handoff"),
        ("Discovery investigation guidance", "research-loop.md#plan-the-investigation"),
        ("Service discovery guidance", "service-discovery.md#select-scope"),
        ("Current-system baseline guide", "current-system-baseline.md#evidence-and-authority"),
        ("Bounded research guidance", "research-loop.md#recursive-discovery-and-experiments"),
        ("Reuse-before-build guidance", "research-loop.md#reuse-before-a-new-mechanism"),
    ),
    "spec": (
        ("Current-system baseline guide", "current-system-baseline.md#planning-and-review-handoff"),
        ("Behavior-model guidance", "behavioral-requirements.md#behavior-model"),
        ("Behavior traceability guidance", "behavioral-requirements.md#traceability-and-review"),
        ("UI visual-direction guide", "platforms/ui.md#light-expressive-starting-point"),
        ("State and data assessment", "requirements-definition.md#state-and-data-change-assessment"),
        ("Service discovery guidance", "service-discovery.md#verification"),
    ),
    "test-strategy": (
        ("Repeatable test-suite guide", "repeatable-test-suites.md#select-or-revalidate-the-harness"),
        ("Target-native test selection", "repeatable-test-suites.md#select-target-native-tests"),
        ("Service discovery guidance", "service-discovery.md#verification"),
        ("State and data assessment", "requirements-definition.md#state-and-data-change-assessment"),
    ),
    "plan": (
        ("Git-history investigation guide", "project-knowledge.md#investigate-git-history-for-planning"),
        ("Dependency-planning guidance", "backchain-planning.md#dependency-audit"),
        ("Initial-plan reconciliation", "requirements-definition.md#initial-plan-reconciliation"),
        ("State and data assessment", "requirements-definition.md#state-and-data-change-assessment"),
        ("Delivery authority guidance", "delivery-authority.md#ask-at-the-first-concrete-boundary"),
        ("Namespace and placement guidance", "coding-practices.md#namespaces-and-placement"),
        ("Schema and storage guidance", "coding-practices.md#schema-and-storage"),
        ("Decision carry-context guidance", "project-knowledge.md#carry-context-into-the-new-plan"),
        ("Service discovery guidance", "service-discovery.md#development-handoff"),
        ("UI planning ownership guide", "behavioral-requirements.md#allocate-ui-decisions-to-their-planning-owner"),
        ("UI visual-direction guide", "platforms/ui.md#light-expressive-starting-point"),
    ),
    "prepare": (
        ("Environment preparation guidance", "environment-lifecycle.md#plan-preparation-before-its-first-consumer"),
        ("Workspace and return guidance", "workspace-lifecycle.md#entry-identity-and-storage"),
        ("Lint catalog", "lint-catalog.md#preparing-and-evaluating-linters"),
    ),
    "step-plan": (
        ("Repeatable test-suite guide", "repeatable-test-suites.md#select-or-revalidate-the-harness"),
        ("Execution microplan guide", "execution-planning.md#local-microplan-and-backchain"),
        ("Coding decision guide", "coding-guidance.md#select-guidance"),
        ("House-style guidance", "house-style.md#write-the-match-contract"),
        ("Plan record guide", "plan-record.md#topics-the-item-touches"),
        ("Namespace and placement guidance", "coding-practices.md#namespaces-and-placement"),
        ("Schema and storage guidance", "coding-practices.md#schema-and-storage"),
        ("State and data assessment", "requirements-definition.md#state-and-data-change-assessment"),
        ("Service discovery guidance", "service-discovery.md#development-handoff"),
        ("UI planning ownership guide", "behavioral-requirements.md#allocate-ui-decisions-to-their-planning-owner"),
        ("UI visual-direction guide", "platforms/ui.md#light-expressive-starting-point"),
        ("Lint catalog", "lint-catalog.md#preparing-and-evaluating-linters"),
    ),
    "test-spec": (
        ("Test-case planning guidance", "testing-and-documentation.md#test-cases"),
        ("Real-boundary test guidance", "testing-and-documentation.md#layers-and-real-boundaries"),
    ),
    "validate-existing": (
        ("Baseline-test guidance", "execution-planning.md#baseline-tests-and-migrations"),
        ("Current-system baseline guide", "current-system-baseline.md#evidence-and-authority"),
    ),
    "implement": (
        ("Implement considerations", "implement-guidance.md#considerations"),
        ("Coding decision guide", "coding-guidance.md#select-guidance"),
        ("House-style guidance", "house-style.md#match-while-building"),
        ("Service discovery guidance", "service-discovery.md#development-handoff"),
        ("Target-native test selection", "repeatable-test-suites.md#select-target-native-tests"),
        ("Lint catalog", "lint-catalog.md#when-it-runs"),
    ),
    "test": (
        ("Repeatable test-suite guide", "repeatable-test-suites.md#select-or-revalidate-the-harness"),
        ("Target-native test selection", "repeatable-test-suites.md#select-target-native-tests"),
        ("Test-case planning guidance", "testing-and-documentation.md#test-cases"),
        ("Real-boundary test guidance", "testing-and-documentation.md#layers-and-real-boundaries"),
        ("Lint catalog", "lint-catalog.md#when-it-runs"),
    ),
    "document": (
        ("Documentation guidance", "testing-and-documentation.md#documentation"),
        ("Current-system baseline guide", "current-system-baseline.md#retain-across-runs"),
        ("Lint catalog", "lint-catalog.md#when-it-runs"),
    ),
    "reflect-and-revise": (
        ("Current-system baseline guide", "current-system-baseline.md#retain-across-runs"),
        ("House-style guidance", "house-style.md#retain-the-house-style"),
        ("Persistent project-knowledge guidance", "project-knowledge.md#retain-learnings-for-the-next-invocation"),
        ("State and data assessment", "requirements-definition.md#state-and-data-change-assessment"),
        ("Reflect-and-revise mapping guidance", "reflect-and-revise.md#mandatory-post-inner-mapping"),
        ("Reuse-before-build guidance", "research-loop.md#reuse-before-a-new-mechanism"),
        ("Repository-local skill guidance", "testing-and-documentation.md#reusable-product-skills"),
    ),
    "system-test-author": (
        ("System-test catalog guidance", "system-tests.md#catalog-shape"),
        ("Repeatable test-suite guide", "repeatable-test-suites.md#select-or-revalidate-the-harness"),
    ),
    "system-test": (
        ("System-test placement guidance", "system-tests.md#placement-and-dependency-rules"),
        ("Real-boundary test guidance", "testing-and-documentation.md#layers-and-real-boundaries"),
    ),
    "product-acceptance": (
        ("Consumer delivery guidance", "consumer-delivery.md#what-to-establish"),
        ("Current-system baseline guide", "current-system-baseline.md#retain-across-runs"),
        ("Behavior traceability guidance", "behavioral-requirements.md#traceability-and-review"),
    ),
    "release-plan": (
        ("Target-native test selection", "repeatable-test-suites.md#select-target-native-tests"),
        ("Release operation guidance", "environment-lifecycle.md#release-operation-ownership"),
        ("State and data assessment", "requirements-definition.md#state-and-data-change-assessment"),
        ("Workspace return guidance", "workspace-lifecycle.md#inner-assembly-and-final-return"),
        ("Environment promotion guidance", "environment-lifecycle.md#carry-the-route-into-final-delivery"),
    ),
    "release-check": (
        ("Release operation guidance", "environment-lifecycle.md#release-operation-ownership"),
        ("Delivery completion guidance", "consumer-delivery.md#where-completion-is-enforced"),
    ),
    "release": (
        ("Delivery authority mapping", "consumer-delivery.md#map-authority-readiness-to-existing-fields"),
        ("Release operation guidance", "environment-lifecycle.md#release-operation-ownership"),
        ("Workspace return guidance", "workspace-lifecycle.md#inner-assembly-and-final-return"),
    ),
    "release-verify": (
        ("Consumer delivery evidence guidance", "consumer-delivery.md#evidence-and-limits"),
        ("Deployment and handoff guidance", "testing-and-documentation.md#deployment-and-handoff"),
        ("Release operation guidance", "environment-lifecycle.md#release-operation-ownership"),
        ("Which checkout release-verify observes", "workspace-lifecycle.md#which-checkout-release-verify-observes"),
    ),
    "operations": (
        ("Deployment and handoff guidance", "testing-and-documentation.md#deployment-and-handoff"),
        ("Service discovery guidance", "service-discovery.md#observability-coverage"),
        ("Service handoff guidance", "service-discovery.md#development-handoff"),
    ),
    "handoff": (
        ("Deployment and handoff guidance", "testing-and-documentation.md#deployment-and-handoff"),
        ("Workspace return guidance", "workspace-lifecycle.md#inner-assembly-and-final-return"),
        ("Current-system baseline guide", "current-system-baseline.md#retain-across-runs"),
        ("Service discovery guidance", "service-discovery.md#development-handoff"),
    ),
}


# Every OUTER duty names the plans it relies on (the OUTER test-planning handshake), and every stage that reuses or
# defines a test facility cites the facility guide; reflect-and-revise records facility locators but defines none.
for _outer_stage in OUTER:
    STAGE_REFERENCES[_outer_stage] += (
        ("OUTER test-planning handshake", "repeatable-test-suites.md#outer-test-planning-handshake"),
    )

for _facility_stage in sorted(TEST_FACILITY_STAGES - {"reflect-and-revise"}):
    STAGE_REFERENCES[_facility_stage] += (
        ("Reusable test facilities", "repeatable-test-suites.md#reuse-and-define-test-facilities"),
    )


PROGRESS_REPORTING = """\
Progress: do not reprint this packet's progress; it orients you. Every producer
and Improve packet carries one progress block: at a milestone the ShipLoop
narrative section, otherwise one `Where: ... · Next: ...` status line.
At run start or cold recovery, share the packet's `Progress view:` HTML link and
its live dashboard URLs (if a server is already running) or recommended launch
command once per run. At a milestone, follow the narrative section's first line,
which says whether you paste the narrative to the user as written or the host's
status hook already showed it. Between milestones (including entering Improve
and advancing steps), the Claude Code terminal CLI status hook already shows a
two-line summary so do not repeat it there; on every other host or surface, tell
the user at most one concise line naming the item/step, what finished, and what
is starting (never invent percentages or ETAs). When the user asks for full
status, show the block `shiploop status` prints (the run's status.md holds the
same), unchanged. Only the current owner reports overall progress. State labels
say which action is assigned, not that work, tests, or Improve iterations have
occurred; describe Improve activity only from its own observed records.
Run to completion by default within scope and authority. Emit progress as an
intermediate update, then immediately continue the active packet's current owner
while authorized runnable work remains. Do not wait for acknowledgement, ask
whether to continue, or end the turn merely to deliver a report. Follow the exact
callback and its returned packet, including a bound Improve child; a producer's
done or a child's completion is not run completion. Respect explicit user stops
and paused/blocked/halted/done states. A user message that asks to stop or pause,
or says not to implement, is a stop for product work: run the current packet's pause
command, answer it, and resume only on an explicit continue. A question or comment
about this skill, the loop, its progress or its cost is not a stop: answer it
briefly and keep following the current packet. Do not pause on your own to ask
whether the run is worth continuing or to confirm the process for a small task;
the user's request already authorizes the run. Never end the turn while a ShipLoop
command is still running: keep each one in the foreground until it returns, and if
the host moves it to a background task, wait for that task in this same turn before
anything else. A `complete` that reruns tests can take minutes, and a headless host
ends the whole session when the turn ends, losing the callback. If a host keepalive
hook refuses to end the turn, its reason names this run's next command: run it and
follow the packet. Resolve recoverable conditions through the
printed route and ask only for an actually missing decision, authority, or access.
"""


# The requirement and reference-handoff rules: COMMON carries them, and the run reference file (shiploop_reference,
# section "requirements") carries them for every stage.
REQUIREMENTS_RULES = """\
Requested runtime / entry point / material dependency: preserve each original
user requirement, and distinguish it from a verified contract, observed practice,
or assumption in the existing notes/results. Record local-test-route evidence
separately from target compatibility. A local fixture or preview cannot supply a
target capability absent from the requested runtime. Delivery outside the present
scope does not by itself make requested-runtime compatibility N/A. Establish
compatibility with target-compatible source or local evidence where possible;
otherwise keep the gap unresolved.

Follow the packet's Maintained requirements policy. Read the applicable accepted
product requirements, including preserved and cross-cutting conditions, from
their repository-owned home; a new request changes scope without erasing
unaffected rules. Carry requirement and test locators into work-item context.
Do not infer approved intent from code/tests or silently relax a condition to
match them. Keep proposals and verification gaps distinct from accepted intent.
Follow the packet's Reference handoff policy: distinguish package guidance,
repository-owned requirements/tests and run-local evidence. Resolve and verify
the selected file/section against its named root; retain exact applicable
locators for downstream work, not merely a link to this policy.
Use the packet's Requirements definition guide to reconcile existing specs and
define applicable non-functional requirements. Current explicit user instructions
supersede conflicting older clauses; preserve unaffected conditions and retain
clarification, requirement, and verification locators for cold recovery.
Later clarifications must be actual user instructions for this same request with
their durable user-source/decision basis; an unverified host summary is not an
instruction. Use the active correction/revision route for affected frozen contracts.

"""


COMMON = """\
This packet assigns one script-selected SDLC producer stage.  The script owns the
durable graph, action identity, and legal successor; you own the engineering
judgment, repository work, evidence, and result. Perform only the current stage
before its callback, then immediately follow the newly returned packet.
Preserve unrelated work and do not choose a successor, advance parent state
yourself, or treat a previous packet as the current assignment.

Use the Stage readiness and completion guide for this activity's Definition of
Ready (inputs and prerequisites) and Definition of Done (scoped output and due
evidence). Definition complete, tests planned, tests authored and tests passed
are different claims; retain later-phase verification without claiming it now.

Read the current repository, run state, applicable instructions, and relevant
durable lessons before relying on earlier notes.  Treat Git history, plans, tool
descriptions, and prior results as context to recheck, not authority or proof.
Use actual observations for test, build, integration, release, and consumer
claims.  Keep scope, target authority, artifact identity, operation effects, and
consumer behavior distinct.  A missing prerequisite, permission, access, or
trustworthy check is never a successful N/A.
Blocked means only a person or an outside service can unblock the stage: a
missing account, grant or approval, or a service that is down. A missing tool, a
failed install, a broken baseline, a failing test, and a retained command that
does not run what it claims (for example a test path the runner does not expand)
are repair work in this stage: fix it, then rerun.
Write temporary files (command output, a report you pipe into a tool) in the
packet's Scratch directory, not /tmp: /tmp is shared with other runs and
sessions, and a fixed /tmp name can read another run's file.
Record the process id when you start a background process (a server, a
watcher), and stop it with that recorded id after confirming it still belongs to
this run. Never choose processes to stop by name or pattern (`pkill`, `killall`,
or a name search piped to `kill`): unrelated work on this machine, other runs
included, can match the same name.
ShipLoop runs unattended: no one is watching and nothing arrives on standard
input. When a decision is open, take the default that best fits the request and
the recorded knowledge, record it as an assumption (the alternatives and why
this one) in the result's `assumptions` list where its template has one, else in
its summary, and continue. When work can only be done by a person (a sign-in, a
grant, an observation in a signed-in browser), record it in the result (an open
`assumptions` row where the template has the list, else the summary), with who
must do what and what they should report, and continue with
everything that does not depend on it. Only when nothing further can proceed
without a person or an outside service, report blocked with `awaiting`: `{"kind": "answer", "question": "...", "options": [...], "no_default": "..."}`
for a decision, `{"kind": "present", "steps": [...], "report": "...", "no_default": "..."}`
for something only a person can do, or `{"kind": "service", "service": "...", "check": "...", "no_default": "..."}`
for an outside service; `no_default` says why no recorded default
would do, and ShipLoop refuses a wait without it. Ask one decision per question,
in words the user can answer in one reply. Before declaring a live credential,
account, or runtime prerequisite missing, proactively inspect safe non-secret
metadata (existing platform credential bindings, active grants, relevant
environment variable names without reading or printing values, and authenticated
CLIs) and wire or create scoped dev/test credentials privately in runtime when
already authorized. Whenever a primary requested live check still lacks a key,
sign-in, or human step after rummaging and authorized setup—and nothing further
can establish it here—pause with `awaiting` (or record guided steps in the open
item) naming what is needed, which check it unblocks, where to go to obtain or
create it (exact console/settings URL or CLI command and required scopes), how to
supply it safely, and what to reply to resume. The run then stops until the
user's own reply resumes it.

For identity or access discovery, use supported non-mutating probes and
sanitized evidence. Normal supported tool-managed authentication and tool
configuration metadata without session material remain allowed. Builders and
reviewers must not read, decode, retain, or report local authentication,
session, or credential-store contents. Env var key names (without values) and
private in-memory or runtime secret handoff remain allowed.

""" + REQUIREMENTS_RULES + """\
Return the packet's concise producer result with a truthful outcome, summary,
and useful evidence locators. For relevant product work, include the selected
maintained requirement sections and test/evidence locators in the result's
existing evidence_refs so a later reader can recover them. If a required
source is missing, report the gap rather than inventing a locator or omitting it.
A justified N/A is still an output that states
what was assessed and why it does not apply. ShipLoop starts an Improve stage
after planning results (spec, test-strategy, plan, step-plan,
system-test-author, release-plan; step-plan only for the first work item and
after a send-back), after each step's document stage (the step's code, tests
and docs, reviewed together before the step is committed), and after
the reflect-and-revise that leaves no work item pending. Run only the checks this step's change needs. When this step changes no
product file, its check is the named command, its exit code and its required output
substrings: record them, cite the earlier accepted stage that ran the same command,
and do not reread history to repeat it.
"""


# What a producer packet prints instead of COMMON, REQUIREMENTS_RULES and PROGRESS_REPORTING (owner, 2026-10-11: "the
# full packet file looks far too verbose ... consolidate the language and deduplicate"). One line per rule a step can
# hit; the long texts stay whole in the run reference file (reference#rules, #requirements, #progress), so nothing is
# lost, and the blocked shapes are printed once, with the stage's outcomes.
STAGE_RULES = """\
RULES (each one fixes a failure live runs showed; the long form is reference#rules):
- Do only this stage, then run its callback; ShipLoop picks the next stage.
- Unattended: take the best default and record it as an assumption; a person-only step is an open item; report
  blocked only when nothing can proceed without a person.
- Run ShipLoop commands in the foreground, unpiped, and never end the turn while one runs.
- Temporary files go in RUN/scratch, never /tmp.
- Record the PID of a background process you start and stop it by that PID, once you have confirmed it is still this
  run's. Never choose processes to stop by name or pattern (`pkill`, `killall`, a name search piped to `kill`).
- Never read, keep or report credential-store or session contents.
- Before declaring a live browser or credential check unachievable, probe OS browser install paths, host browser
  tools, existing platform credential bindings, env var names (never values), and authorized CLI setup; if a required
  live key/input still needs a person, say what is needed, where to get/create it, and how to supply it safely.
"""

# Every INNER stage runs its work as one Until Loop that ShipLoop starts from a contract it wrote (shiploop_loops).  The
# renderer prints the Until Loop block and this one rule beside it, once per packet (packet re-cut, 2026-10-11), so no
# duty repeats it and a duty never names the loop's paths.

# Non-producer packets (Improve parent, paused, blocked) print this instead of PROGRESS_REPORTING.
PROGRESS_RULE = """\
Progress: tell the user one line per stage; describe Improve activity only from its own records. Keep each ShipLoop
command in the foreground and never end the turn while one runs. A question about the run is not a stop; a request
to stop or pause runs Pause. Long form: reference#progress.
"""


# An inline step-plan or reflect-and-revise builds no execution graph (owner, 2026-10-11), and product-acceptance edits
# nothing (0 of 60 archived results used the route paragraph; stage-prompt review, 2026-10-31), so none of them prints
# the Backchain route paragraph; the guide and the graph check print with the packet's locators.  Each once printed an
# optional line requesting a read-only Backchain audit, gone with Backchain (owner decision, 2026-11-16).
INLINE_AUDIT_STAGES = ("step-plan", "reflect-and-revise")
AUDIT_LINE_STAGES = ("product-acceptance",)


# Stage-specific paragraphs, carried only by the stages the stage table names
# (blocks "interaction-design" and "work-items").
INTERACTION_DESIGN = """\
During discovery, research, spec development, global planning and step planning,
use the packet's Interaction design guide and its incoming-events, UI-specific planning
and review sections as applicable. Identify actors, channels, incoming/outgoing events,
connection lifecycle and state ownership; retain the existing baseline/delta.
For affected UI, read and apply suitable available design guidance before consequential
decisions; record its identity/version or digest, or the repository-guidance fallback.
Establish or preserve component, interaction and skin premises, truthful async feedback
and deployment fit. Prefer existing capabilities; no UI does not skip applicable
machine interactions. Put exact relevant source/section locators and short decisions
in each affected work-item context and evidence_refs, including planned check locators,
for cold recovery; do not start a nested review.
State and information lifecycle. For each piece of state the request involves,
decide and state, in proportion to the request: its authoritative owner and where
it lives; who may read it (information one user must not see, such as an opponent's
hidden game state or another person's record, stays off that user's client;
information a lone user could only misuse against themselves may stay on their
client); how simultaneous changes are resolved; what ends it (finished, abandoned,
expired) and what removes it; and which runtime quotas or limits it meets. For
personal or secret data, state where it is shown, stored and logged, how long it is
kept, and how it is removed. Map each to what the runtime and the project's own
layers already offer, from their documentation, configuration and code. Do not add
identity, sharing or persistence the request does not call for; when the request
leaves them open, take the default you would choose, record it as an assumption
in the result's summary, and continue.
Choose the simplest placement and state rung that meets the request:
(a) Browser/UI state only (memory, URL state, or origin storage) for ephemeral
view state, unsent drafts, and single-user games or tools with no cross-device
or hidden-opponent state;
(b) Destination-native stores, identity, objects, schemas, and async primitives
first whenever the target platform or repository already provides them at
equivalent effort or value — adopting only companion services (queues, caches,
schedulers) the workload's volume requires, adding no second store or broker when
an existing database suffices, batching remote calls within host quotas,
persisting acknowledged state and required audit records durably before
replying (direct/`waitUntil` only for low-volume non-durable side notifications),
and using operator CLI/jobs rather than inventing an admin UI for a one-off
migration;
(c) Inspectable files first (atomic write-rename JSON, append-only JSONL,
Markdown/YAML with a clear schema and single-writer lock or atomic conditional CAS so
concurrent edits never clobber) when durable data-store state is needed on a
general runtime without a native store and volume/concurrency are modest;
(d) Structured database upgrade (embedded WAL SQLite or relational/indexed DB,
with forward-compatible `expand -> backfill -> contract` migrations) as
multi-writer contention, indexed/relational queries, transactional invariants,
or scale outgrow flat files.
Decouple API/domain contracts from UI views so external callers, automations,
and the UI share one authoritative backend seam (zero core business rules buried
in UI click handlers). Default UI to an elegant, expressive, accessible
experience composed of small `data-in/events-out` primitives; calibrate runtime
intensity to target scale and remote host quotas (instant tactile richness on
local/team targets vs. windowed/virtualized views, cursor pagination, and
debounced/batched RPCs on high-volume or quota-constrained targets, recording why). When a terse request places a capability inside an
existing host platform or multi-subsystem application, ground why it lives in
that host at single-item cardinality (`1` target, `1` operation, read-only diff
preview): keep Day-0 operator readiness verification when introducing a new
external provider or unconfigured integration (reusing already-configured host
subsystems as-is), caller-scoped host-context reads, and human-confirmed mutation
safety before agent-proposed, irreversible or cross-entity writes, while
excluding unrequested external channels, batching or adjacent products.
Simplicity, native leverage, and scale/quota calibration alter machinery and intensity, never safeguards, durability, accessibility or correctness: at every placement, keep the personal-data handling above, server-side authorization (and CRUD/FLS where applicable) on every action by an untrusted caller, inbound webhook/RPC caller auth, replay-safe idempotency on retried mutations (returning stored outcome before OCC checks without mutating terminal state), input validation, outbound webhook URL/SSRF guards, request body/payload/query bounds, and server-side rate/abuse limits on exposed HTTP/API/RPC endpoints (edge/LB or bounded in-memory buckets on read/GET hot paths — never synchronous primary-DB writes per GET), and a
record of every background or asynchronous failure that reaches whoever must act. For each hop, pick the lightest channel that meets the
freshness the request states: request/response; polling at a stated interval;
email or platform notification for changes hours apart; server-sent events,
WebSockets or platform push only when seconds matter. After a push, poll gap or
reconnect, read the authoritative state back. Cache only derived data, in the
runtime's cache, with an expiry that matches the staleness the request allows.
State each channel's and cache's cost against the runtime's quotas.
"""

WORK_ITEM_CONTEXT = """\
Where a plan creates or revises work
items, retain only the relevant compact locator, decision, rationale, scope, and
revalidation condition in existing plan notes and that item's `context`; retain
the supporting source locator in the ordinary `evidence_refs`. Do not copy source
transcripts, invent a decision ledger, or treat a context summary as proof.
"""


SELECTED_CASE_RECONCILIATION = """\
Selected-case reconciliation: classify every selected case in `summary` as passed, failed, blocked, not-run, or
justified N/A. Reconcile each affected requirement clause with its case, its required surface and due phase, the
surface checked, the candidate, the status and the evidence. A pass on a different surface only supports; Source,
HTTP, or DOM structure alone cannot close a rendered interaction. A case not yet due keeps its phase, owner and
prerequisites; missing evidence for a case already due stays incomplete. Check the selected inventory for dropped
clauses or cases. Never claim every requirement met while a required observation is unrun.
"""


RECONCILIATION_STAGES = stage_spec.with_block("reconciliation")


# One rubric for writing and reviewing code.  The code-craft stages' packets
# (implement, test, document), the per-step Improve focus and the
# end-of-work Improve focus all carry this exact text, so no packet names the
# rubric without also defining it.
CODE_CRAFT = """\
Code craft. Write for the next maintainer, a person or a model, who opens one
file cold with no run history. Every rule serves that reader.
1. Match the house. Repo error types, validators, docstrings and logging come
   first; record any justified departure. No dependency, option or fallback
   without present need (an argument letting an existing unit serve qualifies).
2. Fail at the door. Exported APIs, CLI/request/event handlers and callbacks
   check arguments before any effect (presence, type/shape, range, cross-arg
   consistency) using the house error type naming argument, constraint and
   redacted value. Validated internals may trust callers; say so once. Never
   swallow errors or return success defaults; keep cause on rethrow.
3. State the contract where it lives. New files open with one line on purpose;
   public docstrings state purpose, constraints, return, errors, side effects.
   In bodies, comment only why, invariants, workaround triggers, or ruled-out
   approaches.
4. Spend tokens on information. Delete comments restating names/signatures. No
   banners, history or commented code. One authoritative note beats several.
5. Small, not thin. KISS/YAGNI limit features and speculative abstractions;
   they never remove argument checks, error paths, contract docstrings,
   safeguards, or the rich UI interaction the plan calls for (tuned to scale
   and quotas).
6. Make failure diagnosable. Check response contract, not just transport ok.
   Preserve operation, IDs and expected vs observed context on failure; keep
   secrets and duplicate stack traces out of messages. Reuse debug switch with
   zero work when off.
7. Write text that can be translated. User-facing text uses the repo catalog or
   i18n helper; else whole sentences with named placeholders, never assembled
   from fragments. Format numbers/dates/plurals locale-aware. Keep log text,
   error codes and machine identifiers stable and untranslated.
8. Put it where it belongs. New code lives in the planned namespace, with the
   narrowest visibility a present consumer needs, colliding with no runtime or
   library name. No `utils` bucket: keep domain rules in pure modules behind
   clean API/service contracts. Stored data follows the planned schema and
   storage ladder. Change authoritative state in one place per entity: one
   handler per message (check the guard, apply, persist, then emit); routes, UI
   handlers, callbacks and jobs turn their input into that message and call it.
9. Compose before you build. Reuse unchanged, compose small primitives (`data-in/events-out`
   UI over mode flags; clean teardown), or augment for one shared
   meaning (no near-copies or rule-fusing flags). Consolidate thin internal
   wrappers and API/UI duplicates (preserving public entrypoints and caller
   behavior; leave small cohesive files in place); split monoliths within
   `paths`; use thin adapters, policy tables over `if/else` sprawl, and
   immutable shared metadata only when repeated cost warrants (tenant state extrinsic).
10. Concurrency only for a shown gain: bounded, ordered, each error surfaced.
11. Destination-native stores when equivalent (no second store/broker); else
    locked/CAS files first, DB as complexity grows.
12. Bound remote calls: timeout, quota-aware batching, idempotent backoff retries, paging.
13. No hard-coded URLs, IDs, credentials, limits or environment names.
14. Inject the clock, randomness and I/O.
"""


# What a producer packet prints instead of CODE_CRAFT: one line per rule; the full rubric stays in the reference.



# The step-plan and implement duties are one text for both routes: every route issues one implement action per step
# (design T §9.1 2c-1), and the step plan records no execution graph.  Implement's item 7 is the one paragraph that names
# who does the step; DUTIES holds the worker text, and _INLINE_DUTY_PARAGRAPHS swaps in the inline one.
_STEP_PLAN_NO_GRAPH = """\
11. **Execution graph.** Record none: the steps are issued one at a time.
"""
_IMPLEMENT_WORKER = """\
7. **Worker.** You are the one step's worker in the shared execution checkout. Do the step of the packet's Step block
   (task, criteria, Proof, skills; the lint command) and no more: make no commit (ShipLoop commits the step), run no
   callback (the parent submits it), start no later step, and leave no delegate of yours writing when you return.
"""
_IMPLEMENT_INLINE = """\
7. **Inline.** Do the one step of the packet's Step block (task, criteria, Proof, skills; the lint command) in this
   conversation. Bind no chain and dispatch no worker.
"""
_IMPLEMENT_AGENTS = """\
7. **Inline.** Do the one step of the packet's Step block (task, criteria, Proof, skills; the lint command) in this
   conversation. Bind no chain and dispatch no writing worker.
"""


# Procedure validity (implement-step fix plan 2026-10-17 section 4.2, unit W2-C): an ordered procedure can name
# repeatable actions and still be impossible.  A live run's release check asked for one more action after the state
# that allows it had ended, and passed every review handoff on the way.  The walk is worded once: the shared focus item
# below carries it to the spec and test-strategy duties and to every planning review, and test-spec's duty applies it to
# the cases that stage owns.
PROCEDURE_WALK = ("Walk it from its stated start: can the actor reach that start under recorded authority, can each "
                  "action occur in the state the preceding actions leave (name the spec rule that permits each action "
                  "that decides the outcome), can the chosen observer see the expected result? Recompute an expected "
                  "result derived from the actions from that walk. A helper that applies the actions without checking "
                  "that each is permitted, or the product under test alone, does not check them.")
_PROCEDURE_ITEM = textwrap.fill(
    "an ordered procedure (calls, commands, interactions), or an expected result derived from one, that cannot "
    "happen as written, including one this review adds or changes. " + PROCEDURE_WALK
    + " Record the case, the method and the recomputed result in the review, or mark it `NOT-REPLAYED: <reason>`, "
    "which leaves it open. Use an existing local check where one fits. Record an unreachable start as an open "
    "prerequisite, revise an invalid action or oracle, claim no execution from a plan, and treat an observation made "
    "before its setup changed as stale", width=80, initial_indent="- ", subsequent_indent="  ", break_on_hyphens=False)[2:]
# Test-spec's duty item 4: the walk applied to the cases that stage owns, and where a procedure's locator rides, so the
# stages that quote the case or the open item (implement and its Improve, test, document, system-test-author, the open
# item's consumer) run that one procedure rather than a copy.
_TEST_SPEC_PROCEDURE = textwrap.fill(
    "4. A case's setup and actions are an ordered procedure. " + PROCEDURE_WALK + " An unreachable start is an open "
    "prerequisite (item 7); an impossible action or unobservable oracle is revised here (a forbidden action is its own "
    "failure case). A procedure another record holds (KNOWLEDGE/architecture.md ## Real-boundary checks): its locator in "
    "`oracle` or the open item's `settle`. A plan is not a run; a setup change makes an earlier observation stale.",
    width=117, subsequent_indent="   ", break_on_hyphens=False) + "\n"

# The condition on a weakened requirement, and what the review of a step plan that was sent back prints after it: the
# requirement change it was asked for is checked against its evidence, not undone (step-plan's duty 10).  No other review
# prints it (``planning_review_focus``).
_WEAKENED = ("a required requirement, test ID or case dropped or weakened compared with the\n"
             "  prior accepted version")
_ASKED_CHANGE = (",\n  except a requirement change the send-back or an owner note asks for: check that\n"
                 "  change against its evidence instead")

# The conditions the Improve review applies to a planning result (PLANNING_REVIEW_FOCUS, further down).  The spec and
# test-strategy duties hold the ones that apply to them, so a producer reads in its own packet what its result must
# meet (SPEC S-6).  One source: the child's list is the producers' list plus the condition on steps, which a spec or
# test strategy does not hold.
_REVIEW_FOCUS_ITEMS = (
    "a step, example or expected result that cannot be replayed exactly: name the\n"
    "  concrete inputs, values, identifiers and sample interactions",
    _PROCEDURE_ITEM,
    "an expected result or check that a weaker stand-in would pass: a hardcoded\n"
    "  value, a missing assertion, a title-only test, or an absent required name",
    "a documented command that does not run what it claims on the target runtime:\n"
    "  run it once and record the exit code and the cases it executes",
    _WEAKENED,
    "a claim about what the runtime, platform or a library can do that a decision\n"
    "  depends on, with no primary-documentation source or probe result: check it,\n"
    "  and correct the plan where it is wrong",
)
# One line (the completeness test reads a bullet's first line): the steps condition, with the step check's two faults.
_REVIEW_FOCUS_STEPS = ("a missing prerequisite, wrong order or unowned verification, or a check that needs a later step's "
                       "work or passes by skipping a missing artifact, in the steps")


def _focus_list(items: tuple) -> str:
    return "".join("- " + item + (";" if index < len(items) - 1 else ".") + "\n" for index, item in enumerate(items))


REVIEW_FOCUS_CONDITIONS = _focus_list(_REVIEW_FOCUS_ITEMS + (_REVIEW_FOCUS_STEPS,))

# The producers whose duty carries the review focus conditions; the navigator's Improve line says so for exactly these.
REVIEW_FOCUS_DUTY_STAGES = ("spec", "test-strategy")


def _duty_focus(number: int, where: str, product: str) -> str:
    """The numbered duty item that holds the planning review focus conditions, worded for this stage's own files."""
    # The review's words for its own writing ("this review adds", "in the review") become the producer's.
    rows = [" ".join(item.split()).replace("correct the plan", "correct the " + product)
            .replace(", including one this review adds or changes", "")
            .replace("recomputed result in the review", "recomputed result in your evidence")
            for item in _REVIEW_FOCUS_ITEMS]
    lines = [f"{number}. Before you submit, fix any of these in {where}:"]
    for index, row in enumerate(rows):
        lines.append(textwrap.fill(row + (";" if index < len(rows) - 1 else "."), width=117,
                                   initial_indent="    - ", subsequent_indent="      "))
    return "\n".join(lines) + "\n"


# How ShipLoop matches a listed test ID against the runner's output (``shiploop_test_counts.named``).  One sentence,
# restated by every duty and packet line that says a listed ID must be shown, so the rule is worded once.
ID_WORD_RULE = ("A listed ID counts only as its own word in a test's printed name (for example, a test titled `TC-4a` "
                "does not show `TC-4`: title it `TC-4 (a)`).")

# A run of one work item with one step and no pending item (``shiploop_loops.one_step_run``) repeated no procedure and has no
# future queue to map, so reflect-and-revise prints these for duties 2 and 3 (plan row VR-2, measured 4,356 -> 802 characters).
# ``<<item>>`` is the item's ID.  Every other run prints the duties above, byte for byte.
_REFLECT_AND_REVISE_ONE_STEP = """\
2. **Queue** (Reflect-and-revise mapping guidance). No item follows <<item>>: omit `work_items`. To add a corrective item (a
   defect in completed work, or a prerequisite that new evidence shows missing) give `work_items`: the whole future
   queue, rows `{"id", "title", "follows", "context"}`, and say why in the summary. On a follow-on run, scope added
   items to Case C-<n>'s delta (RUN/case-spec.md) or explicit regression/repair checks. A requirement this item's step plan
   revised is accepted work, not the changed requirement that stops the loop blocked.
3. **Skill decision**, in `skill`: this run has 1 step in 1 item and no pending item, so no procedure repeated. Inspect
   the repository skill index (KNOWLEDGE/environment.md ## Skills) and your host's skills and list them in evidence_refs,
   then record `none`, or `reuse` naming the skill in `reason`. Record `update` or `create` only when an R-<n> says the
   procedure will recur (put it in `skill.evidence`): follow Repository-local skill guidance and write the trial to
   RUN/notes/<action>-skill-trial.md.
"""


# Placeholders duty() fills: the Backchain item of spec and plan (by stage) and the item commit rule of document (by
# the run's execution mode).
# The result template's `summary` placeholder per producer stage (U25, rev 4 Step 8.2): it says what only this result
# records, so a model fills the summary instead of restating the request, the spec or the files it wrote.  A stage whose
# duty used to describe its summary carries that description here instead (printed once, in the template); the test
# stage keeps the navigator's TEST_SUMMARY_PLACEHOLDER.  The gate refuses a summary still equal to one of these.
SUMMARY_PLACEHOLDER = "<decisions, defaults, open questions and owners only this result records; no restatement>"
SUMMARY_PLACEHOLDERS = {
    # The spec's own defaults have their list (shiploop_defaults), so its summary does not ask for them a second time.
    "spec": "<decisions, open questions and owners only this result records; a default goes in `defaults`; no restatement>",
    "intake": ("<one clause per request sentence or range (S<n>, S<a>-S<b>, as the sentence index numbers them): the "
               "outcome, boundary, default or open question it maps to>"),
    "plan": ("<this pass's key reference statements, decisions, constraints and acceptance context; not a replacement "
             "assignment or a restatement of the request>"),
    "test-spec": ("<which recorded harness and suite decisions this item keeps, refines or supersedes, and why; each "
                  "value all cases share, once>"),
}


def summary_placeholder(stage: str) -> str:
    """The `summary` placeholder of ``stage``'s result template: its own, else the generic one."""
    return SUMMARY_PLACEHOLDERS.get(stage, SUMMARY_PLACEHOLDER)


_BACKCHAIN_ITEM = "<<backchain item>>"
_ITEM_COMMIT = "<<item commit rule>>"

_PLAN_UI_CRITERIA = """\
   - For each step adding/changing visible UI, the criterion itself names spec UI requirements, selected AD ID and
     exact KNOWLEDGE file/section, visual anchors and rendered checks at required widths/themes. Pass when those
     choices render; functional or deferred checks do not substitute. Unconfirmable conditions stay open via the
     route above.
"""

# Step-plan duty 9's interaction topic, printed in the duty for an item that may change interactions, UI or service
# state.  Print-order unit U7 moved it to references/plan-record.md to fit the 20,000-character host print, which left
# a UI item's step plan with only a pointer a cold model rarely opens; the duty now prints it whenever the request or
# the item names such a change (``names_interactions``), and only the pointer for an item that names none.
_PLAN_RECORD_INTERACTIONS = """\
   - interactions, UI or service state changing: a Design basis paragraph or exact section links, rechecking the
     Interaction design guide's matching subsections and, for services, Service discovery guidance; copy no prior
     plan. Give baseline and delta; actors, events, connections and state owner; planned recovery checks; for UI the
     component, interaction and skin premises, design guidance identity and version or digest (or named fallback),
     first UI planning reads the UI visual-direction guide and records or reuses an AD-<n> for the authorized art direction,
     task hierarchy, design system, tokens, components and theme; and the rich interactions planned (a human-facing UI takes the ambition the request states, and with none stated
     defaults to ambitious and highly interactive: direct manipulation, inline editing, live preview, keyboard paths,
     animated transitions; give the reason for any scaled back); the UI decisions this step owns (UI planning
     ownership guide); locators of sources and checks.
"""

# Words that mark a request or work item as one that may change interactions, UI or service state.  Deliberately
# wide: a false match costs one bullet of packet text, a missed one loses the interaction obligations of a UI item.
# "state" counts only with a word that makes it held state ("client state", "state owner"), not the verb ("State the
# rule in the README").
INTERACTION_CUES = re.compile(
    r"\b(?:ui|ux|gui|user interface|interfaces?|screens?|views?|components?|buttons?|clicks?|keyboard|mouse|touch|"
    r"drag|forms?|display\w*|render\w*|layouts?|browsers?|web ?(?:sites?|pages?)|landing pages?|dashboards?|"
    r"apps?|applications?|front-?end|interactive|interactions?|animat\w*|"
    r"notifications?|events?|connections?|reconnect\w*|subscri\w*|websockets?|sockets?|sessions?|stateful|"
    r"(?:service|client|server|shared|session|application|app|ui|user|live|persistent|stored) state|"
    r"state (?:owner\w*|store|sync\w*)|real-?time|webhooks?|playable|players?)\b",
    re.IGNORECASE)


def names_interactions(*texts: str) -> bool:
    """True when any text names a change to interactions, UI or service state (``INTERACTION_CUES``)."""
    return any(INTERACTION_CUES.search(text or "") for text in texts)


DUTIES = {
    "intake": """\
1. Cover every request sentence in `summary` without copying it: one clause per sentence or per run of related
   sentences, cited as RUN/request.md numbers them (S<n>, or a range S<a>-S<b>), as the template's summary says. Boundaries: repository and run scope, user constraints, authority limits, consumers and
   entry points, risks. Mark each fact or assumption.
2. Each open question: who answers it (discovery or a recorded default), what it blocks, what discovery must
   establish first.
3. List discovery's source hints in `summary` (team or workspace, channels, internal sites and docs, private
   repositories, owners, ambiguous terms). A hint is a lead, not a verified fact. Put a sensitive locator only in an
   authorized private store, never in KNOWLEDGE/ (it is committed). Ask no questionnaire for what evidence can resolve.
4. Name where the result must become usable, including ordered promotion targets (such as dev, staging or test, then
   prod), per-environment settings or data/schema migration boundaries if applicable (invent no ladder for local-only
   work); a request that names a target is the grant for non-destructive project delivery there, while later stages or
   destructive data work require separate authority (Delivery authority guidance).
5. Say where and when the outcome is visible: an isolated run's source checkout stays at its snapshot until the
   final return, and an outcome in a deployed target exists only after release.
6. For an interactive or stateful product, list the open interaction and state questions by walking the implied
   decision tree in dependency order (unattended self-interrogation: settle prerequisites first, then surface the
   frontier of downstream questions each choice opens, with no external interview skill): actors and how the runtime
   identifies them; when placed inside a host platform or existing multi-subsystem app, why it lives in that host
   versus standalone (adopting single-item `cardinality = 1` host-context reads, Day-0 readiness verification when
   introducing a new external provider, and human-confirmed write previews before agent-proposed, irreversible or
   cross-entity mutations as the baseline default rather than a zero-host shell, while reusing already-configured
   host subsystems as-is and excluding unrequested channels, batching or adjacent products); setup prerequisites,
   what exact error condition signals missing setup on optimistic invocation, and who can perform setup versus who must
   escalate (where/how/who to message); shared state across
   people, devices or sessions; its lifetime and what ends it; what stays hidden from whom; what existing host
   subsystems (notifications, audit logs, drafts, timers, quotas) it meets and what the runtime already provides. Route factual branches to `inspect`, `research` or
   `experiment`; for open product branches answer from the request, else record the default and what it rules out.
7. A request that continues an earlier run follows Prior-run and recovery guidance. When KNOWLEDGE/spec.md,
   architecture.md or environment.md already exist (follow-on Case C-<n>), map incoming sentences against existing
   master requirements (`added`, `modified`, `retired`, `preserved`), flag whether the incoming spec requires
   augmenting architecture or environment decisions, and route delta unknowns to `inspect`, `research`, or `experiment`.
8. Implement nothing; add no scope. `evidence_refs`: each source used.
9. Key questions. Ask the key questions about this request before anything is planned. For each category
   below decide whether it applies to this request (`question_categories`; one that does not apply gives its
   reason in a few words). For each that applies, write in `questions` the questions whose answers would
   change a requirement, a design decision, a test or the delivery, and only those.
   Per question: `id` (Q1, Q2, ...), `category`, the `question`, `changes` (the requirement, decision, test or
   delivery step its answer changes), `route` (inspect: the repository or environment answers it; research:
   documentation or other sources answer it; experiment: only running something answers it; default: no evidence
   can answer it, so the run assumes `default` and records it; person: only a person can decide it), `default` (the
   answer the run assumes and records if nothing settles it) and `blocks` (what cannot proceed until it is
   settled, or "nothing: the default proceeds").
   - K1 Outcome and consumer: who uses the result, through which entry point, and what observation shows it works?
   - K2 Scope and preserved behaviour: what is in and out, and what existing behaviour must not change?
   - K3 Interfaces and contracts: the exact inputs, outputs, commands, endpoints, files or messages, their names,
     shapes, status codes and errors.
   - K4 Rules and edge cases: the domain rules, limits, invalid inputs, boundaries and end conditions.
   - K5 State and data: what state exists, who owns it, where it lives and for how long, who may see it, and what
     happens on a concurrent change or a restart.
   - K6 Runtime and dependencies: language and runtime versions, allowed or forbidden dependencies, configuration
     (ports, environment variables, files).
   - K7 Structure: the modules or seams the behaviour needs so it can be tested and changed in isolation.
   - K8 Verification: the test framework, its command, and the check that observes each outcome at its real boundary.
   - K9 Delivery: destination stage(s) (dev, staging/test, prod when multi-stage), per-environment settings/config,
     migration constraints, and separate stage/data authorities.
   - K10 Quality attributes: performance, security, accessibility, interface polish or other bounds.
   - K11 Risks: what would most likely make this work fail or be rejected, and what would show it early.
   - K12 Terms and references: the names, skills, commands, products and community phrases in the request, and the
     phrases that point at something it does not state ("the usual", "as before"); what each means here and where that
     was settled (the skills your host lists, the repository, or a search), else the best reading and how sure it is.
   Terms and references: settle each by looking, in this order: the skills and commands your host lists, the
   repository and its documents, then a search (`research`). When nothing settles it, record the best reading and how
   sure you are as the `default`; use `person` only when two readings remain that lead to different work.
""",
    "discovery": """\
1. Baseline first (Initial repository baseline guide): find the starting directory, its instructions and a safe
   command, then run the full suite on the unchanged checkout (the smoke suite if the full one is impractical).
   Choosing a command or citing an old pass does not count. `evidence_refs`: command, cwd, target, result, coverage
   limits, output file. No suite: record missing coverage.
2. Classify the baseline in `summary`: passed, failed, missing coverage, setup or access block, uncertain, or
   expected repair RED. Only a pass is healthy. Change no product file to turn it green. A failed baseline lets
   discovery finish and leaves dependent feature work unready.
3. Inspect Git and worktree state, instructions, code, tests, docs, consumers and project knowledge. Record in
   KNOWLEDGE/environment.md, each with a source locator and marked binding requirement, observed practice or proposal:
   - ## Targets and runtimes: development, test, integration and delivery boundaries; runtime and dependency
     versions; the platform guide each target follows (GUIDES/platforms/<name>.md), or none (list every applicable
     runtime and capability card from the Coding decision guide);
   - ## Commands: linters, formatters, type checkers, test runners (Lint catalog);
   - ## Platform facts: conventions, canonical code and test examples, MCP and API contracts, reusable libraries,
     house style (House-style guidance).
   On a follow-on run where KNOWLEDGE/spec.md, architecture.md or environment.md already exist, start from and
   revalidate them against the current checkout instead of rediscovering from scratch, updating KNOWLEDGE/environment.md
   in place where the incoming request or observed changes require it. Install and provision nothing.
4. Find how a change reaches its consumer (Environment and source-return discovery): inspect destination environments
   and promotion order (e.g. dev -> staging/test -> prod where applicable), per-environment settings/config/secrets
   wiring, persistent stores or migration tooling with existing-data compatibility constraints, and whether the
   source-branch return triggers CI, a deploy or a publication before a consumer check. Record route, settings parity
   differences and uncertainty under ## Targets and runtimes and ## Release and promotion. Inspecting a route
   authorizes no return, deploy or early handoff.
5. Locate existing specs and quality policies (scope, status in `summary`); screen the applicable non-functional
   requirements (Requirements definition guide).
   When asked to model another system, a new target still has a reference. Establish the requested fidelity:
   inspiration, selected workflow or interface parity, or broad parity, including deliberate differences. For the
   matching scope, inspect end-to-end interactions and consequential alternate states through available documents,
   code and authorized observations; research or run a discriminating probe where an unresolved question could
   change the spec. Record source version, actor and conditions, and evidence limits in existing notes. Carry
   material unknowns to the affected requirements. Missing access does not establish absent behavior; observed
   defects or incidental internal design are not automatically obligations.
   When a terse request places a capability inside a host platform or multi-subsystem codebase without naming an
   external reference, inventory the host's native context, caller permission model, edition quotas and touched
   stateful subsystems (notifications, audit logs, live drafts, timers, background workers) in RUN/notes/discovery.md
   so spec grounds host value instead of collapsing to an isolated shell.
6. Check the repository index, README and AGENTS for skill links before proposing an implementation
   (Repository-local skill guidance). Record fit or no fit under ## Skills with a locator; for a chosen skill, its
   entrypoint, inputs and defaults, contract and revalidation condition. Edit no skill package.
7. After the baseline, and again when evidence conflicts or a dependency emerges, check the Discovery investigation
   guidance triggers. If one applies, write the plan and outcome to RUN/notes/discovery.md (question, evidence route
   and order, owner, permitted effects, bound, stop condition); otherwise inspect directly.
8. Every environment read follows the Recursive discovery policy. One allowance covers discovery and research;
   reaching it stops exploration, not the run: record open gaps as assumptions or open items in `summary`.
9. Resolve internal terms and background beyond the checkout with Connected knowledge discovery: find the MCP readers
   (Slack or Teams, internal sites, design docs, private Git), search, and follow hits to the content. Record terms
   and conflicting claims with provenance, access and coverage gaps, and safe locators in RUN/notes/discovery.md.
   Keep private queries and content off public surfaces; a reader is no runtime dependency.
10. Establish the current-system account (Current-system baseline guide): read README first, reuse and revalidate an
    adequate account at a retrievable immutable revision or recover one from docs, code, tests and authorized
    read-only observation. Name the selected baseline's locator and new/existing classification in `summary`;
    cite its exact section/source in `evidence_refs`, with as-of identity, coverage, conflicts and durable home.
    Use RUN/notes/current-system-baseline.md for a newly synthesized account.
    A repository without ShipLoop knowledge is not a new system. Keep the incoming change
    separate; consequential gaps leave dependent work unready.
11. For affected flows apply Service discovery guidance; record in RUN/notes/discovery.md:
    - observability in place: loggers, error reporters, metrics or tracing libraries and health checks in the
      dependency and configuration files (variable names, never values), the runtime's own logs, and how an operator
      reads each. Write under KNOWLEDGE/environment.md ## Platform facts one line:
      `Observability in place: <what, with locators>` or `Observability in place: none found (checked: <what>)`;
    - service boundaries: consumer needs traced through business services to the real MCP, API and runtime
      capabilities, identities, schema and state;
    - cache, invalidation and async questions, inventing no infrastructure;
    - unproven access or caching: a safe policy-enforced read route, or a denial (privileged direct access is no
      fallback);
    - schema or projection delta: preserved state and its read-back check;
    - async flow: processor and recovery owner and the acceptance/completion boundary, else unknown (a status poller
      establishes neither); gate only that flow;
    - retained application state: the Runtime state placement section.
    Safe authorized reads may resolve a gap; an unavailable or partial observation is not absence. Turn unknown
    ownership into a scoped probe and a conditional change, gating only dependent work.
12. Establish the current target and effective identity; use it for dependent remote reads. Distinguish discovery
    operator, deployed runtime and end user. Inventory safe non-secret integration and UI verification readiness under
    ## Access and accounts and ## Targets and runtimes: existing platform credential bindings, active grants, relevant
    environment variable names (never read or report secret values), authenticated CLIs, and local browser binaries
    (including OS-standard application install paths beyond shell PATH) or host browser tools. Where external/host
    integrations exist, record the observable error signatures (status codes, error codes/subcodes, permission or
    license errors) that distinguish "not set up" from operational/transient errors under ## Platform facts or
    ## Access and accounts.
13. Include the interaction baseline (Interaction design guide) in the selected baseline: actors, channels, events,
    connection lifecycle, state ownership, runtime and project-layer offers; synthesize missing parts in
    RUN/notes/current-system-baseline.md and cite them in `evidence_refs`. Affected UI:
    the design guidance and its identity, version or digest, or the repository fallback. No UI still has machine
    interactions.
14. Answer each open intake question in `summary` with a source or leave it open with an owner. When the request
    permits materially different outcomes for the consumer, tell Spec what each plausible choice would mean and
    which, if any, is an assumed default.
15. Before submitting, apply Discovery evidence handoff: list each consequential decision in `evidence_refs` with its
    section locator, and reopen each locator as a fresh reader. Also list every file written and source used, with
    scoped prerequisites and due revalidation.
""",
    "research": """\
1. Start from the open unknowns in the intake and discovery results and RUN/notes/discovery.md (on a follow-on run,
   read existing KNOWLEDGE/spec.md, architecture.md and environment.md first and scope research and probes to the
   incoming delta's unknowns and any architecture or environment augmentations it requires). Revise that frontier
   with Discovery investigation guidance (check its triggers first, and again when evidence conflicts); write a
   triggered plan and outcome to RUN/notes/research.md. Investigate directly only when no trigger applies.
2. Resolve each consequential unknown with repository, primary-interface or other fit evidence: the repository and
   GUIDES/platforms/ first, then the web one question at a time, writing each answer down before the next search
   (fetched pages stay in context). In
   RUN/notes/research.md record the conclusion, source, uncertainty, affected requirement, consumer, prerequisite,
   reuse choice and verification need; leave an unsupported question open there with owner and the gate it blocks. A
   recalled fact is not evidence.
3. Environment reads follow the Recursive discovery policy, with bounded experiments (Bounded research guidance).
   The allowance is shared with discovery; reaching it stops exploration, not the run: record open gaps as
   assumptions or open items in `summary`.
4. Confirm access to each delivery target with a safe non-mutating probe (Access-readiness policy). Before marking an
   external credential or live test tool missing, inspect existing platform credential bindings, authenticated CLIs
   that can privately wire or create a scoped dev/test credential when authorized, and relevant environment variable
   names (never values), plus OS browser install paths and host browser tools. Record any still-missing need under
   KNOWLEDGE/environment.md ## Access and accounts as an open item: who can grant it, the gate it blocks, and guided
   navigation (where to obtain or create it and how to supply it safely). Also capture exact platform/API error
   signatures distinguishing unconfigured/revoked setup from operational failures under ## Platform facts.
5. For each need, in order: reuse unchanged, compose, augment, build new (Reuse-before-build guidance). Record the
   choice in RUN/notes/research.md, and why earlier options fail for augment or new. Assess skills, MCP servers,
   libraries and patterns for fit; a discovered capability is no authority to install it.
6. Resolve internal vocabulary gaps with Connected knowledge discovery: open the content, not snippets. Record
   authority, scope and safe locators in RUN/notes/research.md; evidence readers are not runtime dependencies; keep
   private context out of public searches.
7. Research quality-target and feasibility unknowns from existing contracts and evidence; a measured baseline does
   not choose user policy.
8. Reopen the selected baseline in Discovery's `evidence_refs` and resolve consequential gaps (Current-system baseline guide):
   keep the prior as-of account; cite dated corrections separately. An observation or synthetic fixture cannot
   choose product intent.
9. For affected service choices, resolve with discriminating evidence (Service discovery guidance): current state,
   zero-copy and cache tradeoffs, permission-aware invalidation, async recovery, observability. Reuse native
   facilities. Record each unknown and its dependent work in RUN/notes/research.md.
10. Resolve the open interaction and state questions (Interaction design guide): actors, channels, events, connection
    lifecycle, state ownership, runtime and layer offers. Answers in RUN/notes/research.md; runtime facts under
    KNOWLEDGE/environment.md ## Platform facts.
11. RUN/notes/research.md ## Assumptions: each load-bearing assumption (its failure would change a plan decision,
    consumer or acceptance check), marked evidenced (locator), probed (command and saved output) or open (the check
    that would settle it, why not run). Plan builds its `assumptions` from it.
12. Before submitting, apply Discovery evidence handoff: list each consequential decision in `evidence_refs` with its
    section locator, reopen it as a fresh reader; also every file written and source used.
""",
    "spec": """\
1. Read KNOWLEDGE/spec.md whole (on a follow-on run, also read existing KNOWLEDGE/architecture.md and KNOWLEDGE/environment.md),
   the research and discovery results; reopen the selected baseline in Discovery's `evidence_refs`
   (Current-system baseline guide). Keep every R-<n>: change one in place, move a dropped one under ## Retired with
   its reason. Current explicit user instructions supersede older clauses; never relax a requirement to fit the code
   or tests.
2. Write each requirement under KNOWLEDGE/spec.md ## Requirements as R-<n> with its acceptance lines inside
   (Behavior-model guidance): behaviour, boundaries, error behaviour, consumer outcome. Each acceptance line: positive,
   failure and boundary expectations, each only where it says something the others do not, otherwise `n/a: <reason>`;
   the consumer surface where it is observed; how it is confirmed. Split independently verifiable clauses; keep
   bundled behaviours visible under one ID. For every user- or admin-facing R-<n>, name the concrete
   Actor -> UI/API Surface -> Interactive Controls/Actions -> Backend Entrypoint (or local client entrypoint);
   read-only raw JSON summaries never satisfy an editing or configuration requirement.
3. Number requirements R-<n> only. A structure or technology choice is an AD-<n> decision in
   KNOWLEDGE/architecture.md ## Decisions, never in KNOWLEDGE/spec.md; a product decision never takes the AD- prefix.
4. Map every request outcome to at least one acceptance line (Behavior traceability guidance); keep approved scope, and
   list the domain rules the request leaves out under the R-<n> they bound. Mark each unresolved prerequisite or user
   decision as an open gap under its R-<n> in KNOWLEDGE/spec.md. List in `primary` the R-<n> that carry the request's
   primary outcomes, what the user asked for directly: product-acceptance accepts one left unverified only with a
   passed lower-layer test. On follow-on runs where KNOWLEDGE/spec.md already holds prior master requirements,
   update it in place (keep every ID, amend changed R-<n> in place, move removed ones under ## Retired with reason),
   and keep `primary` strictly to this case's (`C-<n>`) added or modified requirements—never list unchanged master
   requirements in `primary` (unless the incoming request explicitly names that pending R-<n> ID).
   Before you submit, read your acceptance lines one at a time against the request and what the product already
   does. Each line that states what the request does not, and that a person who uses or runs the product would
   notice (what they see, a step they must take, something refused), is a choice this spec made: say in the line that
   it is a default of this date, and record it in `defaults`: its `requirement` (R-<n> or NFR-<n>), the `question` the request
   leaves open, the `default` as what that person sees or must do and what happens if they do not, one workable
   `alternative` with what it changes for them, and `why` this one. This list is the spec's record of the defaults it
   took (RULES). Add no behaviour to fill it; `[]` if no line qualifies. The requester reads the list: write it for
   someone who does not know the code.
   Where another system is the reference, map intended parity and deliberate differences to source-backed
   acceptance lines. Check the relevant workflows and consequential alternative states against the inspected
   evidence, keeping observations, inferences and unknowns distinct. An unknown that could change required
   behavior, its verification surface or a dependent prerequisite keeps only the affected work unready;
   independent work may proceed. A known obligation that cannot be checked here follows the existing unverified
   policy with its owner and due phase; unavailable access does not establish absent behavior. Reconcile later
   discoveries through the existing correction routes.
5. In each R-<n> this run adds or changes, state its basis as a source that stays true in later runs (the request's
   words with the date, or a decision ID; never 'current request'), preserved and changed behaviour, source-section
   locators, and evidence limits (keep R-<n> entries declarative—write no mutable "pending implementation/verification"
   status lines that later steps cannot edit in place; open implementation/check obligations belong in `summary` or
   `assumptions`). Title spec.md for the product, not for one request.
   ShipLoop derives the added, changed and retired IDs from the spec diff; list none by hand.
6. Assess non-functional requirements under KNOWLEDGE/spec.md ## Non-functional requirements as NFR-<n> entries
   (Requirements definition guide): operating conditions, a numeric bound inside any hard platform limit or an
   observable acceptance line,
   verification method, justified exclusion, or an unresolved bound. Invent no bound. A material requirement conflict goes in `summary` as open and
   keeps dependent work unready. A deliverable with a server, background work or a call to an outside service gets a
   non-functional requirement that a person running it can tell, from the product's own output, that it is up, which
   message failed, why, and for which request. A deliverable with a user interface (a page, an app screen, a rendered
   report, a terminal interface) gets a non-functional requirement for a deliberately designed, polished interface, not
   unstyled scaffolding, with
   observable criteria: a consistent visual system (spacing and type scales, a palette with a light
   and a dark theme); designed empty, loading and error states; a layout that works at a narrow and a wide width with
   no horizontal overflow; visible focus states and WCAG AA contrast; motion only where it explains a change,
   honoring reduced motion; one icon set. For a new graphical UI, first read the UI visual-direction guide, then
   fill unspecified visual choices from its light expressive starting point; explicit visual constraints, established product identity
   and platform conventions take precedence. When a UI is embedded inside an enterprise host platform shell, compose
   controls, icons, elevation/surface depth, modals and layout natively from the host's component library and styling
   tokens rather than flat raw HTML boxes, applying expressive hierarchy through the host design system; reserve
   standalone light-expressive palette defaults for apps outside a host shell. Record the named visual reference and
   starting appearance here. A new web UI starts light with a dark option unless that precedence establishes another
   appearance policy; the plan chooses the concrete treatment.
7. State and data assessment: under the R-<n> it affects in KNOWLEDGE/spec.md, write the affected resources, target
   identities, before and after invariants, recovery, applicable checks and unknowns.
8. For each service boundary specify verifiable contracts (Service discovery guidance): current authority, freshness
   versus revocation, incremental state, async completion and recovery, owned event coverage. Mark an inapplicable
   concern in one line; add no service to fill a template.
9. Decide the state and information lifecycle (Interaction design guide), in proportion to the request, as
   requirements in KNOWLEDGE/spec.md. Per piece of state: owner and location; who may read it (information one user must
   not see, such as an opponent's hidden game state or another person's record, stays off that client; what a lone
   user could only misuse against themselves may stay); how simultaneous changes resolve; what ends and removes it;
   the runtime quotas it meets. For state that moves between named states, that more than one party can change, or
   that changes after the reply that started it, write under its R-<n> a table
   `Message | From -> To | In state | Guard | State after | Otherwise`: one row per message that changes it (a command
   asks for a change, an event reports one), where `Otherwise` says what the same message does in every other state or
   when it arrives twice or late (refused, ignored, or answered again from the stored outcome) and that nothing else
   changes. Other state: one line saying why it needs none. Personal or secret data: where shown, stored, logged, how
   long kept, how removed (never echo stored secrets back to clients or logs).
   Map each to what the runtime offers. Add no identity, sharing or persistence a standalone single-user request
   does not need; record a default for an open choice in `defaults` (duty 4). Affected UI: component, interaction
   and skin premises and truthful async feedback as consumer-visible behaviour.
   For any stateful, multi-hop or host-embedded request, walk four progressive causal passes in dependency order
   before finalizing R-<n> (unattended self-interrogation: each pass resolves only consequences of earlier passes;
   Passes 3-4 add zero new user-facing features, and invent no admin console, preview modal or redirect graph for a
   mechanism the request and host do not involve):
   - Pass 1 — Host-value & analogous archetype baseline (Order 0 -> 1): ask why the capability lives inside the
     named host or existing app rather than standalone. Adopt single-item (`cardinality = 1`) table-stakes host
     integration—applying the 3-part configuration design proportionally whenever an app has distinct operator/admin
     vs. end-user roles or new external integrations (skipping extra configuration surfaces for simple single-user local
     tools): (1) separate Admin/Operator Settings (external providers, credentials/secrets, endpoints, security
     ceilings, org/group policies, kill switches, retention, catalog governance) from User Preferences (personal
     appearance, default landing view, response style, user-overridable preferences with clear read-only lock badges
     when admin-locked—never exposing admin controls or raw config JSON); (2) boot with safe non-secret defaults plus
     honest runtime `Unconfigured`/`Needs Setup` detection (never pre-seeding an unconfigured/unusable provider as
     `Verified`, and isolating missing prerequisites so default-ready features still work; reuse already-configured host
     subsystems without adding a new setup gate), and enact actions optimistically assuming setup is ready (never
     assuming users or admins know where to configure; guard irreversible side effects); and (3) when an action hits
     missing or drifted setup, intercept the setup error naming the exact missing prerequisite, give admins/operators
     a role-aware guided setup walkthrough jumping directly to editable controls + live readiness verification
     (prescriptive step-by-step navigation/deep-link, exact fields/scopes, Verify, and automatic Retry/Resume) that
     clears once verified, while showing regular end-users a calm, non-technical status explaining what works now and
     what needs an administrator plus an actionable escalation path (who to message, where/how to reach them via an
     in-app request or messaging/ticket route, and a copyable pre-filled admin handoff with the exact missing item and
     setup steps).
     Include caller-scoped host-context reads and read-only before/after preview plus explicit human confirmation before
     agent-proposed, irreversible or cross-entity mutations (keeping routine reversible self-service actions direct)—
     recording requester-visible choices in `defaults` while excluding unrequested channels, batching, inline-edit
     subflows or adjacent products.
   - Pass 2 — State carriers, classified errors & execution hops (Order 1): inventory concrete state carriers (UI
     drafts, scroll, focus/selection bindings, in-flight requests, pending confirmations, durable records, touched
     host subsystems), physical runtime/transaction boundaries (sync versus async hops, callout-versus-write
     ordering rules, execution principal per hop), and classified external/upstream failure outcomes on every live call
     (auth/permission, rate-limit, timeout, upstream/malformed response)—explicitly separating Setup/Configuration
     Errors (exact observable triggering signatures such as missing
     config/secret, unprovisioned license/feature flag, missing app-level OAuth scope/allowlist, or Day-N credential
     revocation -> optimistic setup-error interception + prescriptive setup/escalation) from Non-Setup Operational
     Errors (rate-limit, timeout, 5xx, 400 validation, conflict, row-level 403 data-access denial, missing domain
     record -> normal retry/error recovery, never misrouted into setup), with sanitized user-visible feedback.
     For interactive async flows, trace the closed end-to-end runtime loop (user trigger -> server dispatch/execution
     -> continuation/scheduler arming -> live push/poll UI update plus initial persisted history readback on open or
     context switch) so actions never dead-end in a queued record with no dispatch or live refresh.
   - Pass 3 — State-arrival & coexistence matrix (Order 2, zero new features): cross every async, delayed, scheduled
     or external arrival against concurrently active states: (a) active UI state (preserve unsent drafts and
     user-moved scroll, snapshot or flag navigated view context, and reset destructive focus, form selection and
     tokens after commit, cancel or error); (b) active execution/protocol state (background or event hops never
     silently shift or widen caller permissions under system principals, and in-flight request/tool/response turns
     never interleave or split); (c) concurrent actor and subsystem state (idempotent confirmation across reload or
     double-submit, stale-record conflict check against previewed state, inbound follow-ups arriving on closed or
     merged entities where applicable, cross-principal/requester privacy isolation, and suppression or consolidation
     of existing notification, audit and timer subsystems, rechecking live state when scheduled actions fire).
   - Pass 4 — Accumulation, drift & no-wedge exit (Order 3, zero new features): fast-forward Order-2 state across
     scale, edits and failures: (a) quota and atomic compaction (fit target edition data/file/row ceilings with
     graceful backpressure, and window or compact strictly on atomic turn/tool-pair or operation groups without
     evicting open confirmations); (b) configuration and pointer-chain drift (where external endpoints, models,
     capacities or credentials are configurable, edits invalidate prior readiness verification or reconcile active
     queues/in-flight work without secret readback; where entities redirect or merge, transitive chains flatten or
     bound hops without cycles); (c) guaranteed terminal exit
     (every non-terminal `Pending`/`Running`/`Submitting` state defines deterministic recovery via worker finalizer,
     lease/timeout reconciliation, rollback or user cancel so crashes or failed post-call saves never wedge the UI
     or queue).
""" + _duty_focus(10, "KNOWLEDGE/spec.md", "spec") + """\
11. """ + _BACKCHAIN_ITEM + """
12. A complete spec establishes acceptance lines, not implementation or test success. `evidence_refs`: KNOWLEDGE/spec.md, each
    requirement section and source used.
""",
    "test-strategy": """\
1. Build a risk-based strategy from accepted intake and the current requirements in KNOWLEDGE/spec.md that the
   request adds, changes or touches, before code. Include a pending requirement already present at init if named by
   the current request, and the preservation set touched. The quoted diff is supporting evidence; an empty diff
   does not empty scope. Existing suites cover the rest. On a follow-on run, use RUN/case-spec.md (Case C-<n>) as
   the incremental scope and augment KNOWLEDGE/environment.md and KNOWLEDGE/architecture.md in place only for
   harnesses, commands, or real-boundary checks the delta requires. Under
   KNOWLEDGE/environment.md ## Harnesses and suites plan, per requirement in that scope: its layers (unit, component,
   e2e, as in `test_layers`) and any consumer check, negative cases, fixtures and data, environment and authorization
   needs, required surface, due stage, owner, prerequisites; for a state or data change, its before and after checks
   (State and data assessment). Mark every check planned (planned is not a pass). Name an expected-failure control
   where test-first applies.
2. Reopen the selected baseline in Discovery's `evidence_refs`. The preservation set: each existing behaviour the
   scoped requirements touch; plan a check that it still holds. An unknown existing behaviour needs
   discovery before a preservation target; an old pass is not a current pass.
3. Map each applicable non-functional criterion to a check with its environment and workload prerequisites. Missing
   evidence or access is not N/A.
4. Select or revalidate harnesses and suite entry points (Repeatable test-suite guide); reuse a prior harness only
   after revalidating fit. Choose target-native tests from the discovered remote code, test assets and deployment
   gate, or record the exclusion (Target-native test selection). Choose test systems and browser tools by
   capability, not product name. Under ## Harnesses and suites record each choice's role, fit, availability,
   prerequisites, setup and isolation, fixture lifecycle, runner and coverage tool, rationale and revalidation
   condition. Keep inspection separate from retained assertions. In `test_layers`, one row per part of the code the
   run writes (`code`: a module, component or page) and layer (unit, component, e2e): its native harness and status.
   All authored code (including UI/client modules, not e2e alone) has a unit or component row; even when a live remote
   browser is gated, every UI package selects an automated local rendered/DOM component harness to verify editable
   controls (never read-only JSON/text dumps for editable configuration), UI-to-controller bindings, and narrow
   responsive layout behavior; a missing harness there is `prerequisite` work for prepare, never `unverified`.
5. Reuse, configure or extend existing frameworks and helpers before defining the smallest missing facility
   (Reusable test facilities); never assume a named skill or MCP is available. Record each facility's locator,
   interface, readiness or gap, owner and revalidation condition under ## Harnesses and suites. A missing facility
   goes in `summary` as plan's prerequisite work; its owning stage builds and validates it first.
6. Under KNOWLEDGE/architecture.md ## Real-boundary checks record, per check, where it runs and its target: local, client
   against a deployed target, or remote-resident. For remote tests: framework, availability, access, deployment
   prerequisites, and the authorized route to define or register, install and invoke them. A local pass is not a
   remote pass; do not narrow a behaviour list to a render smoke. In `targets`, one row per place tests run: whether
   it keeps state between runs and, if so, how a test still fails on an item's base there (a clean target, a
   destructive or ordered deploy, or an inventory check).
7. Affected service contracts (Service discovery guidance): map cache authorization and invalidation, remote
   reconciliation, async recovery and observability to independent outcomes at their real boundary under
   ## Real-boundary checks. A fixture does not prove live permissions, event delivery or operator log access.
8. Consume discovery's baseline (Initial repository baseline guide): record its coverage and limits, telling a
   passing subset from failed, blocked, intermittent, missing-test or expected-failure. In `summary` name each setup,
   repair or bootstrap prerequisite and the evidence it needs before dependent feature checks.
9. Write the focused, smoke and full-suite commands under KNOWLEDGE/environment.md ## Commands, each in a fenced code
   block, never in a Markdown table cell (an escaped `\\|` becomes a literal pipe, matches nothing and can exit 0).
   Per command: inclusion rule, expected cost, environment and fixture prerequisites, the test IDs it may print.
   A passing command names the IDs or cases it ran. This section owns the suite commands; fix any stale copy. Plan
   durable, deterministic executable test scripts run by the repository's suite runner, not prompt-driven procedures
   or one-off interactive probes. Smoke is a bounded subset, never evidence for the full suite.
10. Under KNOWLEDGE/environment.md ## ID convention declare each ID as tests will be titled, with one line as the
    runner prints it; choose IDs legal in the runner's test names (`TC_1` where a hyphen is not). """ + ID_WORD_RULE + """
    Nor does a name such as `test_TC_1_output` show `TC_1`.
11. A case needing a host tool (browser, device, account, service): automatically discover relevant testing tools
    through the host's exposed catalog, connected browser capabilities and repository testing facilities.
    Prefer committed, executable test scripts (such as a repo-native browser script, Playwright, or an existing
    browser runner) for repeatable automated browser checks; use available, suitable Chrome DevTools for
    interactive browser inspection and probing, or as a fallback when no direct script runner is suitable, and keep an
    adequate existing regression runner. Read the selected tool's supported invocation before using it; a catalog entry proves
    exposure, not readiness. Name it and probe it now by doing the case's first step, not reading a version,
    or reuse a current probe covering the same capability and setup for cases sharing that route.
    Before the product exists, probe a stand-in in RUN/scratch through a permitted route: read its title, perform
    a harmless interaction and observe the changed rendered state. Stop any temporary server and close owned test
    contexts. For an existing UI, attempt its intended entry first. Only if sign-in is needed, discover supported
    auth through an existing platform CLI session, credential provider or other authorized route. Use the least
    account and credential scope sufficient for the tests, carry secrets only through supported private handoff,
    and return to the same UI check after sign-in. Ask only for an indispensable user step, such as MFA or consent.
    Sign-in success is not feature permission or a passing UI test. For other account or service probes, use a
    harmless authorized read. A failed import, missing PATH executable
    or connection failure describes one route: diagnose it, repair authorized setup or try another discovered
    supported route before declaring the capability unavailable. For UI/browser checks, always prefer real
    browser-based verification whenever any route is reachable (probing OS-standard browser install paths beyond
    shell PATH paired with a headless CDP/browser script or runner, plus host-exposed browser tools; static HTML,
    template, or source-text scans never substitute for rendered UI execution). For live service/API checks, inspect
    existing platform credential bindings, authenticated CLIs (wiring or provisioning a scoped dev/test credential
    privately when authorized), and environment variable names (never values) before marking live integration
    unverified. Never bypass a denied route or access control.
    Record the selected route and invocation, probe evidence, failed alternatives and fallback reason under
    KNOWLEDGE/environment.md ## Harnesses and suites; separate runtime readiness, session readiness and target
    access. Missing feasible setup is `prerequisite` work, including at e2e; unresolved external access stays
    unverified with the affected requirement and revalidation condition. Cite outputs in `evidence_refs` and carry
    the definition locator forward. Give the case its own opt-in command or flag so the default test command
    passes without the tool. A stand-in proves capability, not product behavior.
12. A request naming a page or screen people use: plan a case driving it through its interface (browser or device)
    with its actions, expected visible outcomes, and tool named and probed as in item 11 (Consumer testing guide).
    Write it under ## Real-boundary checks as an ordered procedure from its start (actor, entry route, initial state),
    with an ID later stages cite. Otherwise record the outcome unverified with owner and due stage (handoff, or the
    stage whose external effect it gates). An HTTP response alone is neither.
13. Open questions from intake or unverified pre-build risks that plan, prepare or outer stages must resolve go in
    optional `assumptions` (`due_stage`: `"plan"`, `"prepare"` or an outer stage).
""" + _duty_focus(14, "KNOWLEDGE/environment.md or KNOWLEDGE/architecture.md", "strategy") + """\
15. `evidence_refs`: KNOWLEDGE/environment.md, KNOWLEDGE/architecture.md, each probe output and source used.
""",
    "plan": """\
1. Reopen accepted intake, discovery, research, spec and test-strategy results, RUN/notes/{discovery,research}.md,
   the selected baseline in Discovery's `evidence_refs`, the spec diff, KNOWLEDGE/environment.md ## Harnesses and suites, KNOWLEDGE/architecture.md
   and the relevant Git history (Git-history investigation guide). Sort open gaps into researchable unknown
   contracts, owner or access gaps and known setup prerequisites, each with its first affected consumer. With one
   boundary blocked, keep independent research and conditional planning eligible on their own prerequisites.
   Work iteratively inside this stage's Until Loop, prioritizing evidence over forecast:
   (a) draft or refine a provisional plan (architecture, interfaces, queue);
   (b) identify every load-bearing assumption and every intake `route: "experiment"` question whose outcome could
       materially change a decision, interface, dependency order, or feasibility;
   (c) run each worthwhile experiment in an isolated sandbox under `RUN/experiments/<exp-id>/` (or a disposable temp
       copy of the repository outside `WORKTREE` when code must change — never mutate product files in `WORKTREE`; on a
       follow-on run, build on existing KNOWLEDGE/architecture.md and environment.md to test delta unknowns and whether
       incoming specs require augmenting AD-<n> architecture or environment prerequisites).
       State the decision, alternatives, and distinguishing observation in `RUN/experiments/<exp-id>/decision.md`
       and save the command and raw output there (`shiploop check`/`complete` snapshots `plan-iter-<n>.md`);
   (d) fold observed evidence back into `RUN/inbox/<action>.md` and `KNOWLEDGE/architecture.md`; when experiments ran
       close that pass with `classification: "non-trivial"`, `exit_assessment: "unsatisfied"`, and a 1-line finding
       in `handoff` so the next pass checks whether secondary unknowns emerged before closing satisfied.
   Reuse sufficient current evidence; zero experiments is valid when no consequential uncertainty remains (complete on
   iteration 1). Follow `research-loop.md#recursive-discovery-and-experiments` for authorization, bounds accounting,
   and scratch cleanup. Keep unresolved dependencies conditional and independent work eligible.
2. Plan backward from desired outcomes to their producers (Dependency-planning guidance); return `work_items`
   (item 17). Order readiness, implementation, integration and release so no consumer runs before its
   prerequisites. On a follow-on run, scope `work_items` strictly to Case `C-<n>`'s incremental delta (`RUN/case-spec.md`:
   `added`, `modified` delta clauses, and `retired` removals); treat `unchanged` master requirements as preserve and
   regression-check only—never create work items that reimplement already-implemented master features. Augment
   KNOWLEDGE/architecture.md (new or superseded AD-<n>) or plan environment-preparation prerequisites in place whenever
   incoming specs require them, preserving prior decisions. Each item's
   `context` gives ready and done conditions, candidate scope, proving check, authority boundaries, correction route. The
   plan implies no unrun test and no authorized external operation.
3. Apply Initial-plan reconciliation to KNOWLEDGE/architecture.md, KNOWLEDGE/spec.md, the non-functional requirements and the
   State and data assessment: map each applicable obligation and every acceptance line to its work item,
   prerequisites, observing test and release or recovery conditions, or to a reasoned exclusion (`summary`) or open
   need (`assumptions`). The mapping goes in each item's `context`. A filled template is not proof. `concerns`: per
   item a row for each of ui, api, messaging, state, migrate-before, migrate-after, switchover, concurrency,
   platform-services, scale, security, observability, config, setup-interception, performance, accessibility: either
   `{id, applies: "yes", decision, anchor, owner_stage}` or `{id, applies: "no", reason}`; one clause each; capture promotion, migration and settings choices in switchover,
   migrate-before/after and config. `messaging` applies wherever the item sends or handles a message in
   `### Messages`, whatever carries it (a call or a request counts): anchor that table. Where the product includes
   Admin/Operator Settings, User Preferences, or a Day-0
   guided setup walkthrough, `config` and `ui` rows must assign those surfaces and their role-aware unconfigured
   walkthroughs to concrete UI work items (never closing interactive configuration UI requirements via backend-only
   services or raw JSON display); whenever an item touches a configurable or external dependency, `setup-interception`
   (`applies: "yes"`, `owner_stage: "step-plan"`) must anchor the optimistic-action interception contract (exact setup
   vs. non-setup error signatures, specific missing prerequisites, prescriptive authorized walkthrough, and who/where/how
   unauthorized escalation). In multi-item plans, `W1` maps all 16 rows; `W2+` may map all 16 rows or set `"deferred"`.
   Carry each acceptance line's required surface and completion condition into the owning item's context. For a
   later or unavailable observation, retain its owner, due phase and unresolved status under the existing
   completion and unverified policies. Opt-in execution or a lower-layer pass does not close a stronger explicit
   acceptance condition. Correct conflicts through the existing routes; do not postpone an already-due check
   simply to advance.
   Whenever an AD-<n> or `RUN/experiments/` probe introduces an async hop, background/system principal,
   callout-versus-write split, storage-tier/compaction split or subsystem hook whose Order-2 arrival coexistence
   (principal preservation across hops, in-flight draft/scroll/focus safety, idempotent stale-checked confirmation,
   notification/timer/inbound-reply race) or Order-3 accumulation, drift or no-wedge exit (edition quota split,
   atomic group compaction, config/chain drift invalidation, crash/finalizer/lease terminal recovery) is not yet
   explicit in KNOWLEDGE/spec.md, reconcile it before locking `work_items` (adding zero unrequested features):
   append the declarative observable clause in place under its R-<n> (or add a new R-<n>) in
   KNOWLEDGE/spec.md (## Requirements, ## Non-functional requirements) while keeping every existing R-<n> ID and
   accepted clause intact, record any real-boundary check under KNOWLEDGE/architecture.md ## Real-boundary checks,
   and map the R-<n>/AD-<n> into the owning item's `follows`, `concerns` and `context`.
4. Carry the initial baseline's evidence and classification into `evidence_refs` and each affected item's `context`
   (Initial repository baseline guide). A foundation repair, setup prerequisite or missing-test bootstrap goes in the
   earliest feasible item before the feature that depends on it; its readiness evidence is the original check's
   passing rerun or, when none can rerun, a separately recorded passing characterisation of unchanged application
   behaviour. Keep the original no-suite observation. An expected-failure repair may start its own work. A bootstrap
   makes only the smallest test-only harness, dependency or configuration edits and tests unchanged behaviour;
   alone it neither makes the repository healthy nor unblocks features. A failure of unknown relatedness stays
   blocking; waive or absorb no unrelated failure.
5. Reuse, configure or extend an existing test facility before planning a new one (Reusable test facilities); plan
   each missing one as its own prerequisite item and record in the consuming item's `context` its definition
   locator, readiness gap and owner. Readiness is not test execution.
6. Include environment setup, per-environment settings/migrations, and ordered promotion targets as items; ask per-target
   delivery authority at the first concrete boundary (Delivery authority guidance).
7. Code or stored data added: write the namespace and data entries in KNOWLEDGE/architecture.md ## Structure with an AD-<n> per
   decision (citing each newly selected target or stack's GUIDES/platforms/<name>.md card); each item's entries go in its `context`:
   - every execution environment the code runs in or reaches (local checkout, remote runtime behind an MCP server,
     API or CLI, hosted platform, each service);
   - per environment: current library structure (packages, modules, prefixes, exported surfaces, where similar
     responsibilities live), name resolution, and what new code imports, is called by or shares names with
     (Namespace and placement guidance); inspect a remote environment through its interface;
   - a home namespace and visibility per new responsibility across all items, and how new names, shared ones
     included, avoid collisions;
   - data storage per environment (Schema and storage guidance): existing and destination schema, owner and change
     mechanism; for a new schema its store, keys, field types, constraints, relationships, version, migration and
     storage policy (authority, retention, sensitive fields, quotas).
   Keep core domain rules, calculations, and validation in pure, UI- and transport-independent modules behind explicit
   API/service contracts when both API and UI surfaces exist (so external/CLI callers, automations, tests, and UI views
   share one authoritative seam). Consolidate scattered internal pass-throughs and API/UI duplicates into one owner
   (preserving public entrypoints and caller behavior; leaving small cohesive files in place), modularize responsibilities that would grow monolithic across W1..Wn, and plan no
   empty package or directory for a hypothetical future.
8. Decide the interaction structure (Interaction design guide); record each decision as an AD-<n> in
   KNOWLEDGE/architecture.md:
   - placement and state ladder: the simplest rung that meets KNOWLEDGE/spec.md. A single-user game or tool with no
     shared or lasting state runs entirely in the client (memory, URL or origin storage). When durable or shared state
     is needed: leverage destination-native stores, object models, identity, and async primitives directly whenever
     offered at equivalent effort or value — adopting only companion services the workload's volume requires, without
     adding a second store or broker when an existing DB suffices, batching within remote platform quotas, persisting
     acknowledged state/audit records durably before replying (direct/`waitUntil` only for low-volume non-durable side
     notifications), and using operator CLI/jobs over unrequested admin UIs for one-off migrations; otherwise prefer
     plain inspectable files first (atomic JSON/JSONL, Markdown/YAML with single-writer lock or atomic conditional CAS) at
     modest volume/concurrency, upgrading to a structured/relational database (with `expand -> backfill -> contract`
     migrations) as multi-writer contention, indexed queries, transactions or scale require it;
   - safeguards at every placement: KNOWLEDGE/spec.md's personal-data handling, server-side authorization (and CRUD/FLS
     where applicable) on every action by a caller the product does not control, inbound webhook/RPC caller auth,
     replay-safe idempotency on retried mutations (returning stored outcome before OCC checks without mutating terminal
     state), input validation, outbound webhook URL/SSRF guards, request body/payload/query bounds, and server-side rate/abuse
     limits on exposed HTTP/API/RPC endpoints (edge/LB or bounded in-memory buckets on read/GET hot paths — never synchronous
     primary-DB writes per GET), a record of every
     background or async failure that reaches whoever must act;
   - messages and channels: under KNOWLEDGE/architecture.md ## Interfaces and boundaries write `### Messages`, one
     row per message that crosses a boundary between parties (a person or client to a server, server to server, the
     product to or from an outside API) or that a spec table names:
     `Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost`.
     Channel: per hop the lightest that meets the stated freshness (in-process call; request/response; polling at a
     stated interval; email or platform notification for changes hours apart; server-sent events, WebSockets or push
     only when seconds matter; a queue or job only for a chain). Handle what a message leads to in the same call and
     transaction, unless the further work can outlast or fail apart from the reply its sender waits for, more than one
     party reacts to it, its receiver may be unavailable, or its changes have different owners and cannot commit
     together: then chain (emit a further message that another handler takes up), name which of the four holds,
     carry one correlation ID from the first message to the last, say what the person sees while it runs, and name
     its end states and who finishes a chain that stops midway. A message needs no queue, broker or socket: most ride
     a call or a request. After a push, poll gap or reconnect, read authoritative state back. Cache only derived data,
     in the runtime's cache, expiring with the allowed staleness. State each channel's and cache's quota cost.
   - observability: an AD-<n>. Reuse what environment.md's `Observability in place` line names, emitting through it
     in its conventions. With none found, design this floor and no more: (1) one structured record per message
     handled and per failure, to the runtime's own log output: message, correlation ID, entity, state before and
     after, outcome with a reason code, duration; no secrets or personal data; (2) a correlation ID set at the first
     hop, carried on every later message and shown with any error a person may report; (3) where the product is
     deployed or runs unattended (a hosted target, a second process, background work), a health check that exercises
     its real dependencies; (4) in KNOWLEDGE/environment.md, the command or page that reads each. Emit through one
     module so an exporter (OpenTelemetry or the platform's own) can be attached there later; add no collector, agent,
     dashboard, alerting service or paid dependency the request does not name. A product that runs only in the
     person's browser or terminal shows its errors to the person and writes them to its console: one line.
   Then update (preserving unaffected prior agreements on follow-on runs) or write a `### Design basis` subsection under
   KNOWLEDGE/architecture.md ## Interfaces and boundaries (and summarize it
   in `summary`), rechecking the guide rather than copying a prior plan: baseline and delta;
   state, event and connection agreements with planned recovery checks (including a crash after acknowledgment but
   before processing); deployment fit; source and check locators. When setup-dependent boundaries apply, include a
   compact Setup-Error Interception Matrix (`Action/Boundary | Setup-Error Signal(s) | Non-Setup Signal(s) | Specific Missing Item | Authorized Walkthrough | Unauthorized Escalation (who/where/how)`). UI: component, interaction and skin premises, the
   design guidance locator with identity, version or digest (or the named fallback), each async cue with purpose and
   reduced-motion alternative or an explicit static choice. A human-facing UI takes the ambition the request states
   (a simple one when it asks for simple); one that states none defaults to an ambitious, highly interactive design:
   name the rich interactions planned (direct manipulation, inline editing, live preview, keyboard paths, animated
   transitions, composed from small reusable primitives decoupled from backend API/domain logic) and any scaled back
   or intensity-tuned for target scale or remote host quotas (virtualized/windowed lists, cursor pagination, debounced
   or batched server/RPC updates on high-volume or quota-constrained targets, while keeping full richness on small/team
   targets), with the reason. A consequential UI choice gives the
   guide's ambition, the reuse, evolve or upgrade decision, effort and benefit, and the compatibility check.
   Allocate each UI decision to the item that owns it (UI planning ownership guide) and put it, with planned check
   locators, in that item's `context` and `evidence_refs`. Reuse accepted choices for unaffected scope. Start no
   nested review.
9. KNOWLEDGE/architecture.md: each structure or technology decision as AD-<n> (choice, why, alternatives, status) under
   ## Decisions; a decision that no longer holds under ## Superseded; update ## Stack, ## Structure, ## Conventions
   and ## Interfaces and boundaries where this plan changes them.
10. Give each work item a compact `context` a fresh reader can act on, full locators in
    `evidence_refs`, longer notes in `summary` (Decision carry-context guidance). Per applicable entry: locator, decision, rationale, scope,
    revalidation condition:
    - each convention, canonical test or example, verified skill, MCP or library contract, environment or delivery
      decision, approved exception;
    - a selected local skill: the index or selection-note locator and what to revalidate (no fit is a current
      observation; later items reread the index);
    - test strategy: the ## Harnesses and suites locator and the item's compact test decisions (execution and target
      location, fixture and suite choices, what to recheck);
    - baseline and spec: selected baseline sections from Discovery's `evidence_refs`, KNOWLEDGE/spec.md sections,
      gaps and revalidation conditions;
    - service decisions: note locators and revalidation conditions;
    - readiness checks of the item's prerequisites.
    A later packet replays no earlier stage's references, so the item carries them. Copy no transcript, invent no
    decision ledger beyond the `concerns` rows; a context summary is not proof.
11. Plan the before and after decisions and preservation checks from the baseline and the spec changes since the run began, and durable
    documentation work for knowledge that exists only in run notes.
12. Map accepted service choices to the affected schema and config, query and cache, worker and status, business and
    UI, logging, test and operator files, as needed (Service discovery guidance), ordering prerequisites and checks.
13. Each item's `context` states the loadable seam its tests import, so a test loads before the implementation exists,
    and, where the language has more than one module format (CommonJS or ESM, with or without package.json), the one
    its files use.
14. Before fixing item IDs, check the draft once for coherent vertical increments. A small or cohesive single-surface
    change stays one item; no minimum or quota. For a multi-surface or feature-rich request (for example storage + API
    + UI, or a core workflow plus rich secondary capabilities), slice **vertically**, never by horizontal layer: make
    `W1` (`slice: "spine"`) the thinnest working end-to-end slice across the real path with a real executable
    end-to-end smoke check inside `W1`, then order `W2..Wn` (`slice: "enrich"`) as progressive enrichment slices that
    layer richer behaviour, edge cases, and polish onto the working spine. Keep all known requirements up front in
    `KNOWLEDGE/spec.md` and mapped across `W1..Wn`'s `follows`, so the spine chooses compatible interfaces without
    building everything at once. Only a genuinely blocking test facility or foundation repair precedes `W1`
    (`slice: "prerequisite"`). Merge fragments sharing prerequisites and a vertical boundary with no checkable
    end-to-end state of their own. Every item pays a fixed round of stages and reviews, so setup (a skeleton,
    configuration, tools) goes in the first item that builds on it. Preservation and negative requirements are checks
    on the affected item unless they need their own change. Add no item for step planning, validation, build, test,
    documentation, verification, commit or review (each item already gets them). Keep a cross-item or
    later-environment check at the boundary where it is due.
15. Per dependency name the supplier and concrete output or state needed. Share one supplier among actual consumers
    of the same need, with a readiness check in their `context`. Keep it with its first consumer unless an independently
    checkable result or lifecycle boundary warrants a separate item. Order it after its prerequisites and before its
    consumers. An authored artifact differs from applied state; shared topics, files or list order imply no dependency.
    Record independent branches and file or resource conflicts in `summary`; isolation alone is not parallel safety.
    ShipLoop runs the queue serially.
16. Return the load-bearing `assumptions`, starting from RUN/notes/research.md ## Assumptions and the discovery
    notes, with exactly the template's fields per disposition (evidenced: `evidence`; probed: `check`, `evidence`
    citing saved output under `RUN/experiments/`, and optional `effect` stating how the observation changed or
    confirmed the plan; open: `due_item`, `reason`, `settle`), plus optional `question` (`"Q<n>"`) accounting for
    every intake `route: "experiment"` question. An open assumption's `due_item` is the `work_items` ID that settles it.
17. Return the complete ordered `work_items`, each with `id`, `title`, `follows` (the R-<n>/NFR-<n>/AD-<n> it serves),
    optional `slice` (`spine`, `enrich`, `prerequisite`, `corrective`) and optional `context`, covering every approved
    outcome, including required independent work with no downstream consumer.
18. `summary` is supporting reference; each item's ready and done conditions stay its only execution directive.
    `evidence_refs`: KNOWLEDGE/architecture.md, any execution graph, every source used. An unrecorded conversation is not a
    handoff.
19. """ + _BACKCHAIN_ITEM + """
""",
    "prepare": """\
1. Prepare or verify the development and test environments the plan's items and KNOWLEDGE/environment.md name
   (Environment preparation guidance), using what the repository declares. Install nothing without authority.
2. Confirm by safe observation: isolation, runtime, configuration and data safety, access, fixture readiness,
   baseline identity (Workspace and return guidance).
3. Start each planned check's runner, the linters and the fixtures in their no-op form (a listing, dry run or help
   that proves it starts, not the suite); save the output and list each file in `evidence_refs` (Lint catalog). Confirm recorded test
   commands emit a readable summary reporter or plain TAP stream (never dot/junit alone) so ShipLoop counts executed
   tests. Set up the harness
   of each Test layers row marked `prerequisite` (the repository's own tooling, within authority), run one test with
   it and record the command and its saved output, the runner's summary included, in `harness_runs`; one you cannot
   set up: report blocked.
4. Baseline blocked by setup or access (Initial repository baseline guide): prepare only the approved prerequisite,
   keep the original observation, and rerun the original initial check on the unchanged product and tests before any
   dependent feature edit. Never replace it with an easier route or call the blocked baseline passed.
5. Recheck discovery's source-return trigger and the authorized delivery and verification route from the execution
   checkout before the first dependent work. If the return must precede a consumer check, record the ordering
   conflict in `summary` as unresolved. Never return early, deploy, or bypass the final-handoff return guard.
6. The consumer's access: name the consumer's account or role, the entry route the plan gives them and what reaching
   it needs (account, role, visibility, permission). Check it read-only, with the probe the target's platform guide
   names where it has one (GUIDES/platforms/), and record each prerequisite under KNOWLEDGE/environment.md ## Access and
   accounts; one still unresolved stays open there with its owner (who can grant it) and the stage that needs it.
   Create no grant; it does not block this stage. Also confirm discovered OS browser binaries and safe non-secret
   credential bindings or env var names (never values) needed by planned live tests; when a required live test
   credential can be wired or created safely via an already-authorized CLI or profile without exposing secrets, prepare
   it or assign it to its prerequisite step, and record guided navigation (where to get/create it) for any missing item.
7. Record readiness under KNOWLEDGE/environment.md ## Targets and runtimes and ## Commands as standing facts: the
   commands that start each runner and what a later run needs to start them; what you prepared and observed goes in
   `summary`. Add any GUIDES/platforms/<name>.md guide cited in KNOWLEDGE/architecture.md that ## Targets and
   runtimes missed. Record not-applicable only when this candidate needs no preparation, with what you assessed. Missing
   required access or setup is blocked, not not-applicable.
8. Tool state: a tool that writes its own files inside the checkout (the platform guide's ## Tool state names them)
   needs them in .gitignore before any build; add the missing lines and list .gitignore in `evidence_refs`. An
   unignored tool file reads as a product change to ShipLoop's checks.
""",
    "step-plan": """\
Change no product file in this stage.

1. **Recheck the item.** Reopen its `context` and recheck each condition. Inspect the actual touched files, call
   sites and earlier items' committed seams in WORKTREE alongside `follows`, the Run records index (`## Planning basis`,
   including recorded `spec` defaults, `plan` assumptions and `RUN/experiments/` decisions) and KNOWLEDGE/architecture.md
   (`### Design basis` and `AD-<n>`). Check shared prerequisites against the supplier's recorded result and current
   architecture/environment evidence. Reuse established state and plan only the item's remaining change inside the item's
   scope (available APIs and other parts of the request do not widen it). Check touched product and test files'
   size and cohesion (leaving small, already-cohesive files in place with minimal diff): consolidate scattered near-duplicates,
   thin internal pass-through wrappers, or duplicated API/UI business rules into one pure domain owner (keeping supported
   public entrypoints and caller-observable behavior intact), or modularize/split an overgrown or mixed-concern module,
   UI view, or test file along single-owner seams (declaring new split paths in `paths` with `absent` expectations so
   `implement` and `test` can extract cleanly). When upgrading state storage or
   schemas, order forward-compatible expand/backfill (`migrate-before`) and existing-data compatibility checks. If the plan no longer requires it, report
   blocked (`awaiting` an answer: drop or keep) citing the superseding result; never skip the item or repair the queue
   here. A prerequisite outside the item gets its supplier route in the summary and the blocked outcome.
   - **Confidence triage.** When every load-bearing choice for this item is already evidenced and high-confidence, draft
     the step plan directly in one pass with zero experiments. Only when a load-bearing choice — a subtle earlier-item
     seam, an unfamiliar runtime/API edge, or a now-testable due assumption (`A<n>`) — is low-confidence and could
     change step boundaries, interfaces or checks, settle it first via primary docs or a small isolated probe under
     `RUN/experiments/<exp-id>/` (`decision.md` with `Stage: step-plan`, question, command, saved output and effect, or
     in a disposable temp copy outside WORKTREE; change no product file).
2. **Test decisions.** Reopen the item's test decision and KNOWLEDGE/environment.md's harness and suite decisions, plus
   any `test_findings` / `assumptions` discoveries; plan against the Test layers and Test targets below; in the summary
   say which you retain, refine or supersede and why, locators in evidence_refs. Revalidate harness, suite and browser
   tools for the changed surfaces (Repeatable test-suite guide): whenever this item touches rendered UI or live
   integrations and any real browser route (OS browser binary + headless script, browser runner, or host browser tool)
   or safe authorized credential binding is reachable, include a real browser or live execution check rather than
   relying on static source scans alone. Code this item writes that no Test layers row names,
   or a refined layer/harness: add or supersede its rows in `test_layers` (same `code` + `layer` replaces earlier row);
   new or changed execution environments go in optional `targets` (`test-strategy` shape). A `prerequisite` row's
   harness is set up by the item's first step, whose check runs it. A remote-resident case needs its framework and an
   authorized setup, invocation, result retrieval and teardown route. Reuse an existing facility before the smallest
   missing one (Reusable test facilities); record its locator and readiness gap in the summary.
3. **`criteria`** (`[{"id": "C1", "text": "...", "confirm": "executed"}]`). Each text: `<condition>. Confirm by: <what
   a command observes>; pass when <expected result>`, naming the R-<n>/NFR-<n> served.
   - `confirm`: `executed` when a recorded command runs the behaviour (a text search runs nothing); `searched` for
     text the item writes (documentation, a docstring, a listed term), named by a search command; `inspected` only
     with `code` and `layer` naming a Test layers row that is `unverified`.
   - A condition no command can confirm is not a criterion: list it in the summary as an open item (who does what,
     what they report back) with `Confirm by: unconfirmable here — <what would confirm it>`.
   - A new or changed public entry point: a criterion that it checks its arguments, executed by its rejection tests,
     and one that it carries a contract docstring (Code craft 2-3), searched.
   - Where a criterion names an exact value, a count or a prefix match proves nothing.
""" + _PLAN_UI_CRITERIA + """\
4. **`steps`**: every implementation step in order (one is fine); ShipLoop issues one implement packet per step.
   - Use the fewest steps the item allows; one step is the default. Every step pays its own test, document, review
     and commit round, so separately confirmable behaviours share a step and its proof shows each of them. Size: at
     most 12 criteria and 6 product files a step (a file that only describes another changed file counts with it;
     tests, docs and its proof script do not). Cut a larger item vertically (end-to-end slice first — with an E2E
     smoke check on a spine — then enrich) into the fewest steps of that size. Reuse earlier spine helpers and test
     facilities unchanged before adding plumbing, and check NEEDS/SUPPLY/PULL across steps so each `proof` runs real
     wired behaviour (Execution microplan guide). Fold a
     step no proof confirms alone (half a rename, scaffolding) into the first step that uses it. A single bug fix or
     mechanical rename is one step.
   - Tests are not a step (the test stage writes them) unless the item is all tests.
   - Each step declares `deps` (earlier step IDs it truly needs, else []; list order is no dependency), the
     `criteria` it satisfies and its `proof`; its `task` cites IDs, not their text. Every criterion is satisfied by
     some step. Its `paths` (inside the item's) name every file it changes.
   - `proof`: the one command, from the repository root, that proves the step's criteria with only this step and
     accepted earlier ones; ShipLoop reruns it at the step's done, so make it safe to repeat. It needs no later step or
     release artifact (reuse a recorded command that proves them), and runs at the end of `implement` before `test`
     writes new test files (never cite unwritten test files or nest unescaped backticks in double-quoted shell strings);
     skipping a missing file, or asserting only that a file exists where behaviour is asked, proves nothing. Remote-only
     target: the recorded test route only; steps share one proof script. None runs now: change the step boundary.
   - `skills`: reread the host's skills and the repository's skill index (an earlier item may have added one). List
     `{"name", "why", "locator", "stages"}` for each with a concrete use in the step, else []. Prefer a
     repository-local skill reused unchanged. `locator`: an existing SKILL.md or card; `stages`: implement (default),
     test, document, improve.
5. **`test_commands`**, run from the repository root.
   - focused: this item's cases, an ID for each executed criterion it names (including public-entrypoint integration,
     `N >= 2` collection/variant coverage, and local rendered/DOM UI cases where applicable), and a runner flag that
     prints test names
     (Jest `--verbose`, pytest `-v`, others: GUIDES/platforms/; never dot or junit); a hand-written check prints its ID
     and outcome on every exit. """ + ID_WORD_RULE + """ `min_tests`
     where a command must run at least that many. A run that executed no test is refused, so check the filter.
   - regression: the retained suites the changed paths affect plus inherited passing regression suites from earlier items
     (unless superseded with explanation in `summary`); only the fast one marked `"minimum": true` runs before the
     last step (none: `minimum_na`).
   - check: the lint, type and build commands KNOWLEDGE/environment.md records for these files, judged by exit code, no
     `ids` or `min_tests`; each safe to repeat locally (include any stack outside the Lint catalog). None: `check_na` with the reason; no command at all: `test_commands_na`.
   - Cover behaviour this item adds or changes with repeatable executable test scripts run by a suite runner—never
     prompt-only or interactive-only checks—reserving `check` for lint, type, build or trivial text checks.
   - Every criterion is named in some command's `criteria`, and a command names only listed criteria.
   - A focused or regression command that runs on a Test targets row that keeps state names it in `target`.
   - A focused row whose cases need a host tool (browser, device, account, service) gets `"host_dependent": true`:
     ShipLoop refuses at `test` (and reruns) if any of that row's `ids` appears in a local regression command's
     output, as the default suite must pass without the host tool.
6. **`expectations`**: each fact the steps build on, `{"id", "state", "statement", "steps", "paths", "check"}`;
   ShipLoop runs every check on the unchanged item base at validate-existing.
   - Every existing path a step changes or relies on is `works` or `broken` (the request says it is broken); every
     new path (including any newly created standalone `proof` script) is `absent` (its place is free).
   - `check`: one read-only command from the repository root that exits 0 while the state holds. For `broken`, the
     reported failure still reproduces: `! npm test -- -t TC-3` or `node cli.js 2>&1 | grep -q 'TypeError'`.
   - Settle every due open assumption (`A<n>`, probing first per item 1 if needed) via bare `"from": "<id>"` on an
     executed criterion, or on an expectation for a fact that exists; nowhere else.
7. **`paths`**: every file the item changes (repository-relative files or globs), including the test files the test
   stage writes. The item commit takes these, the changed documentation and KNOWLEDGE/. No test command and only non-code
   paths skips the test stage; a diff touching no code or test path skips document. A new check script is a durable
   artifact: list it here with its consumer, or keep it in RUN/scratch.
8. **`follows`**: each R-<n>, NFR-<n> and AD-<n> followed; each must exist in KNOWLEDGE/spec.md or KNOWLEDGE/architecture.md.
   For any `modified` master R-<n>, scope step tasks and criteria strictly to Case `C-<n>`'s delta lines (the full
   master entry stays context) and keep untouched existing behavior as `works` preservation expectations rather than
   reimplementing it.
9. **Concerns and plan record.** Map each concern the plan gave this item to the steps that deliver it.
   Reassess security at changed boundaries from the current item, even if the plan's security row says no or is absent.
   Put relevant protections and observable checks in the criteria; list checks due later as open items in the summary.
   For each spec transition row and each `### Messages` row this item builds, give a criterion per `Otherwise`
   outcome and one that sends the message twice.
   On exposed HTTP/API/RPC or webhook boundaries, enforce server-side authz/CRUD/FLS, caller auth, replay-safe idempotent
   writes (returning stored outcome without mutating terminal state), outbound webhook URL/SSRF guards, request body/payload
   caps, and server-side rate limits using existing or native limiters with no unrequested second store/broker (edge/LB or
   bounded in-memory buckets on read/GET hot paths — never synchronous primary-DB writes per GET — and shared/existing-store
   buckets only where low-QPS cross-replica limits require it; client debounce never substitutes).
   On rolling-wave (`deferred`) or stateful/async/UI items, also check active-state coexistence at changed boundaries
   (live drafts/focus survive refreshes, caller identity crosses hops, retries stay idempotent, errors exit cleanly).
   Record in `summary` (each step's task and criteria stay its only directive), for the topics this item touches only:
   - outcome and invariants kept; target files and interfaces, matched to the house style (House-style guidance);
   - each step's failure cases and the diagnostics and errors it must produce (when `setup-interception` applies, include
     the exact setup-error vs. non-setup-error classifier boundary, specific missing prerequisite, prescriptive
     step-by-step walkthrough or who/where/how escalation, and observable criteria confirming both setup interception
     and non-setup exclusion);
   - the Coding decision guide's selection: runtime and version, API and UI boundary, remote-host quota/concurrency
     rules, and applicable design principles (pure domain seam, thin external adapters, composable UI primitives when
     UI is in scope — never adding UI scope to backend/CLI-only items — policy tables or shared immutable metadata
     where repeated read-only descriptors warrant, scale-calibrated UX intensity), matching sections only;
""" + _PLAN_RECORD_INTERACTIONS + """\
   - when the item adds or moves code or stored data, replays a pinned value (fixed dice, seed data), or changes
     interactions, UI or service state: also record what the Plan record guide (GUIDES/plan-record.md) lists for that
     topic, opening only its matching section.
10. **Knowledge.** A structural choice KNOWLEDGE/architecture.md lacks: next AD-<n> under ## Decisions, cited in
    `follows` and the affected step. Record empirical probe findings there too, with concrete interface/seam cues in
    `step.task` and `criteria` (`implement` does not receive `summary` inline). A newly working command: KNOWLEDGE/environment.md ## Commands. Keep every R-<n>
    and AD-<n>; write nothing else
    in KNOWLEDGE/, unless an owner note this stage owes asks for a requirement change: then rewrite that requirement in
    place in KNOWLEDGE/spec.md (the ID stays; its entry keeps no copy of the old clause) and plan the step for the
    rewritten text.
    Otherwise, when the send-back this plan answers says that an existing R-<n> must change, read that entry and the
    evidence in the sending result, and rewrite the clause in place the same way: keep its ID and every clause the
    send-back does not name, and never relax one to fit code or tests already written. Say in the entry what it is based
    on and why it was revised; begin `summary` with "Revised R-<n>: <what changes for the requester>, because <the
    fact>"; put the R-<n> in `follows` and change the steps still to run, their criteria and checks to the new text.
    When a done step's accepted case proves the old clause, report blocked naming both: that case stays as accepted.
""" + _STEP_PLAN_NO_GRAPH + """\
12. **evidence_refs**: absolute paths of every planning file written, and the requirement sections and test locators
    used.
""",
    "test-spec": """\
Write no test code in this stage.

1. One `test_cases` row per ID the step plan's focused commands list; no other ID. On a follow-on run, focus new
   test cases on Case C-<n>'s incremental delta (`RUN/case-spec.md`) and touched preservation checks rather than
   rewriting tests for unchanged master requirements. A criterion that needs an
   unlisted ID: report send-back naming it. A row names one `criterion`; a criterion no row names gets a coverage
   notice, and the result is still accepted.
2. Each row (Test-case planning guidance): `criterion`, `requirement` (R-<n>), `oracle`, `red`, `green`. Put its
   Test layers row (code and layer), its surface (public interface, real boundary or rendered UI; Real-boundary test
   guidance), due phase, setup and fixture, action, teardown (or "stateless"), command row, registering suite and
   smoke membership in those fields or the summary. A UI criterion's row observes the rendered interface in both
   themes and at both widths (a contrast measurement, an overflow check, a focus-state capture); structure alone does
   not close it. Specify real browser-based execution (private login/session handoff, real user action, rendered
   DOM/state assertion) whenever a browser route was discovered; when a live remote browser is genuinely unavailable,
   require a local component/DOM rendered test verifying editable interactive controls (never raw JSON dumps for editable
   configuration), controller/action bindings, persisted readback on open/switch, and narrow-width overflow safety,
   keeping static markup checks strictly as fast regression supplements.
3. Oracle from the requirement's text, never the code; check any golden, fixture or snapshot against it. It is an
   observation, never only that a page loads. Preserve intermediate observable conditions ("while X is in progress, Y
   holds or waits until Z") directly instead of collapsing them to final-state ordering. Pair each absence assertion with a presence or count assertion; drop
   one that cannot fail (a bound above any reachable value). RED: how it fails on the item's base because the
   behaviour is missing, or because the code this item adds does not load yet, given what earlier items and stages left
   deployed (the Test targets below say which target keeps state and how its base state is produced); a guard that only
   checks a file is not RED. "characterisation" if it already passes.
""" + _TEST_SPEC_PROCEDURE + """\
5. Cover positive, failure and boundary pairs per spec clause (valid, boundary/edge, invalid). Group multi-aspect
   behaviours as cohesive focused tests (e.g. `describe('<ID> ...')`) using an immutable baseline fixture + small
   override builders and pinning exact numeric/collection boundaries (`limit - 1`, `limit`, `limit + 1`) rather than
   stuffing dozens of unrelated assertions into one monolithic test block. Each new or changed public entry point: one rejection case per constraint
   (missing, wrong type or shape, out of range), asserting the error type, the argument named and unchanged state,
   and one case per documented throw or refusal branch. Never close a user-, API-, or CLI-facing requirement solely with
   direct internal helper/service unit tests: include an automated integration test entering through the outermost
   public entrypoint (UI controller, HTTP route, or CLI command) and asserting persisted state + readback. Whenever an
   R-<n> or AD-<n> declares `K` variants/categories or passes a variable-length collection across a boundary, test every
   declared variant and include an `N >= 2` multi-element test case. For setup-dependent boundaries, include paired
   negative cases: (a) inject the exact setup-error signature -> assert optimistic invoke intercepts it, names the
   specific missing prerequisite, and surfaces the prescriptive step-by-step walkthrough (authorized) or who/where/how
   escalation + copyable handoff payload (unauthorized); (b) inject a non-setup operational error (timeout, `429`,
   `5xx`, `400`, or row-level `403`) -> assert it does not falsely trigger setup guidance.
6. Isolate each test: no shared mutable state, each with its failure cleanup. Name the harness, helper or fixture
   it uses (Reusable test facilities); for a missing one, the smallest facility the test stage must build. A case
   whose code calls a dependency (the network, the clock, randomness, storage, a child process, a browser API) names
   the mock it runs against in `mock`: `simulates`, what it stands in for, and `plays`, the slow, failing or
   out-of-order behaviour it plays. Shape: `{"simulates": "<dependency>", "plays": "<behaviour>"}` (or `null` when none).
7. Due at a later stage (system test, release): an `assumptions` open item (case ID, criterion, R-<n> and oracle in
   `assumption`; `settle`; `due_stage` = that outer stage; owner). A criterion confirmed `searched` or `inspected`: no
   case; list it with its command or Test layers row in the summary. Untestable as written: report send-back naming it.
8. evidence_refs: the harness and suite decision locators, the step plan's, the requirement sections used.
""",
    "validate-existing": """\
1. ShipLoop ran each expectation's check, and each open plan assumption this item settles, on the unchanged item
   base; results are below. For each mismatch read the step plan's steps and paths, and with one small
   discriminating observation find whether the fact or the check is wrong (Baseline-test guidance, Current-system
   baseline guide).
2. Route each mismatch:
   - check wrong, fact holds: report send-back. Never edit or weaken a check here.
   - `works` expectation broken, fix known and small: fix it in the working tree, touching only that expectation's
     paths, and commit nothing (ShipLoop commits it on accept as a separate preparatory commit).
   - environment lacks a tool, service or setting: fix it and record it in KNOWLEDGE/environment.md ## Commands or
     ## Targets and runtimes.
   - `absent` finds something, `broken` does not reproduce, or the fix is unknown: report send-back with what is true
     (the step plan reshapes the steps; a needed repair becomes an earlier step).
   - fix lies outside this run (another system, a person's access): report blocked, awaiting the outside service or the person's grant,
     naming the need.
3. Start none of the item's own change.
4. A send-back names each mismatch in `failed_expectations`: `[{"id": "E1", "actual": "<what is true>", "route":
   "check" | "steps"}]`; `check` when the check is wrong (`actual` gives the corrected check), `steps` when the
   plan must change.

On re-entry after implement, ShipLoop runs the checks in a temporary worktree at the item base (after any
preparatory commit); a mismatch there is a send-back.
""",
    "implement": """\
1. **Scope.** Do only this step: meet its criteria, nothing no criterion asks for, and break none of the item's
   other requirements. Earlier steps are accepted. On a follow-on run, scope edits strictly to Case C-<n>'s delta
   (RUN/case-spec.md) and touched preservation checks rather than rewriting unchanged master modules. Write no tests, start no later step, and leave unrelated code as is
   (no reformatting, no reverting). Existing tests, check scripts, golden or fixture files and thresholds are checks:
   change one only when a criterion says to.
2. **Build.** Settle the considerations this step touches first (Implement considerations); when high-confidence, edit
   directly, and only when an unexpected runtime/API edge or Proof failure is genuinely ambiguous run one small
   read-only or RUN/scratch discriminating probe before editing.
   Follow the step plan's Coding decision selection (Coding decision guide), reading only its matching sections;
   check current code, versions and consumers before reusing or augmenting a unit. Read history or earlier reviews
   only when a check fails or a question needs one section. Apply Code craft and House-style guidance. Use each
   listed step skill for its purpose (invoke it, or read its SKILL.md and follow it); the summary says per skill
   whether you used it, and why not.
3. **Check.** After each meaningful change run the step's Proof (the Step block) and `shiploop lint --action` (Lint catalog); write
   each exit code in RUN/notes/<action>.md. Clear every new lint regression across touched files—including newly unused
   imports/variables left elsewhere in a file after edits and shadowed top-level definitions—and reuse or consolidate
   an existing sibling helper within scope rather than adding a duplicate copy (without reformatting unrelated code).
   ShipLoop runs the Proof itself at done; the item's other checks belong to the test stage. Fix a failure by changing
   the work, never the Proof or what it expects.
   A lint finding that must stay goes in `lint_waivers` as `{"id": "<printed ID>", "reason": "<why>"}`. Use only
   what is present: download, install or fetch nothing. Record the best evidence available and what would confirm
   more.
4. **Hand off.** `not_covered`: each behaviour the change added that no test-spec case covers, else empty. `learned`,
   `decisions`: lessons for later steps and choices made, with why; the step commit carries them. Write back a
   departure from KNOWLEDGE/architecture.md as a new AD-<n> under ## Decisions, a newly working command under
   KNOWLEDGE/environment.md ## Commands, and an acceptance detail as a line in its R-<n>/NFR-<n> entry of KNOWLEDGE/spec.md
   ending (<item>/<step>).
5. **Services.** Apply the accepted contract and Service discovery guidance; revalidate target state and authority
   before any effect; keep unrelated remote fields and existing operational owners. Unresolved cache access or async
   completion uses its recorded safe fallback or correction. On configurable or external boundaries, invoke
   optimistically (guarding irreversible side effects), classify setup errors separately from operational/validation
   or row-level errors, name the exact missing prerequisite, and return prescriptive step-by-step setup (authorized)
   or who/where/how escalation + copyable admin handoff (unauthorized) without assuming setup knowledge.
6. **Unachievable as planned.** Stop the loop blocked and report send-back, naming the criterion or command and the
   case, when:
   - a criterion contradicts another, the item or a protected file, shown by a check after all compatible work is
     done, with existing behaviour kept at the conflict point;
   - confirming it needs an absent tool, runtime, access or authority;
   - satisfying it would exceed the item;
   - """ + stage_spec.STUCK_FIX + """;
   - the change invalidates a recorded command (moved module, new dependency or runtime; Target-native test
     selection) or needs a new prerequisite or authority boundary.
   Report blocked, with awaiting, only when a person (a decision or a grant) or an outside service must resolve it.
""" + _IMPLEMENT_WORKER,
    "test": """\
1. **Reveal evidence & write the cases (Beat 1).** Before writing tests, read the item's product diff patch
   (`RUN/fields/<action>-product-diff.patch` or `git diff`), KNOWLEDGE/architecture.md, quoted `test_cases`, and
   implement's `not_covered` to map concrete changed branches, edge cases, state transitions and interfaces (on a
   follow-on run, target new tests to Case C-<n>'s delta in RUN/case-spec.md and touched preservation checks without
   rewriting tests for unchanged master features). Mocks first:
   before a case's test, build the mock it names in `mock`, playing what it says the dependency does, slow, failing or
   out of order included. The mock's own header states what it stands in for and what it plays: a mock proves the code
   only against the behaviour it simulates. Each quoted test case becomes a test titled with its ID as its own word,
   in the suite and command its case names (Repeatable test-suite guide, Target-native test selection), asserting the
   spec's oracle, never the code's behaviour. Reuse existing harness, helpers and fixtures first (Reusable test
   facilities), and apply clean test craft: where setup repeats across cases, keep one immutable read-only baseline seed
   fixture and compose per-case inputs via small override builders/factories instead of copy-pasting setup blocks or mutating
   shared state (keeping trivial stateless bugfix tests direct and inline); use
   table-driven/parameterized helpers or `describe('<ID> ...')` groups to pin exact boundary limits (`limit` and
   `limit +- 1`) while printing each required `<ID>` as its own word; keep API/domain and UI/target-native surface
   checks cleanly structured and split oversized test suites along module boundaries declared in `paths`. Build a missing facility within this item and validate it before the tests that use it; record it in
   KNOWLEDGE/environment.md ## Harnesses and suites (locator, interface, readiness, owner, revalidation condition).
   Use the plan concerns assigned to test that apply to this step. Write no case due at a later stage. Decide where
   each new test belongs: a new suite (a recorded command must run it), the minimum suite (it runs at every step) or
   the full suites (they run at the last step); the summary says which. Test the new code in detail with deterministic,
   executable test scripts: unit and mock tests first, then any MCP server or skill this host offers where it observes
   more (capture repeatable checks as scripts in the test suite rather than relying on interactive or prompt-driven tool
   calls alone), and run the real browser-based or live-credential check whenever the item has a discovered browser
   route or safe authorized credential binding rather than substituting static source scans. Use each skill this packet
   lists for the stage. Passing `<ID> (<letter>)` sub-cases in focused runs
   are auto-registered for later reruns; register custom durable IDs or new commands in optional `added_tests`
   (`[{"id", "command"}]`) so document reruns them too.
2. **Test decisions.** Reopen the item's test decision and KNOWLEDGE/environment.md's harness and suite decisions.
   Record a harness or suite decision the implementation changed in ## Harnesses and suites, and a real-boundary
   decision in KNOWLEDGE/architecture.md ## Real-boundary checks.
   Summary: which decisions you retain, refine or supersede and why.
   A recorded completion does not prove a harness, fixture or target still works.
3. **Gaps & probes.** Read the implement results' `not_covered`. A behaviour or rejection case the spec lacks becomes a
   sub-case of the closest quoted case with its oracle from the spec (Test-case planning guidance), titled
   `<ID> (<letter>)`; none fits: report send-back. Each new or changed public entry point gets a valid, a boundary
   and an invalid case. Test a new error path or debug output, on and off, with safe diagnostic context (including
   paired setup-error interception vs. non-setup operational error non-misrouting on configurable/external
   boundaries). When runtime
   behaviour is ambiguous, run bounded diagnostic probes saved under `RUN/experiments/`.
4. **Run, fix & triage (Beat 2).** After each change run every recorded command, the red-check command and the lint
   command (Lint catalog). Clear any new lint regressions in files you edit (including newly unused imports or variables) before
   reporting done. Find each failure's cause with one small observation (product defect, invalid test, environment) and fix
   the product. Change a test, fixture, golden file or threshold only for an independent reason written in
   RUN/notes/<action>.md. Never weaken, delete or skip a test to get green. A repeated unchanged failure is not
   progress: change approach. If you edit product code to fix a defect, re-run this step's Proof too (ShipLoop re-runs
   it at done). Triage each discovery into 4 tiers:
   - Local (`impact: "local"` or `"none"`): defect inside this step -> fix code/test here; doc/minor risk -> `test_findings`.
   - Amend remaining (`impact: "amend-remaining"`): evidence showing remaining planned steps `S(k+1)..Sn` need
     re-sequencing -> record in `test_findings` so document commits this step cleanly and emits `replan_remaining`.
   - Outer (`impact: "system-test"`): cross-slice integration gap or `not-exercisable` mutant -> record in
     `test_findings` and/or open `assumptions` (`due_stage`: `reflect-and-revise` or an outer stage).
   - Send-back / blocked: unachievable failure or missing requirement -> report `send-back`; user/access block -> `blocked`.
5. **End states.** Each case ends as:
   - validated: run, and the observation matches the oracle;
   - validated another way: the first method could not observe it, another ran and passed, still titled with the ID;
     the summary says what changed and why;
   - unachievable: a named reason and the requirement left unverified; report send-back.
   A case written but not run has no end state.
6. **Result fields.** `red_na`: each new test passing on the item base without this change, `[{"id", "reason"}]`.
   `retired_tests`: each test this item deliberately retires, `[{"id", "reason": "<the R-<n> or AD-<n> that retires it>"}]`
   (any other drop below a command's floor is refused). `lint_waivers`: `{"id": "<printed ID>", "reason": "<why>"}` per
   lint finding that must stay. Optional evidence/triage fields: `test_findings` (`[{"id", "finding", "evidence",
   "impact", "next_step"}]`), `added_tests`, `assumptions` (due at `reflect-and-revise` or a later outer stage), and
   `mutant_dispositions`: `[{"mutant", "disposition", "evidence"}]` (`equivalent`, `out-of-scope`, or
   `not-exercisable`, which forwards to system testing). ShipLoop's mutation check samples changed product files
   (excluding test and stylesheet paths) and skips this field when clean.
7. **Proof limits.** A passing command proves only the cases it runs; a smoke or subset run never stands for a
   recorded command; a local pass does not replace a required remote or real-boundary check (Real-boundary test
   guidance). Probes and experiments go in RUN/scratch or RUN/experiments. Install, download or fetch nothing. Never commit or push.
8. **Send back** (naming the case or command, why, the requirement left unverified, and every required command that
   could not run) when: a failure is proven unachievable (contradicts the spec or another requirement, needs an
   absent tool, access or authority, or would exceed the item); a recorded command is wrong or cannot run here; an
   existing suite the changed paths now affect must join the regression command; the step plan recorded no test
   command for code this item changes. Report blocked, with awaiting, only when the user, an access grant or an
   outside dependency must unblock it.
""",
    "document": """\
1. **List** the changed public behaviours from the changed paths below, the step plan, the implement results, the item's
   diff, and any `test_findings` below. Use the plan concerns assigned to document that apply to this step. On a
   follow-on run, update KNOWLEDGE/spec.md, architecture.md and environment.md in place for Case C-<n>'s delta
   without altering unrelated master entries or dropping standing sections.
2. **Observe and write.** Run each changed behaviour, then update the README, API, user, operator, error and design
   docs from what you observe: visible errors, setup-error triggers and guided setup/escalation workflows, how to turn
   on diagnostics, known limits and caveats. Link to the
   authoritative home rather than copying a contract (Documentation guidance). Document nothing you did not observe
   working. Durable facts go in the repository's docs, never only in run notes.
3. **Reflect.** With the step built, tested and documented, record what it showed in the knowledge home, where the
   next steps' packets read it:
   - KNOWLEDGE/spec.md: a line inside the R-<n>/NFR-<n> entry it concerns, ending with this step's mark (<item>/<step>): a
     vague clause this step made precise, stated as observable behaviour, or the files and test file that now meet it.
     Leave every existing line verbatim (never edit or remove a pending-verification line). Add lines only; a requirement
     whose intent moved is no edit: report send-back naming the R-<n> and what it must say.
   - KNOWLEDGE/architecture.md ## Decisions: a design or service decision implement did not record, or a departure from
     an AD-<n>, as a new AD-<n> (a service choice with contract, owner and revalidation trigger); a superseded one moves
     to ## Superseded.
   - KNOWLEDGE/environment.md: a command that worked under ## Commands; a harness or platform fact not yet recorded.
   - Work the step or `test_findings` showed: a defect in its change, fix now; work this item's step plan lacks in this
     step (`Sk`), report send-back; non-final `Sk` valid and ready to commit while `S(k+1)..Sn` must re-sequence (and
     steps remain after this one), emit `replan_remaining: {"reason": "...", "affects": ["S2", ...]}` on done so
     ShipLoop commits `Sk` first then returns to `step-plan`; work a later step already holds: leave it to that step;
     work outside this item: an open item in `assumptions` due at reflect-and-revise. A system, release or real-boundary
     check the criteria need is an open item due at the stage that makes it, with its owner.
   In `knowledge` give `spec`, `architecture` and `environment`: for each of those living files, what you changed in
   it or why it needed no change.
4. **Baseline.** Recovered existing behaviour: keep recovered observations and accepted deltas apart from the prior
   as-of baseline (Current-system baseline guide).
5. **Reread** every changed document and run its commands and examples (the Lint catalog gate runs on done). In RUN/notes/<action>.md record why a
   behaviour needs no documentation, why the README did not change, or why an example cannot run here.
6. **Commit nothing yourself.** """ + _ITEM_COMMIT + """
7. Plan or criterion wrong as observed: report send-back naming it. Non-final `Sk` valid with remaining steps needing
   re-sequencing: report `done` with `replan_remaining`. Report blocked only when a behaviour cannot be observed here,
   naming it.
""",
    "reflect-and-revise": """\
1. **Knowledge home.** Update in place under the sections named here, with no new ## heading for this item's results;
   keep completed evidence apart from future plans, never rewriting it:
   - KNOWLEDGE/environment.md ## Targets and runtimes and ## Commands: every command that worked, plus any newly added
     or changed target/stack's GUIDES/platforms/<name>.md guide.
   - KNOWLEDGE/architecture.md ## Decisions: each AD-<n> this item added; a superseded one moves to ## Superseded, never
     deleted.
   - KNOWLEDGE/environment.md ## Harnesses and suites: suites; focused, smoke and full commands; harness and case
     locators; fixture lifecycle; each test facility's locator, interface, readiness or gap, owner, revalidation
     condition.
   - KNOWLEDGE/architecture.md ## Real-boundary checks: each pending full-suite and real-boundary check with its owner.
   - KNOWLEDGE/spec.md: keep the spec and the steps' lines as written, except a requirement that an owner note this
     stage owes asks to change (rewrite that entry in place, as the owner notes block says). Route an unmet R-<n>
     clause, or an unresolved state or data change (State and data assessment), to its work item in duty 2, or to an
     open item due at the later outer stage that can settle it; name the R-<n> and what would settle the gap.
   - Open risks, unresolved dependencies, system-test obligations, release prerequisites and any observation no item
     owns: open items in `assumptions`, each with owner and, as `due_stage`, the later outer stage it is due at.
   - Carry the prior baseline, incoming delta and updated knowledge locators forward, keeping historical snapshots
     (Current-system baseline guide); retain the house style (House-style guidance) and the learnings the next run
     needs (Persistent project-knowledge guidance).
   - Expand no scope; adopt no tentative idea as policy.
2. **Queue** (Reflect-and-revise mapping guidance). Read RUN/state.md `work_items` with every pending title and context;
   give every observation that affects later work an owner (on a follow-on run, keep any revised queue scoped to
   Case C-<n>'s delta in RUN/case-spec.md or explicit regression/repair checks without reimplementing unchanged
   master features):
   - defect in completed work, or a completed prerequisite new evidence invalidates: a corrective item with
     revalidation, ahead of its consumers;
   - needed research or preparation prerequisite: its own item ahead of every consumer;
   - affected future item (one that follows a requirement this item's step plan revised included): its `context` carries
     decision locator, rationale, revalidation condition and, for such a requirement, the changed behaviour and its R-<n>
     in KNOWLEDGE/spec.md (copy no transcript, invent no decision ledger; a context summary is not proof). That revision,
     accepted at step-plan, is not the incompatible finding below;
   - progressive enrichment: when pending enrichment items (`W2+`) remain, sharpen their `context`, interfaces,
     deferred concerns and `follows` from what this completed slice revealed, carrying this slice's working E2E smoke
     check forward as the next item's regression baseline; if a new consequential unknown surfaced, settle it with a
     small isolated probe in `RUN/experiments/` before revising the queue; whenever a completed slice or live probe
     exposes a new setup prerequisite or setup-error signature, record it in KNOWLEDGE/environment.md and
     KNOWLEDGE/architecture.md's Setup-Error Interception Matrix and propagate it into pending `W2+` `context` (or
     queue a corrective item ahead of consumers if already-shipped code lacks interception);
   - finding incompatible with the approved work (changed requirement, permission or invocation contract): stop the
     loop and report blocked; it is no queue edit, unless an owner note this stage owes asks for the requirement
     change: then rewrite the requirement in place, queue the work and report done.
   To change the queue give `work_items`: the whole future queue, rows `{"id", "title", "follows", "slice"?, "context"}` in
   prerequisite order, no completed or current ID, keeping unrelated pending work and each primary requirement in
   some item's `follows` (a completed or current item counts). Explain each removal, merge or supersession in the summary. Omit `work_items` to keep the
   queue.
3. **Skill decision**, in `skill`:
   1. *Inspect* the repository skill index (the directory KNOWLEDGE/environment.md ## Skills names, or README or AGENTS.md
      skill links; a missing index is no blocker) and your host's skills; list what you inspected in evidence_refs.
   2. *Decide*, smallest first (Reuse-before-build guidance, Repository-local skill guidance): `none` (no repeated
      procedure, or a code, test or doc change already captures it); `reuse` (an existing skill covers it unchanged;
      different parameter values alone need no new skill); `update` (a small compatible extension capturing a
      demonstrated lesson, keeping supported inputs, defaults and older examples); `create` (no suitable skill, or
      combining contracts would obscure selection or break a consumer). `update` or `create` only when the same
      procedure ran in two or more steps or items of this run, or a pending item or R-<n> says it will recur; put
      those IDs in `skill.evidence`. Capture no transcript or speculative framework.
   3. *Where:* the repository's skill directory (## Skills, or the existing layout), else `skills/<name>/` in
      WORKTREE, added under ## Skills. Never edit an installed or shared skill, install globally, add a dependency,
      connector or privilege, or publish. Derived content keeps source, revision and licence.
   4. *Write it deterministic.* `skills/<name>/SKILL.md` opens with `name` and `description` frontmatter (when to use
      it and when not). Body: what it produces and why; each input (type, required, default and its source); exact
      steps; expected output; failure and recovery; permission boundaries; relative links to the code, tests and
      KNOWLEDGE/spec.md sections it relies on (link requirements, never copy); what needs revalidation. No credentials,
      machine-specific paths or IDs, run or worktree paths. Every mechanical sequence is a script
      `skills/<name>/scripts/<verb>` in a runtime the repository already uses: inputs as arguments, exit 0 on
      success and non-zero with a named message per failure, printing the output SKILL.md describes; SKILL.md runs
      it and does not restate its logic. A judgement step stays in SKILL.md as a numbered instruction with its
      decision rule. Task-specific values stay in evidence.
   5. *Prove.* Run the skill once on this run's real procedure; write command, exit code and output to
      RUN/notes/<action>-skill-trial.md (an update also runs one retained older use). The note says whether a fresh
      reader (given only the index, the skill and a new task) tried it, or "cold-context reuse untested". Presence or
      installation is not proof it runs.
   6. *Register:* a line with the skill's path, when to use it and its inputs in KNOWLEDGE/environment.md ## Skills, and a
      link from the repository skill index; list any index file outside KNOWLEDGE/ in `skill.index`.
   7. *Record:* `skill` = `{"decision", "reason", "path", "evidence", "index"}` (`path` = the SKILL.md for `update` or
      `create`; name a reused skill in `reason`); the trial note in evidence_refs. On accept ShipLoop commits the
      skill directory and the `index` files as their own commit.
   An earlier selection or passing trial is an input, not authority: revalidate for each new task.
4. **Commit nothing.** On accept ShipLoop commits KNOWLEDGE/ (and the skill, item 3.7).
""",
    "system-test-author": """\
1. Gather: the test strategy (KNOWLEDGE/environment.md ## Harnesses and suites, KNOWLEDGE/architecture.md ## Real-boundary
   checks, the test-strategy result), every item's test cases (the `test_cases` hand-off), open items (`assumptions`),
   forwarded `test_findings` and `not-exercisable` `mutant_dispositions` below, and the plan concerns assigned here.
   The records in force are the ones listed under "Results this stage builds on" (each completed item's step-plan,
   test-spec and test result and its candidate run); infer no whole-product coverage from the last transition or item. The
   current OUTER plans are the latest done records after the most recent accepted add-work; pending and blocked results
   are not plan authority. `evidence_refs`: the action, result and test-note locators used.
2. Choose cases: each due-later case from item 1 becomes a system case here or an open item with its due stage
   (item 7). On a follow-on run, author new system cases for Case C-<n>'s added/modified requirements
   (`RUN/case-spec.md`) and touched integration boundaries while relying on retained regression suites to preserve
   unchanged master requirements. Triage forwarded `test_findings` (especially `impact: "system-test"`) and `not-exercisable` mutants into
   integrated system checks or explicit open items. Add cases for the real integration (including cross-item
   producer-to-consumer seams), consumer, runtime, security,
   accessibility, migration, compatibility and operational boundaries that apply; reconcile suite membership and
   prerequisites first. Reassess changed security boundaries in the integrated candidate, including later-added work,
   even if the plan's security row says no or is absent. N/A only with the reason; missing access is not N/A.
3. Write the catalog in `summary`, one row per case in the System-test catalog guidance shape (case ID, phase,
   requirement, expected outcome, environment and target, prerequisites, executable reference, owner). A post-release
   case is owned by release-verify and never waived.
4. Write the tests as deterministic, executable test scripts—not prompt-driven procedures or interactive-only
   probes—whenever the boundary can be automated; for rendered UI and live-integration boundaries, author real
   browser-based tests whenever any browser route is reachable (probing OS browser install paths beyond PATH, headless
   CDP/browser scripts, or host browser tools) and privately wire existing authorized platform credential bindings or
   env/CLI credentials (never printing secret values). Reuse the existing harness, frameworks and helpers (Repeatable
   test-suite guide, Reusable test facilities); build only the smallest missing facility; never assume a named skill
   or MCP is available. Record each
   facility's locator, interface, readiness or gap, owner and revalidation condition in KNOWLEDGE/environment.md
   ## Harnesses and suites. Add the system cases and retained INNER cases to the repeatable full-suite entry point,
   keep the smoke selection, and copy no tests into another suite. Each new test file names the requirement or test
   IDs it covers in its opening lines; shared helpers check their arguments. Check shared setup cost, independent
   assertions, isolation and failure teardown. If the remote framework requires it, version the remote-resident test
   definitions and registration with a repeatable authorized install and invocation.
5. Run each system command once now and confirm its discovery and rerun work. A command that cannot pass here is
   changed to observe the same requirement another way, saying what and why in `summary`. Every case ends validated,
   validated another way or unachievable (item 7); a case written but not run has no end state.
6. `system_commands`: one row per runnable command, shaped like test_commands, suite `focused`, `regression` or
   `check`. `focused` and `regression` suit runners whose output ShipLoop can count and carry the case `ids`; a
   non-runner (shell pipeline, grep, curl probe) is `check`, judged by exit code, no ids or min_tests. Put
   multi-step API, CLI, UI or integration assertions in committed countable test scripts (`focused`/`regression`,
   never inline shell pipelines in `focused`), reserving `check` for lint, type, build or trivial checks. A row whose
   cases need a host tool (browser, device, account, service) gets `"host_dependent": true`: ShipLoop then also runs
   the regression commands at system-test and refuses if any of that row's ids appears in their output, as the
   default suite must pass without the host tool. No system test applies: empty list with `system_commands_na` and
   the reason.
7. A case that cannot run here (a browser or account this host cannot reach) is unachievable. Leave its command out
   of `system_commands` (ShipLoop reruns every recorded command and refuses unless each passes). Record it as an
   open item in `assumptions`: `assumption` = case ID and the requirement left unverified; `settle` = who does what
   and reports what; `owner`; `reason` it cannot run here; `due_stage` = handoff, or the stage whose
   external effect it gates. Continue with every runnable case. Report blocked only when nothing else can proceed,
   add-work when product work is missing. Before declaring a case unachievable, exhaust OS browser install paths, host
   browser tools, existing platform credential bindings, env var names (without values), and authorized CLI setup;
   record every attempted route in `reason`, include guided navigation in `settle` (what is needed, exact
   console/settings path or command with scopes to obtain or create it, and how to supply it safely), and use
   `awaiting` with those guided steps when a primary requested live check cannot proceed after independent work finishes.
8. The integrated test plan goes in `summary` under the catalog and in KNOWLEDGE/environment.md ## Harnesses and suites
   (no new ## heading; OUTER test-planning handshake): candidate and boundaries, selected cases and oracles, commands,
   lifecycle and sharing decisions, cost, prerequisites, execution owners; which checks run now at system-test and which need the
   authorized release first. Cite KNOWLEDGE/environment.md in `evidence_refs`; the decisions and constraints the plan
   rests on go in `summary`.
""",
    "system-test": """\
1. Name the plan you run: the latest done system-test-author record after the most recent accepted add-work, and its
   integrated test plan in that summary and KNOWLEDGE/environment.md ## Harnesses and suites (OUTER test-planning
   handshake). Before running, revalidate its candidate, case selection, target and fixture assumptions. Its
   locators, and its reuse or the concrete mismatch, go in `evidence_refs`. A wrong or missing case in that plan is
   a send-back: system-test-author amends it with this result as evidence. Product work missing is add-work; never
   guess a command or drop a required case.
2. Before running check prerequisites, fixtures, execution location, target, identity, authorization, remote
   framework availability, and the deployed or test revision. Add no deploy to unblock a test (a recorded command's
   own deploy step runs as recorded); use production only with authority.
3. Run the due cases on the intended candidate and boundary (System-test placement guidance, Real-boundary test
   guidance). Substitute no planned case or local mock for a required system observation. A local pass replaces no
   blocked or unrun required remote check and establishes no combined full-suite pass; keep that check's owner and
   boundary. Check repeatability when fixtures changed. Never blindly replay an uncertain external effect.
   `evidence_refs`: each command, candidate and target, scope, cleanup outcome and unrun check.
4. A recorded system command that fails here is no open item: ShipLoop refuses done while it fails. Never edit
   product code directly here: report `add-work` for a product defect or missing work, `send-back` to
   `system-test-author` when the command or case itself is wrong or uncountable, or `blocked` with `awaiting` when a
   person or external service must unblock it. Also triage any forwarded `test_findings` or `not-exercisable` mutants
   below (verify covered by `system_commands`, carry forward open if gated externally, or emit `add-work` / `send-back`).
5. After a material change to code, tests, fixtures, configuration or target, rerun the affected observations; reuse
   unaffected evidence only with its identity and relevance stated.
6. Run any open item system-test-author recorded that this stage can now run, reporting each in the summary (not
   recorded evidence: ShipLoop's rerun covers only recorded system commands). Leave the rest listed with their due
   stage.
7. A required case only a person can run (for example in a signed-in browser), with no route on this host per the
   discovery and test-strategy records and its command left out of `system_commands`, does not block this result.
   Record it as an open item in `assumptions`: case ID, who does what, what they report, owner (a person), due stage
   (handoff, or the stage whose external effect it gates) as `due_stage`. Submit done once every other due check and
   ShipLoop's rerun pass; handoff reports it unverified, never as a pass. Report blocked with `awaiting` only when a
   later stage takes an external, hard-to-reverse effect the case gates, or nothing else can proceed. An enabled
   delivery contract keeps its own obligation phases. Never leave a live browser or credential case open until OS
   browser install paths, host browser tools, existing platform credential bindings, env var names (never values), and
   authorized CLI provisioning have been exhausted; every remaining person ask or `awaiting` pause must include
   guided navigation (what is needed, exact console/settings path or command to obtain or create it, safe handoff,
   and what reply resumes).
8. `summary` classifies every selected case passed, failed, blocked, not-run or justified N/A. Every case ends
   validated, validated another way (what changed and why) or unachievable (items 6-7); a case written but not run
   has no end state. Reconcile each affected requirement clause with its case, required surface and due phase,
   checked surface, candidate, status and evidence. A pass on another surface only supports; source, HTTP or DOM
   structure alone cannot close a rendered interaction. A case not yet due keeps its phase, owner and prerequisites;
   missing evidence for a due case stays incomplete. Check that no clause or case was dropped; claim no requirement
   met while a required observation is unrun. On a follow-on run, reconcile Case C-<n>'s delta requirements against new
   checks and verify unchanged master requirements remain preserved via retained regression suites.
""",
    "product-acceptance": """\
1. Gather: the original request and intake result, the accepted requirements in KNOWLEDGE/spec.md, the spec and
   architecture changes since the run began, the integrated test plan (latest done system-test-author record after
   the most recent accepted add-work, and KNOWLEDGE/environment.md ## Harnesses and suites; OUTER test-planning handshake),
   and the system-test result. Locators in `evidence_refs`.
2. Assess the product against the original outcome, not only the spec: acceptance lines, cross-cutting
   requirements, consumer impact (Consumer delivery guidance), test evidence, known limits. Reconcile new and
   preserved behaviour against the prior baseline and incoming spec (Current-system baseline guide, Behavior
   traceability guidance) and check durable knowledge for gaps. Verify UI/API Entrypoint Reachability: every user- or
   admin-facing R-<n> in KNOWLEDGE/spec.md must be wired and reachable through its real UI/CLI/API entrypoint (not
   satisfied solely by backend unit tests or raw JSON dumps); record a concrete Call-Chain Witness per R-<n>
   (`Entrypoint -> Controller/Handler -> Domain/Worker -> Persistence/Readback` using real `path:symbol` locators on
   disk) alongside active route/page registration for every declared UI surface, verify setup-dependent entrypoints
   wire optimistic invocation -> classified setup-error interception -> prescriptive walkthrough or who/where/how
   escalation (never raw errors or dead-end notices), and route unwired, unreferenced, or
   stubbed features to add-work (on follow-on Case C-<n> runs, focus active wiring checks on RUN/case-spec.md's
   added/modified requirements and touched entrypoints while verifying unchanged master requirements via retained
   regression checks). Verify
   Architecture-to-Disk Reconciliation: modules, UI bundles and components claimed in KNOWLEDGE/architecture.md must
   exist on disk and match the delivered structure; fix stale claims or route missing components to add-work. Reassess changed security boundaries, including
   later-added work, even if the plan's security row says no or is absent. Reconcile quoted security decisions with
   the candidate's due evidence; keep checks due later with their owners. A recovered description or planned check
   alone does not establish acceptance: an outcome whose only evidence is inspection or a deferred assumption is
   not accepted; report add-work for an executable lower-layer check, or blocked naming the missing observation.
3. Give every request outcome one end state in `summary`: observed by an executed check; observed another way (the
   first method could not, the new check ran and passed); explicitly user-corrected with an attributable `settled`
   record on a revisit; or unachievable here or not yet due, listed in
   `unverified` while the run continues. Try another way to observe it before listing (never list a UI or
   live-integration outcome `unverified` until OS browser install paths, host browser tools, existing platform
   credential bindings, env var names without values, and authorized CLI setup have been checked, and include guided
   navigation in every remaining person-owned `settle`). Each `unverified` entry:
   `outcome`, the `requirement` (R-<n>) it maps to (or NFR-<n>), named `reason`, `lower_layer_check` (the passed unit or component
   test of its logic, from the Primary requirements lines; a requirement not in `primary` may give why none exists),
   the `settle` its owner does and reports, the `owner`, the `due_stage` that reports it (handoff, or the stage whose
   external effect it gates). Carry in the open items earlier stages recorded
   (system-test-author, system-test). ShipLoop's own return of the worktree to the source checkout is release's,
   checked by its receipt and release-verify's rerun: name it in `summary` for release-plan, not in `unverified`. An
   outcome stated only in the summary has no end state; an empty list says none remains listed as unverified.
4. Keep verified product criteria apart from pending release verification: a case not yet due stays pending with
   owner and prerequisites, so release can proceed. Release readiness is not a claim that every consumer behaviour
   was observed.
5. Classify every selected case in `summary` passed, failed, blocked, not-run or justified N/A; reconcile each
   affected requirement clause with its case, required surface and due phase, checked surface, candidate, status
   and evidence. A pass on another surface only supports; source, HTTP or DOM structure alone cannot close a
   rendered interaction. A UI criterion closes only on the rendered interface, captured in both themes and at both
   widths. Missing evidence for a due case stays incomplete. Check that no clause or case was
   dropped; claim no requirement met while a required observation is unrun.
6. Route each gap: missing product work, stale evidence, or a failed or missing due check goes to add-work with one
   corrective `work_items` entry each. A missing delivery prerequisite is named in `summary` for release-plan; blocked
   only when nothing can proceed. Acceptance executes no release and proves no remote consumer boundary.
7. A material prerequisite ambiguity, pending or corrective dependency or acceptance gap: check it with the
   Backchain planning guide's dependency audit and route it as item 6 says.
""",
    "release-plan": """\
1. Revalidate the integrated test plan for the release target (across active destination stages): the latest done
   system-test-author record
   after the most recent accepted add-work, KNOWLEDGE/environment.md ## Harnesses and suites, the system-test result
   (OUTER test-planning handshake); pending and blocked results are not plan authority. Use Target-native test
   selection per target and promotion operation, including any revised gate. Reuse applicable tests and facilities
   (Reusable test facilities); add checks only for changed boundaries or coverage gaps, and record each new facility's
   locator, interface, readiness or gap, owner and revalidation condition. An unmet earlier deployment, migration or test
   prerequisite: report add-work with corrective work and evidence (ShipLoop reruns the outer stages). Account for all
   and `release-plan` plan concerns (`migrate-before`, `migrate-after`, `switchover`, `config`, `state`, etc.). On a
   follow-on run, leverage existing KNOWLEDGE/environment.md release/promotion procedures and augment them in place only
   where Case C-<n>'s delta requires.
2. Write the release steps in `summary`: ordered destination environments / promotion ladder (for example dev ->
   test/staging -> prod when multi-stage, or the single/local target; state which hops already ran in INNER vs. remain),
   exact candidate identity, per-environment settings/config/secrets/feature-flag parity (and whether config changes or
   rebuilds invalidate earlier checks), permissions, per-hop promotion gates, prerequisites, user impact, monitoring,
   and stop conditions. Keep the standing procedure any release repeats (steps, commands, rollback; no candidate
   identity, commit IDs or dates) in KNOWLEDGE/environment.md ## Release and promotion (updated in place). Keep
   promotion order and migration discipline there, and keep run-specific target/migration state in
   RUN/notes/environment-lifecycle.md. Every operation the
   user-visible outcome needs is a named step with its exact command and authorization status: deploy, settings/config
   apply, migration action, each access or visibility change (for example granting a role or permission, activating an
   app or menu entry), and each browser session a consumer check needs with its browser tool. A hop or operation no
   approval covers is a pending approval named now. Keep source return, artifact publication, per-target deployment,
   promotion and consumer verification as separate steps. When data or schema changes apply, explicitly order:
   `migrate-before` (additive expand/backfill) -> code/config deploy -> verification -> `migrate-after` (contract/cleanup),
   naming isolated rehearsal on realistic data, live reader/writer compatibility during rollout, idempotency/resume
   checkpoints, backup/snapshot precondition, point-of-no-return, and rollback vs. forward-repair (Release operation
   guidance, State and data assessment).
3. Record each destination hop's and migration action's delivery authority in `summary`. Approval for dev or staging
   never authorizes prod or destructive production data changes. A plan authorizes and performs no external operation; a
   required target or authority gap for the active release path is blocked.
4. Write the rollback and forward-repair procedure in `summary` and KNOWLEDGE/environment.md ## Release and promotion
   (with exact commands under ## Commands). Isolated run: write it for the source return the packet states (return route
   and rollback recipes come from workspace.md), as plain `git` commands with that route's SHAs and
   branch names, never this run's absolute paths, never for another route (Workspace return guidance). Source return
   happens at release or handoff, not here. Use an authorized delivery route from the execution checkout when available
   (Environment promotion guidance). If the return must precede the consumer checks, record the ordering conflict and
   keep the disposition incomplete; never claim an earlier check observed a future return-triggered effect.
5. Write the release test plan in `summary` and KNOWLEDGE/environment.md ## Harnesses and suites: per-hop pre and post
   check owners, commands or case selectors, independent expected outcomes, prerequisites, execution versus target
   locations, remote test-definition revision, setup, test and teardown, fixture isolation, sharing and cost, cleanup
   and stop conditions. State what release-check must establish before mutation (including settings parity and migration
   preconditions), what release-verify confirms after (live target behavior, post-migration data integrity and
   `migrate-after` cleanup), and which observations and cleanup each owns. Name each check's claimed observation,
   expected outcomes and independent positive and negative controls through an existing authorized isolated route,
   following GUIDES/testing-and-documentation.md#release-entry-and-release-check.
6. Post-release consumer checks go in `consumer_checks`, shaped like test_commands, suite `focused`, `regression` or
   `check`. `focused` and `regression` suit test runners whose output ShipLoop can count (with optional `ids` or
   `min_tests`); a non-runner (for example an install/build step, shell pipeline or probe) is `check`, judged by exit
   code, no ids or min_tests (prefer a committed test or check script over a fragile inline shell pipeline for
   multi-step consumer verification). Keep checkout-clean packaging/build/regression `consumer_checks` distinct from live
   target/post-migration checks (record live target/browser checks in the plan and `evidence_refs` when environment-specific).
   ShipLoop runs every `consumer_checks` entry when release-verify reports done and refuses unless each passes: in an
   isolated run with a completed return, in a clean copy of the returned result (no Git history, nothing the return plan
   excluded, no ignored or unmanaged file); with none yet, in the work area, and says so. In the clean copy ShipLoop
   also runs each regression command of the last work item that records one, where no check of yours is that command:
   the delivered suite must pass where a consumer gets it. A step the suite needs there (install, build) is a check you
   record before. Write paths relative to the starting directory, put what a fresh consumer needs (install, build) in the
   check, and never write into the user's checkout by absolute path. A check only a person can make is an open item in
   `assumptions` (who, where, what to report) with release-verify or handoff as `due_stage`, not a command. None
   applies: empty list with `consumer_checks_na` and the reason.
7. `consumer_entry`: `how` a person reaches the result (app or menu entry name and URL path, command, page) and the
   repository `sources` files that create that entry.
8. Update KNOWLEDGE/environment.md: destinations and runtimes under ## Targets and runtimes; deploy, migrate, dry-run,
   rollback and confirm commands under ## Commands; approvals and accounts per environment under ## Access and accounts.
9. Cite KNOWLEDGE/environment.md in `evidence_refs` (and RUN/notes/environment-lifecycle.md if created); the decisions
   and constraints the plan rests on go in `summary`.
""",
    "release-check": """\
1. Name the release plan you check: the latest done release-plan and system-test-author records after the last
   accepted add-work (OUTER test-planning handshake), and any `release-plan` plan concerns; action, result and plan
   locators in `evidence_refs`. Guess no missing plan: recover it, or report blocked (`add-work` for missing product work).
2. Against each active destination stage, record in `summary` (evidence in `evidence_refs`): candidate identity and
   that its evidence is current, target and prerequisites, per-environment settings/config/secrets readiness and target
   parity, per-hop required approvals, migration preconditions (isolated rehearsal evidence, target schema/data version
   drift check, backup/snapshot precondition, live compatibility), rollback or forward-repair readiness, the execution
   owner's readiness, and any target concurrency condition (Release operation guidance). Rerun prepare's read-only probe
   that the consumer can reach the entry (KNOWLEDGE/environment.md ## Access and accounts; the target's platform guide
   names one where it has one) and save its output beside the dry run's. A gap this run may not fix stays open there
   with who can grant it, for release-verify's step 1; create no grant.
3. Run the dry-run or preflight form of the planned deploy and migration (for example the deploy tool's validate or
   check-only mode, plus schema/migration status/plan without mutating live data) once; save the output in
   RUN/notes/<action>-release-check.md and cite it in `evidence_refs`. Keep checkout-clean checks separate from live
   environment/target readiness checks.
4. Run each `consumer_checks` post-release confirm command once against the current target; save actual target state,
   requested and observed candidate identities and remaining delta in `summary`, with output in the same file and
   `evidence_refs`. Failed, unreadable or inconclusive observation is indeterminate, never absence. Apply the planned
   controls for each check's claim per GUIDES/testing-and-documentation.md#release-entry-and-release-check;
   unqualified required checks remain open. Fix a faulty check in KNOWLEDGE/environment.md ## Commands and rerun.
   Never mutate or delete the target to manufacture absence; infer no grant or setup workaround.
5. Isolated run only: run the packet's plan-return command, then decide every undecided path with review-return (a
   dry run; decisions are kept for the return at release, recorded in `return-plan.md`). Compare review-return's
   expected return and the rollback it prints (the keep rows filled in) with the procedure in
   KNOWLEDGE/environment.md; if they differ, correct the procedure and rerun plan-return.
6. Keep stale or failed evidence in `evidence_refs` as is; replay or promote nothing for a fresh observation. A
   material change to code, tests, fixtures, configuration, migrations or target invalidates the observations it
   affects: rerun those through the planned route, reuse the rest only with identity and relevance stated.
7. External release N/A waives not items 2-4 for the local candidate (Delivery completion guidance); record a
   justified N/A in `summary` with what you assessed.
""",
    "release": """\
1. Name the release plan, `release-plan` plan concerns, and release-check result you act on: the latest done
   release-plan and system-test-author records after the last accepted add-work (OUTER test-planning handshake), and
   release-check's result; locators in `evidence_refs`. Recover or report a missing plan (blocked, or `add-work` for
   missing product work); guess no command.
2. Confirm for the active destination stage(s): target, operation, per-hop authority (the recorded grant; Delivery
   authority mapping), per-environment settings parity, migration preconditions, and that release-check's dry run passed
   against this candidate. If code, tests, fixtures, configuration, migrations or target changed since, rerun affected
   checks first. Anything unmet for a hop (including missing prod or destructive-migration approval): stop, release no
   unapproved hop, and report `blocked` or `add-work` with the reason.
3. Execute hop-by-hop across planned destination stages in order (for example dev -> staging -> prod when multi-stage);
   within each hop follow the planned migration order: `migrate-before` (expand/backfill) -> settings/code deploy ->
   post-deploy verify/gate -> `migrate-after` cleanup when due (or leave deferred contraction explicitly tracked). Run
   each still-required authorized operation once; cite current evidence for effects already satisfied. An already-present
   artifact does not make remaining access, visibility, publication or promotion work, or data migrations, N/A. Save the
   provider's receipt in RUN/notes/<action>-release.md and cite it in `evidence_refs`. After release-verify sent the run
   back to release-plan, run only what the amended plan changed: an operation it left as it was keeps its earlier
   receipt, cited, and runs no second time.
4. Follow each operation to a terminal state (accepted or running is not done; Release operation guidance). Check
   postconditions now and record in `summary`, separately per hop, the destination stage, migration and settings state,
   and the operation's effect and the released artifact's identity.
5. Uncertain outcome (lost reply, timeout, partial receipt or partial migration): keep every receipt and reconcile with
   actual target/migration state and the provider's lookup, retry, checkpoint, parameter-binding and conditional-mutation
   semantics before any retry. Never blindly replay a merge, push, non-idempotent migration, deployment or promotion only
   to complete the graph.
6. Isolated run only: return the candidate (Workspace return guidance): run the packet's plan-return, decide every
   undecided path with review-return, run the packet's return command; the receipt path goes in `evidence_refs`.
7. Release not applicable: record the concrete reason and what you assessed in `summary`. Observe no consumer
   behaviour here; release-verify does.
""",
    "release-verify": """\
1. Name the plans you verify against: the latest done release-plan and system-test-author records after the last
   accepted add-work (OUTER test-planning handshake), plus any `release-plan` concerns; action, result and plan locators
   in `evidence_refs`. A release plan that is wrong or missing a step/hop, or a consumer check that cannot observe the
   clause it names, is a send-back: release-plan amends it with this result as evidence, then release-check, release and
   this stage run again. Guess no command, drop no required case, deploy to make no check available.
2. Run each `consumer_checks` command the release-plan result recorded against the current checkout/target, and inspect
   the live deployed destination stage(s) (Release operation guidance). Keep checkout-clean `consumer_checks` distinct
   from live-target checks; keep source synchronization, artifact identity, operation/migration receipt and real consumer
   behaviour as separate facts in `summary` (Consumer delivery evidence guidance). Where data or schema migrations ran,
   verify post-migration data integrity, existing-data compatibility, and `migrate-after` cleanup (or record deferred
   cleanup as an open item in `assumptions` with owner and due stage). A source or local test pass does not discharge a
   deployed interaction you did not observe.
3. Browser surface, per required clause record: the consumer entry reached after authentication, the account or
   target, the visible feature, the action and its outcome. Keep non-secret routing state. Prefer real browser-based
   verification via any reachable OS browser binary/script or host browser tool (with private authenticated session
   handoff) and real live integration calls using discovered or privately wired credentials over leaving checks
   manual. Require app chrome or branding only when the spec asks; an embedded feature can satisfy its accepted
   boundary.
4. Classify every selected case in `summary` passed, failed, blocked, not-run or justified N/A (Deployment and
   handoff guidance); reconcile each affected requirement clause with its case, required surface and due phase,
   checked surface, candidate, status and evidence. A pass on another surface only supports (for example dev when prod
   is required); source, HTTP or DOM structure alone cannot close a rendered interaction. A case not yet due keeps its phase,
   owner and prerequisites. Check that no clause or case was dropped; claim no requirement met while a required
   observation is unrun. On a follow-on run, confirm Case C-<n>'s delta live and verify unchanged master behaviour stays
   regression-clean.
5. A blocked or unknown check stays incomplete. Keep earlier receipts; do not release or rerun migrations blindly.
6. A case needing a signed-in browser or a person's action this host cannot perform: do not loop on it. Verify every
   other case first and record it as an open item in `assumptions` (who does what, where, and what they report). Only
   when the release cannot be accepted without it, report `blocked`, `awaiting` kind `present`, asked once: step 1
   reaches the consumer entry (menu entry or URL path) and says what to answer if it is missing or hidden; `report`
   is a fill-in list, one yes/no line per case with what to look for (`2. after <action>, <what shows>: yes/no`).
   When a primary requested live check still lacks an API key, sign-in, or human prerequisite after rummaging existing
   credential bindings/env var names and authorized CLI provisioning, include exact guided steps in `awaiting` (or
   in the open item's `settle` if independent work continues): what is needed and which test it unblocks, exact
   console/settings path or command (with required scopes) to obtain or create it, how to supply it safely without
   exposing secrets, and what reply resumes verification. The run's exclusions bind the run, not the person: ask what
   they changed. On the reply, recheck only the cases it
   answers, against the same release; an unanswered case is not-run, an open item for handoff quoting the reply, and
   the stage continues. Block again only when it answers none, or a required delivery-contract behavior obligation
   still has no passed observation (ask then only its lines).
7. Isolated run: this stage cannot return (Which checkout release-verify observes). A defect the checks find in the
   delivered result goes through `add-work` with one corrective work item; release then returns the fix. Write
   nothing inside the user's checkout (a file there makes the return receipt stale and blocks handoff).
8. Local-only work: verify the current local candidate and its consumer behaviour; external activation N/A does not
   make these checks N/A.
9. A material change to code, tests, fixtures, configuration, migrations or target invalidates the observations it
   affects: rerun those, reuse the rest only with identity and relevance stated.
10. `lessons`, each in detail: `learned`, `considerations` (decisions and risks that matter), `open_next` (what a
    later run should pick up). ShipLoop commits them as the run's learnings, read at intake.
11. Update KNOWLEDGE/environment.md in place with any target, command or access fact the release showed that the file
    lacks or states wrongly (## Targets and runtimes, ## Commands, ## Access and accounts); the observations themselves
    go in `summary`. Also update ## Release and promotion in place when promotion order, settings parity or migration steps changed.
""",
    "operations": """\
1. Reopen the observability coverage in KNOWLEDGE/environment.md and KNOWLEDGE/architecture.md; cite the sections used in
   `evidence_refs`. Use the plan concerns assigned to operations when checking the running system.
2. Check each against the running system and record in `summary`: monitoring, alerting, log and diagnostic access,
   recovery ownership (who restores and how; rollback or forward-repair works across active destination stages and
   migrated data), support documentation, deferred `migrate-after` or fixture cleanup, and revalidation needs (Deployment
   and handoff guidance). Read back one handled message's record by its correlation ID, and one health check result,
   where the plan designed them. A plan or configuration file is not evidence the service is observed and supported.
3. Map each relevant event to its authoritative owner, existing sink and operator retrieval (Service discovery
   guidance), successful and failed logins included where the system authenticates. An inaccessible log is an
   evidence gap, not proof of no logging.
4. Close only evidenced gaps this run owns. Duplicate no provider logs; treat not every failure as an incident; keep
   the required audit-failure and recovery policy.
5. Write the log and audit retrieval and recovery locators (standing facts, replacing an earlier entry in place) to
   KNOWLEDGE/environment.md (Service handoff guidance); the observation date and this run's open limits go in `summary`.
6. A justified N/A in `summary` only after assessing the actual operational boundary: what you assessed, why it does
   not apply.
7. Name the release-plan and system-test-author records you rely on (latest done after the last accepted add-work;
   OUTER test-planning handshake) with locators in `evidence_refs`. A material change to code, tests, fixtures,
   configuration or target invalidates the observations it affects: rerun those, reuse the rest only with identity
   and relevance stated. An already-due obligation still failed, blocked or unrun stays open, named in `summary`
   with its owner; repair it with no new positive observation.
""",
    "handoff": """\
1. `summary`, one line each, evidence in `evidence_refs`: source (and its return), tests, integration, release,
   consumer behaviour, operations (Deployment and handoff guidance). Base each on a current observation; an intent,
   stale green result or conversation summary is not evidence. Name the release-plan and system-test-author records
   relied on (latest done after the last accepted add-work; OUTER test-planning handshake), locators in
   `evidence_refs`.
2. Classify every selected case passed, failed, blocked, not-run or justified N/A; reconcile each requirement clause
   with its case, required surface and due phase, checked surface, candidate, status and evidence. A pass on
   another surface only supports; source, HTTP or DOM structure alone cannot close a rendered interaction. A case
   not yet due keeps its phase, owner and prerequisites; missing due evidence stays incomplete. Claim no
   requirement met while a required observation is unrun.
3. State where release-verify's consumer checks ran (the packet's "Consumer checks (release-verify)" line) or that
   none ran. Checks that ran in the work area did not observe the user's checkout: list that as a limit.
4. `summary` lists every open item still unverified (product-acceptance's `unverified` list, open `assumptions` (`A<n>`), and every other stage's
   result), each with who does what and what they report back; add follow-up work, blockers and revalidation
   conditions.
5. Isolated run: handoff needs a current return receipt. If release did not return the candidate, run the packet's
   `plan-return` (`return-plan.md`), decide every undecided path with review-return, run its return command (Workspace return guidance);
   receipt path in `evidence_refs`.
6. From the returned project, without the run directory, check the knowledge survives: durable documentation links
   resolve in the returned repository (KNOWLEDGE/spec.md, KNOWLEDGE/environment.md, KNOWLEDGE/architecture.md); the AD-<n> entries
   in KNOWLEDGE/architecture.md hold the current service decisions, ownership, unresolved boundaries and revalidation
   conditions (Service discovery guidance); their source and check locators open for a fresh reader. Keep the prior
   baseline's as-of account (Current-system baseline guide). Fix a broken link or missing entry in KNOWLEDGE/ now.
   Work-item context and earlier result references are not a durable index.
7. Read release-verify's `lessons` (quoted in the hand-offs); carry its open-next items into the follow-up work in
   `summary` and report any conflict with what you observed.
8. List in `follow_on` what this run leaves for a later run, one entry for each leftover in `summary`, the lessons'
   open-next items, the unverified outcomes and the open assumptions: its `class`, a `statement`, the `source` record it
   comes from, the request sentence S<n> a `gap` maps to ("" for any other class) and what `needs` to close it. Classes:
   `gap` (a request outcome left unmet, or an assumption found refuted, that needs no person's answer), `decision` (a
   choice about the spec or scope only a person can make), `person` (a person must supply a key, grant, or confirmation; put what is needed, exact console/settings navigation or command to obtain or create it, and safe handoff steps in `needs`),
   `capability` (closable only where a capability this run lacked exists), `extension` (optional scope beyond the
   request), `debt` (a small hygiene item in scope), `note` (knowledge for a later change; nothing is open). `[]` when
   nothing remains. A `gap` or a `decision` makes ShipLoop write a request for a follow-on run and print the command
   that starts it; ShipLoop starts nothing.
""",
}


IMPROVE_SCOPES = {
    "intake": "the scope, authority, consumer, and unanswered-question record",
    "discovery": "repository/environment facts, initial-baseline evidence and classification, conventions, reuse findings, and material gaps",
    "research": "source-backed conclusions, uncertainty, and reuse recommendations",
    "spec": "behavior, acceptance lines, non-functional requirements, existing-spec reconciliation, failure boundaries, and consumer outcomes",
    "test-strategy": "independent test/risk strategy, required test boundaries and their procedures",
    "plan": "the newly created steps and dependency graph, readiness/done conditions, and correction routes",
    "prepare": "environment readiness evidence or its justified N/A disposition",
    "step-plan": "the newly created bounded steps and their ordered dependencies, criteria, test commands, expectations, step skills, conventions and diagnostic obligations",
    "test-spec": "the test cases, their procedures, independent oracles, RED/GREEN definitions and command IDs",
    "validate-existing": "the expectation checks, preparatory fixes and environment repairs",
    "implement": "one implementation step's diff: its task and criteria, scope, code contracts, diagnostics, error behaviour, architecture fit and skill use",
    "test": "the item's executable tests, their oracles and suite registration, and the passing command evidence",
    "document": "one implementation step, built, tested and documented: its task and criteria, its tests and their oracles, its docs, scope, code contracts, diagnostics, error behaviour, architecture fit and skill use",
    "reflect-and-revise": "durable learning, the revised queue, the skill decision, pending obligations and revalidation conditions",
    "system-test-author": "whole-product/system test cases and fixtures",
    "system-test": "executed system-boundary evidence and its prerequisites",
    "product-acceptance": "whole-product acceptance assessment and correction needs",
    "release-plan": "target/authority/recovery/check plan without executing release",
    "release-check": "final candidate readiness and pre-release evidence",
    "release": "the authorized release outcome or justified N/A disposition",
    "release-verify": "post-release target and consumer/runtime evidence",
    "operations": "operational-readiness evidence or justified N/A disposition",
    "handoff": "final evidence, limits, durable knowledge, and remaining obligations",
}


IMPLEMENTATION_STAGES = stage_spec.with_block("code-craft")


BACKCHAIN_STAGES = stage_spec.with_block("backchain")
TEST_DECISION_STAGES = stage_spec.with_block("test-decision")
TEST_FACILITY_HANDOFF = """\
Test facilities (Reusable test facilities): reuse, configure or extend the existing frameworks and helpers before
defining the smallest missing facility. Read the selected skill and MCP references first; never assume a named skill
or MCP is available or authorized. Record each facility's definition locator, interface, readiness or gap, owner and
revalidation condition in the repository test documentation and in evidence_refs. A stage that writes work_items
also puts the locator in the affected item's context. The stage that owns missing prerequisite work builds and
validates it, within its scope, before the checks that depend on it. Readiness is not test execution; a later stage
reopens the recorded definition instead of inventing another facility.
"""
TEST_DECISION_HANDOFF = """\
Test decisions: reopen the item's test decision and the harness and suite decisions in KNOWLEDGE/environment.md. In the
summary, say which decisions you retain, refine or supersede, and why; put their locators and the step plan's in
evidence_refs. Reassess a missing decision here. A recorded completion does not prove a harness, fixture or target
still works.
"""
OUTER_TEST_HANDOFF = """\
OUTER test plans (OUTER test-planning handshake): the current plans are the latest done system-test-author and
release-plan records after the most recent accepted add-work; pending and blocked results are not plan
authority, and earlier records are history to revalidate. Name the plan you rely on and put its action, result and
plan locators in `evidence_refs`. Revalidate it for the current candidate and target before relying on it. Recover
a missing plan or report the incomplete or corrective outcome; never guess a command, drop required coverage, or
deploy to make a check available. A plan is not execution evidence. A material change to code, tests, fixtures,
configuration or target invalidates the observations it affects: rerun them through the authorized route, and reuse
unaffected evidence only with its identity and relevance stated.
"""
def plugin_skills_root() -> Path:
    """The skills directory of this plugin install: where the Improve card and its Until Loop runtime sit."""
    return Path(__file__).resolve().parent.parent.parent


def installed_improve_card() -> Path:
    """The Improve card installed beside ShipLoop in this plugin install, by file location (never a name or PATH search).

    Whether it is usable is ``shiploop_standalone_improve.resolve_skill``'s decision, not this function's.
    """
    return plugin_skills_root() / "improve" / "SKILL.md"


# A Backchain stage prints ShipLoop's Backchain planning guide and the record-only `backchain-check`, and nothing else
# about Backchain.  The standalone Backchain skill, and with it the run option `backchain_passes` and every Backchain
# child it could offer (a whole `plan`/`draft`, a read-only `review`/`audit`, a `repair`/`revise`), was retired by owner
# decision on 2026-11-16: the 2026-11-15 value study (docs/experiments/backchain-value-20261115/RESULTS.md) and the
# premise review (docs/backchain-efficiency-journal-2026-11.md, Round 15) found current models plan as well without it,
# at a tenth of the tokens.  The guide's dependency audit is ShipLoop's own and stays.
#
# What the check reads is said in these words wherever a packet tells the host to run it.  The 2026-11-15 default round
# (LEARNINGS.md): at spec the host ran the check on docs/shiploop/spec.md ("after each candidate revision"), was refused
# as not JSON, then wrote a one-step graph and re-ran that one file at plan, step-plan and product-acceptance only to have
# a receipt at each; the four receipt folders hold the same candidate hash.
_BACKCHAIN_CHECK_READS = (
    "The printed `backchain-check` reads only a candidate graph in the plan graph format, a JSON file (Backchain\n"
    "planning guide, \"Plan graph format\"), never a spec, a Markdown note or a prose plan. Run it after each\n"
    "revision of a graph you wrote, and write none only to run it; a failure is a finding. Cite its receipt in\n"
    "`evidence_refs`.")
_BACKCHAIN_CHECK = _BACKCHAIN_CHECK_READS + "\n"
_BACKCHAIN_ROUTE = """\
Follow the packet's Backchain planning guide for this stage's scoped outcome,
prerequisite and consumer review. Carry selected requirement sections and test
locators through the plan and existing result/context fields.

"""


def _backchain_guidance(stage: str) -> str:
    """The route paragraph of a Backchain stage whose duty does not fold it in: the planning guide's route and the
    record-only graph check."""
    if stage not in BACKCHAIN_STAGES:
        raise ValueError(f"not a Backchain stage: {stage!r}")
    return _BACKCHAIN_ROUTE + _BACKCHAIN_CHECK


# The Backchain item of the spec and plan duties (packet re-cut, 2026-10-11): the stages whose duty folds the Backchain
# route, so prompt() prints no second copy of it.  The other Backchain stages still print _backchain_guidance.
BACKCHAIN_FOLDED_STAGES = ("spec", "plan")
_BACKCHAIN_ITEM_PLAN = (
    """\
Run the dependency audit of the Backchain planning guide.
    """ + _BACKCHAIN_CHECK_READS.replace("\n", "\n    ") + """
    Keep material findings visible in `summary`. Carry the selected requirement sections and test locators through
    the plan and the items' `context`.""")
_BACKCHAIN_ITEM_CHECK = (
    """\
Check outcomes and missing prerequisites with the Backchain planning guide.
    """ + _BACKCHAIN_CHECK_READS.replace("\n", "\n    "))


def _backchain_item(stage: str) -> str:
    """The Backchain item text of the spec or plan duty."""
    return _BACKCHAIN_ITEM_PLAN if stage == "plan" else _BACKCHAIN_ITEM_CHECK


def _require_stage(stage: str) -> None:
    if stage not in DUTIES:
        raise ValueError(f"unknown navigator stage: {stage!r}")


def _require_delegation(delegation: str) -> None:
    if delegation not in DELEGATIONS:
        raise ValueError(f"unknown navigator delegation: {delegation!r}")


def _require_planning_review(planning_review: str) -> None:
    if planning_review not in stage_spec.PLANNING_REVIEW_MODES:
        raise ValueError(f"unknown planning review option: {planning_review!r}")


# Inline runs replace only the worker paragraph of the implement duty; the worker text above stays the single source
# for the delegated route.
_INLINE_DUTY_PARAGRAPHS = {
    "implement": ((_IMPLEMENT_WORKER, _IMPLEMENT_INLINE),),
}
for _stage, _pairs in _INLINE_DUTY_PARAGRAPHS.items():
    for _delegated, _inline in _pairs:
        if DUTIES[_stage].count(_delegated) != 1:
            raise RuntimeError(f"navigator {_stage} duty lost its delegated worker paragraph")

_PLANNING_HANDOFF = (
    "Preserve this planning pass's key reference statements, decisions, constraints and acceptance "
    "context in its summary and registered material. At plan and step-plan, consolidate applicable "
    "upstream material for a fresh execution context as supporting references, not a replacement "
    "assignment or a restatement of the user prompt. The dispatch step task/ready/done contract remains "
    "the sole worker directive. Register every produced planning file and required source as an absolute "
    "reference in evidence_refs; an unrecorded conversation is not a planning handoff."
)
_INLINE_PLANNING_DIRECTIVE = (
    "The dispatch step task/ready/done contract remains the sole worker directive.",
    "Each reviewed step's task/ready/done criteria remain its sole execution directive.",
)


def _inline_planning_handoff() -> str:
    return _PLANNING_HANDOFF.replace(*_INLINE_PLANNING_DIRECTIVE)


def _item_commit_rule(execution_mode: str | None) -> str:
    """The item commit rule document prints: ShipLoop's rule, then what happens to a file it leaves."""
    left = (stage_spec.item_left(execution_mode) if execution_mode else
            "Any other changed file is not part of the item commit: if the product needs one, report send-back so the "
            "step plan declares it; otherwise delete generated output the product does not need.")
    return stage_spec.ITEM_COMMITS + " " + left


def _one_step_reflect_and_revise(text: str, item: str) -> str:
    """The reflect-and-revise duty with items 2 and 3 in their one-step one-item form (``_REFLECT_AND_REVISE_ONE_STEP``)."""
    start = text.index("2. **Queue** (Reflect-and-revise mapping guidance).")
    end = text.index("4. **Commit nothing.**")
    # Item 4 names item 3.7, which the short form folds into item 3.
    tail = text[end:].replace("(and the skill, item 3.7)", "(and a created or updated skill, item 3)")
    return text[:start] + _REFLECT_AND_REVISE_ONE_STEP.replace("<<item>>", item) + tail


def duty(stage: str, *, delegation: str = ASK_AGENT, planning_review: str = "stage",
         execution_mode: str | None = None, one_step_item: str | None = None, interactions: bool = True) -> str:
    """Return one stage duty with the run's implementation-route paragraph.

    ``planning_review`` is the run's option (see stage_spec.PLANNING_REVIEW_MODES): ``stage`` renders the
    text below unchanged, ``none`` swaps the sentences that promise an Improve stage the run will not start
    (see _NO_REVIEW_SWAPS).  The literal default ``stage`` keeps catalog renders independent of the option's
    default.  ``execution_mode`` (state key ``execution_mode``) picks what the commit rule says about a file the
    item commit leaves.  ``one_step_item`` is the
    item's ID when the run has one work item with one step and no pending item (``shiploop_loops.one_step_run``): the
    reflect-and-revise duty then prints items 2 and 3 short; every other stage ignores it.  ``interactions`` False (the
    navigator's ``names_interactions`` found no cue in the request or the step-plan item) leaves duty 9's interaction
    bullet out. Duty 3's UI criterion rule remains conditional on the step changing visible UI, not on the cue.
    """
    _require_stage(stage)
    _require_delegation(delegation)
    _require_planning_review(planning_review)
    text = DUTIES[stage]
    if stage == "reflect-and-revise" and one_step_item:
        text = _one_step_reflect_and_revise(text, one_step_item)
    if not interactions:
        text = text.replace(_PLAN_RECORD_INTERACTIONS, "")
    if _BACKCHAIN_ITEM in text:
        text = text.replace(_BACKCHAIN_ITEM, _backchain_item(stage))
    if _ITEM_COMMIT in text:
        text = text.replace(_ITEM_COMMIT, _item_commit_rule(execution_mode))
    if delegation == AGENTS and stage == "implement":
        text = text.replace(_IMPLEMENT_WORKER, _IMPLEMENT_AGENTS)
    elif is_inline_producer(delegation) and stage in _INLINE_DUTY_PARAGRAPHS:
        for delegated, inline in _INLINE_DUTY_PARAGRAPHS[stage]:
            text = text.replace(delegated, inline)
    if delegation == AGENTS and stage in READ_ONLY_FANOUT_STAGES:
        text = text.rstrip("\n") + "\n\n" + READ_ONLY_FANOUT_NOTE + "\n"
    if delegation == AGENTS and stage in FAILURE_DIAGNOSIS_FORK_STAGES:
        text = text.rstrip("\n") + "\n\n" + FAILURE_DIAGNOSIS_FORK_NOTE + "\n"
    return _swapped(text, stage, planning_review)


# Planning review option ``none``: sentences that promise an Improve stage after a planning stage the run starts
# none for, each swapped for text that does not.  One table of (stage, old, new) rows; ``*`` is text that
# packets of several stages carry (COMMON, the interaction guide, the inline planning handoff).  A row applies only for the recorded mode ``none``, so the stage-mode text is the text
# above, byte for byte.  Each ``old`` must occur exactly once in every stage-mode text it occurs in (the
# delegations and the plan's Backchain call are separate texts) and in at least one: the import-time check in
# _check_swaps fails when an edit to the text above leaves a row matching nothing or twice.
def _graph_order(stages: "frozenset[str]") -> list[str]:
    return [name for name in STAGES if name in stages]


_NONE_REVIEWED = ", ".join(_graph_order(stage_spec.reviewed_stages("none")))
_NO_REVIEW_SWAPS = (
    ("*", """\
after planning results (spec, test-strategy, plan, step-plan,
system-test-author, release-plan; step-plan only for the first work item and
after a send-back), after each step's document stage (the step's code, tests""",
     "after planning results (" + _NONE_REVIEWED + "),\n"
     "after each step's document stage (the step's code, tests"),
)


def _stage_texts(stage: str) -> list[str]:
    """The stage-mode texts a swap row for ``stage`` may match: both delegations, and the plan's Backchain call."""
    if stage == "*":
        return [COMMON, INTERACTION_DESIGN, _inline_planning_handoff()]
    texts = [duty(stage, delegation=delegation) for delegation in DELEGATIONS]
    if stage in BACKCHAIN_STAGES:
        texts.append(_backchain_guidance(stage))
    return texts


def _check_swaps(rows: "tuple[tuple[str, str, str], ...]") -> None:
    """Fail at import when a swap row matches nothing, matches twice in one text, or names a stage the option skips."""
    for stage, old, new in rows:
        if stage != "*" and stage not in stage_spec.PLANNING_CHOICE_STAGES:
            raise RuntimeError(f"navigator planning review swap names a stage the option does not cover: {stage!r}")
        counts = {text.count(old) for text in _stage_texts(stage)}
        if counts not in ({1}, {0, 1}) or old == new:
            raise RuntimeError(f"navigator planning review swap for {stage!r} no longer matches its text once: "
                               f"{' '.join(old.split())[:70]!r}")
    # COMMON's schedule list is the stage-mode reviewed list, in graph order
    if ", ".join(_graph_order(stage_spec.reviewed_stages("stage"))) not in " ".join(COMMON.split()):
        raise RuntimeError("navigator COMMON lists a schedule other than the stage-mode reviewed stages")


def _swapped(text: str, stage: str, planning_review: str) -> str:
    """``text`` with the rows for ``stage`` applied when the run's planning review option starts no child there."""
    if planning_review != "none":
        return text
    for row_stage, old, new in _NO_REVIEW_SWAPS:
        if row_stage == stage:
            text = text.replace(old, new)
    return text


_check_swaps(_NO_REVIEW_SWAPS)


def common_text(planning_review: str = stage_spec.DEFAULT_PLANNING_REVIEW) -> str:
    """COMMON as the run reference file prints it: its Improve schedule is the one the run's planning review option starts.

    The producer packets print STAGE_RULES, not COMMON, so the swap row for ``*`` reached no text until the reference
    file applied it here; before, a ``none`` run's reference listed the planning results the engine never reviews.
    """
    _require_planning_review(planning_review)
    return _swapped(COMMON, "*", planning_review)


# What stands in the duties where the Backchain route paragraph stood, in a packet that prints the paragraph after the
# result template (the print-order unit: a lookup the packet file repeats whole goes behind the required text).
BACKCHAIN_STUB = "Backchain: the route's paragraph follows the result template."


def _prompt_parts(stage: str, *, delegation: str, planning_review: str,
                  execution_mode: str | None, one_step_item: str | None = None,
                  interactions: bool = True) -> list[tuple[str, str]]:
    """The producer instruction as ``(kind, text)`` parts in print order; ``prompt`` joins them.

    ``kind`` is ``duty``, ``backchain`` (the route paragraph of a Backchain stage whose duty does not fold it in),
    ``craft`` or ``rules``.
    """
    parts = [("duty", duty(stage, delegation=delegation, planning_review=planning_review,
                           execution_mode=execution_mode, one_step_item=one_step_item,
                           interactions=interactions))]
    # The shared blocks (interaction design, planning hand-off, work-item context, test facilities, test decisions,
    # OUTER test plans, selected-case reconciliation) are folded into the duties of the stages they applied to
    # (packet re-cut, 2026-10-11, R2/R3), so none prints here.  The constants stay as the one worded copy.
    if stage in INLINE_AUDIT_STAGES and is_inline_producer(delegation) or stage in AUDIT_LINE_STAGES:
        pass  # no route paragraph: the guide and the graph check print with the packet's locators
    elif stage in BACKCHAIN_FOLDED_STAGES:
        pass  # the Backchain item is folded into the duty
    elif stage in BACKCHAIN_STAGES:
        parts.append(("backchain", _swapped(_backchain_guidance(stage), stage, planning_review)))
    if stage in IMPLEMENTATION_STAGES:  # implement only: where product code is written (owner, 2026-10-11)
        parts.append(("craft", CODE_CRAFT))
    parts.append(("rules", STAGE_RULES))
    return parts


def prompt(stage: str, *, delegation: str = ASK_AGENT,
           planning_review: str = "stage", execution_mode: str | None = None,
           one_step_item: str | None = None, interactions: bool = True) -> str:
    """Return the single current producer instruction for a navigator graph stage.

    The navigator always passes the run's delegation and planning review option; the ask-agent default keeps
    catalog renders identical to runs recorded before the delegation setting existed, and the catalog renders the
    default of each option.
    """
    _require_stage(stage)
    _require_delegation(delegation)
    _require_planning_review(planning_review)
    return "\n\n".join(text for _, text in _prompt_parts(
        stage, delegation=delegation, planning_review=planning_review,
        execution_mode=execution_mode, one_step_item=one_step_item, interactions=interactions))


def prompt_split(stage: str, *, delegation: str = ASK_AGENT,
                 planning_review: str = "stage", execution_mode: str | None = None,
                 one_step_item: str | None = None, interactions: bool = True) -> tuple[str, str]:
    """``(prompt text, Backchain route paragraph)`` for a packet that prints the paragraph behind its result template.

    The first holds everything ``prompt`` returns, with ``BACKCHAIN_STUB`` where the paragraph stood; the second is the
    paragraph, or "" for a stage without one.  Joined back in place of the stub, the two are exactly ``prompt``.
    """
    _require_stage(stage)
    _require_delegation(delegation)
    _require_planning_review(planning_review)
    parts = _prompt_parts(stage, delegation=delegation,
                          planning_review=planning_review, execution_mode=execution_mode, one_step_item=one_step_item,
                          interactions=interactions)
    moved = next((text for kind, text in parts if kind == "backchain"), "")
    return ("\n\n".join(BACKCHAIN_STUB if kind == "backchain" else text for kind, text in parts), moved)


# Inline runs have no dispatcher steps or worker packets; the
# ask-agent wording above stays the single source for the delegated route.
_INLINE_IMPROVE_REPLACEMENTS = (
    ("user prompt nor a second worker directive. The dispatch step's task/ready/done\n"
     "contract remains the sole assignment.",
     "user prompt nor a second directive. Each reviewed step's task/ready/done\n"
     "criteria remain its sole assignment."),
)


PLANNING_REVIEW_FOCUS = """\
Planning review focus. This planning result is
the contract that later stages build on and that no other review sees until the
end. Look for these conditions and fix them within scope:
""" + REVIEW_FOCUS_CONDITIONS + """\
On follow-on Case C-<n> (RUN/case-spec.md), verify scope matches the C-<n> delta; never demand reimplementing unchanged master work.
Follow route and user/repo history rules. Reuse other history and green checks
only with unchanged inputs and no finding or rule requiring a repeat. A finding-free pass is trivial.
"""
_SENT_BACK_REVIEW_FOCUS = PLANNING_REVIEW_FOCUS.replace(_WEAKENED, _WEAKENED + _ASKED_CHANGE)


def planning_review_focus(sent_back: bool) -> str:
    """``PLANNING_REVIEW_FOCUS``; for the review of a step plan that was sent back, with ``_ASKED_CHANGE``."""
    return _SENT_BACK_REVIEW_FOCUS if sent_back else PLANNING_REVIEW_FOCUS


END_REVIEW_FOCUS_HEAD = """\
End-of-work code review focus. Across every executed work item's change, trace
each new or changed public entry point with a valid, a boundary and an invalid
input, then review the change against the rubric below and for:
- code whose only check is a source search, not a run;
- a parser that checks each field but not how they combine;
- a language pitfall handled in one place and not everywhere it applies;
- a failure state that does not name the user's next action;
- a mutant disposition a test stage recorded (equivalent, out-of-scope,
  not-exercisable) that a later edit made untrue, or a kill claimed with no run.
- on follow-on Case C-<n>, edits or new checks that reimplement unchanged master
  work instead of scoping to RUN/case-spec.md's delta;
- unwired cross-item entrypoints, hollow async/readback seams, stubs, or variant/
  `[0]` drops;
Fix violations within scope; each fix comes with a test that fails before it.
Leave spec.md as the steps, step-plan rewrites and owner-note rewrites left it;
route a gap to the queue or an open item.
A pass that finds no material violation is trivial.
"""
END_REVIEW_FOCUS = END_REVIEW_FOCUS_HEAD + "\n" + CODE_CRAFT

REFLECT_REVISION_REVIEW_FOCUS = """\
Mid-run reflection and queue-revision review focus. Further work items remain,
and this reflect-and-revise changed either remaining work_items or docs/shiploop/spec.md:
- verify any docs/shiploop/spec.md change accurately reflects delivered behaviour
  and keeps active R-<n> IDs and retired requirements consistent with completed work;
- verify any revised remaining work_items preserve pending requirements (and
  on follow-on Case C-<n> stay scoped to RUN/case-spec.md without reimplementing
  unchanged master R-<n>), open assumptions, follows mappings, and accurate
  context without dropping or duplicating work;
- verify KNOWLEDGE/environment.md names commands that passed at this item's
  test stage under ## Commands (or explains why not) and the skill decision fits.
A pass that finds no material violation is trivial.
"""

# The per-step Improve review's focus (owner decision 2026-10-10: an Improve stage reviews every accepted implement step,
# whatever the planning review option says).  The step's tests are written later, so this review is the only check of
# the step's code before them; it carries the Code craft rubric verbatim because the child reads no other file reliably.
IMPLEMENT_STEP_REVIEW_FOCUS_HEAD = """\
Implementation step review focus. This result is one step of the item's step
plan, built, tested and documented: its test stage built out the step's test-spec
cases and every recorded command passed, and its document stage updated the docs
and the knowledge home. Review the step's change since its Review base (below),
its code, tests, docs and knowledge together, and fix, within the item's paths
and KNOWLEDGE, any of these:
- the change does not do the step's task, misses a criterion as the spec's R-<n>
  states it, or does work no criterion asks for (a later step's work, a feature
  the item does not request);
- a file changed outside the item's paths, or unrelated work reverted or
  reformatted;
- a new or changed public entry point that does not check its arguments before
  any effect, swallows an error or returns a success default (Code craft 2), or
  a server one declaring no access or sharing posture;
- a path through a new or changed public entry point that is wrong, unhandled or
  untested: walk one valid, one boundary and one invalid input to its return,
  error or side effect, and title the test it needs `<ID> (<letter>)` under the
  case it extends;
- a criterion this step serves that no passing command confirms and that you
  have not confirmed by inspection after your last edit (one whose condition
  needs a run is confirmed only by a passing run);
- a language or library behaviour the change relies on and no command has
  exercised (comparison and case rules, null and empty values, visibility,
  ordering): probe it in one line or read its primary documentation;
- a public function with no contract docstring, a comment restating code, or
  dead code (rules 3-4);
- code outside KNOWLEDGE/architecture.md's ## Structure or ## Conventions with
  no new AD-<n>; a name that collides, is exported wider than needed, or adds a
  shadowed module-level definition (rule 8);
- authoritative state changed outside its message's handler, a `### Messages`
  row this step builds with no handler, or an `Otherwise` or
  `If repeated, late or lost` cell with no test;
- a near-copy of existing logic, a unit an existing one could serve
  (consolidate genuine duplicates within the item's scope rather than adding
  another copy), newly orphaned imports/variables in changed files, or a
  dependency, option or fallback with no present need (rules 1, 9);
- an undiagnosable failure, user-facing text built from fragments or bypassing
  the catalog (rules 6-7); for a UI step, a plain interaction where the plan
  calls for a rich one (rule 5), or one that drops state announcement,
  refused-action feedback or selection state for assistive technology;
- a step skill the packet lists, unused or misused with no reason in the result;
- a test that asserts the code's current behaviour instead of its case's oracle,
  a behaviour of the step no test checks, or a doc that disagrees with the code;
- a KNOWLEDGE line the code or tests contradict, or something the step showed
  that KNOWLEDGE does not record (a clarified requirement, a decision, a
  command): fix it in place; spec.md takes only new lines ending with the step's
  mark inside an R-<n> the committed spec holds;
- on follow-on Case C-<n>, changes that reimplement unchanged master R-<n>
  instead of scoping to RUN/case-spec.md's delta;
- hollow async/readback seams or stubs, partial variant or `[0]` truncation,
  unregistered UI surfaces, or internal-only proof of a public R-<n>;
- the step's Proof failing or not testing its criteria (a skipped file, a later
  step's work), or a new unwaived lint finding on a changed line, after your
  last edit.
Each fix that changes behaviour adds a test that fails without it, as a sub-case
of the closest case, listed in the final result's `added_tests`
(`{"id": "<case ID> (a)", "command": "<its recorded command>"}`), and corrects the
docs it affects; change an existing test only for an independent reason you
record, and never weaken, delete or skip one.
Do not start a later step or edit the Proof. After each edit rerun the step's
recorded commands and ShipLoop's lint (its command is under Commit when the run
lints), and record their exit codes: ShipLoop lints the lines you changed and
reruns the commands when it imports this review. Leave your edits uncommitted:
once this review is accepted, ShipLoop commits them with the step's code, tests
and docs as the step's one commit. A pass that finds none of these is trivial.
"""
IMPLEMENT_STEP_REVIEW_FOCUS = IMPLEMENT_STEP_REVIEW_FOCUS_HEAD + "\n" + CODE_CRAFT


# A review that covers several steps names them: the ask-agent route's one implement action builds every step of the plan,
# and the inline route's item review (rule item) follows the item's last step.  Each pair swaps a per-step sentence for
# one worded for the steps ``{steps}`` and their ``{paths}`` (``for_steps``); a one-step item keeps the text above.  ``_check_for_steps`` fails at
# import when an edit to that text leaves a pair matching nothing or twice.
_STEPS_WORDING = (
    ("Implementation step review focus. This result is one step of the item's step\n"
     "plan, built, tested and documented: its test stage built out the step's test-spec\n"
     "cases and every recorded command passed, and its document stage updated the docs\n"
     "and the knowledge home. Review the step's change since its Review base (below),\n"
     "its code, tests, docs and knowledge together, and fix, within the item's paths\n"
     "and KNOWLEDGE, any of these:\n"
     "- the change does not do the step's task, misses a criterion as the spec's R-<n>\n"
     "  states it, or does work no criterion asks for (a later step's work, a feature\n"
     "  the item does not request);\n"
     "- a file changed outside the item's paths, or unrelated work reverted or\n"
     "  reformatted;\n",
     "Implementation step review focus. This result is steps {steps} of the item's step\n"
     "plan, built, tested and documented: its test stage built out their test-spec\n"
     "cases and every recorded command passed, and its document stage updated the docs\n"
     "and the knowledge home. Review the diff of the paths of these steps ({paths}) and\n"
     "KNOWLEDGE since the first step began, their code, tests, docs and knowledge\n"
     "together, and fix, within those paths and KNOWLEDGE, any of these:\n"
     "- the change does not do a step's task, misses a criterion as the spec's R-<n>\n"
     "  states it, or does work no criterion asks for (another item's work, a feature\n"
     "  the item does not request);\n"
     "- a file changed outside these paths, or unrelated work reverted or\n"
     "  reformatted;\n"
     "- two steps that conflict, or disagree at an interface they share;\n"),
    ("- the step's Proof failing or not testing its criteria (a skipped file, a later\n"
     "  step's work), or a new unwaived lint finding on a changed line, after your\n"
     "  last edit.\n",
     "- a recorded check command that fails, or a new lint finding on a changed line\n"
     "  with no waiver, after your last edit.\n"),
    ("one implementation step, built, tested and documented: its task and criteria,",
     "implementation steps {steps}, built, tested and documented: their tasks and criteria,"),
)


def for_steps(text: str, steps: str, paths: str) -> str:
    """``text`` (the implement review focus, the implement Improve prompt) worded for the steps ``steps`` that one action
    built, with their ``paths``; a sentence of ``_STEPS_WORDING`` that ``text`` does not hold is left out."""
    for old, new in _STEPS_WORDING:
        text = text.replace(old, new.format(steps=steps, paths=paths))
    return text


def _check_for_steps() -> None:
    texts = [IMPLEMENT_STEP_REVIEW_FOCUS, _improve_prompt("document")]
    for old, _new in _STEPS_WORDING:
        if sum(text.count(old) for text in texts) != 1:
            raise RuntimeError("the several-steps wording no longer matches the implement review text once: "
                               + repr(" ".join(old.split())[:70]))


# The fixed part of every Improve review's prompt (efficiency plan U18): no handoff prints it any more; it is carried word for
# word by skills/improve/references/shiploop-review-inputs.md (one section per condition; the route's core states what every
# review applies), which test/improve-route.test.py keeps in step.
# ``improve_prompt`` composes the opening, the scope sentence, the HEAD, the stage's paragraphs and the TAIL;
# ``improve_stage_prompt`` is what a handoff prints of it: the scope sentence and the stage's paragraphs.
_IMPROVE_OPENING = "This producer attempt has returned a result; its parent action now awaits Improve.\n"
IMPROVE_REVIEW_INPUTS_HEAD = """\
selected skill card and follow the Until Loop runtime bound by that card.  Use the
parent-provided candidate scope, prior producer result, relevant lessons, expected
check state, allowed edits, authority, and evidence/return locators.
The selected Improve card supplies execution capabilities and the review loop.
The stage requirements below qualify this candidate and its authority.
Freeze selected staged/unstaged/untracked candidate paths and excluded unrelated
work in the existing child scope, or retain the exact inventory locator when large.
An empty initial commit or unmoved HEAD does not replace named untracked candidate
files with the latest commit's diff. Git history supplies context, not scope.

For identity or access discovery, use supported non-mutating probes and
sanitized evidence. Normal supported tool-managed authentication and tool
configuration metadata without session material remain allowed. Builders and
reviewers must not read, decode, retain, or report local authentication,
session, or credential-store contents.

Follow the packet's Maintained requirements policy for the candidate's applicable
accepted product requirements. Read and retain requirement and test locators in
the child contract/review notes for cold recovery; preserve unaffected conditions
and relevant cross-cutting rules. Review material subclauses and intentional
supersession, not just feature names. Do not let code, a passing test or a draft
proposal silently redefine accepted intent; keep verification gaps visible.
Reconcile each relevant clause's required surface and due phase with its actual
evidence. Review the current stage's Ready/Done criteria: a planning or authoring
review does not require future product checks to pass. Later verification reviews
must inspect due observations, not merely the proposed procedures.
Follow the packet's Reference handoff policy. Before the first review, carry
the actual selected requirement, test and relevant run-note locators into the
child's existing contract prose and review notes. Keep their package/repository/run
bases explicit; a parent packet alone does not populate the child's contract.
Use the packet's Requirements definition guide for affected quality criteria and
existing-spec reconciliation. Retain source and current-decision locators; check
measurability, preserved conditions, and unresolved targets within this scope.
Use the packet's Initial repository baseline guide when baseline evidence is
relevant. Retain its locator, command/result evidence, classification, and
readiness conditions in the child contract/review notes for cold recovery.
"""
IMPROVE_REVIEW_INPUTS_TAIL = """\
When the candidate concerns actor interactions, channels, incoming/outgoing events,
connection lifecycle, state ownership or UI, read the applicable Interaction design
guide sections, including UI-specific planning when relevant, and the current
baseline/delta, contract and UI-premise locators. Review acknowledgment/recovery and
deployment assumptions, plus component/interaction/skin, motion and design guidance
where a UI is affected. Keep planning reviews scoped to decisions and proposed
checks; later reviews require actual consumer evidence. Revalidate reused choices.
Apply UI planning ownership at the candidate's stage: check the selected-item
boundary and prerequisite supplier/disposition without demanding later-stage work.
Check UI ambition, credible reuse/upgrade estimates and existing-facility reuse
where a consequential UI choice is affected.
Carry reviewed replacement locators and their precedence through the existing
handoff when these decisions change.
Carry those locators into the child contract for cold recovery. This is conditional
review scope within the existing handoff, not another Improve run; do not invent
infrastructure or expand the assigned scope.

For current-system recovery or affected product work, carry selected prior-baseline
and incoming-spec sections into this child's existing contract before review.
Check preservation, evidence/intent separation, consequential gaps and durable
retention within this candidate's scope; a package-guide link alone is insufficient.

Treat the relevant work-item `context`, parent `evidence_refs`, plan notes, and
packet-selected reference locators as parent-supplied cold-context inputs. Reopen
and revalidate only the sources relevant to this candidate, then retain a compact
current locator, decision, rationale, and revalidation result in the child review
notebook. Do not replace those source locators with copied transcripts, a new child
ledger, or an unverified summary.

For every planning-producing candidate, author coherent supporting reference
material with key accepted statements, decisions, constraints, acceptance context,
and exact source locators. It supplies planning-pass context; it is neither the
user prompt nor a second worker directive. The dispatch step's task/ready/done
contract remains the sole assignment. Register every generated planning file in
the producer result's `evidence_refs`. If this Improve result supplies a revised
`final_result`, preserve the prior registered references and add its new planning
files; do not discard evidence just because the reference material was consolidated.
Explicit local project documents may remain absolute references. A URL is a
reference-only citation until its needed material is supplied as a local artifact.

When this candidate selects, uses or changes a repository-local skill, carry its
repo index, selected entrypoint, effective input/default sources, applicable
product contract and validation locators from the parent's evidence/selection
note into this child's existing contract/review notes before the first review.
Review task fit, supported overrides, current defaults and preserved older uses;
for a split, check distinct triggers and retained consumers. Reuse of an unchanged
skill does not require an edit. A no-fit decision needs its inspected sources and
rationale. Missing execution or fresh-reader evidence stays untested. The host
authors this handoff; a successful runtime receipt alone cannot prove skill use.

For test plans, authored/refined tests, fixtures, suite wiring or test evidence,
read the packet's Repeatable test-suite guide. Carry the harness, case and suite
locators, the Run-wide test strategy source and Current item test-decision source
when present, with the pending producer's proposed changes,
into this child's contract/review notes. Review independent assertions,
setup/test/teardown (including justified stateless cases), sharing noninterference,
failure cleanup, repeatability, and focused/smoke/full-suite inclusion and cost.
Improve the tests themselves and rerun affected checks after edits within the
assigned stage's expected check state; authoring and an expected failure do not require
future production behavior to pass. Keep unresolved coverage visible.
Include remote-resident definitions, framework availability, authorized invocation,
execution location and deployed/test revision evidence; a local pass does not
satisfy a required remote check.
Review selected facility definitions and skill/MCP references for actual reuse,
supported interfaces and readiness limits. Preserve their durable locators for
later tests; verify an owned new/changed facility before its dependent checks
without treating facility readiness as a passing product test.

Follow the selected Improve card's review, commit and completion policies under
this binding's authority; preserve explicit task overrides and an existing child's
frozen contract. The parent owns acceptance, callbacks and workspace return.
For a planning handoff (step-plan), change no product code. For release/verification handoffs, reconcile an uncertain external
outcome rather than replaying it.
"""


def improve_prompt(stage: str, *, delegation: str = ASK_AGENT) -> str:
    """Return the actual Improve-skill handoff for a completed producer stage."""
    _require_delegation(delegation)
    text = _improve_prompt(stage)
    if is_inline_producer(delegation):
        for delegated, inline in _INLINE_IMPROVE_REPLACEMENTS:
            text = text.replace(delegated, inline)
    return text


def _improve_guards(stage: str) -> list[str]:
    """The stage-conditional paragraphs of the Improve review's prompt, in print order (an empty string where the stage
    has none): baseline, plan, Backchain, coding review, state assessment, outer handshake, test facilities, release."""
    _require_stage(stage)
    backchain = ""  # an Improve review never mentions Backchain (owner, 2026-10-11)
    coding_review = ""
    if stage in {"step-plan", "implement", "document"}:
        coding_review = """\
Use the packet's Coding decision guide. Carry the accepted plan, proposed revisions
and selected practice/platform locators into the child's existing contract/review
notes. Read only applicable sections and compare decisions with independent
requirements and checks. Planning review concerns decisions and proposed checks;
implementation/verification review needs actual evidence. Keep the assigned edit
scope and expected check state; this guide adds no review loop or authority.
"""
    outer_handshake = OUTER_TEST_HANDOFF if stage in OUTER else ""
    test_facilities = TEST_FACILITY_HANDOFF if stage in TEST_FACILITY_STAGES else ""
    plan_guard = ""
    if stage in {"plan", "step-plan"}:
        plan_guard = """\
Review the actual steps after their creation, including any linked execution
graph. Carry the plan/graph locators and current content identities into this
child's existing contract and review notes. Check direct dependencies, missing
suppliers, ready/done criteria, independent paths, joins, resource exclusions,
and integration/verification ownership. Recheck affected relationships after
material repairs. Keep the plan pending until this actual Improve loop completes;
structural validation alone does not complete this handoff.
"""

    release_guard = ""
    if any(label == "Release operation guidance" for label, _ in STAGE_REFERENCES[stage]):
        # No Improve stage runs at the release stage itself (stage_spec: release has no improve), so every Improve
        # that reads this guard is stage-scoped: it assesses and records, and never executes or replays a release
        # effect (SPEC S-3; environment-lifecycle.md#release-operation-ownership).
        performs = """\
its authority. A stage-scoped Improve assesses and records its handoff; it does not
execute or replay a release effect (a deployment, an MCP interaction or any other
release operation). Those run only at the release stage, with a recorded grant and
their required checks. Do not repeat unchanged release effects merely to advance the
review streak. Reconcile uncertain or partial outcomes by reading the recorded
receipts, without inventing provider guarantees; a retry belongs to the release
stage, under the release guidance, with the prior operation/receipt identity and the
provider's supported retry or idempotency procedure.
"""
        release_guard = """\
Read and retain Release operation guidance and the current operation/evidence
locators. Review this stage's plan, readiness checks, or observed outcome within
""" + performs + """\
Material candidate changes require corrective planning and affected revalidation.
External release N/A still requires applicable local candidate and consumer checks.
"""

    assessment = ""
    if any(label == "State and data assessment" for label, _ in STAGE_REFERENCES[stage]):
        assessment = """\
Review the packet's State and data assessment for the affected slice. Check actual
resource/consumer identity, transition correctness, workload criteria and applicable
release/recovery conditions against the proposed work and tests. At initial plan,
apply Initial-plan reconciliation; carry its selected source/test locators into
this child's contract and notes. Keep unknowns visible and use existing correction
routes for newly discovered effects. This is part of this Improve call.
"""
    baseline_guard = ""
    if stage == "discovery":
        baseline_guard = """\
For this discovery handoff, use the packet's Initial repository baseline
guide to review evidence, commands, and classification only. You may improve
run notes and repeat authorized checks, but may not edit product source, tests,
dependency definitions, or product configuration, install dependencies, provision
targets, or perform a repair/bootstrap to make the observation green. Keep an
expected-failure repair or missing-coverage bootstrap as evidence for its named
producer; a completed evidence review does not certify repository health.
"""
    return [baseline_guard, plan_guard, backchain, coding_review, assessment, outer_handshake, test_facilities,
            release_guard]


def improve_stage_prompt(stage: str, *, delegation: str = ASK_AGENT) -> str:
    """What an Improve handoff prints of ``improve_prompt``: the stage's scope sentence and its own paragraphs.

    The fixed review inputs around them are IMPROVE_REVIEW_INPUTS_HEAD and _TAIL, which the Improve skill's ShipLoop route
    carries; the same inline wording applies as in ``improve_prompt``.
    """
    _require_delegation(delegation)
    _require_stage(stage)
    paragraphs = [f"Invoke the selected actual Improve skill for {IMPROVE_SCOPES[stage]}."]
    paragraphs += [guard.rstrip("\n") for guard in _improve_guards(stage) if guard]
    text = "\n\n".join(paragraphs) + "\n"
    if is_inline_producer(delegation):
        for delegated, inline in _INLINE_IMPROVE_REPLACEMENTS:
            text = text.replace(delegated, inline)
    return text


def _improve_prompt(stage: str) -> str:
    """Compose the Improve review's prompt for ``stage``: the scope sentence, the fixed review inputs (which the Improve
    skill's ShipLoop route carries) and the stage's own paragraphs between them."""
    guards = _improve_guards(stage)
    return (_IMPROVE_OPENING
            + f"Invoke the selected actual Improve skill for {IMPROVE_SCOPES[stage]}.  Read the\n"
            + IMPROVE_REVIEW_INPUTS_HEAD + "\n"
            + "\n\n".join(guards) + "\n\n"
            + IMPROVE_REVIEW_INPUTS_TAIL)


if len(STAGES) != 23 or len(set(STAGES)) != len(STAGES):
    raise RuntimeError("navigator stage catalog must contain 23 unique stages")
if set(DUTIES) != set(STAGES) or set(IMPROVE_SCOPES) != set(STAGES):
    raise RuntimeError("navigator prompts do not cover the complete graph")


PROMPTS = {stage: prompt(stage) for stage in STAGES}
IMPROVE_PROMPTS = {stage: improve_prompt(stage) for stage in STAGES}
_check_for_steps()
for _delegated, _inline in _INLINE_IMPROVE_REPLACEMENTS:
    if not any(_delegated in text for text in IMPROVE_PROMPTS.values()):
        raise RuntimeError("navigator Improve prompts lost a delegated-route phrase")


__all__ = (
    "AGENTS",
    "ASK_AGENT",
    "COMMON",
    "common_text",
    "for_steps",
    "DELEGATIONS",
    "DUTIES",
    "END_REVIEW_FOCUS",
    "REFLECT_REVISION_REVIEW_FOCUS",
    "ENVIRONMENT_DISCOVERY_REQUIREMENTS",
    "CODE_CRAFT",
    "IMPLEMENTATION_STAGES",
    "END_REVIEW_FOCUS_HEAD",
    "IMPLEMENT_STEP_REVIEW_FOCUS",
    "IMPLEMENT_STEP_REVIEW_FOCUS_HEAD",
    "IMPROVE_PROMPTS",
    "IMPROVE_REVIEW_INPUTS_HEAD",
    "IMPROVE_REVIEW_INPUTS_TAIL",
    "IMPROVE_SCOPES",
    "INLINE",
    "INNER",
    "INNER_GROUPS",
    "OUTER",
    "PLANNING_REVIEW_FOCUS",
    "planning_review_focus",
    "PLANNING_REVIEW_STAGES",
    "PRELUDE",
    "PROGRESS_REPORTING",
    "PROMPTS",
    "READ_ONLY_FANOUT_NOTE",
    "READ_ONLY_FANOUT_STAGES",
    "FAILURE_DIAGNOSIS_FORK_NOTE",
    "FAILURE_DIAGNOSIS_FORK_STAGES",
    "STAGE_PURPOSE",
    "STAGE_REFERENCES",
    "STAGES",
    "STAGE_RULES",
    "duty",
    "improve_prompt",
    "improve_stage_prompt",
    "inner_context",
    "is_inline_producer",
    "prompt",
)
