#!/usr/bin/env python3
"""The one declarative inventory for the repository's hermetic checks.

The shell entrypoints deliberately contain no test membership.  Keeping that
membership here lets local component runs, quick, full qualification and CI
shards answer the same question without maintaining parallel lists.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
import json
import math
from pathlib import Path, PurePosixPath
import re
from typing import Iterable


DEFAULT_TIMEOUT_SECONDS = 1_800
SHIPLOOP_SHARD_COUNT = 3


@dataclass(frozen=True)
class Suite:
    """One fixed, hermetic process invocation owned by this catalog."""

    id: str
    family: str
    path: str
    argv: tuple[str, ...]
    groups: frozenset[str]
    timeout_seconds: int
    hermetic: bool


def _suite(
    identifier: str,
    family: str,
    path: str,
    *argv: str,
    groups: Iterable[str] = (),
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> Suite:
    """Build a catalog entry while making the hermetic classification explicit."""

    return Suite(
        id=identifier,
        family=family,
        path=path,
        argv=tuple(argv),
        groups=frozenset(groups),
        timeout_seconds=timeout_seconds,
        hermetic=True,
    )


def _identifier(path: str) -> str:
    """Derive a stable, readable id for a ShipLoop test path."""

    name = path.removeprefix("test/")
    for suffix in (".test.py", ".test.cjs", ".test.js", ".test.sh"):
        if name.endswith(suffix):
            name = name.removesuffix(suffix)
            break
    else:
        # Nested experiment modules use the normal unittest ``test_*.py``
        # spelling instead of the repository's ``*.test.py`` spelling.
        name = name.removesuffix(".py")
    name = name.replace("test_", "")
    return name.replace("/", "-").replace("_", "-")


# The ordered ShipLoop inventory.  Order remains meaningful for full local
# output and for deterministic component unions.
_E2E_SPLIT_IDS = ("shiploop-e2e-analysis", "shiploop-e2e-hosts", "shiploop-e2e-resources")
_E2E_SPLIT_PATHS = tuple(f"test/{identifier}.test.py" for identifier in _E2E_SPLIT_IDS)
_E2E_TEST_PATHS = frozenset({"test/shiploop-e2e.test.py", "test/shiploop-e2e-support.py", *_E2E_SPLIT_PATHS})

_SHIPLOOP_PATHS = (
    "test/shiploop-no-model-launch.test.py",
    "test/shiploop-navigator-contract.test.py",
    "test/shiploop-navigator-v4.test.py",
    "test/shiploop-stopped-improve.test.py",
    "test/shiploop-standalone-improve.test.py",
    "test/shiploop-actual-improve-cli.test.py",
    "test/shiploop-packet-bounds.test.py",
    "test/shiploop-packet-completeness.test.py",
    "test/shiploop-packet-vocabulary.test.py",
    "test/shiploop-step-packets.test.py",
    "test/shiploop-packet-recut.test.py",
    "test/shiploop-head-order.test.py",
    "test/shiploop-reference.test.py",
    "test/shiploop-guidance.test.py",
    "test/shiploop-local-skills.test.py",
    "test/experiments/shiploop_ui_allocation/test_evidence.py",
    "test/shiploop-full-runtime.test.py",
    "test/shiploop-navigator-dry-run.test.py",
    "test/shiploop-status-display.test.py",
    "test/shiploop-narrative.test.py",
    "test/shiploop-progress.test.py",
    "test/shiploop-progress-data.test.py",
    "test/shiploop-progress-render.test.py",
    "test/shiploop-stage-spec.test.py",
    "test/shiploop-send-back.test.py",
    "test/shiploop-step-edges.test.py",
    "test/shiploop-rehydration.test.py",
    "test/shiploop-confirmation.test.py",
    "test/shiploop-auth-readiness.test.py",
    "test/shiploop-cross-run.test.py",
    "test/shiploop-workspace.test.py",
    "test/shiploop-return-review.test.py",
    "test/shiploop-consumer-delivery.test.py",
    "test/shiploop-consumer-delivery-cli.test.py",
    "test/shiploop-delegation.test.py",
    "test/shiploop-improve-schedule.test.py",
    "test/shiploop-lint.test.py",
    "test/shiploop-quality.test.py",
    "test/shiploop-loops.test.py",
    "test/shiploop-iteration.test.py",
    "test/shiploop-seed-seam.test.py",
    "test/shiploop-test-loop.test.py",
    "test/shiploop-test-counts.test.py",
    "test/shiploop-backchain-check.test.py",
    "test/shiploop-improve-changes.test.py",
    "test/shiploop-knowledge.test.py",
    "test/shiploop-handoff.test.py",
    "test/shiploop-follow-on.test.py",
    "test/shiploop-defaults.test.py",
    "test/shiploop-needed-inputs.test.py",
    "test/shiploop-assumptions.test.py",
    "test/shiploop-evidence-testing.test.py",
    "test/experiments/shiploop_delivery/fake_deployment.test.py",
    "test/experiments/shiploop_delivery/browser_consumer/serve_fixture.test.py",
    "test/shiploop-store.test.py",
    "test/shiploop-literal-transport.test.py",
    "test/shiploop-discovery.test.py",
    "test/shiploop-capability-fixture.test.py",
    "test/shiploop-capability-runtime.test.py",
    "test/shiploop-generalized-discovery.test.py",
    "test/shiploop-probe-decisions.test.py",
    "test/shiploop-capability-async.test.cjs",
    "test/shiploop-repeatable-experiments.test.py",
    "test/shiploop-privacy.test.py",
    "test/shiploop-reference-routing.test.py",
    "test/shiploop-domain-words.test.py",
    "test/shiploop-retired-terms.test.py",
    "test/shiploop-keepalive.test.py",
    "test/shiploop-model-routing.test.py",
    "test/shiploop-skill-calls.test.py",
    "test/shiploop-trace.test.py",
    "test/shiploop-owner-notes.test.py",
    "test/shiploop-planning-handoff.test.py",
    "test/shiploop-planning-loop.test.py",
    "test/shiploop-package-integrity.test.py",
    "test/shiploop-python-floor.test.py",
    "test/shiploop-clean-consumer.test.py",
    *_E2E_SPLIT_PATHS,
    "test/shiploop-e2e-discovery.test.py",
    "test/shiploop-e2e-qualification.test.py",
    "test/shiploop-e2e-roles.test.py",
    "test/shiploop-e2e-roundtable.test.py",
    "test/shiploop-e2e-epoch.test.py",
    "test/shiploop-e2e-predecessor.test.py",
    "test/shiploop-e2e-predecessor-wiring.test.py",
    "test/shiploop-e2e-intent-continuity.test.py",
    "test/shiploop-e2e-learning-records.test.py",
    "test/shiploop-e2e-cycle.test.py",
    "test/shiploop-e2e-runrecord.test.py",
    "test/shiploop-e2e-slice.test.py",
    "test/shiploop-e2e-fidelity.test.py",
    "test/shiploop-e2e-fork-completeness.test.py",
    "test/shiploop-e2e-reorientation.test.py",
    "test/shiploop-e2e-environment.test.py",
    "test/shiploop-e2e-baseline.test.py",
    "test/shiploop-e2e-quality.test.py",
    "test/shiploop-e2e-scoring-id.test.py",
    "test/shiploop-e2e-packet-anatomy.test.py",
    "test/shiploop-e2e-render-diff.test.py",
    "test/shiploop-e2e-commit-counters.test.py",
    "test/shiploop-e2e-cloudybot.test.py",
    "test/shiploop-e2e-hive.test.py",
    "test/shiploop-e2e-platform.test.py",
    "test/shiploop-e2e-status-card.test.py",
    "test/shiploop-e2e-efficiency.test.py",
    "test/shiploop-e2e-dodges.test.py",
    "test/shiploop-e2e-owner-page.test.py",
    "test/shiploop-e2e-experiments.test.py",
    "test/shiploop-e2e-sdlc-probes.test.py",
    "test/shiploop-e2e-review-attribution.test.py",
    "test/shiploop-e2e-ticket-semantics.test.py",
    "test/shiploop-e2e-scope-discovery.test.py",
    "test/shiploop-e2e-stage-oracle.test.py",
    "test/shiploop-e2e-stage-build.test.py",
    "test/shiploop-e2e-stages.test.py",
    "test/shiploop-e2e-stage-live.test.py",
    "test/shiploop-e2e-stage-report.test.py",
    "test/shiploop-e2e-run-trace.test.py",
    "test/shiploop-e2e-brownfield.test.py",
    "test/shiploop-e2e-brownfield-tickets.test.py",
    "test/shiploop-e2e-test-adequacy.test.py",
    "test/shiploop-e2e-delta.test.py",
    "test/shiploop-e2e-corpus.test.py",
    "test/shiploop-e2e-incremental-pilot.test.py",
    "test/shiploop-e2e-ticket-comments.test.py",
    "test/shiploop-e2e-ticket-sla.test.py",
    "test/shiploop-e2e-user-chain.test.py",
    "test/shiploop-e2e-user-directory.test.py",
    "test/shiploop-e2e-recovery.test.py",
    "test/shiploop-e2e-lifecycle.test.py",
    "test/shiploop-e2e-sail.test.py",
    "test/shiploop-e2e-sail-readers.test.py",
    "test/shiploop-packet-obligations.test.py",
    "test/shiploop-efficiency-journal.test.py",
    "test/shiploop-run-review.test.py",
    "test/shiploop-callback-contract.test.py",
    "test/shiploop-loophole-gates.test.py",
)

# Scheduling costs and their measured provenance live separately from selection policy.
# Refreshing these observations must never silently remove quick coverage.
_TIMINGS = json.loads(Path(__file__).with_name("suite_durations.json").read_text())
_DURATION_SECONDS = _TIMINGS["seconds"]
# These observations affect placement only. A noisy runner must not drop coverage.
_MATRIX_SECONDS = {**_DURATION_SECONDS, **_TIMINGS["matrix"]["mean_seconds"]}
_FALLBACK_DURATION_SECONDS = 60.0

# The quick tier's fixed ShipLoop baseline: fast graph, packet and boundary checks (<= 30s each).
_QUICK_PATHS = frozenset({
    "test/shiploop-stage-spec.test.py",
    "test/shiploop-model-routing.test.py",
    "test/shiploop-no-model-launch.test.py",
    "test/shiploop-navigator-v4.test.py",
    "test/shiploop-stopped-improve.test.py",
    "test/shiploop-packet-bounds.test.py",
    "test/shiploop-narrative.test.py",
    "test/shiploop-planning-handoff.test.py",
    "test/shiploop-evidence-testing.test.py",
    # In the baseline, not only beside the packet sources: a gate module that gains a member (#32's host_dependent in
    # shiploop_test_loop.py) is a hub, and the hub rule would not select this suite.
    "test/shiploop-packet-vocabulary.test.py",
})

# Current Ask-Agent checks.  The adapter rows exercise the ShipLoop consumers
# that make the current helper contract material.
_ASK_AGENT_PATHS = frozenset({
    "test/shiploop-consumer-delivery.test.py",
    "test/shiploop-consumer-delivery-cli.test.py",
})

_COMPOSITION_PATHS = frozenset({
    "test/shiploop-actual-improve-cli.test.py",
    "test/shiploop-consumer-delivery-cli.test.py",
    "test/shiploop-consumer-delivery.test.py",
    "test/shiploop-delegation.test.py",
    "test/shiploop-full-runtime.test.py",
    "test/shiploop-improve-schedule.test.py",
    "test/shiploop-standalone-improve.test.py",
    "test/shiploop-stopped-improve.test.py",
})


# python-floor is a legacy local component selector: every ShipLoop suite except shiploop-e2e*.
# It uses the caller's interpreter and has no duplicate CI leg; the five normal full groups already cover these suites.
def _shiploop(path: str) -> Suite:
    groups: set[str] = set()
    if path in _QUICK_PATHS:
        groups.add("quick")
    if path in _ASK_AGENT_PATHS:
        groups.add("ask-agent")
    if path in _COMPOSITION_PATHS:
        groups.add("shiploop-composition")
    if not _identifier(path).startswith("shiploop-e2e"):
        groups.add("python-floor")
    interpreter = "node" if path.endswith(".cjs") else "python3"
    return _suite(_identifier(path), "shiploop", path, interpreter, path, groups=groups)


_CORE_SUITES = (
    _suite("backchain-graph", "core", "test/backchain-graph.test.py", "python3", "-B", "test/backchain-graph.test.py"),
    _suite("test-groups", "core", "test/test-groups.test.py", "python3", "test/test-groups.test.py"),
    _suite("ci-summary", "core", "test/ci-summary.test.py", "python3", "test/ci-summary.test.py"),
    _suite("external-skills", "core", "test/external-skills.test.py", "python3", "test/external-skills.test.py"),
    _suite("release-reuse", "core", "test/release-reuse.test.py", "python3", "test/release-reuse.test.py"),
    _suite("ci-policy", "core", "test/ci-policy.test.py", "python3", "test/ci-policy.test.py"),
    _suite("ci-strategy", "core", "test/ci-strategy.test.py", "python3", "-B", "test/ci-strategy.test.py"),
    _suite("integration-boundaries", "core", "test/integration-boundaries.test.py", "python3", "test/integration-boundaries.test.py"),
    _suite("release-push", "core", "test/release-push.test.py", "python3", "test/release-push.test.py"),
    _suite("release-refresh", "core", "test/release-refresh.test.py", "python3", "-B", "test/release-refresh.test.py"),
    _suite("antigravity-skill-refresh", "core", "test/antigravity-skill-refresh.test.py", "python3", "-B", "test/antigravity-skill-refresh.test.py"),
    _suite("ask-agent-workspace", "core", "test/ask-agent-workspace.test.py", "python3", "test/ask-agent-workspace.test.py", groups=("ask-agent",)),
    _suite("ask-agent-delivery", "core", "test/ask-agent-delivery.test.py", "python3", "test/ask-agent-delivery.test.py", groups=("ask-agent",)),
    _suite("ask-agent-managed-harness", "core", "test/ask-agent-managed-harness.test.py", "python3", "test/ask-agent-managed-harness.test.py", groups=("ask-agent",)),
    _suite("ask-agent-parallel", "core", "test/ask-agent-parallel.test.py", "python3", "test/ask-agent-parallel.test.py", groups=("ask-agent",)),
    _suite("ask-agent-current-workspace", "core", "test/ask-agent-current-workspace.test.py", "python3", "test/ask-agent-current-workspace.test.py", groups=("ask-agent",)),
    _suite("ask-agent-task", "core", "test/ask-agent-task.test.py", "python3", "test/ask-agent-task.test.py", groups=("ask-agent",)),
    _suite("ask-agent-host", "core", "test/ask-agent-host.test.py", "python3", "test/ask-agent-host.test.py", groups=("ask-agent",)),
    _suite("in-parallel-queue-audit", "core", "test/experiments/in_parallel_queue/test_experiment.py", "python3", "-B", "test/experiments/in_parallel_queue/test_experiment.py", groups=("agent-harness", "in-parallel")),
    _suite("in-parallel-queue", "core", "test/in-parallel-queue.test.py", "python3", "-B", "test/in-parallel-queue.test.py", groups=("agent-harness", "in-parallel")),
    _suite("in-parallel-composition", "core", "test/in-parallel-composition.test.py", "python3", "-B", "test/in-parallel-composition.test.py", groups=("agent-harness", "in-parallel")),
    _suite("agent-harness", "core", "test/agent-harness.test.py", "python3", "-B", "test/agent-harness.test.py", groups=("agent-harness", "in-parallel")),
    _suite("agent-harness-delivery", "core", "test/agent-harness-delivery.test.py", "python3", "-B", "test/agent-harness-delivery.test.py", groups=("agent-harness", "in-parallel")),
    _suite("agent-harness-boundaries", "core", "test/agent-harness-boundaries.test.py", "python3", "-B", "test/agent-harness-boundaries.test.py", groups=("agent-harness", "in-parallel")),
    _suite("agent-harness-audit", "core", "test/experiments/agent_harness/test_audit.py", "python3", "-B", "test/experiments/agent_harness/test_audit.py", groups=("agent-harness", "in-parallel")),
    _suite("skill-interop-hygiene", "core", "test/skill-interop-hygiene.test.sh", "bash", "test/skill-interop-hygiene.test.sh"),
    _suite("audit-remote-skill", "core", "test/audit-remote-skill.test.py", "python3", "-B", "test/audit-remote-skill.test.py"),
    _suite("sync-plugin-views", "core", "test/sync-plugin-views.test.sh", "bash", "test/sync-plugin-views.test.sh"),
    _suite("release-flow", "core", "test/release-flow.test.sh", "bash", "test/release-flow.test.sh"),
    _suite("release-boundary", "core", "test/release-boundary.test.sh", "bash", "test/release-boundary.test.sh"),
    _suite("release-preflight", "core", "test/release-preflight.test.py", "python3", "test/release-preflight.test.py"),
    _suite("native-marketplace-adapters", "core", "test/native-marketplace-adapters.test.sh", "bash", "test/native-marketplace-adapters.test.sh"),
    _suite("marketplace-package", "core", "test/marketplace-package.test.py", "python3", "test/marketplace-package.test.py"),
    _suite("finish-feature-agy-hooks", "core", "test/finish-feature-agy-hooks.test.py", "python3", "-B", "test/finish-feature-agy-hooks.test.py"),
    _suite("finish-feature-evidence-diff", "core", "test/finish-feature-evidence-diff.test.py", "python3", "-B", "test/finish-feature-evidence-diff.test.py"),
    _suite("question-cards-mcp", "core", "test/question-cards-mcp.test.py", "python3", "-B", "test/question-cards-mcp.test.py"),
    _suite("diagram-annotator-mcp", "core", "test/diagram-annotator-mcp.test.py", "python3", "-B", "test/diagram-annotator-mcp.test.py"),
    _suite("marketplace-host-isolation", "core", "test/marketplace-host-isolation.test.py", "python3", "test/marketplace-host-isolation.test.py"),
    _suite("installed-skill-invocation", "core", "test/installed-skill-invocation.test.py", "python3", "test/installed-skill-invocation.test.py"),
    _suite("prompt-marketplace-contract", "core", "test/prompt-marketplace-contract.test.py", "python3", "test/prompt-marketplace-contract.test.py"),
    _suite("skill-frontmatter", "core", "test/skill-frontmatter.test.js", "node", "test/skill-frontmatter.test.js"),
    _suite("test-harness", "core", "test/test-harness.test.py", "python3", "test/test-harness.test.py"),
    _suite("scaffold-skill", "core", "test/scaffold-skill.test.sh", "bash", "test/scaffold-skill.test.sh"),
    _suite("marketplace-run", "core", "test/marketplace-run.test.sh", "bash", "test/marketplace-run.test.sh"),
    _suite("install-targets", "core", "test/install-targets.test.sh", "bash", "test/install-targets.test.sh"),
    _suite("install-arbitrary-skill", "core", "test/install-arbitrary-skill.test.sh", "bash", "test/install-arbitrary-skill.test.sh"),
    _suite("install-status-uninstall", "core", "test/install-status-uninstall.test.sh", "bash", "test/install-status-uninstall.test.sh"),
    _suite("improve", "core", "test/improve.test.sh", "bash", "test/improve.test.sh"),
    _suite("improve-plugin", "core", "test/improve-plugin.test.py", "python3", "test/improve-plugin.test.py"),
    _suite("improve-agent", "core", "test/improve-agent.test.py", "python3", "test/improve-agent.test.py"),
    _suite("improve-runtime", "core", "test/improve-runtime.test.py", "python3", "test/improve-runtime.test.py"),
    _suite("improve-route", "core", "test/improve-route.test.py", "python3", "-B", "test/improve-route.test.py"),
    _suite("until-loop-vendor", "core", "test/until-loop-vendor.test.py", "python3", "test/until-loop-vendor.test.py"),
    _suite("rubric-eval", "core", "test/rubric-eval.test.py", "python3", "test/rubric-eval.test.py"),
    _suite("run-status", "core", "test/run-status.test.js", "node", "--test", "test/run-status.test.js"),
    _suite("dual-body-guard", "core", "test/dual-body-guard.test.sh", "bash", "test/dual-body-guard.test.sh"),
    _suite("plan-dispatcher-state", "core", "test/plan-dispatcher-state.test.js", "node", "test/plan-dispatcher-state.test.js"),
    _suite("plan-dispatcher-harness", "core", "test/plan-dispatcher-harness.test.js", "node", "--test", "test/plan-dispatcher-harness.test.js", groups=("agent-harness", "in-parallel")),
    _suite("plan-dispatcher-cli", "core", "test/plan-dispatcher-cli.test.js", "node", "test/plan-dispatcher-cli.test.js"),
    _suite("plan-dispatcher-progress", "core", "test/plan-dispatcher-progress.test.js", "node", "test/plan-dispatcher-progress.test.js"),
    _suite("plan-dispatcher-planning-context", "core", "test/plan-dispatcher-planning-context.test.js", "node", "test/plan-dispatcher-planning-context.test.js"),
    _suite("plan-dispatcher-compound", "core", "test/plan-dispatcher-compound.test.js", "node", "test/plan-dispatcher-compound.test.js"),
    _suite("plan-dispatcher-decisions", "core", "test/plan-dispatcher-decisions.test.js", "node", "test/plan-dispatcher-decisions.test.js"),
    _suite("plan-dispatcher-exact-calls", "core", "test/plan-dispatcher-exact-calls.test.js", "node", "test/plan-dispatcher-exact-calls.test.js"),
    _suite("plan-dispatcher-scenarios", "core", "test/plan-dispatcher-scenarios.test.js", "node", "test/plan-dispatcher-scenarios.test.js"),
    _suite("plan-dispatcher-mutants", "core", "test/plan-dispatcher-mutants.test.py", "python3", "test/plan-dispatcher-mutants.test.py"),
    _suite("native-setup-pilot", "core", "test/native-setup-pilot.test.py", "python3", "-B", "test/native-setup-pilot.test.py"),
    _suite("planning-score", "core", "test/experiments/shiploop_spec_discovery/test_scoring.py",
           "python3", "-B", "test/experiments/shiploop_spec_discovery/test_scoring.py"),
    _suite("security-harness", "core", "test/experiments/shiploop_security/run_tests.py",
           "python3", "-B", "test/experiments/shiploop_security/run_tests.py"),
)

SHIPLOOP_SUITES = tuple(_shiploop(path) for path in _SHIPLOOP_PATHS)

# These apparatus IDs stay outside the ShipLoop leaf and legacy aggregate stem matches.
_PLANNING_APPARATUS_SUITES = (
    _suite("planning-boundary", "e2e-apparatus", "test/shiploop-e2e-planning-boundary.test.py",
           "python3", "-B", "test/shiploop-e2e-planning-boundary.test.py", groups=("core",)),
    _suite("planning-comparison", "e2e-apparatus", "test/shiploop-e2e-planning-comparison.test.py",
           "python3", "-B", "test/shiploop-e2e-planning-comparison.test.py", groups=("core",)),
)

SUITES = (*_CORE_SUITES, *SHIPLOOP_SUITES, *_PLANNING_APPARATUS_SUITES)

RELEASE_SHARD_COUNT = 8
RELEASE_GROUPS = tuple(f"release-{i+1}" for i in range(RELEASE_SHARD_COUNT))
CARD_CHECKS = ("skill-frontmatter", "marketplace-package", "installed-skill-invocation")

GROUPS = (
    "all",
    "quick",
    "quick-1",
    "quick-2",
    "smoke",
    "affected",
    "prompt",
    "fast",
    "release",
    *RELEASE_GROUPS,
    "card",
    "core",
    "shiploop",
    "shiploop-1",
    "shiploop-2",
    "shiploop-3",
    "ask-agent",
    "agent-harness",
    "in-parallel",
    "shiploop-composition",
    "python-floor",
    "e2e-apparatus",
)

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def _lpt_shards(suites: tuple[Suite, ...], count: int = SHIPLOOP_SHARD_COUNT, *, costs=None) -> tuple[tuple[Suite, ...], ...]:
    """Use a deterministic longest-processing-time partition, then re-order.

    LPT decides ownership using descending committed timing estimates.  Each
    returned shard is subsequently filtered through the source inventory, so
    logs stay in the familiar catalog order while the shards remain balanced.
    """

    costs = _DURATION_SECONDS if costs is None else costs
    indexed = list(enumerate(suites))
    indexed.sort(key=lambda item: (-costs.get(item[1].path, _FALLBACK_DURATION_SECONDS), item[0]))
    loads = [0.0] * count
    members: list[set[str]] = [set() for _ in range(count)]
    for original_index, suite in indexed:
        del original_index
        shard = min(range(count), key=lambda index: (loads[index], index))
        members[shard].add(suite.id)
        loads[shard] += costs.get(suite.path, _FALLBACK_DURATION_SECONDS)
    return tuple(tuple(suite for suite in suites if suite.id in member) for member in members)


SHIPLOOP_SHARDS = _lpt_shards(SHIPLOOP_SUITES)


def validate_catalog() -> None:
    """Reject accidental ambiguity before a runner can execute a suite."""

    identifiers = [suite.id for suite in SUITES]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("catalog contains duplicate suite ids")
    commands = [(suite.path, suite.argv) for suite in SUITES]
    if len(commands) != len(set(commands)):
        raise ValueError("catalog contains duplicate suite commands")
    if not all(suite.hermetic for suite in SUITES):
        raise ValueError("every catalog entry must be explicitly hermetic")
    for suite in SUITES:
        if not _ID_RE.fullmatch(suite.id):
            raise ValueError(f"invalid suite id: {suite.id}")
        if suite.family not in {"core", "shiploop", "e2e-apparatus"}:
            raise ValueError(f"invalid suite family: {suite.family}")
        if not suite.argv or suite.argv[0] not in {"python3", "node", "bash"}:
            raise ValueError(f"unsupported fixed command for {suite.id}")
        if suite.path not in suite.argv or not suite.path.startswith(("test/", "skills/")):
            raise ValueError(f"catalog path is not fixed in command for {suite.id}")
        if suite.timeout_seconds <= 0:
            raise ValueError(f"non-positive timeout for {suite.id}")
    shard_ids = [suite.id for shard in SHIPLOOP_SHARDS for suite in shard]
    if len(shard_ids) != len(SHIPLOOP_SUITES) or set(shard_ids) != {suite.id for suite in SHIPLOOP_SUITES}:
        raise ValueError("ShipLoop shard partition is not exhaustive and disjoint")
    missing_costs = {suite.path for suite in SHIPLOOP_SUITES} - _DURATION_SECONDS.keys()
    if missing_costs:
        raise ValueError("ShipLoop suites need explicit scheduling costs: " + ", ".join(sorted(missing_costs)))
    if any(not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0
           for value in _DURATION_SECONDS.values()):
        raise ValueError("suite scheduling costs must be finite non-negative seconds")
    over_budget = {suite.id for suite in SUITES if _light(suite)
                   and _DURATION_SECONDS.get(suite.path, 0.0) > QUICK_MAX_SECONDS}
    if over_budget - _QUICK_OVER_BUDGET_IDS:
        raise ValueError("quick costs need an explicit coverage decision: " +
                         ", ".join(sorted(over_budget - _QUICK_OVER_BUDGET_IDS)))
    unlisted = {suite.id for suite in release() if _DURATION_SECONDS.get(suite.path, 0.0) > QUICK_MAX_SECONDS}
    if unlisted:
        raise ValueError("release costs need an explicit coverage decision: " + ", ".join(sorted(unlisted)))
    slow_smoke = {suite.id for suite in smoke()
                  if _DURATION_SECONDS.get(suite.path, _FALLBACK_DURATION_SECONDS) > SMOKE_MAX_SECONDS}
    if slow_smoke:
        raise ValueError(f"smoke suites exceed {SMOKE_MAX_SECONDS:g}s budget: " + ", ".join(sorted(slow_smoke)))
    # A renamed suite would otherwise drop out of a selection rule without a word.
    named = {*_QUICK_CORE_IDS, *_HUB_SUITE_IDS, *_SHIPLOOP_PROMPT_IDS, *_SHIPLOOP_PACKET_IDS,
             *_FULL_ONLY_IDS, *_QUICK_OVER_BUDGET_IDS, *_FAST_ALSO_IDS, *_NIGHTLY_IDS,
             *(i for ids in _PATH_SUITE_IDS.values() for i in ids),
             *(i for ids in _PREFIX_SUITE_IDS.values() for i in ids)}
    unknown = named - set(identifiers)
    if unknown:
        raise ValueError("selection rules name unknown suites: " + ", ".join(sorted(unknown)))


# ---------------------------------------------------------------- quick tier
#
# The quick tier is what an ordinary push or pull request runs: a small fixed
# baseline plus the suites that match the changed files. Eligibility is explicit:
# the seven existing full-only suites stay full-only when timings are refreshed.
# QUICK_MAX_SECONDS audits new costs; it does not silently change selection.
# SMOKE_MAX_SECONDS enforces the ci-strategy Tier 1 cap (<= 30s per smoke suite).

SMOKE_MAX_SECONDS = 30.0
QUICK_MAX_SECONDS = 120.0
_FULL_ONLY_IDS = frozenset({
    "plan-dispatcher-mutants", "shiploop-full-runtime", "shiploop-workspace",
    "shiploop-e2e-test-adequacy", "shiploop-e2e-ticket-sla", "shiploop-e2e-user-directory",
})
# These previously eligible suites exceeded the old two-minute estimate in the
# full CI receipt recorded in suite_durations.json. Keep their coverage, explicitly.
# A new over-budget suite requires a full-only decision or a documented exception.
_QUICK_OVER_BUDGET_IDS = frozenset({
    "ask-agent-parallel", "in-parallel-queue", "plan-dispatcher-scenarios",
    "shiploop-navigator-contract", "shiploop-actual-improve-cli", "shiploop-loops",
    "shiploop-test-loop", "shiploop-keepalive", "shiploop-skill-calls",
    "shiploop-owner-notes", "shiploop-loophole-gates", "shiploop-handoff",
    "shiploop-run-review", "shiploop-trace",
    "shiploop-e2e-resources", "shiploop-e2e-stage-build", "shiploop-e2e-user-chain",
    "shiploop-e2e-slice", "shiploop-e2e-platform",
    "shiploop-e2e-stages", "shiploop-e2e-stage-live", "shiploop-e2e-brownfield-tickets",
    "shiploop-callback-contract",
    # Over the estimate in the 2026-12-22 receipt (997d4a02d); kept in quick as before.
    "shiploop-step-edges", "shiploop-e2e-review-attribution",
})
_QUICK_CORE_IDS = frozenset({"ci-policy", "skill-frontmatter"})

# Repository files whose suites a name match would not find.
_PATH_SUITE_IDS = {
    "test/ci_summary.py": ("ci-summary",),
    # SKILL.md is a generic filename. Record direct readers by full path.
    "skills/ci-strategy/SKILL.md": ("prompt-marketplace-contract",),
    "skills/compare-prompts/SKILL.md": ("prompt-marketplace-contract",),
    "skills/c-plan/SKILL.md": ("prompt-marketplace-contract",),
    "skills/improve-agent/SKILL.md": ("ask-agent-current-workspace",),
    "skills/sail-shiploop/SKILL.md": ("shiploop-navigator-contract",),
    "test/external_skills.py": ("external-skills",),
    ".github/workflows/external-skills.yml": ("external-skills",),
    "test/ci_node_stable.cjs": ("ci-policy",),
    "test/suite_durations.json": ("test-groups", "ci-policy"),
    "test/suite_catalog.py": ("test-groups", "ci-policy", "ci-summary"),
    "test/run_suites.py": ("test-groups",),
    "test/run-all.sh": ("test-groups",),
    "install.sh": ("install-targets", "install-arbitrary-skill", "install-status-uninstall"),
    "scripts/antigravity-zip.py": ("sync-plugin-views", "native-marketplace-adapters", "marketplace-package", "release-push"),
    "scripts/gemini-archive.py": ("marketplace-package", "release-push"),
    "scripts/build-packages.py": ("marketplace-package",),
    "scripts/check-release-boundary.py": ("release-boundary",),
    "scripts/release-push.py": ("release-push",),
    "scripts/release-refresh.py": ("release-refresh",),
    "scripts/antigravity-refresh-gate.py": ("antigravity-skill-refresh",),
    "scripts/antigravity-skill-refresh-hook.py": ("antigravity-skill-refresh",),
    "catalog/external-plugins.json": ("external-skills", "marketplace-package", "native-marketplace-adapters"),
    "catalog/plugins.json": ("marketplace-package", "native-marketplace-adapters", "release-flow"),
    "skills/question-cards/host-mcp.json": ("question-cards-mcp", "marketplace-package", "native-marketplace-adapters", "sync-plugin-views", "release-refresh"),
    "skills/question-cards/scripts/question_cards_mcp.py": ("question-cards-mcp", "marketplace-package", "native-marketplace-adapters", "sync-plugin-views"),
    "skills/question-cards/assets/question-cards-ext-apps-bridge.min.js": ("question-cards-mcp", "marketplace-package"),
    "skills/question-cards/assets/question-cards-ext-apps-bridge.meta.json": ("question-cards-mcp",),
    "scripts/build-ext-apps-bridge.mjs": ("question-cards-mcp", "diagram-annotator-mcp", "marketplace-package"),
    "scripts/build-question-cards-bridge.mjs": ("question-cards-mcp", "marketplace-package"),
    "skills/illustrated-authoring/host-mcp.json": ("diagram-annotator-mcp", "marketplace-package", "native-marketplace-adapters", "sync-plugin-views", "release-refresh"),
    "skills/illustrated-authoring/scripts/diagram_annotator_mcp.py": ("diagram-annotator-mcp", "marketplace-package", "native-marketplace-adapters", "sync-plugin-views"),
    "skills/illustrated-authoring/assets/diagram-annotator-ext-apps-bridge.min.js": ("diagram-annotator-mcp", "marketplace-package"),
    "skills/illustrated-authoring/assets/diagram-annotator-ext-apps-bridge.meta.json": ("diagram-annotator-mcp",),
    "scripts/build-diagram-annotator-bridge.mjs": ("diagram-annotator-mcp", "marketplace-package"),
    "test/diagram-annotator-browser.mjs": ("diagram-annotator-mcp",),
    "catalog/assets/shiploop-icon.png": ("sync-plugin-views", "marketplace-package"),
    "catalog/assets/skill-craft-icon.png": ("sync-plugin-views", "marketplace-package"),
    # Comparison loads the boundary suite's fixture. Cataloged suite paths bypass reference lookup.
    "test/shiploop-e2e-planning-boundary.test.py": ("planning-comparison",),
    # Names without separators and transitive planning dependencies need exact rows.
    "test/shiploop_e2e/metrics.py": ("planning-boundary", "planning-comparison"),
    "test/shiploop_e2e/slice.py": ("planning-comparison",),
    "test/shiploop_e2e/planning_boundary.py": ("planning-comparison",),
    "test/shiploop_e2e/planning_trace.py": ("planning-boundary", "planning-comparison"),
    "test/shiploop_e2e/planning_evidence.py": ("planning-comparison",),
    # The E2E spec has three logical readers; the original harness suite is now three components.
    "test/shiploop_e2e/SPEC.md": (*_E2E_SPLIT_IDS, "shiploop-navigator-contract", "shiploop-run-review"),
    # The packet obligation ledger and its checker; the code that writes the text its anchors live in is in
    # _SHIPLOOP_PACKET_SOURCES.
    "test/shiploop_e2e/packet_obligations.json": ("shiploop-packet-obligations",),
    "test/shiploop_e2e/obligations.py": ("shiploop-packet-obligations",),
    # Conservative named readers, including fixtures (test-economy review 2026-10-17, row 1).
    "test/shiploop_e2e/LEARNINGS.md": (*_E2E_SPLIT_IDS, "release-preflight", "shiploop-actual-improve-cli", "shiploop-e2e-sail"),
    "test/shiploop_e2e/baselines.jsonl": ("shiploop-e2e-baseline", "shiploop-e2e-platform", *_E2E_SPLIT_IDS,
                                      "shiploop-e2e-epoch"),
    # The workspace module is driven through the CLI by the return-review, handoff and knowledge suites (row 3).
    "skills/shiploop/scripts/shiploop_workspace.py": ("shiploop-return-review", "shiploop-handoff", "shiploop-knowledge"),
    # The navigator is a hub, so its edit selects the hub consumers; the seam's equivalence with complete is pinned by one
    # suite that no hub rule finds.
    "skills/shiploop/scripts/shiploop_navigator.py": ("shiploop-seed-seam",),
    # The prompt module is a hub too; which stages print the Backchain check line is pinned by one light
    # suite no hub rule finds (release 2.26.2: a prompts edit passed quick and failed CI there).
    "skills/shiploop/scripts/shiploop_prompts.py": ("shiploop-backchain-check",),
    # The structural check library moved here from the retired Backchain skill (2026-11-16); its parity suite and the
    # verb's suite read it.
    "skills/shiploop/scripts/backchain_graph.py": ("backchain-graph", "shiploop-backchain-check"),
}

# Paths whose row above is their whole selection, beside the suite that carries their own name: the wider rule that
# would otherwise run is skipped, because it only adds suites that do not read them.  For the two data files that rule
# is the E2E prefix (the whole family, about 616 s of catalog estimate, for a journal or a data push); for the workspace
# module it is the hub fallback (nine consumers, one more than HUB_REFERENCE_LIMIT, so the hub set ran in their place
# and none of the suites that drive the module).  A new suite that reads one of these files is added to its row; the
# E2E README.md, cases.json, suites.json and packet_changes.json stay on the prefix, because the family reads them
# through a path helper, run.py and render_diff.py, which no file-name search sees.
_ROW_ONLY_PATHS = frozenset({
    *_E2E_TEST_PATHS,
    "test/shiploop_e2e/LEARNINGS.md",
    "test/shiploop_e2e/baselines.jsonl",
    "skills/shiploop/scripts/shiploop_workspace.py",
})

# Every E2E harness component that the catalog holds (shiploop-e2e-<topic> files; the
# apparatus is another family and not a ShipLoop suite).  Read from the catalog, so a group that adds a family suite is
# selected without a second list here; test-groups pins the family as it stands.
_E2E_FAMILY_IDS = tuple(suite.id for suite in SHIPLOOP_SUITES
                        if suite.id.startswith("shiploop-e2e-"))
# Shared fixtures and compatibility exports are consumed across this family.
_PATH_SUITE_IDS.update({path: _E2E_FAMILY_IDS for path in _E2E_TEST_PATHS})

# The public skill composes the existing adapter suites without renaming persisted schemas.
_IN_PARALLEL_IDS = tuple(suite.id for suite in SUITES if "in-parallel" in suite.groups)

# Directories whose files have names too common to select by (run.py, hosts.py), and the leaf whose
# ShipLoop-family suite its name does not select (the leaf-name rule skips that family).  A new leaf's
# package build is its release gate, so the Run Review leaf also selects marketplace-package.  Each family
# suite reads the harness's modules (run.py, metrics.py) itself, so an edit of one runs them all: the 18 family suites
# sum to about 668 s of the estimates in _DURATION_SECONDS on 2026-10-18 (shiploop-e2e 100, -chess-salesforce 115,
# -slice 81, -platform 75, -environment 65, -battleship-salesforce 45, -quality 43, -release-slice 37, -baseline 25,
# -commit-counters 24.5, -sf-guard 20, the other seven 38 together); it was about 182 s for five suites on 2026-10-09.  Two data files are the exception, see _ROW_ONLY_PATHS.
_PREFIX_SUITE_IDS = {
    "test/experiments/shiploop_spec_discovery/": ("planning-score",),
    "test/experiments/shiploop_security/": ("security-harness",),
    "test/fixtures/native-setup-pilot/": ("native-setup-pilot",),
    "test/fixtures/codex-review-relay/": ("diagram-annotator-mcp",),
    "skills/shape-and-ship/": ("marketplace-package",),
    "skills/finish-feature/": ("finish-feature-agy-hooks", "finish-feature-evidence-diff", "marketplace-package"),
    "skills/question-cards/": ("question-cards-mcp", "marketplace-package", "native-marketplace-adapters", "sync-plugin-views", "dual-body-guard"),
    "skills/illustrated-authoring/": ("diagram-annotator-mcp", "marketplace-package", "native-marketplace-adapters", "sync-plugin-views", "dual-body-guard"),
    "skills/in-parallel/": (*_IN_PARALLEL_IDS, "marketplace-package"),
    "test/experiments/in_parallel_queue/": ("in-parallel-queue-audit",),
    "agents/in-parallel.md": (*_IN_PARALLEL_IDS, "marketplace-package"),
    "test/shiploop_e2e/": _E2E_FAMILY_IDS,
    # The committed output of `run.py --baseline-report` and the script that cut its fixtures: the baseline suite pins both.
    "docs/experiments/baseline-spread-20261009/": ("shiploop-e2e-baseline",),
    # The packets and commits regrade of the saved runs, its mutation record and the script that wrote them.
    "docs/experiments/commit-baseline-20261010/": ("shiploop-e2e-commit-counters",),
    # The saved pass-1 and pass-2 living files of the ticket pair and the delta ledgers cut from them, and the script that cut them.
    "docs/experiments/multipass-20261031/": ("shiploop-e2e-delta",),
    # The real pass-1 living files chain B's words and ledger patterns were written from, and the script that cut them.
    "docs/experiments/multipass-chain-b-20261101/": ("shiploop-e2e-user-directory",),
    "docs/experiments/incremental-feature-chain-20261101/": ("shiploop-e2e-incremental-pilot",),
    "docs/experiments/user-listing-chain-20261101/": ("shiploop-e2e-user-chain",),
    # The frozen record shapes the Run Review tests read (figures.json) and the scripts that cut them: the Run Review suite pins both.
    "docs/experiments/run-review-r22c-20261009/": ("shiploop-run-review",),
    "docs/experiments/run-review-r23-20261009/": ("shiploop-run-review",),
    # Frozen extracts of saved runs, each read by the one family suite named here (their file names select nothing).
    "test/fixtures/baseline-spread/": ("shiploop-e2e-baseline",),
    "test/fixtures/fidelity/": ("shiploop-e2e-fidelity",),
    "test/fixtures/shiploop-tap/": ("shiploop-test-counts",),
    "test/fixtures/reorientation/": ("shiploop-e2e-reorientation",),
    "test/fixtures/e2e-environment/": ("shiploop-e2e-environment",),
    "test/fixtures/quality/": ("shiploop-e2e-quality", "shiploop-e2e-brownfield", "shiploop-e2e-brownfield-tickets",
                               "shiploop-e2e-test-adequacy", "shiploop-e2e-ticket-comments", "shiploop-e2e-ticket-sla",
                               "shiploop-e2e-user-chain", "shiploop-e2e-user-directory"),
    "test/fixtures/commit-counters/": ("shiploop-e2e-commit-counters",),
    # The two saved-run extracts the efficiency measurement reads, and the journal rows its test checks.
    "test/fixtures/efficiency/": ("shiploop-e2e-efficiency",),
    "docs/experiments/shiploop-eff-journal-rows/": ("shiploop-efficiency-journal",),
    "docs/shiploop-efficiency-journal-": ("shiploop-efficiency-journal",),
    # Any ShipLoop text may gain a domain word or bring back a retired term: the denylist lint (about 3 s) and the
    # glossary's retired-term scan (under 1 s) read the whole skill folder.
    "skills/shiploop/": ("shiploop-domain-words", "shiploop-retired-terms"),
    # The Improve skill's ShipLoop route files are text a ShipLoop child reads, scanned for retired terms too.
    "skills/improve/references/shiploop-": ("shiploop-retired-terms",),
    "skills/shiploop-run-review/": ("shiploop-run-review", "marketplace-package"),
    # The vendored Until Loop runtime: one suite pins its provenance and hashes, one starts it from a read-only installed
    # copy. Their file names select nothing, so an edit of the runtime ran neither (the stop-rule branch's F2).
    "skills/improve/runtime/until-loop/": ("until-loop-vendor", "installed-skill-invocation"),
}


def _light(suite: Suite) -> bool:
    """Quick/prompt eligibility, independent of refreshed scheduling costs."""
    return suite.id not in _FULL_ONLY_IDS


def _stem(path: str) -> str:
    """A file name as a suite-id stem: shiploop_keepalive.py -> shiploop-keepalive."""

    name = PurePosixPath(path).name
    for suffix in (".test.py", ".test.cjs", ".test.js", ".test.sh"):
        name = name.removesuffix(suffix)
    return PurePosixPath(name).stem.replace("_", "-").lower()


def _prefixed(stem: str, suites: Iterable[Suite]) -> set[str]:
    return {suite.id for suite in suites if suite.id == stem or suite.id.startswith(stem + "-")}


# File names that say nothing about which suite covers them.  plan, review and spec join the list because frozen
# evidence and fixtures carry them (PLAN.md, SPEC.md, review.json, frames/plan.txt: 56 tracked files, all but two
# of them not read by the suites those names matched), and a name match would run eight plan-dispatcher suites, or
# shiploop-e2e, shiploop-navigator-contract and shiploop-run-review, for a push that edits one.  The two real files
# are named explicitly in _PATH_SUITE_IDS and _PREFIX_SUITE_IDS.  shiploop joins the list because the baseline-report
# fixtures carry nineteen frozen copies of the CLI entry, each named shiploop, and a name match ran all seventy-one
# ShipLoop suites (about nineteen minutes) for a push that edits one; the real entry is the leaf's own file name, which the
# leaf rule already skips, and _SHIPLOOP_WIDE_PATHS selects its hub consumers.
_GENERIC_STEMS = frozenset({"skill", "readme", "changelog", "license", "--init--", "plan", "review", "spec", "shiploop"})

_ROOT = Path(__file__).resolve().parents[1]

# The packet-size suites: each renders packets offline and holds their heads under the cut, in order and complete
# (about 25 s together).  A prompt or packet source change is the edit most likely to break them, yet the hub rule
# selected none of them for shiploop_prompts.py: on 2026-10-25 two quick runs after a step-plan prompt edit missed them,
# and a third, wider run caught a head over its cut.
PACKET_SIZE_IDS = (
    "shiploop-packet-completeness",
    "shiploop-step-packets",
    "shiploop-packet-recut",
    "shiploop-head-order",
)

# The code that writes packet text: the prompt catalog, the navigator that assembles each packet, the stage spec
# that orders the stages, and the loop and narrative text the packet obligation ledger anchors in.  Each selects the
# packet-size suites and the ledger beside whatever its name or the hub rule selects.
#
# Assumptions (guarded by PacketSourceSelectionTest in test/test-groups.test.py; change one only with its guard):
# - Every module that writes packet text is listed here.  A new one that is not stays unguarded on a quick run.
# - The hub rule replaces a hub's consumers with _HUB_SUITE_IDS, so the packet suites reach a packet edit only through
#   this explicit list.  Folding this rule into the hub rule, or dropping a module from it, brings back the
#   2026-10-25 miss.
# - The ledger travels with the packet-size suites: its anchors are literal phrases of the prompt text, which a
#   rewrap can split (2.11.0), while the packet-size suites check only sizes and order.
# - Rules only add suites.  targeted() is a union, so this rule never removes a suite another rule selected.
_SHIPLOOP_PACKET_SOURCES = frozenset({
    "skills/shiploop/scripts/shiploop_prompts.py",
    "skills/shiploop/scripts/shiploop_navigator.py",
    "skills/shiploop/scripts/shiploop_report_render.py",
    "skills/shiploop/scripts/shiploop_status_view.py",
    "skills/shiploop/scripts/shiploop_results.py",
    "skills/shiploop/scripts/shiploop_improve_flow.py",
    "skills/shiploop/scripts/shiploop_handoff_gates.py",
    "skills/shiploop/scripts/shiploop_stage_spec.py",
    "skills/shiploop/scripts/shiploop_loops.py",
    "skills/shiploop/scripts/shiploop_narrative.py",
})
# The vocabulary suite checks that each packet names every key and value its stage's gate checks (#39, #32); a prompt
# edit that drops one fails there, so it runs in the prompt loop too.
_SHIPLOOP_PACKET_IDS = (*PACKET_SIZE_IDS, "shiploop-packet-obligations", "shiploop-packet-vocabulary")

# ShipLoop's prompt surface: the skill card and its references
# reach models through packets that these suites render and check.
_SHIPLOOP_PROMPT_IDS = (
    "shiploop-package-integrity",
    "shiploop-guidance",
    "shiploop-reference-routing",
    "shiploop-delegation",
    "shiploop-packet-bounds",
    *PACKET_SIZE_IDS,
    "shiploop-reference",
    "shiploop-navigator-dry-run",
)
_SHIPLOOP_PROMPT_PREFIXES = ("skills/shiploop/references/",)

# The ShipLoop entrypoint, its protocol module, and the five core navigator
# submodules extracted from shiploop_navigator.py; suites invoke these through
# shiploop / shiploop_navigator rather than naming each extracted file directly.
_SHIPLOOP_WIDE_PATHS = frozenset({
    "skills/shiploop/scripts/shiploop",
    "skills/shiploop/scripts/shiploop_protocol.py",
    "skills/shiploop/scripts/shiploop_report_render.py",
    "skills/shiploop/scripts/shiploop_status_view.py",
    "skills/shiploop/scripts/shiploop_handoff_gates.py",
    "skills/shiploop/scripts/shiploop_results.py",
    "skills/shiploop/scripts/shiploop_improve_flow.py",
})

# A file most suites reference (the navigator, the store, the prompt catalog,
# the CLI entrypoint) is a hub: selecting every consumer runs most of ShipLoop
# for any edit.  A hub selects this fixed set of its representative consumers
# instead; the full tier on release commits still runs everything.
HUB_REFERENCE_LIMIT = 8
_HUB_SUITE_IDS = (
    "shiploop-delegation",
    "shiploop-lint",
    "shiploop-actual-improve-cli",
    "shiploop-guidance",
    "shiploop-quality",
    "shiploop-store",
    "shiploop-privacy",
    "shiploop-keepalive",
    "shiploop-planning-handoff",
    "shiploop-rehydration",
    "shiploop-consumer-delivery",
    "shiploop-consumer-delivery-cli",
    "shiploop-literal-transport",
)

# Code paths whose names suites mention; a document's name says nothing.
_REFERENCE_PREFIXES = ("skills/", "agents/", "scripts/", "test/")


# Selection-policy meta-tests name dozens of repository files as test fixtures rather than runtime dependencies.
_SELECTION_META_SUITE_IDS = frozenset({"test-groups"})


@cache
def _suite_sources() -> dict[str, str]:
    """Each suite's source text plus the test helper modules it imports by name."""

    helpers = {
        path.stem: path.read_text(errors="ignore")
        for path in (_ROOT / "test").glob("*.py")
        # The catalog lists every suite and many fixture paths. Reading its
        # selection API does not make a test a consumer of all those files.
        if path.name != "suite_catalog.py" and not path.name.endswith(".test.py")
    }
    sources = {}
    for suite in SUITES:
        if suite.id in _SELECTION_META_SUITE_IDS:
            continue
        path = _ROOT / suite.path
        text = path.read_text(errors="ignore") if path.is_file() else ""
        text += "".join(body for stem, body in helpers.items()
                        if re.search(rf"\b{re.escape(stem)}\b", text))
        sources[suite.id] = text
    # Splitting one suite must preserve its reference selection and hub weight.
    # Any constituent reference selects all three, as the old aggregate did.
    e2e_text = "\n".join(sources[identifier] for identifier in _E2E_SPLIT_IDS)
    for identifier in _E2E_SPLIT_IDS:
        sources[identifier] = e2e_text
    return sources


def _referencing(path: str) -> set[str]:
    """Suites whose source names the changed file (a module name or a file name).

    Only code paths qualify; a document's name (docs/notes.md) says nothing
    about coverage.  Names without a separator (run.py, the bare shiploop
    entrypoint) are too common to mean anything and select nothing here.
    Retained fidelity fixtures use their registered path/prefix consumers:
    a shared basename such as timeline.json does not establish a reader.
    """

    if path.startswith("test/fixtures/fidelity/") or not path.startswith(_REFERENCE_PREFIXES):
        return set()
    name = PurePosixPath(path).name
    token = PurePosixPath(name).stem if name.endswith(".py") else name
    if _stem(path) in _GENERIC_STEMS or not re.search(r"[_.-]", token):
        return set()
    pattern = re.compile(rf"(?<![\w.-]){re.escape(token)}(?![\w-])")
    return {identifier for identifier, text in _suite_sources().items() if pattern.search(text)}


def targeted(changed: Iterable[str]) -> set[str]:
    """Suite ids that a set of changed repository paths points at.

    A changed suite runs itself.  A changed file selects the suites named after
    it (shiploop_navigator.py selects its consumers).  A change under
    skills/<leaf>/, agents/<leaf>.md or changes/<leaf>/ selects the core suites
    named after the leaf, except ShipLoop's, whose leaf name prefixes every
    one of its suites.  A changed file also
    selects the suites whose source names it, so a shared module such as
    shiploop_navigator.py or a test helper reaches its consumers; a hub that more
    than HUB_REFERENCE_LIMIT suites reference, and ShipLoop's entrypoint, select
    the fixed hub consumer set instead.  ShipLoop's prompt surface selects the
    packet suites, and a packet source the packet-size suites, whatever the hub
    rule picks.  A path in _ROW_ONLY_PATHS selects its row, and nothing from
    the prefix, consumer or hub rules.
    """

    ids: set[str] = set()
    for path in changed:
        parts = PurePosixPath(path).parts
        if not parts:
            continue
        row_only = path in _ROW_ONLY_PATHS
        ids.update(suite.id for suite in SUITES if suite.path == path)
        ids.update(_PATH_SUITE_IDS.get(path, ()))
        for prefix, prefixed_ids in _PREFIX_SUITE_IDS.items():
            if path.startswith(prefix) and not row_only:
                ids.update(prefixed_ids)
        leaf = None
        if parts[0] in ("skills", "changes") and len(parts) > 2:
            leaf = parts[1]
        elif parts[0] == "agents" and len(parts) == 2:
            leaf = PurePosixPath(parts[1]).stem
        stem = _stem(path)
        if stem and stem != leaf and stem not in _GENERIC_STEMS:
            ids.update(_prefixed(stem, SUITES))
        if leaf:
            ids.update(_prefixed(leaf, (suite for suite in SUITES if suite.family != "shiploop")))
        if path not in {suite.path for suite in SUITES} and not row_only:
            consumers = _referencing(path)
            logical_count = len(consumers - set(_E2E_SPLIT_IDS)) + bool(consumers.intersection(_E2E_SPLIT_IDS))
            ids.update(consumers if logical_count <= HUB_REFERENCE_LIMIT else _HUB_SUITE_IDS)
        if path == "skills/shiploop/SKILL.md" or path.startswith(_SHIPLOOP_PROMPT_PREFIXES):
            ids.update(_SHIPLOOP_PROMPT_IDS)
        if path in _SHIPLOOP_PACKET_SOURCES:
            ids.update(_SHIPLOOP_PACKET_IDS)
        if path in _SHIPLOOP_WIDE_PATHS:
            ids.update(_HUB_SUITE_IDS)
    return ids


def hub_paths(changed: Iterable[str]) -> tuple[str, ...]:
    """Paths in ``changed`` that touch high-fanout hubs and warrant full CI escalation."""
    suite_paths = {suite.path for suite in SUITES}
    found: list[str] = []
    seen: set[str] = set()
    for path in changed:
        if path in seen:
            continue
        is_hub = path in _SHIPLOOP_WIDE_PATHS
        if not is_hub and path not in suite_paths and path not in _ROW_ONLY_PATHS:
            consumers = _referencing(path)
            logical_count = len(consumers - set(_E2E_SPLIT_IDS)) + bool(consumers.intersection(_E2E_SPLIT_IDS))
            is_hub = logical_count > HUB_REFERENCE_LIMIT
        if is_hub:
            seen.add(path)
            found.append(path)
    return tuple(sorted(found))


def smoke() -> tuple[Suite, ...]:
    """Fixed baseline, independent of the change set."""
    ids = set(_QUICK_CORE_IDS) | {suite.id for suite in SHIPLOOP_SUITES if "quick" in suite.groups}
    return tuple(suite for suite in SUITES if suite.id in ids and _light(suite))


# The full tier's early warning: the short suites again, in their own CI job, so most reds show in minutes rather
# than at the end of a long shard. It repeats suites the full groups already run, so it never owns coverage, and a
# timing refresh may move a suite in or out of it.
FAST_MAX_SECONDS = 15.0
# Longer than the cap, and red in 9 full runs between 2026-11-28 and 2026-12-22 (docs/release-ci-journal.md).
_FAST_ALSO_IDS = frozenset({"shiploop-head-order"})


def fast() -> tuple[Suite, ...]:
    return tuple(suite for suite in SUITES if suite.id in _FAST_ALSO_IDS
                 or _DURATION_SECONDS.get(suite.path, _FALLBACK_DURATION_SECONDS) <= FAST_MAX_SECONDS)


# What a release waits for: every suite but these long ones (owner decision 2026-12-22, docs/release-ci-journal.md).
# They run in the full tier (daily, on CI infrastructure and hub edits, on request) and in quick when a change
# selects them; never at release. So a release can ship a
# break that only they would catch, found by the next full run. The list is explicit: a timing refresh never moves a
# suite in or out, and validate_catalog refuses an unlisted suite over QUICK_MAX_SECONDS.
_NIGHTLY_IDS = frozenset({
    "ask-agent-parallel", "in-parallel-queue", "plan-dispatcher-mutants", "plan-dispatcher-scenarios",
    "shiploop-actual-improve-cli", "shiploop-callback-contract", "shiploop-e2e-brownfield-tickets",
    "shiploop-e2e-review-attribution", "shiploop-e2e-slice", "shiploop-e2e-stage-build",
    "shiploop-e2e-stage-live", "shiploop-e2e-stages", "shiploop-e2e-test-adequacy", "shiploop-e2e-ticket-sla",
    "shiploop-e2e-user-directory", "shiploop-full-runtime", "shiploop-handoff", "shiploop-keepalive",
    "shiploop-loophole-gates", "shiploop-loops", "shiploop-navigator-contract", "shiploop-owner-notes",
    "shiploop-skill-calls", "shiploop-step-edges", "shiploop-test-loop", "shiploop-workspace",
})


def release() -> tuple[Suite, ...]:
    return tuple(suite for suite in SUITES if suite.id not in _NIGHTLY_IDS)


def quick(changed: Iterable[str] = ()) -> tuple[Suite, ...]:
    """Baseline plus eligible targets; an exact catalog runner edit always runs itself."""
    paths = set(changed)
    ids = {suite.id for suite in smoke()} | targeted(paths)
    return tuple(suite for suite in SUITES if suite.id in ids
                 and (_light(suite) or suite.path in paths))


QUICK_SHARD_THRESHOLD_SECONDS = 600.0


def quick_fifo_seconds(suites: Iterable[Suite]) -> float:
    """Estimate catalog-order FIFO wall time with CI's four suite workers.

    Committed costs are scheduling observations, not eligibility or time limits.
    Missing observations retain the existing conservative 60-second fallback.
    """
    workers = [0.0] * 4
    for suite in suites:
        worker = min(range(4), key=lambda index: (workers[index], index))
        workers[worker] += _DURATION_SECONDS.get(suite.path, _FALLBACK_DURATION_SECONDS)
    return max(workers)


def planned_quick_groups(changed: Iterable[str] = ()) -> tuple[str, ...]:
    """Split only when the unchanged quick selection estimates above ten minutes."""
    if quick_fifo_seconds(quick(changed)) > QUICK_SHARD_THRESHOLD_SECONDS:
        return ("quick-1", "quick-2")
    return ("quick",)


def affected(changed: Iterable[str] = ()) -> tuple[Suite, ...]:
    """Quick's changed-file portion, disjoint from the fixed smoke baseline."""
    baseline = {suite.id for suite in smoke()}
    return tuple(suite for suite in quick(changed) if suite.id not in baseline)


def prompt(changed: Iterable[str] = ()) -> tuple[Suite, ...]:
    """The prompt tier: the packet suites plus the light suites whose own files changed.

    The packet suites are the packet-size suites and the obligation ledger, whose
    anchors are literal phrases in the prompt text: the 2.11.0 release failed CI
    there after a rewrap split one across two source lines, while the four
    packet-size suites passed locally.  It is the local loop for a prompt or
    packet edit, about 25 s; quick stays the gate before a push.

    Assumptions: it is never a gate (it leaves out the hub consumers that quick
    adds), it runs only light suites, so a changed heavy suite
    waits for the full tier.
    """

    paths = set(changed)
    ids = set(_SHIPLOOP_PACKET_IDS) | {suite.id for suite in SUITES if suite.path in paths}
    if paths.intersection(_E2E_TEST_PATHS):
        ids.update(_E2E_SPLIT_IDS)
    return tuple(suite for suite in SUITES if suite.id in ids and _light(suite))


def select(groups: Iterable[str], changed: Iterable[str] = ()) -> tuple[Suite, ...]:
    """Return the deduplicated union in catalog order for named local groups.

    ``changed`` (repository-relative paths) affects quick, its shards, affected and prompt.
    """

    requested = tuple(groups)
    changed = tuple(changed)
    unknown = set(requested) - set(GROUPS)
    if unknown:
        raise ValueError("unknown test group: " + ", ".join(sorted(unknown)))
    if not requested or "all" in requested:
        return SUITES
    selected: set[str] = set()
    for group in requested:
        if group == "quick":
            selected.update(suite.id for suite in quick(changed))
        elif group in {"quick-1", "quick-2"}:
            selected.update(suite.id for suite in _lpt_shards(quick(changed), count=2)[int(group[-1]) - 1])
        elif group == "card":
            selected.update(CARD_CHECKS)
            selected.update(targeted(changed))
        elif group == "release":
            selected.update(suite.id for suite in release())
        elif group.startswith("release-"):
            shards = _lpt_shards(release(), count=RELEASE_SHARD_COUNT, costs=_MATRIX_SECONDS)
            selected.update(suite.id for suite in shards[int(group.removeprefix("release-")) - 1])
        elif group == "fast":
            selected.update(suite.id for suite in fast())
        elif group == "smoke":
            selected.update(suite.id for suite in smoke())
        elif group == "affected":
            selected.update(suite.id for suite in affected(changed))
        elif group == "prompt":
            selected.update(suite.id for suite in prompt(changed))
        elif group.startswith("shiploop-") and group[-1:] in {"1", "2", "3"}:
            selected.update(suite.id for suite in SHIPLOOP_SHARDS[int(group[-1]) - 1])
        else:
            selected.update(
                suite.id for suite in SUITES
                if suite.family == group or group in suite.groups
            )
    return tuple(suite for suite in SUITES if suite.id in selected)


validate_catalog()
