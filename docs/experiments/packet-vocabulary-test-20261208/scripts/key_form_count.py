#!/usr/bin/env python3
"""How many findings the JSON-key form ("member":) would add on each key-set row of the vocabulary test's table.

usage: key_form_count.py <dir of walk-<stage>.packet.txt files>   (run from the checkout root)
A row's object is "whole" in the Result template when every member it checks appears as a key, "part" when some
do, "none" when none do.  The test uses the key form only on the "whole" rows.
"""
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("pv", "test/shiploop-packet-vocabulary.test.py")
pv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pv)
KEYSETS = {"_PLAN_OPEN", "ROW_TEMPLATE", "TARGET_TEMPLATE", "KEYS", "SKILL_KEYS", "COMMAND_KEYS",
           "CASE_PLACEHOLDERS", "TEST_CASE_KEYS", "MOCK_KEYS", "FIELDS"}
rows = [r for r in pv.TABLE if r.form is not None and (r.name in KEYSETS or (r.name == "_FIELDS" and r.item))]
counts = {"whole": [0, 0], "part": [0, 0], "none": [0, 0]}
for r in rows:
    text = (Path(sys.argv[1]) / f"walk-{r.stage}.packet.txt").read_text()
    members = [m for m in pv.members(r) if m not in r.exclude]
    as_key = [m for m in members if pv.named(text, m, pv.KEY)]
    missing = [m for m in members if m not in as_key]
    state = "whole" if not missing else ("part" if as_key else "none")
    counts[state][0] += 1
    counts[state][1] += len(missing)
    print(f"{r.stage:18s} {r.label:44s} form={r.form:6s} object-in-template={state:5s} missing-as-key={missing}")
for state, (n, m) in counts.items():
    print(f"{state}: {n} rows, {m} members a key-form check would flag")
