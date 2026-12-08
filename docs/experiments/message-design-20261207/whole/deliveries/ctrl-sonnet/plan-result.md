# ShipLoop navigator result

```shiploop-state
{
  "action": "nav-a9a22ffc702a48c8add37cb4ef626253",
  "navigator_protocol_version": 4,
  "result": {
    "assumptions": [
      {
        "assumption": "Node 26 has fetch and WebSocket built in",
        "disposition": "evidenced",
        "evidence": [
          "<run>/.shiploop-runs/work-20261208-084621-d1393b/run/scratch/node-globals.txt"
        ],
        "id": "A1"
      },
      {
        "assumption": "Headless Chrome can be driven from a script for the page check",
        "disposition": "evidenced",
        "evidence": [
          "<run>/.shiploop-runs/work-20261208-084621-d1393b/run/scratch/cdp-probe.txt"
        ],
        "id": "A2"
      },
      {
        "assumption": "node --test does not run files under e2e/",
        "disposition": "evidenced",
        "evidence": [
          "<run>/.shiploop-runs/work-20261208-084621-d1393b/run/scratch/disc.txt"
        ],
        "id": "A3"
      }
    ],
    "concerns": {
      "W1": [
        {
          "anchor": "R-2 R-7 NFR-1 AD-5",
          "applies": "yes",
          "decision": "single page, form, order list, 1 s poll, light/dark",
          "id": "ui",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "R-3 R-6 R-8",
          "applies": "yes",
          "decision": "state, place, cancel, callback endpoints",
          "id": "api",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "R-4 R-5",
          "applies": "yes",
          "decision": "charge request then later callback, possibly duplicated or missing",
          "id": "messaging",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "R-9 AD-3 AD-8",
          "applies": "yes",
          "decision": "one JSON file through the store",
          "id": "state",
          "owner_stage": "step-plan"
        },
        {
          "applies": "no",
          "id": "migrate-before",
          "reason": "new system, no data"
        },
        {
          "applies": "no",
          "id": "migrate-after",
          "reason": "no data to migrate"
        },
        {
          "applies": "no",
          "id": "switchover",
          "reason": "local demo, nothing to switch"
        },
        {
          "anchor": "R-5 AD-8",
          "applies": "yes",
          "decision": "single process, synchronous changes; only awaiting orders change",
          "id": "concurrency",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "AD-7",
          "applies": "yes",
          "decision": "Node built-ins only",
          "id": "platform-services",
          "owner_stage": "step-plan"
        },
        {
          "applies": "no",
          "id": "scale",
          "reason": "single-person demo"
        },
        {
          "anchor": "NFR-2 AD-6",
          "applies": "yes",
          "decision": "loopback bind, loopback callbacks, foreign Origin 403, 10 KB body limit, textContent",
          "id": "security",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "R-1",
          "applies": "yes",
          "decision": "startup line and errors on stderr, including failed charge requests",
          "id": "observability",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "R-1 R-9",
          "applies": "yes",
          "decision": "PORT, PROVIDER_PORT, DATA_FILE",
          "id": "config",
          "owner_stage": "step-plan"
        },
        {
          "anchor": "R-3",
          "applies": "yes",
          "decision": "provider not running: order accepted, expires, shop logs the failed charge",
          "id": "setup-interception",
          "owner_stage": "step-plan"
        },
        {
          "applies": "no",
          "id": "performance",
          "reason": "no bound requested"
        },
        {
          "anchor": "NFR-1",
          "applies": "yes",
          "decision": "labelled controls, focus outline, AA contrast, status in words",
          "id": "accessibility",
          "owner_stage": "step-plan"
        }
      ]
    },
    "evidence_refs": [
      "<run>/.shiploop-runs/work-20261208-084621-d1393b/run/loops/nav-a9a22ffc702a48c8add37cb4ef626253-terminal.json",
      "<run>/.shiploop-runs/work-20261208-084621-d1393b/worktree/docs/shiploop/architecture.md",
      "<run>/.shiploop-runs/work-20261208-084621-d1393b/worktree/docs/shiploop/spec.md"
    ],
    "headline": "One work item: the whole shop and provider with their tests",
    "outcome": "done",
    "summary": "One cohesive item (small app; splitting adds stage rounds without a separate checkable result). No experiments needed. Added NFR-2 clause: foreign-Origin POSTs get 403. Dependency order inside the item: lib/orders.js, lib/store.js, provider.js, shop.js, lib/page.js, browser check.",
    "work_items": [
      {
        "context": "Ready: empty repo, Node 26 (baseline: no tests, missing coverage). Done: node --test passes TC-1..TC-12 and node e2e/browser-check.js passes TC-13. Specs: KNOWLEDGE/spec.md; checks: environment.md#harnesses-and-suites; structure and seams: architecture.md#structure (CommonJS; tests require lib/orders.js and lib/store.js, e2e spawns shop.js and provider.js). Also add README.md and .gitignore (data/). Authority: files in the worktree and local processes on loopback only. Correct conflicts by amending spec in place.",
        "follows": [
          "R-1",
          "R-2",
          "R-3",
          "R-4",
          "R-5",
          "R-6",
          "R-7",
          "R-8",
          "R-9",
          "R-10",
          "NFR-1",
          "NFR-2",
          "AD-1",
          "AD-2",
          "AD-3",
          "AD-4",
          "AD-5",
          "AD-6",
          "AD-7",
          "AD-8",
          "AD-9"
        ],
        "id": "W1",
        "slice": "spine",
        "title": "Corner Shop: order rules, store, provider, shop API and page, with tests"
      }
    ]
  },
  "run_id": "nav-f70467123f8c4171b89e538ac5d7190c",
  "stage": "plan",
  "workitem": null
}
```
