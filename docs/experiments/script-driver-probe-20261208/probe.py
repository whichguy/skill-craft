#!/usr/bin/env python3
"""Script-driver probe (2026-12-08): build a stage result ONLY from the packet's text, submit it through the CLI.

Usage (one ShipLoop checkout per process; the environment must carry SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off
SHIPLOOP_KEEPALIVE=off, a private XDG_STATE_HOME and TMPDIR):

    python3 -B probe.py case <checkout> <stage> <label> <evidence-dir>
    python3 -B probe.py walk <checkout> <label> <evidence-dir>
    python3 -B probe.py stages <checkout> <label> <evidence-dir>

``case`` walks a run to <stage> with the checkout's own test helpers (test/shiploop-test-loop.test.py TestLoopTests),
then fills the stage's Result template by the pre-registered rule (PREREGISTRATION.md, T0-T8) and runs the packet's
printed callback once.  ``walk`` does that at every producer stage of one whole delivery, advancing a refused stage
with the helper's synthetic result.  The fill rule never reads a validator or a test to choose a value.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

STAGE_WORDS = ("intake discovery research spec test-strategy plan prepare step-plan test-spec validate-existing "
               "implement test document reflect-and-revise system-test-author system-test product-acceptance "
               "release-plan release-check release release-verify operations handoff").split()
# Longest first, so "release-plan" wins over "release" and "test-spec" over "test".
STAGE_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, STAGE_WORDS), key=len, reverse=True))
                      + r")(?![\w-])")
PLACEHOLDER_RE = re.compile(r"<[^<>]*>")
ID_FORM_RE = re.compile(r"^<?([A-Z]+)-<n>")
ABS_RE = re.compile(r"^<absolute path")
REPO_FILE_RE = re.compile(r"^<(repository-relative |existing )?(file|path)|file or glob")
NEW_FILE_RE = re.compile(r"\bnew file\b")
# Post-hoc sensitivity variant (PROBE_RULE=v3, README "v3"): two sub-rules that bring T3/T4 closer to the brief's
# wording ("an enumeration ... R-<n> -> R-1") after v2 showed T3 and T4 narrower than it.  Off by default.
V3 = __import__("os").environ.get("PROBE_RULE") == "v3"
ID_ANY_RE = re.compile(r"([A-Z]+-?)<n>")
ENUM_RE = re.compile(r"^<?([a-z][a-z-]*)(\|[a-z][a-z-]*)+>?$")


# --------------------------------------------------------------------------------------------- the fill rule

class Packet:
    """The packet text and the run-specific values it points to."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.lines = text.splitlines()
        self.symbols = dict(re.findall(r"\b(KNOWLEDGE|RUN|GUIDES|WORKTREE) = (\S+)", text))

    def line_of(self, needle: str) -> int:
        for number, line in enumerate(self.lines, 1):
            if needle in line:
                return number
        return 0

    def expand(self, value: str) -> str:
        for name, path in self.symbols.items():
            if value.startswith(name + "/"):
                return path + value[len(name):]
        return value

    def template(self) -> tuple[Any, int]:
        start = self.line_of("Result template:")
        if not start:
            raise ValueError("packet prints no Result template")
        body: list[str] = []
        inside = False
        for line in self.lines[start:]:
            if line.startswith("```shiploop-state"):
                inside = True
                continue
            if inside and line.startswith("```"):
                break
            if inside:
                body.append(line)
        return json.loads("\n".join(body)), start  # T0: a non-JSON template raises, recorded as a finding

    def callback(self) -> tuple[str, list[str], int]:
        number = self.line_of("Callback for this stage")
        line = self.lines[number - 1]
        inbox = re.search(r"result written to (\S+?);", line).group(1)
        command = line[line.rindex("): ") + 3:]
        return inbox, shlex.split(command), number

    def keeps_up_to_date(self) -> tuple[list[str], int]:
        number = self.line_of("This stage keeps these up to date")
        if not number:
            return [], 0
        tail = self.lines[number - 1].split(":", 1)[1].strip().rstrip(".")
        return [self.expand(item.strip()) for item in tail.split(",") if item.strip()], number

    def pass_log(self) -> tuple[str, int]:
        number = self.line_of("This action's pass log")
        if not number:
            return "", 0
        found = re.search(r"(RUN/notes/\S+?\.md)", self.lines[number - 1])
        return (self.expand(found.group(1)) if found else ""), number

    def repo_file(self) -> tuple[str, int]:
        worktree = self.symbols.get("WORKTREE", "")
        listed = subprocess.run(["git", "-C", worktree, "ls-files"], capture_output=True, text=True).stdout.split()
        knowledge = self.symbols.get("KNOWLEDGE", "")
        home = knowledge[len(worktree) + 1:] if knowledge.startswith(worktree + "/") else "\0"
        files = sorted(f for f in listed if not f.startswith(".") and not f.startswith(home + "/"))
        return (files[0] if files else ""), self.line_of("WORKTREE = ")


def is_placeholder(value: str) -> bool:
    return value == "..." or bool(PLACEHOLDER_RE.search(value)) or (V3 and bool(ENUM_RE.match(value)))


def fill(packet: Packet) -> tuple[Any, list[str]]:
    """The result the rule builds from ``packet`` alone, and the log of every forced choice."""
    template, template_line = packet.template()
    choices: list[str] = []

    def one(value: str, key: str) -> str:
        if V3:
            enum = ENUM_RE.match(value)
            if enum:
                choices.append(f"T4b enum (v3) {key!r}: {value!r} -> {enum.group(1)!r} (first listed option)")
                return enum.group(1)
            anywhere = ID_ANY_RE.search(value)
            if anywhere and not ID_FORM_RE.match(value):
                choices.append(f"T3b id (v3)  {key!r}: {value!r} -> {anywhere.group(1)}1")
                return anywhere.group(1) + "1"
        found = ID_FORM_RE.match(value)
        if found:
            choices.append(f"T3 id form   {key!r}: {value!r} -> {found.group(1)}-1 (template line ~{template_line})")
            return found.group(1) + "-1"
        stage = STAGE_RE.search(value) if value.startswith("<") else None
        if stage:
            choices.append(f"T4 enum      {key!r}: {value!r} -> {stage.group(1)!r} (named in the placeholder)")
            return stage.group(1)
        if ABS_RE.search(value):
            files, number = packet.keeps_up_to_date()
            if files:
                choices.append(f"T5 abs path  {key!r}: {value!r} -> {files[0]!r} (packet line {number})")
                return files[0]
            log, number = packet.pass_log()
            if log:
                Path(log).parent.mkdir(parents=True, exist_ok=True)
                with open(log, "a", encoding="utf-8") as handle:
                    handle.write("x-pass-log\n")
                choices.append(f"T5 abs path  {key!r}: {value!r} -> pass log {log!r} created (packet line {number})")
                return log
        if REPO_FILE_RE.search(value) and not NEW_FILE_RE.search(value):
            path, number = packet.repo_file()
            if path:
                choices.append(f"T6 repo file {key!r}: {value!r} -> {path!r} (WORKTREE, packet line {number})")
                return path
        choices.append(f"T7 generic   {key!r}: {value!r} -> 'x-{key}'")
        return "x-" + key

    def walk(value: Any, key: str) -> Any:
        if isinstance(value, dict):
            return {name: walk(item, name) for name, item in value.items()}
        if isinstance(value, list):
            return [walk(item, key) for item in value]
        if isinstance(value, str) and is_placeholder(value):
            return one(value, key)
        return value

    return walk(template, ""), choices


# --------------------------------------------------------------------------------------------- the run walk

class Driver:
    """A run walked with the checkout's own TestLoopTests helpers; one stage at a time measured through the CLI."""

    def __init__(self, checkout: Path) -> None:
        self.checkout = checkout
        sys.path.insert(0, str(checkout / "skills/shiploop/scripts"))
        sys.path.insert(0, str(checkout / "test"))
        spec = importlib.util.spec_from_file_location("probe_test_loop", checkout / "test/shiploop-test-loop.test.py")
        self.tl = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tl)
        import shiploop_loop_support as support  # the checkout's own
        import shiploop_knowledge_support as knowledge_support
        self.support = support
        self.knowledge_support = knowledge_support
        self.case = self.tl.TestLoopTests("runTest")
        self.case.setUp()
        self.case.start()

    def close(self) -> None:
        self.case.doCleanups()

    def stage(self) -> str:
        return self.tl.nav.current_stage(self.case.state())

    def inner(self) -> bool:
        return self.tl.loops.cursor(self.case.state()) is not None

    def product_work(self, stage: str) -> None:
        """The product files the helper's pass_loop writes at a test-loop stage (not result content)."""
        if stage in self.tl.test_loop.STAGES:
            (self.case.repo / "fixed.txt").write_text("fixed\n")
            (self.case.repo / "retained.txt").write_text("retained\n")

    def packet(self) -> tuple[Packet, str]:
        """The packet a model is given: the CLI's ``next``, then the full packet file it names."""
        argv = [sys.executable, str(self.checkout / "skills/shiploop/scripts/shiploop"), "next",
                "--run-dir=" + str(self.case.run_dir)]
        out = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        found = re.search(r"Full packet: (\S+\.md)", out.stdout)
        text = Path(found.group(1)).read_text(encoding="utf-8") if found else out.stdout
        return Packet(text), out.stdout

    def measure(self, label: str, evidence: Path) -> dict[str, Any]:
        """Fill the current stage's template from its packet, submit it once through the printed callback."""
        stage = self.stage()
        self.product_work(stage)
        if self.inner():
            self.support.finish_loop(self.case.run_dir, outcome="done")
        state = self.case.state()
        if stage in self.knowledge_support.knowledge.CLOSES:
            self.knowledge_support.write(state)
        packet, stdout = self.packet()
        # Driver work the packet asks for (PREREGISTRATION.md, "besides the result file"): each file of the packet's
        # "This stage keeps these up to date (create them if missing)" line is created when missing, with the body
        # the helpers write for that file.  (Fixed after the first chained walk, evidence/head-v1.*: the code had
        # created them only at the stages in knowledge.CLOSES, which the pre-registration did not say.)
        work: list[str] = []
        files, number = packet.keeps_up_to_date()
        for name in files:
            path = Path(name)
            if not path.is_file():
                path.parent.mkdir(parents=True, exist_ok=True)
                body = (self.knowledge_support.sections(path.name)
                        if path.name in self.knowledge_support.knowledge.SECTIONS else "Synthetic knowledge.\n")
                path.write_text("# " + path.stem + "\n\n" + body, encoding="utf-8")
                work.append(f"driver work: created {name} (packet line {number}, 'create them if missing')")
        record: dict[str, Any] = {"label": label, "stage": stage}
        (evidence / f"{label}.packet.txt").write_text(packet.text, encoding="utf-8")
        try:
            result, choices = fill(packet)
        except (ValueError, json.JSONDecodeError) as exc:
            record.update(outcome="not measurable", reason=f"template: {exc}")
            return record
        choices = work + choices
        inbox, argv, callback_line = packet.callback()
        body = "```shiploop-state\n" + json.dumps(result, indent=2) + "\n```\n"
        Path(inbox).parent.mkdir(parents=True, exist_ok=True)
        Path(inbox).write_text(body, encoding="utf-8")
        (evidence / f"{label}.result.txt").write_text(body, encoding="utf-8")
        (evidence / f"{label}.choices.txt").write_text("\n".join(choices) + "\n", encoding="utf-8")
        started = time.monotonic()
        done = subprocess.run(argv, capture_output=True, text=True, timeout=600)
        seconds = round(time.monotonic() - started, 2)
        (evidence / f"{label}.cli.txt").write_text(
            f"callback (packet line {callback_line}): {shlex.join(argv)}\nexit: {done.returncode}\nseconds: {seconds}\n"
            f"--- stderr ---\n{done.stderr}\n--- stdout (first 4000 chars) ---\n{done.stdout[:4000]}\n",
            encoding="utf-8")
        after = self.stage()
        record.update(exit=done.returncode, seconds=seconds, stage_after=after,
                      outcome="accepted" if done.returncode == 0 else "refused",
                      refusal=done.stderr.strip()[-1500:] if done.returncode else "")
        return record

    # The helper's own result for a stage, as TestLoopTests.drive_to submits it (used only to move past a refusal).
    def helper_advance(self, stage: str) -> None:
        DONE = self.tl.DONE
        if stage == "step-plan":
            COMMANDS = self.tl.COMMANDS
            recorded = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:]], "paths": ["a.py"],
                        "criteria": [{"id": "C1", "text": "The item's focused check passes."}]}
            recorded = {"steps": [self.tl.one_step(recorded)], **recorded}
            self.case.complete(dict(DONE, **recorded))
        elif stage == "release-plan":
            self.case.complete(dict(DONE, consumer_entry={"how": "run python3 a.py", "sources": ["a.py"]},
                                    consumer_checks=[self.tl.COMMANDS[1]]))
        elif stage == "system-test-author":
            self.case.complete(dict(DONE, system_commands=[self.tl.COMMANDS[1]]))
        elif stage in self.tl.test_loop.STAGES:
            receipt = self.tl.loops.receipt_path(self.case.run_dir, self.case.action())
            self.case.complete(dict(DONE, evidence_refs=[str(receipt)]) if receipt.is_file() else DONE)
        else:
            self.case.complete(DONE)


def run_case(checkout: Path, stage: str, label: str, evidence: Path) -> dict[str, Any]:
    started = time.monotonic()
    driver = Driver(checkout)
    try:
        driver.case.drive_to(stage)
        walked = round(time.monotonic() - started, 2)
        record = driver.measure(label, evidence)
        record.update(walk_seconds=walked, total_seconds=round(time.monotonic() - started, 2),
                      commit=subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True,
                                            text=True).stdout.strip())
        return record
    finally:
        driver.close()


def run_stages(checkout: Path, label: str, evidence: Path) -> list[dict[str, Any]]:
    """Each producer stage of one delivery measured on its own fresh run, walked there by the helpers only, so no
    earlier packet-derived result reaches a later stage."""
    started = time.monotonic()
    rows: list[dict[str, Any]] = []
    only = [name for name in __import__("os").environ.get("PROBE_STAGES", "").split(",") if name]
    for index, stage in enumerate(STAGE_WORDS, 1):
        if only and stage not in only:
            continue
        begun = time.monotonic()
        driver = Driver(checkout)
        try:
            try:
                driver.case.drive_to(stage)
            except Exception as exc:  # noqa: BLE001 - recorded
                rows.append({"stage": stage, "outcome": "not measurable",
                             "reason": f"helper walk failed: {type(exc).__name__}: {str(exc)[:400]}"})
                continue
            record = driver.measure(f"{label}-{index:02d}-{stage}", evidence)
            record["total_seconds"] = round(time.monotonic() - begun, 2)
            rows.append(record)
            print(json.dumps({k: record.get(k) for k in ("stage", "outcome", "exit", "total_seconds")}), flush=True)
        finally:
            driver.close()
    rows.append({"total_seconds": round(time.monotonic() - started, 2)})
    return rows


def run_walk(checkout: Path, label: str, evidence: Path) -> list[dict[str, Any]]:
    started = time.monotonic()
    driver = Driver(checkout)
    rows: list[dict[str, Any]] = []
    try:
        for index in range(1, 200):
            state = driver.case.state()
            if state.get("active_improve") is not None:
                rows.append({"stage": "improve(" + state["active_improve"]["stage"] + ")", "outcome": "helper"})
                driver.case.finish_improve()
                continue
            if state.get("status") not in ("active", None):
                rows.append({"stage": "(end)", "status": state.get("status"), "outcome": "-"})
                break
            stage = driver.stage()
            if stage in ("done", None):
                rows.append({"stage": "(end)", "status": state.get("status"), "outcome": "-"})
                break
            record = driver.measure(f"{label}-{index:02d}-{stage}", evidence)
            rows.append(record)
            print(json.dumps({k: record.get(k) for k in ("stage", "outcome", "exit", "seconds")}), flush=True)
            if record["outcome"] != "accepted":
                try:
                    driver.helper_advance(stage)
                    record["helper_advance"] = "ok"
                except Exception as exc:  # noqa: BLE001 - recorded, walk stops
                    record["helper_advance"] = f"failed: {type(exc).__name__}: {str(exc)[:600]}"
                    break
        rows.append({"total_seconds": round(time.monotonic() - started, 2)})
        return rows
    finally:
        driver.close()


def main() -> int:
    mode = sys.argv[1]
    if mode == "case":
        checkout, stage, label, evidence = Path(sys.argv[2]), sys.argv[3], sys.argv[4], Path(sys.argv[5])
        record = run_case(checkout, stage, label, evidence)
        (evidence / f"{label}.record.txt").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(record, indent=2))
    elif mode == "walk":
        checkout, label, evidence = Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
        rows = run_walk(checkout, label, evidence)
        (evidence / f"{label}.walk.txt").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    elif mode == "stages":
        checkout, label, evidence = Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
        rows = run_stages(checkout, label, evidence)
        (evidence / f"{label}.stages.txt").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    else:
        raise SystemExit("mode is case, walk or stages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
