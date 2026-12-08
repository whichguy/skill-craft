#!/usr/bin/env python3
"""Vocabulary probe (2026-12-08): is every key and value a stage's gate checks named in that stage's packet?

Usage (one ShipLoop checkout per process; environment SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off SHIPLOOP_KEEPALIVE=off,
a private XDG_STATE_HOME and TMPDIR):

    python3 -B vocab.py trace   <checkout> <out-dir>          # HEAD only: trace.json and map.json
    python3 -B vocab.py map     <checkout> <trace.json> <out-dir>   # rebuild map.json from a saved trace
    python3 -B vocab.py check   <checkout> <map.json> <label> <out-dir> [stage,stage,...]
    python3 -B vocab.py inverse <checkout> <packets-dir> <label> <out-dir>   # EXPLORATORY

``trace`` walks a fresh run to each producer stage with the checkout's own test helpers (probe.py ``Driver``), then
submits the helper's own synthetic result for that stage (as ``TestLoopTests.drive_to`` does) under ``sys.settrace``,
recording every ShipLoop call under the complete gate's two roots, ``shiploop_navigator._evaluate`` (every script gate,
in order) and ``shiploop_navigator.apply`` (the result's canonical shape), with its call path and the lines it ran.
``build_map`` then applies PREREGISTRATION.md rule M (a function called at every traced stage is generic; the first
non-generic function on a call path is a validator, its direct callees are helpers; a constant counts when a line of a
generic function on the way to the validators ran and references it, or a validator or helper references it anywhere),
rule M0 (the first build: a fixed depth of 2 from the roots, kept as a sensitivity variant) and exclusions X1-X3.

``check`` renders the stage packet a model is first given (``next`` right after the helper walk, then the full packet
file it names), reads each mapped constant's value AT THAT CHECKOUT by (module, name), and lists the members the
packet does not name (rule N: primary = inside a backtick span or a double-quoted span as a whole token; secondary =
a JSON key literal ``"member":``).
"""
from __future__ import annotations

import ast
import importlib
import inspect
import json
import os
import re
import subprocess
import sys
import time
import types
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import probe  # noqa: E402  (the earlier probe's Driver and stage list, reused unchanged)

CONST_NAME = re.compile(r"^_*[A-Z][A-Z0-9_]*$")
ROOTS = ("_evaluate", "apply")
M0_DEPTH = 2  # the first map build's fixed depth, kept as a sensitivity variant (map M0)


# --------------------------------------------------------------------------------------------- tracing

CONTAINERS = (dict, list, tuple, set, frozenset)


class Tracer:
    """Every ShipLoop call under a root: its call path (root first, each function marked ``*`` when that call was on
    the result) and, per function, the lines it ran (all calls, and calls on the result).

    A call is *on the result* when one of its arguments is the submitted result, a container inside it, or a container
    a call on the result returned (taint).  A returned run state (a dict with an ``accepted`` key) is never tainted: it
    holds every earlier result."""

    def __init__(self, scripts: Path, root_codes: set) -> None:
        self.prefix = str(scripts.resolve()) + os.sep
        self.root_codes = root_codes
        self.active = 0
        self.real: dict[str, str] = {}
        self.keys: dict[Any, str] = {}
        self.files: dict[str, str] = {}
        self.paths: set[tuple] = set()
        self.lines: dict[str, set[int]] = {}
        self.result_lines: dict[str, set[int]] = {}
        self.tainted: dict[int, Any] = {}
        self.flags: dict[int, bool] = {}

    def seed(self, value: Any) -> None:
        stack = [value]
        while stack:
            item = stack.pop()
            if isinstance(item, CONTAINERS) and id(item) not in self.tainted:
                self.tainted[id(item)] = item
                stack.extend(item.values() if isinstance(item, dict) else item)

    def _file(self, name: str) -> str:
        found = self.real.get(name)
        if found is None:
            found = self.real[name] = os.path.realpath(name)
        return found

    def in_scripts(self, code) -> bool:
        return self._file(code.co_filename).startswith(self.prefix)

    def key(self, code) -> str:
        found = self.keys.get(code)
        if found is None:
            path = self._file(code.co_filename)
            found = self.keys[code] = f"{Path(path).stem}:{code.co_firstlineno}:{code.co_qualname}"
            self.files[found] = path
        return found

    def on_result(self, frame) -> bool:
        code = frame.f_code
        if code in self.root_codes:
            return True
        count = code.co_argcount + code.co_kwonlyargcount
        count += bool(code.co_flags & 0x04) + bool(code.co_flags & 0x08)
        values = frame.f_locals
        for name in code.co_varnames[:count]:
            value = values.get(name)
            if isinstance(value, CONTAINERS) and id(value) in self.tainted:
                return True
            if isinstance(value, (tuple, dict)) and name == code.co_varnames[count - 1]:
                inner = value.values() if isinstance(value, dict) else value
                if any(isinstance(item, CONTAINERS) and id(item) in self.tainted for item in inner):
                    return True
        return False

    def path(self, frame) -> tuple | None:
        """The ShipLoop functions from the root to ``frame``, each ``key`` or ``key*`` (generator expressions,
        comprehensions and lambdas are part of their enclosing function), or None outside every root."""
        keys: list[str] = []
        while frame is not None:
            code = frame.f_code
            if code in self.root_codes:
                keys.append(self.key(code) + "*")
                return tuple(reversed(keys))
            if self.in_scripts(code) and not code.co_name.startswith("<"):
                keys.append(self.key(code) + ("*" if self.flags.get(id(frame)) else ""))
            frame = frame.f_back
        return None

    def global_trace(self, frame, event, arg):
        if not self.active or event != "call":
            return None
        code = frame.f_code
        if not self.in_scripts(code):
            return None
        owner = frame
        if code.co_name.startswith("<") and code not in self.root_codes:
            owner = frame.f_back
            while owner is not None and (not self.in_scripts(owner.f_code) or owner.f_code.co_name.startswith("<")):
                owner = owner.f_back
            if owner is None or id(owner) not in self.flags:
                return None
            flag = self.flags[id(owner)]
        else:
            flag = self.on_result(frame)
            self.flags[id(frame)] = flag
            path = self.path(frame)
            if path is None:
                self.flags.pop(id(frame), None)
                return None
            self.paths.add(path)
        key = self.key(owner.f_code)
        lines = self.lines.setdefault(key, set())
        result_lines = self.result_lines.setdefault(key, set()) if flag else None
        mine = frame

        def local(frame, event, arg):
            if event == "line":
                lines.add(frame.f_lineno)
                if result_lines is not None:
                    result_lines.add(frame.f_lineno)
            elif event == "return" and frame is mine:
                if owner is mine:
                    self.flags.pop(id(mine), None)
                    if flag and isinstance(arg, (dict, list, set)) and not (isinstance(arg, dict) and "accepted" in arg):
                        self.seed(arg)
            return local
        return local


def helper_submit(driver: Any, stage: str) -> None:
    """The helper's own result for ``stage``, exactly as ``TestLoopTests.drive_to`` submits it."""
    tl, case = driver.tl, driver.case
    recorded = {"test_commands": [dict(tl.COMMANDS[0], criteria=["C1"]), *tl.COMMANDS[1:]], "paths": ["a.py"],
                "criteria": [{"id": "C1", "text": "The item's focused check passes."}]}
    recorded = {"steps": [tl.one_step(recorded)], **recorded}
    if stage in driver.knowledge_support.knowledge.CLOSES:
        driver.knowledge_support.write(case.state())
    if stage == "step-plan":
        case.complete(dict(tl.DONE, **recorded))
    elif stage == "release-plan":
        case.complete(dict(tl.DONE, consumer_entry={"how": "run python3 a.py", "sources": ["a.py"]},
                           consumer_checks=[tl.COMMANDS[1]]))
    elif stage == "system-test-author":
        case.complete(dict(tl.DONE, system_commands=[tl.COMMANDS[1]]))
    elif stage in tl.test_loop.STAGES:
        case.pass_loop()
    elif stage == "handoff":
        # drive_to never completes handoff (it is the last stage); the least the gate takes: restate the empty
        # unverified list product-acceptance left (shiploop_unverified.check_restated) and an empty follow_on.
        case.complete(dict(tl.DONE, unverified=[], follow_on=[]))
    else:
        case.complete(tl.DONE)


def trace_stage(checkout: Path, stage: str) -> dict[str, Any]:
    started = time.monotonic()
    driver = probe.Driver(checkout)
    try:
        try:
            driver.case.drive_to(stage)
        except Exception as exc:  # noqa: BLE001 - recorded
            return {"stage": stage, "traced": False, "reason": f"helper walk failed: {type(exc).__name__}: {exc}"[:400]}
        nav = driver.tl.nav
        originals = {name: getattr(nav, name) for name in ROOTS}
        tracer = Tracer(checkout / "skills/shiploop/scripts", {fn.__code__ for fn in originals.values()})

        def wrap(fn):
            signature = inspect.signature(fn)

            def wrapper(*args, **kwargs):
                bound = signature.bind(*args, **kwargs)
                tracer.seed(bound.arguments.get("submitted", bound.arguments.get("result")))
                tracer.active += 1
                try:
                    return fn(*args, **kwargs)
                finally:
                    tracer.active -= 1
            return wrapper

        action = driver.case.action()
        for name, fn in originals.items():
            setattr(nav, name, wrap(fn))
        sys.settrace(tracer.global_trace)
        try:
            helper_submit(driver, stage)
        finally:
            sys.settrace(None)
            for name, fn in originals.items():
                setattr(nav, name, fn)
        after = driver.stage()
        state = driver.case.state()
        # A stage with an Improve child parks its result there (navigator ``apply``): accepted once the child starts.
        accepted = action in state["accepted"] or (state.get("active_improve") or {}).get("action_id") == action
        return {"stage": stage, "traced": True, "accepted": accepted, "stage_after": after,
                "seconds": round(time.monotonic() - started, 2), "files": tracer.files,
                "paths": sorted(list(path) for path in tracer.paths),
                "lines": {key: sorted(lines) for key, lines in sorted(tracer.lines.items())},
                "result_lines": {key: sorted(lines) for key, lines in sorted(tracer.result_lines.items())}}
    finally:
        driver.close()


# --------------------------------------------------------------------------------------------- static references

def chain_of(node: ast.AST) -> tuple | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        base = node.id
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.args and not node.keywords:
        base = node.func.id + "()"
    else:
        return None
    return (base, *reversed(parts))


def refs_in(node: ast.AST) -> set[tuple]:
    found: set[tuple] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
            found.add((sub.id,))
        elif isinstance(sub, ast.Attribute) and isinstance(sub.ctx, ast.Load):
            chain = chain_of(sub)
            if chain:
                found.add(chain)
    return found


class ModuleIndex:
    """One script file: refs per line (a simple statement, or a compound statement's header) and refs per function."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        self.line_refs: dict[int, set[tuple]] = {}
        self.functions: dict[int, ast.AST] = {}
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions[node.lineno] = node
                for decorator in node.decorator_list:
                    self.functions.setdefault(decorator.lineno, node)
            if isinstance(node, ast.stmt):
                for expr in self._own(node):
                    refs = refs_in(expr)
                    for line in range(expr.lineno, (expr.end_lineno or expr.lineno) + 1):
                        self.line_refs.setdefault(line, set()).update(refs)

    @staticmethod
    def _own(node: ast.stmt) -> list[ast.AST]:
        if isinstance(node, (ast.If, ast.While)):
            return [node.test]
        if isinstance(node, (ast.For, ast.AsyncFor)):
            return [node.target, node.iter]
        if isinstance(node, (ast.With, ast.AsyncWith)):
            return [part for item in node.items for part in (item.context_expr, item.optional_vars) if part is not None]
        if isinstance(node, ast.Match):
            return [node.subject] + [case.guard for case in node.cases if case.guard is not None]
        if isinstance(node, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            return [handler.type for handler in node.handlers if handler.type is not None]
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return []
        return [node]

    def function_refs(self, firstlineno: int) -> set[tuple]:
        node = self.functions.get(firstlineno)
        return refs_in(node) if node is not None else set()


def members_of(value: Any) -> tuple[list[str], str] | None:
    if isinstance(value, (tuple, list, set, frozenset)) and value and all(isinstance(item, str) for item in value):
        return sorted(set(value)), type(value).__name__
    if isinstance(value, dict) and value and all(isinstance(key, str) for key in value):
        return sorted(value), "dict-keys"
    return None


def module_of_file(path: str) -> types.ModuleType | None:
    try:
        return importlib.import_module(Path(path).stem)
    except Exception:  # noqa: BLE001 - not importable here
        return None


def resolve(module: types.ModuleType, chain: tuple) -> tuple[str, str, list[str], str] | None:
    """(owner module, name, members, kind) when ``chain`` in ``module`` names a module-level constant of strings."""
    base = chain[0]
    if base.endswith("()"):
        if base != "_nav()" or not callable(module.__dict__.get("_nav")):
            return None
        obj, owner = module.__dict__["_nav"](), None
    else:
        if base not in module.__dict__:
            return None
        obj, owner = module.__dict__[base], module
    for attr in chain[1:]:
        if not isinstance(obj, types.ModuleType) or not hasattr(obj, attr):
            return None
        owner, obj = obj, getattr(obj, attr)
    if owner is None or not CONST_NAME.match(chain[-1]):
        return None
    found = members_of(obj)
    if found is None:
        return None
    return owner.__name__, chain[-1], found[0], found[1]


def build_map(traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Rule M (decides) and rule M0 (the first build, a sensitivity variant), each before and after X1-X3."""
    traced = [row for row in traces if row.get("traced")]
    indexes: dict[str, ModuleIndex] = {}
    files: dict[str, str] = {}
    for row in traced:
        files.update(row["files"])

    def index(key: str) -> ModuleIndex:
        path = files[key]
        if path not in indexes:
            indexes[path] = ModuleIndex(path)
        return indexes[path]

    def split(element: str) -> tuple[str, bool]:
        return (element[:-1], True) if element.endswith("*") else (element, False)

    on_result = {row["stage"]: {split(e)[0] for path in row["paths"] for e in path if e.endswith("*")} for row in traced}
    called_any = {row["stage"]: {split(path[-1])[0] for path in row["paths"]} for row in traced}
    generic = set.intersection(*on_result.values()) if on_result else set()
    generic_any = set.intersection(*called_any.values()) if called_any else set()
    constants: dict[str, dict[str, Any]] = {}

    def resolved(key: str, chains: set[tuple]) -> dict[str, list[str]]:
        module = module_of_file(files[key])
        out: dict[str, list[str]] = {}
        if module is None:
            return out
        for chain in chains:
            found = resolve(module, chain)
            if found is None:
                continue
            owner, name, members, kind = found
            name_key = owner + "." + name
            constants.setdefault(name_key, {"module": owner, "name": name, "kind": kind, "members": members})
            out.setdefault(name_key, [])
        return out

    def lines_refs(key: str, lines: list[int]) -> set[tuple]:
        refs: set[tuple] = set()
        for line in lines:
            refs |= index(key).line_refs.get(line, set())
        return refs

    def body_refs(key: str) -> set[tuple]:
        return index(key).function_refs(int(key.split(":")[1]))

    maps: dict[str, dict[str, dict[str, list[str]]]] = {"M": {}, "M0": {}}
    roles: dict[str, Any] = {}
    for row in traced:
        stage = row["stage"]
        skeleton: set[str] = set()
        validators: set[str] = set()
        helpers: set[str] = set()
        dropped: set[str] = set()
        depth: dict[str, int] = {}
        for path in row["paths"]:
            elements = [split(e) for e in path]
            last = elements[-1][0]
            depth[last] = min(depth.get(last, 99), len(path) - 1)
            before: list[str] = []
            for position, (key, flag) in enumerate(elements):
                if key not in generic:
                    if flag:
                        validators.add(key)
                        if position + 1 < len(elements):
                            helpers.add(elements[position + 1][0])
                        skeleton.update(before)
                    else:
                        dropped.add(key)
                    break
                if flag:
                    before.append(key)
            else:
                skeleton.update(before)
        # A generic helper (``_canonical_result`` under ``_apply_result``) holds every stage's branches: it counts by the
        # lines it ran on this result (A), like the skeleton, never by its whole body.
        generic_helpers = {key for key in helpers if key in generic}
        helpers -= generic_helpers | validators
        skeleton |= generic_helpers
        roles[stage] = {"validators": sorted(validators), "helpers": sorted(helpers),
                        "skeleton": sorted(skeleton), "not_on_result": sorted(dropped - validators)}

        def add(target: dict[str, list[str]], key: str, chains: set[tuple], why: str) -> None:
            for name_key in resolved(key, chains):
                reasons = target.setdefault(name_key, [])
                if why not in reasons:
                    reasons.append(why)

        found: dict[str, list[str]] = {}
        for key in sorted(skeleton):
            add(found, key, lines_refs(key, row["result_lines"].get(key, [])), "A " + key)
        for key in sorted(validators | helpers):
            add(found, key, body_refs(key), ("B validator " if key in validators else "B helper ") + key)
        maps["M"][stage] = found
        first: dict[str, list[str]] = {}
        for key, at in sorted(depth.items()):
            if at <= M0_DEPTH:
                add(first, key, lines_refs(key, row["lines"].get(key, [])), f"A0 depth {at} {key}")
            if 1 <= at <= M0_DEPTH and key not in generic_any:
                add(first, key, body_refs(key), f"B0 depth {at} {key}")
        maps["M0"][stage] = first
    stage_words = set(probe.STAGE_WORDS)
    kept: dict[str, dict[str, list[str]]] = {}
    excluded: dict[str, dict[str, str]] = {}
    for name, stage_map in maps.items():
        everywhere = set.intersection(*(set(found) for found in stage_map.values())) if stage_map else set()
        kept[name], excluded[name] = {}, {}
        for stage, found in stage_map.items():
            keep = []
            for name_key in sorted(found):
                members = constants[name_key]["members"]
                if name_key in everywhere:
                    excluded[name][name_key] = "X1 at every traced stage"
                elif all(member in stage_words for member in members):
                    excluded[name][name_key] = "X2 every member is a stage name"
                elif (all(SHELL_WORD.match(member) for member in members)
                      or constants[name_key]["name"] in SHELL_SETS):
                    excluded[name][name_key] = "X3 shell words"
                else:
                    keep.append(name_key)
            kept[name][stage] = keep
    return {"generic_functions": sorted(generic), "generic_functions_any_call": sorted(generic_any), "roles": roles, "constants": constants, "maps": maps,
            "kept": kept, "excluded": excluded,
            "untraced": [{"stage": row["stage"], "reason": row.get("reason")} for row in traces if not row.get("traced")]}


SHELL_WORD = re.compile(r"^(-.*|[0-9]*[;&|<>()!]+[0-9]*)$")
# X3 by reading each constant's use: sets of command words (program names, subcommands) that ShipLoop compares with a
# word of a shell command string the result carries (the brief's three, and their siblings in the same parsers).
SHELL_SETS = ("_WRITERS", "_GIT_WRITES", "_SEPARATORS", "_PACKAGE_WRITES", "_SHELL_WORDS", "_INLINE_CODE",
              "_FILE_OPERATORS")


# --------------------------------------------------------------------------------------------- the named check

CODE_SPAN = re.compile(r"`([^`\n]+)`")
QUOTE_SPAN = re.compile(r'"([^"\n]*)"')
EDGE = r"A-Za-z0-9_.\-"


def token(member: str) -> re.Pattern:
    return re.compile(r"(?<![" + EDGE + r"])" + re.escape(member) + r"(?![" + EDGE + r"])")


def named(text: str, member: str) -> dict[str, bool]:
    pattern = token(member)
    primary = any(pattern.search(span) for span in CODE_SPAN.findall(text)) or any(
        pattern.search(span) for line in text.splitlines() for span in QUOTE_SPAN.findall(line))
    return {"primary": primary,
            "secondary_key": re.search(r'"' + re.escape(member) + r'"\s*:', text) is not None,
            "bare": pattern.search(text) is not None}


def fresh_packet(checkout: Path, stage: str) -> tuple[str, str]:
    """The packet a model is first given at ``stage``: ``next`` right after the helper walk, full packet file."""
    driver = probe.Driver(checkout)
    try:
        driver.case.drive_to(stage)
        packet, stdout = driver.packet()
        return packet.text, driver.stage()
    finally:
        driver.close()


def value_at(module: str, name: str) -> tuple[list[str], str] | None:
    try:
        mod = importlib.import_module(module)
    except Exception:  # noqa: BLE001 - absent at this checkout
        return None
    if not hasattr(mod, name):
        return None
    return members_of(getattr(mod, name))


def check(checkout: Path, map_path: Path, label: str, out: Path, only: list[str]) -> dict[str, Any]:
    """Every constant either map assigns to a stage (kept or excluded), its value at ``checkout``, its unnamed members."""
    mapped = json.loads(map_path.read_text(encoding="utf-8"))
    started = time.monotonic()
    commit = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True,
                            text=True).stdout.strip()
    rows: list[dict[str, Any]] = []
    for stage in probe.STAGE_WORDS:
        if stage not in mapped["maps"]["M"] or (only and stage not in only):
            continue
        begun = time.monotonic()
        try:
            text, at = fresh_packet(checkout, stage)
        except Exception as exc:  # noqa: BLE001 - recorded
            rows.append({"stage": stage, "packet": None, "reason": f"{type(exc).__name__}: {exc}"[:400]})
            continue
        (out / f"{label}-{stage}.packet.txt").write_text(text, encoding="utf-8")
        keys = sorted(set(mapped["maps"]["M"][stage]) | set(mapped["maps"]["M0"][stage]))
        constants = []
        for key in keys:
            tags = {"M": key in mapped["maps"]["M"][stage], "kept_M": key in mapped["kept"]["M"][stage],
                    "M0": key in mapped["maps"]["M0"][stage], "kept_M0": key in mapped["kept"]["M0"][stage],
                    "excluded": mapped["excluded"]["M"].get(key) or mapped["excluded"]["M0"].get(key)}
            module, name = key.rsplit(".", 1)
            value = value_at(module, name)
            if value is None:
                constants.append({"constant": key, "present": False, **tags})
                continue
            members, kind = value
            checks = {member: named(text, member) for member in members}
            constants.append({
                "constant": key, "present": True, "kind": kind, **tags,
                "same_as_head": members == mapped["constants"][key]["members"], "members": members,
                "unnamed_primary": [m for m in members if not checks[m]["primary"]],
                "unnamed_secondary_key": [m for m in members if not checks[m]["secondary_key"]],
                "unnamed_anywhere": [m for m in members if not checks[m]["bare"]],
            })
        rows.append({"stage": stage, "packet_stage": at, "packet_chars": len(text),
                     "seconds": round(time.monotonic() - begun, 2), "constants": constants})
    report = {"label": label, "commit": commit, "seconds": round(time.monotonic() - started, 2), "stages": rows}
    (out / f"{label}.result.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return report


def inverse(checkout: Path, packets: Path, label: str, out: Path) -> dict[str, Any]:
    """EXPLORATORY.  Each top-level key of a stage's printed Result template against the gate's own registries: the
    keys any result may carry (``_RESULT_KEYS``) and the stage that owns a key (``HANDOFF_FIELDS``,
    ``RECORDED_COMMANDS`` and its ``<field>_na``, ``_RECORD_FIELDS``).  Static: nothing is submitted."""
    sys.path.insert(0, str(checkout / "skills/shiploop/scripts"))
    nav = importlib.import_module("shiploop_navigator")
    owners: dict[str, set[str]] = {}
    for key, owner in nav.HANDOFF_FIELDS.items():
        owners.setdefault(key, set()).add(owner)
    for key, owner in nav.RECORDED_COMMANDS.items():
        owners.setdefault(key, set()).add(owner)
        owners.setdefault(key + "_na", set()).add(owner)
    for key, owner, _outcomes, _shape in nav._RECORD_FIELDS:
        owners.setdefault(key, set()).add(owner)
    rows = []
    for stage in probe.STAGE_WORDS:
        path = packets / f"{label}-{stage}.packet.txt"
        if not path.is_file():
            continue
        try:
            template, _line = probe.Packet(path.read_text(encoding="utf-8")).template()
        except Exception as exc:  # noqa: BLE001 - recorded
            rows.append({"stage": stage, "template": f"not parsed: {type(exc).__name__}: {exc}"[:200]})
            continue
        keys = sorted(template) if isinstance(template, dict) else []
        rows.append({"stage": stage, "keys": keys,
                     "unknown": [key for key in keys if key not in nav._RESULT_KEYS],
                     "wrong_owner": [key for key in keys if key in owners and stage not in owners[key]]})
    report = {"label": label, "exploratory": True, "stages": rows}
    (out / f"{label}.inverse.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return report


def main() -> int:
    mode = sys.argv[1]
    if mode == "trace":
        checkout, out = Path(sys.argv[2]).resolve(), Path(sys.argv[3])
        only = [name for name in os.environ.get("VOCAB_STAGES", "").split(",") if name]
        started = time.monotonic()
        traces = []
        for stage in probe.STAGE_WORDS:
            if only and stage not in only:
                continue
            row = trace_stage(checkout, stage)
            traces.append(row)
            print(json.dumps({k: row.get(k) for k in ("stage", "traced", "accepted", "stage_after", "seconds", "reason")}),
                  flush=True)
        (out / "trace.json").write_text(json.dumps(traces) + "\n", encoding="utf-8")
        built = build_map(traces)
        built["commit"] = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True,
                                         text=True).stdout.strip()
        built["seconds"] = round(time.monotonic() - started, 2)
        built["trace_summary"] = [{k: row.get(k) for k in ("stage", "traced", "accepted", "stage_after", "seconds",
                                                           "reason")}
                                  | {"paths": len(row.get("paths", ())),
                                     "functions": len({path[-1] for path in row.get("paths", ())})} for row in traces]
        (out / "map.json").write_text(json.dumps(built, indent=1) + "\n", encoding="utf-8")
    elif mode == "map":
        # Rebuild map.json from a saved trace.json (same checkout): python3 -B vocab.py map <checkout> <trace> <out>
        checkout, trace_path, out = Path(sys.argv[2]).resolve(), Path(sys.argv[3]), Path(sys.argv[4])
        sys.path.insert(0, str(checkout / "skills/shiploop/scripts"))
        traces = json.loads(trace_path.read_text(encoding="utf-8"))
        built = build_map(traces)
        built["commit"] = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True,
                                         text=True).stdout.strip()
        built["trace_summary"] = [{k: row.get(k) for k in ("stage", "traced", "accepted", "stage_after", "seconds",
                                                           "reason")}
                                  | {"paths": len(row.get("paths", ())),
                                     "functions": len({path[-1] for path in row.get("paths", ())})} for row in traces]
        (out / "map.json").write_text(json.dumps(built, indent=1) + "\n", encoding="utf-8")
    elif mode == "check":
        checkout, map_path, label, out = Path(sys.argv[2]).resolve(), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
        only = sys.argv[6].split(",") if len(sys.argv) > 6 and sys.argv[6] else []
        report = check(checkout, map_path, label, out, only)
        for row in report["stages"]:
            flagged = sum(len(c.get("unnamed_primary", ())) for c in row.get("constants", ()) if c.get("kept_M"))
            print(json.dumps({"stage": row["stage"], "packet_stage": row.get("packet_stage"), "flagged": flagged,
                              "reason": row.get("reason")}), flush=True)
    elif mode == "inverse":
        checkout, packets, label, out = Path(sys.argv[2]).resolve(), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
        report = inverse(checkout, packets, label, out)
        for row in report["stages"]:
            print(json.dumps(row), flush=True)
    else:
        raise SystemExit("mode is trace, map, check or inverse")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
