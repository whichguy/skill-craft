#!/usr/bin/env python3
"""Apply prompt patch v3 (P3-1, P3-2) to a skill-craft worktree. Rerunnable and idempotent.

Usage: python3 apply_v3.py <worktree dir> <patch file>

P3-1: in test/shiploop_e2e/cases.json, breezybot prompt: after the one line starting with
      "**Stop-Reason & Recovery Contract" (followed by an empty line), insert an empty line and the
      paragraph read from the patch file between the lines "<<<P3-1" and "P3-1>>>".
P3-2: in test/shiploop-e2e-cloudybot.test.py, inside def test_breezybot_case_catalog_and_prefix_isolation
      only, after the line holding "Run one SOQL query and get the rows back.", add a line with the
      same indentation: "Non-Text Content Reservation",

Every place is found by text, never by line number. All guards are checked before any file is written.
"""
import json
import sys
from pathlib import Path

CASES_REL = Path("test/shiploop_e2e/cases.json")
TEST_REL = Path("test/shiploop-e2e-cloudybot.test.py")
CASE = "breezybot"
PHRASE = "Non-Text Content Reservation"
STOP_PREFIX = "**Stop-Reason & Recovery Contract"
METHOD_DEF = "    def test_breezybot_case_catalog_and_prefix_isolation("
ANCHOR = '"Run one SOQL query and get the rows back.",'
NEW_ITEM = '"Non-Text Content Reservation",'


def fail(msg):
    print(f"GUARD FAILED: {msg}. Nothing written.", file=sys.stderr)
    sys.exit(2)


def read_paragraph(patch_path):
    lines = patch_path.read_text(encoding="utf-8").split("\n")
    starts = [i for i, ln in enumerate(lines) if ln == "<<<P3-1"]
    ends = [i for i, ln in enumerate(lines) if ln == "P3-1>>>"]
    if len(starts) != 1 or len(ends) != 1:
        fail(f"patch file: expected one '<<<P3-1' and one 'P3-1>>>' line, found {len(starts)} and {len(ends)}")
    if ends[0] - starts[0] != 2:
        fail(f"patch file: expected exactly one line between the markers, found {ends[0] - starts[0] - 1}")
    para = lines[starts[0] + 1]
    if not para.strip() or PHRASE not in para or para.count(PHRASE) != 1:
        fail("patch file: the paragraph is empty or does not contain the phrase exactly once")
    if f"    {NEW_ITEM}" not in lines:
        fail(f"patch file: P3-2 line '    {NEW_ITEM}' not found; the script's P3-2 text no longer matches the patch")
    return para


def plan_p31(prompt, para):
    """Return (new_prompt, status)."""
    count = prompt.count(PHRASE)
    if count == 1:
        if para not in prompt.split("\n"):
            print(f"WARNING: P3-1 '{PHRASE}' is present once but its line differs from the patch paragraph; left as is.")
        return prompt, "already applied"
    if count != 0:
        fail(f"P3-1: '{PHRASE}' occurs {count} times in the {CASE} prompt (expected 0 or 1)")
    lines = prompt.split("\n")
    hits = [i for i, ln in enumerate(lines) if ln.startswith(STOP_PREFIX)]
    if len(hits) != 1:
        fail(f"P3-1: expected exactly one line starting with '{STOP_PREFIX}', found {len(hits)}")
    i = hits[0]
    if i + 1 >= len(lines) or lines[i + 1] != "":
        fail("P3-1: the line after the stop-reason paragraph is not an empty line")
    new_lines = lines[: i + 1] + ["", para] + lines[i + 1:]
    new_prompt = "\n".join(new_lines)
    after = sum(1 for ln in new_lines if PHRASE in ln)
    if after != 1 or new_prompt.count(PHRASE) != 1:
        fail(f"P3-1: after insertion '{PHRASE}' would occur on {after} lines (expected 1)")
    return new_prompt, "applied"


def plan_p32(text):
    """Return (new_text, status)."""
    lines = text.split("\n")
    defs = [i for i, ln in enumerate(lines) if ln.startswith(METHOD_DEF)]
    if len(defs) != 1:
        fail(f"P3-2: expected one line starting with '{METHOD_DEF.strip()}', found {len(defs)}")
    start = defs[0]
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("    def ") or lines[j].startswith("class "):
            end = j
            break
    body = range(start, end)
    have = [j for j in body if f'"{PHRASE}"' in lines[j]]
    if len(have) == 1:
        return text, "already applied"
    if len(have) != 0:
        fail(f'P3-2: "{PHRASE}" occurs on {len(have)} lines of the method (expected 0 or 1)')
    anchors = [j for j in body if ANCHOR in lines[j]]
    if len(anchors) != 1:
        fail(f"P3-2: expected the anchor line once inside the method, found {len(anchors)}")
    a = anchors[0]
    indent = lines[a][: len(lines[a]) - len(lines[a].lstrip())]
    new_lines = lines[: a + 1] + [indent + NEW_ITEM] + lines[a + 1:]
    return "\n".join(new_lines), "applied"


def main():
    if len(sys.argv) != 3:
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        sys.exit(64)
    wt = Path(sys.argv[1])
    patch_path = Path(sys.argv[2])
    cases_path = wt / CASES_REL
    test_path = wt / TEST_REL

    para = read_paragraph(patch_path)

    raw = cases_path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        fail("cases.json is not a JSON object")
    if (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8") != raw:
        fail("cases.json does not round-trip through json.dumps(indent=2, ensure_ascii=False) + newline")
    for name, case in data.items():
        if not isinstance(case, dict) or not isinstance(case.get("prompt"), str):
            fail(f"case '{name}' has no string 'prompt'")
    if CASE not in data:
        fail(f"no '{CASE}' case in cases.json")

    old_prompt = data[CASE]["prompt"]
    new_prompt, s1 = plan_p31(old_prompt, para)

    test_raw = test_path.read_bytes()
    if b"\r" in test_raw:
        fail("test file contains carriage returns")
    test_text = test_raw.decode("utf-8")
    new_test, s2 = plan_p32(test_text)

    # All guards passed: build outputs, verify, then write.
    new_cases = raw
    if s1 == "applied":
        data[CASE]["prompt"] = new_prompt
        new_cases = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if json.loads(new_cases.decode("utf-8"))[CASE]["prompt"] != new_prompt:
            fail("rebuilt cases.json does not read back the new prompt")
    if new_cases != raw:
        cases_path.write_bytes(new_cases)
    if new_test != test_text:
        test_path.write_text(new_test, encoding="utf-8")

    print(f"P3-1 (cases.json {CASE} prompt): {s1}")
    print(f"P3-2 ({TEST_REL.name}): {s2}")
    print(f"{CASE} prompt before: {len(old_prompt)} chars, {len(old_prompt.split(chr(10)))} lines")
    print(f"{CASE} prompt after:  {len(new_prompt)} chars, {len(new_prompt.split(chr(10)))} lines")


if __name__ == "__main__":
    main()
