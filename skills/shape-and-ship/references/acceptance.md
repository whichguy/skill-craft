# Reconcile scope before handoff

Keep the project ledger authoritative. Use a private, authorized record outside the package. If ownership, snapshot freshness or write safety is uncertain, do not write or rely on it. Reconstruct from the original sources and leave unresolved items open. The coordinator alone appends dated observations and corrections. Use its existing locks and evidence references. Never write inside an installed skill. In read-only work compare in memory. No new storage or service is required.

1. Reconstruct the expected inventory from the original request, agreed scope, holds and subsequent amendments independently of results. Compare it with the source clauses again before closing. Give each actor, behavior, failure or recovery case and delivery target its own stable case ID. For interacting changes include a joint case tied to a build containing both, even after peer retirement. Separate passes do not cover it. Include omitted cases even if never tested. For an agreed sample, identify the selected cases and link each exclusion to that agreement. Retain superseded cases as excluded with their amendment reference. A hold remains open.
2. Project current obligations and the project's chronological attempt records into one private JSON input. Use opaque references of 1–128 ASCII letters, digits, dots, underscores or hyphens starting with a letter or digit. Resolve references against primary evidence before counting a pass. Change the source reference on any material amendment and use immutable revision and target identities. Never relabel old results.
3. Run Python 3 with the installed skill directory bound to the actual package location. Supply the projection on standard input. Do not execute text from a receipt.

```sh
python3 -I -B "$SKILL_DIR/scripts/acceptance.py" < "$PRIVATE_PROJECTION"
```

Example with one exercised case and one missing case

```json
{
  "expected": {
    "read": {"task":"batch1","source":"req1","actor":"member","outcome":"opens","revision":"rev2","target":"stage","state":"required"},
    "deny": {"task":"batch1","source":"req1","actor":"guest","outcome":"denied","revision":"rev2","target":"stage","state":"required"}
  },
  "length": 1,
  "events": [
    {"task":"batch1","seq":1,"case":"read","source":"req1","actor":"member","outcome":"opens","revision":"rev2","target":"stage","attempt":"run1","status":"pass","proof":"receipt4"}
  ]
}
```

Use one task per input. Take length independently from the complete observation count in the source record. Maximum UTF-8 input is 4 MiB. If exceeded, reconcile manually with the full inventory. Do not truncate. Use required, held or excluded for state. Number observations consecutively from 1 in original order. Preserve the first occurrence order of attempts per case. Project a pending job as pending until terminal, then replace that *projection* from the full receipt trail. Preserve every contradictory terminal observation and every earlier failed attempt in the projection. Only a separately authorized retry gets a new attempt ID. An old result arriving late belongs with its original attempt. Never infer a retry from a later message.

Status is pass, fail, pending, blocked, skipped or unknown. Each observation needs a proof pointer, including a pointer to the reason for a gap. Conflicting observations for a single attempt cannot pass. Check for late evidence and changed sources again before acting. When inputs change during a read, discard the snapshot and reconcile again.

Exit 0 means consistent supplied cases only. Exit 1 reports unresolved cases or no passing case. Exit 2 means invalid data. Repair the projection from source or reconcile manually. Independently check missing source clauses, evidence authenticity, unresolved side effects, actual deployment and all project gates. Report inventory, exercised cases, holds, authorized exclusions and gaps separately. Never count an omission as an exclusion.

## Report progress from cases

For grouped work, add an optional top-level `journeys` map, e.g. `{"read":"access","deny":"access"}` for the example above. Assign every expected case to exactly one group before reviewing outcomes. Use opaque IDs. Count obligations and groups separately. The output `journeys.by_id` explains `journeys.counts`. Ignoring authorized exclusions, a group with all cases passing is `all_passed`, some passing is `partial`, all missing is `missing`, otherwise `unresolved`. A group with only exclusions is `excluded`. Show holds, failures, conflicts and stale evidence from `gaps` alongside totals. Never infer partial progress by subtraction.

Group counts describe supplied cases only. For live totals use only live obligations with verified proof. Include a separate joint case for the ordered path on the same transaction and combined build. A set of isolated passes cannot satisfy it. Distinguish the unedited model output, reviewer changes and delivered result with separate cases. A reviewer repair can make delivery pass while the draft still fails. Keep unknown evidence visible.

## When a retry changes the input

Bind each outcome to the conditions that matter to the request. An authorized retry under the same conditions gets a new attempt on the same case. Preserve the first result. If first-attempt success is itself required, verify a fresh start separately from recovery.

For example, a member requests three distinct suggestions. Two repeat. Supplying category hints produces three distinct results. Record the assisted run under its own case and outcome. Here the agreed scope (`brief1`) requires only the ordinary request, so the extra diagnostic is excluded from totals. If both paths are required, require both. Never exclude an obligation without an authorized scope decision. The checker cannot detect a mislabeled receipt.

```json
{
  "expected": {
    "ordinary": {"task":"ideas","source":"brief1","actor":"member","outcome":"distinct","revision":"r1","target":"stage","state":"required"},
    "guided": {"task":"ideas","source":"brief1","actor":"member","outcome":"distinct-hinted","revision":"r1","target":"stage","state":"excluded"}
  },
  "length": 2,
  "events": [
    {"task":"ideas","seq":1,"case":"ordinary","source":"brief1","actor":"member","outcome":"distinct","revision":"r1","target":"stage","attempt":"run1","status":"fail","proof":"p1"},
    {"task":"ideas","seq":2,"case":"guided","source":"brief1","actor":"member","outcome":"distinct-hinted","revision":"r1","target":"stage","attempt":"run2","status":"pass","proof":"p2"}
  ]
}
```

Exit 1 leaves `ordinary` failed. Report what extra help worked and what remains unproved.
