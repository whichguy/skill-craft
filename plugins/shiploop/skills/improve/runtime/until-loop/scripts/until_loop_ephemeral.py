"""Script-owned frame policy with automatic session nesting and isolated compatibility."""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import secrets
import shlex
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


MAX_JSON_INTEGER_DIGITS = 4_300
_CONTRACT_FIELDS = {
    "workspace",
    "work",
    "exit_condition",
    "repeat_condition",
    "required_trivial_reviews",
    "context",
    "exit_checks",
}
_REQUIRED_INPUT_CONTRACT_FIELDS = _CONTRACT_FIELDS - {"required_trivial_reviews", "exit_checks"}
_CHECK_FIELDS = {"id", "clause", "command"}
CHECK_OUTPUT_CHARS = 300
_CHECK_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_VERIFY_DELIMITER = "__UNTIL_LOOP_VERIFY__"
_CHECK_HEADER = "=== until-loop check "
_CHECK_RESULT = "UNTIL-LOOP-CHECK"
# Anchored at the end: a check whose output lacks a final newline still yields its result line.
_RESULT_LINE = re.compile(r"UNTIL-LOOP-CHECK (\S+) exit=(\d+)$")
MAX_REPAIRS_PER_CHECK = 2
_REPAIR_FIELDS = {"id", "command", "reason"}
_CONTEXT_FIELDS = {"request", "scope", "authority", "environment", "resources"}
_RESOURCE_FIELDS = {"purpose", "locator"}
_STATE_FIELDS = {
    "contract",
    "run_id",
    "action_number",
    "trivial_streak",
    "last_report",
    "start_tree",
    "receipt",
    "last_checks",
    "check_repairs",
    "verify_record",
}
# Runtime and review-note locations that never count as a change to the workspace.
_RUNTIME_EXCLUDES = (".shiploop-improve", ".shiploop", ".until-loop", ".git")
_TREE_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
INLINE_STDOUT_BYTES = 8500
_REPORT_FIELDS = {
    "classification",
    "exit_assessment",
    "continuation_assessment",
    "evidence",
    "handoff",
}
_CLASSIFICATIONS = {"trivial", "non-trivial", "unresolved"}
_EXIT_ASSESSMENTS = {"satisfied", "unsatisfied", "unknown"}
_CONTINUATION_ASSESSMENTS = {"allowed", "blocked", "cancelled"}


class StateError(ValueError):
    """Raised when callback state or protocol input is absent, unsafe, or invalid."""


def _parse_json_integer(value: str) -> int:
    if len(value.lstrip("-")) > MAX_JSON_INTEGER_DIGITS:
        raise ValueError("JSON integer exceeds the digit limit")
    return int(value)


def _require_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StateError(f"{name} must be a nonblank string")
    return value


def _require_nonnegative_integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise StateError(f"{name} must be a nonnegative integer")
    return value


def _require_positive_integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise StateError(f"{name} must be a positive integer")
    return value


def _validate_context(context: object) -> dict[str, Any]:
    if not isinstance(context, dict) or set(context) != _CONTEXT_FIELDS:
        raise StateError("context has an invalid schema")
    resources = context["resources"]
    if not isinstance(resources, list):
        raise StateError("context.resources must be a list")
    normalized_resources: list[dict[str, str]] = []
    for index, resource in enumerate(resources):
        if not isinstance(resource, dict) or set(resource) != _RESOURCE_FIELDS:
            raise StateError(f"context.resources[{index}] has an invalid schema")
        normalized_resources.append(
            {
                "purpose": _require_text(resource["purpose"], f"context.resources[{index}].purpose"),
                "locator": _require_text(resource["locator"], f"context.resources[{index}].locator"),
            }
        )
    return {
        "request": _require_text(context["request"], "context.request"),
        "scope": _require_text(context["scope"], "context.scope"),
        "authority": _require_text(context["authority"], "context.authority"),
        "environment": _require_text(context["environment"], "context.environment"),
        "resources": normalized_resources,
    }


def _check_command_syntax(check_id: str, command: str) -> None:
    """Refuse a command /bin/sh cannot parse (it would stop the whole verify script before anything is recorded)."""
    if "\x00" in command:
        raise StateError("exit check commands cannot contain NUL")
    if any(line.strip() == _VERIFY_DELIMITER for line in command.splitlines()):
        raise StateError(f"exit check {check_id!r} cannot contain the line {_VERIFY_DELIMITER}")
    try:
        parsed = subprocess.run(["/bin/sh", "-n", "-c", command], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=10)  # -n parses only; nothing runs
    except (OSError, subprocess.TimeoutExpired):
        return
    if parsed.returncode != 0:
        raise StateError(f"exit check {check_id!r} is not valid sh syntax: {parsed.stderr.strip()[-200:]}")


def _validate_checks(checks: object, *, parse: bool = False) -> list[dict[str, str]]:
    """Frozen exit checks: shell commands written from the request before any work."""
    if not isinstance(checks, list):
        raise StateError("exit_checks must be a list of checks")
    out, seen = [], set()
    for check in checks:
        if not isinstance(check, dict) or set(check) != _CHECK_FIELDS:
            raise StateError("each exit check must have exactly id, clause and command")
        item = {k: _require_text(check[k], f"exit_checks.{k}") for k in ("id", "clause", "command")}
        if not _CHECK_ID.fullmatch(item["id"]):
            raise StateError("exit check ids must be 1-64 characters of letters, digits, '.', '_' or '-'")
        if "\x00" in item["command"]:
            raise StateError("exit check commands cannot contain NUL")
        if parse:  # new contracts only; frozen state was parsed when it was created
            _check_command_syntax(item["id"], item["command"])
        if item["id"] in seen:
            raise StateError("exit check ids must be unique")
        seen.add(item["id"])
        out.append(item)
    return out


def _verify_script(path: Path, state: dict[str, Any]) -> str | None:
    """The shell script the executor runs with its own shell tool: every frozen check, piped into `record`.

    The executor's shell tool runs it, so the host's permissions, hooks and sandbox see every check command; the
    pipe hands the real exit codes and output to the runtime, which records them for this action.  The runtime
    itself never executes a check.
    """
    contract = state["contract"]
    if not contract["exit_checks"]:
        return None
    workspace = shlex.quote(contract["workspace"])
    lines = [f"/bin/sh <<'{_VERIFY_DELIMITER}'", "{"]
    for check in contract["exit_checks"]:
        lines += [f"printf '%s\\n' {shlex.quote(_CHECK_HEADER + check['id'])}",
                  f"(cd -- {workspace} || exit 125",
                  "unset UNTIL_LOOP_SESSION_ID CODEX_THREAD_ID CODEX_SESSION_ID CLAUDE_CODE_SESSION_ID GROK_SESSION_ID",
                  check["command"],
                  ") </dev/null 2>&1",
                  f"printf '\\n{_CHECK_RESULT} %s exit=%s\\n' {shlex.quote(check['id'])} \"$?\""]
    record = shlex.join([str(Path(os.path.abspath(sys.executable))), str(Path(os.path.abspath(__file__))),
                         "record", "--state", str(path), f"--action={_action_token(state)}"])
    lines += ["} 2>&1 | " + record, _VERIFY_DELIMITER]
    return "\n".join(lines) + "\n"


def _bounded_lines(stream: Any, limit: int = 8192) -> Any:
    """Yield decoded lines from a byte stream in bounded memory; an over-long line keeps only its end."""
    pending = b""
    while True:
        chunk = stream.read(65536)
        if not chunk:
            break
        pending += chunk
        *lines, pending = pending.split(b"\n")
        for line in lines:
            yield line[-limit:].decode("utf-8", errors="replace") + "\n"
        pending = pending[-limit:]
    if pending:
        yield pending.decode("utf-8", errors="replace")


def _parse_verify_output(stream: Any, contract: dict[str, Any], echo: Any) -> list[dict[str, Any]]:
    """Read verify_script output (echoing it), keeping each check's exit code and a bounded output tail."""
    ids = [c["id"] for c in contract["exit_checks"]]
    codes: dict[str, int] = {}
    tails: dict[str, str] = {i: "" for i in ids}
    current = None
    for line in _bounded_lines(stream):
        echo.write(line)
        stripped = line.rstrip("\n")
        if stripped.startswith(_CHECK_HEADER) and stripped[len(_CHECK_HEADER):] in tails:
            current = stripped[len(_CHECK_HEADER):]
            continue
        match = _RESULT_LINE.search(stripped)
        if match and match.group(1) in tails:
            codes[match.group(1)] = int(match.group(2))
            current = None
            continue
        if current is not None:
            tails[current] = (tails[current] + line)[-4 * CHECK_OUTPUT_CHARS:]
    results = []
    for i in ids:
        code = codes.get(i)
        passed = code == 0
        tail = "" if passed else (tails[i].strip()[-CHECK_OUTPUT_CHARS:] if code is not None
                                  else "no result line: the verify script did not finish this check")
        results.append({"id": i, "passed": passed, "exit_code": code, "output_tail": tail})
    return results


def record(path: str | os.PathLike[str], action_id: str, stream: Any, echo: Any) -> str:
    """Record one verify_script run for the current action; return a one-line summary."""
    mismatch = ("action token does not match the current run and action; run the current packet's "
                "verify_script")
    fd, state_path = _open_state(path, os.O_RDONLY)
    try:
        before = _read_state_fd(fd)
    finally:
        os.close(fd)
    if not isinstance(action_id, str) or action_id != _action_token(before):
        raise StateError(mismatch)
    results = _parse_verify_output(stream, before["contract"], echo)
    # Commit only if the run is still at the same action: a late recorder never overwrites a newer action.
    fd, state_path = _open_state(path, os.O_RDWR)
    try:
        current = _read_state_fd(fd)
        if action_id != _action_token(current) or current["contract"] != before["contract"]:
            raise StateError(mismatch)
        updated = {**current, "last_checks": results,
                   "verify_record": {"action_number": current["action_number"],
                                     "tree": _workspace_tree(current["contract"]["workspace"])}}
        _write_payload_fd(fd, _encode_state(updated))
    finally:
        os.close(fd)
    failed = [r["id"] for r in results if not r["passed"]]
    return (f"UNTIL-LOOP-RECORDED {len(results)} checks for this action: "
            + (f"{len(failed)} failed ({', '.join(failed)})" if failed else "all passed"))


def _validate_contract(contract: object, *, input_contract: bool) -> dict[str, Any]:
    if not isinstance(contract, dict):
        raise StateError("contract must be an object")
    fields = set(contract)
    if "context" not in fields:
        raise StateError(
            "contract.context is required; runs without immutable continuity context "
            "are not supported, so start a new run with a complete context"
        )
    extra = fields - _CONTRACT_FIELDS
    missing = (_REQUIRED_INPUT_CONTRACT_FIELDS if input_contract else _CONTRACT_FIELDS - {"exit_checks"}) - fields
    if extra or missing:
        raise StateError("contract has an invalid schema")

    workspace = _require_text(contract["workspace"], "workspace")
    workspace_path = Path(workspace)
    if not workspace_path.is_absolute() or (input_contract and not workspace_path.is_dir()):
        raise StateError("workspace must be an existing absolute directory")
    normalized: dict[str, Any] = {
        "workspace": workspace,
        "work": _require_text(contract["work"], "work"),
        "exit_condition": _require_text(contract["exit_condition"], "exit_condition"),
        "repeat_condition": _require_text(contract["repeat_condition"], "repeat_condition"),
    }
    normalized["required_trivial_reviews"] = _require_nonnegative_integer(
        contract.get("required_trivial_reviews", 0), "required_trivial_reviews"
    )
    normalized["context"] = _validate_context(contract["context"])
    normalized["exit_checks"] = _validate_checks(contract.get("exit_checks", []), parse=input_contract)
    return normalized


def _validate_report(report: object) -> dict[str, str]:
    if not isinstance(report, dict):
        raise StateError("report has an invalid schema")
    fields = set(report)
    if "handoff" not in fields:
        raise StateError(
            "report.handoff is required; reports without a continuation handoff are not supported"
        )
    if fields - {"check_repairs"} != _REPORT_FIELDS:
        raise StateError("report has an invalid schema")
    classification = report["classification"]
    if not isinstance(classification, str) or classification not in _CLASSIFICATIONS:
        raise StateError("report.classification is invalid")
    exit_assessment = report["exit_assessment"]
    if not isinstance(exit_assessment, str) or exit_assessment not in _EXIT_ASSESSMENTS:
        raise StateError("report.exit_assessment is invalid")
    continuation = report["continuation_assessment"]
    if not isinstance(continuation, str) or continuation not in _CONTINUATION_ASSESSMENTS:
        raise StateError("report.continuation_assessment is invalid")
    evidence = _require_text(report["evidence"], "report.evidence")
    if classification == "unresolved" and exit_assessment == "satisfied":
        raise StateError("an unresolved report cannot claim a satisfied exit")
    validated = {
        "classification": classification,
        "exit_assessment": exit_assessment,
        "continuation_assessment": continuation,
        "evidence": evidence,
        "handoff": _require_text(report["handoff"], "report.handoff"),
    }
    if "check_repairs" in report:
        repairs = report["check_repairs"]
        if not isinstance(repairs, list) or not all(isinstance(r, dict) and set(r) == _REPAIR_FIELDS for r in repairs):
            raise StateError("report.check_repairs must be a list of {id, command, reason}")
        validated["check_repairs"] = [{k: _require_text(r[k], f"check_repairs.{k}") for k in ("id", "command", "reason")}
                                      for r in repairs]
    return validated


def _validate_state(state: object) -> dict[str, Any]:
    if not isinstance(state, dict) or set(state) != _STATE_FIELDS:
        raise StateError("state has an invalid schema")
    contract = _validate_contract(state["contract"], input_contract=False)
    run_id = _require_text(state["run_id"], "run_id")
    action_number = _require_positive_integer(state["action_number"], "action_number")
    trivial_streak = _require_nonnegative_integer(state["trivial_streak"], "trivial_streak")
    last_report = state["last_report"]
    if last_report is None:
        if action_number != 1 or trivial_streak != 0:
            raise StateError("initial state must have action number one and no streak")
    else:
        last_report = _validate_report(last_report)
        if action_number < 2:
            raise StateError("state with a report must have a successor action")
        if last_report["classification"] == "trivial":
            # A failed frozen check resets the streak even for a report that called itself trivial; later
            # records replace last_checks, so with checks a trivial report may legitimately carry no streak.
            if trivial_streak < 1 and not contract["exit_checks"]:
                raise StateError("a trivial report requires a positive streak")
        elif trivial_streak != 0:
            raise StateError("a non-trivial or unresolved report resets the streak")
        if trivial_streak > action_number - 1:
            raise StateError("trivial_streak cannot exceed completed actions")
    start_tree = state["start_tree"]
    if start_tree is not None and (not isinstance(start_tree, str) or not _TREE_ID.fullmatch(start_tree)):
        raise StateError("start_tree must be a Git tree ID or null")
    receipt = state["receipt"]
    if receipt is not None:
        receipt = _require_text(receipt, "receipt")
        if not Path(receipt).is_absolute():
            raise StateError("receipt must be an absolute path")
    last_checks = state["last_checks"]
    if last_checks is not None and not (
        isinstance(last_checks, list)
        and all(isinstance(r, dict) and set(r) == {"id", "passed", "exit_code", "output_tail"} for r in last_checks)
    ):
        raise StateError("last_checks has an invalid schema")
    check_repairs = state["check_repairs"]
    if not isinstance(check_repairs, list):
        raise StateError("check_repairs has an invalid schema")
    verify_record = state["verify_record"]
    if verify_record is not None and not (
        isinstance(verify_record, dict) and set(verify_record) in (
            {"action_number", "tree"}, {"action_number", "tree", "action_token"})
        and ("action_token" not in verify_record or isinstance(verify_record["action_token"], str))
        and isinstance(verify_record["action_number"], int)
        and (verify_record["tree"] is None or (isinstance(verify_record["tree"], str)
                                               and _TREE_ID.fullmatch(verify_record["tree"])))
    ):
        raise StateError("verify_record has an invalid schema")
    return {
        "contract": contract,
        "run_id": run_id,
        "action_number": action_number,
        "trivial_streak": trivial_streak,
        "last_report": last_report,
        "start_tree": start_tree,
        "receipt": receipt,
        "last_checks": last_checks,
        "check_repairs": check_repairs,
        "verify_record": verify_record,
    }


def _receipt_path(value: object) -> Path:
    """An absolute receipt file path whose parent exists and which is not a directory or link."""
    if not isinstance(value, str) or not value.strip():
        raise StateError("receipt must be a nonblank absolute path")
    path = Path(value)
    if not path.is_absolute():
        raise StateError("receipt must be an absolute path")
    if not path.parent.is_dir():
        raise StateError("receipt's parent must be an existing directory")
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise StateError("receipt must be a regular file path, not a link or directory")
    return path


def _check_start_receipt(path: Path) -> None:
    """A new run may replace a terminal receipt, never another run's live files."""
    if not path.exists():
        return
    try:
        previous = json.loads(path.read_text(encoding="utf-8"), parse_int=_parse_json_integer)
    except (OSError, UnicodeError, ValueError, RecursionError):
        previous = None
    if (isinstance(previous, dict) and previous.get("status") in ("complete", "stopped")
            and previous.get("receipt") == str(path)
            and isinstance(previous.get("state_file"), str)
            and Path(previous["state_file"]).is_absolute()
            and not os.path.lexists(previous["state_file"])
            and all(key in previous and previous[key] is None
                    for key in ("next_argv", "done_argv", "report_schema"))):
        return
    raise StateError(
        f"receipt already exists and is not a finished Until Loop receipt: {path}. "
        "Nothing was started and the file is unchanged. For this run's active receipt, "
        "read its next_argv to resume; for a separate child run, use a distinct receipt path."
    )


def _write_receipt(state: dict[str, Any], packet: dict[str, Any]) -> None:
    """Atomically save the packet at the run's receipt path before it is printed.

    The receipt is the durable copy a host reads after it lost the printed
    packet (a compaction, a cleared context, a killed session).  It is written
    before a terminal transition deletes the state file, so a completed run's
    evidence never depends on the host having saved stdout.
    """
    if state.get("receipt") is None:
        return
    path = _receipt_path(state["receipt"])
    payload = (json.dumps(packet, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")
    fd, temporary = tempfile.mkstemp(prefix=".receipt-", suffix=".json", dir=str(path.parent))
    try:
        try:
            os.fchmod(fd, 0o600)
            _write_payload_fd(fd, payload)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def _workspace_tree(workspace: str) -> str | None:
    """A content tree of the workspace (tracked and untracked, never ignored or runtime files).

    Built in a private index so the real index is untouched.  ``None`` outside
    Git or on any Git error: then no pass can be shown unchanged.
    """
    def git(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", workspace, *args], capture_output=True, text=True,
                              env=env, timeout=60, check=False)
    try:
        located = git("rev-parse", "--git-path", "index")
        if located.returncode:
            return None
        real_index = Path(located.stdout.strip())
        if not real_index.is_absolute():
            real_index = Path(workspace) / real_index
        fd, index = tempfile.mkstemp(prefix="until-loop-tree-", suffix=".index")
        os.close(fd)
        try:
            if real_index.is_file():
                Path(index).write_bytes(real_index.read_bytes())
            else:
                os.unlink(index)
            env = {**os.environ, "GIT_INDEX_FILE": index, "GIT_OPTIONAL_LOCKS": "0"}
            excludes = [":(exclude,glob)**/" + part + "/**" for part in _RUNTIME_EXCLUDES]
            excludes.extend((":(exclude,glob)**/innerloop-*.json", ":(exclude,glob)**/innerloop-*.json.lock"))
            if git("add", "-A", "--", ".", *excludes, env=env).returncode:
                return None
            written = git("write-tree", env=env)
            tree = written.stdout.strip()
            return tree if written.returncode == 0 and _TREE_ID.fullmatch(tree) else None
        finally:
            if os.path.exists(index):
                os.unlink(index)
    except (OSError, subprocess.SubprocessError):
        return None


def _encode_state(state: dict[str, Any]) -> bytes:
    normalized = _validate_state(state)
    # No size cap (owner, 2026-10-11): a long-form request, its checks and a full handoff must never be refused for
    # length. The state does not grow with iterations: each report and handoff replaces the last.
    return json.dumps(normalized, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _state_path(path: str | os.PathLike[str]) -> Path:
    try:
        candidate = Path(path)
    except (TypeError, ValueError) as error:
        raise StateError("state path is invalid") from error
    return candidate if candidate.is_absolute() else Path(os.path.abspath(candidate))


def _open_state(path: str | os.PathLike[str], flags: int) -> tuple[int, Path]:
    candidate = _state_path(path)
    try:
        before = os.lstat(candidate)
    except OSError as error:
        raise StateError(f"state file is unavailable: {candidate}") from error
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise StateError("state file must be a regular single-link file")
    try:
        fd = os.open(candidate, flags | getattr(os, "O_NOFOLLOW", 0))
    except OSError as error:
        raise StateError(f"cannot open state file: {candidate}") from error
    try:
        after = os.fstat(fd)
        if (
            not stat.S_ISREG(after.st_mode)
            or after.st_nlink != 1
            or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)
        ):
            raise StateError("state file changed or is unsafe")
    except BaseException:
        os.close(fd)
        raise
    return fd, candidate


def _read_document_fd(fd: int) -> object:
    size = os.fstat(fd).st_size
    if size < 1:
        raise StateError("state file has an invalid size")
    os.lseek(fd, 0, os.SEEK_SET)
    payload = bytearray()
    while len(payload) < size:
        chunk = os.read(fd, size - len(payload))
        if not chunk:
            raise StateError("state file changed while being read")
        payload.extend(chunk)
    try:
        parsed = json.loads(payload.decode("utf-8"), parse_int=_parse_json_integer)
    except ValueError as error:
        raise StateError("state file is not valid JSON") from error
    return parsed


def _read_state_fd(fd: int) -> dict[str, Any]:
    return _validate_state(_read_document_fd(fd))


def _write_payload_fd(fd: int, payload: bytes) -> None:
    os.lseek(fd, 0, os.SEEK_SET)
    os.ftruncate(fd, 0)
    written = 0
    while written < len(payload):
        count = os.write(fd, payload[written:])
        if count <= 0:
            raise OSError("could not write state file")
        written += count


def _write_state_fd(fd: int, state: dict[str, Any]) -> None:
    _write_payload_fd(fd, _encode_state(state))


def _delete_owned(path: Path, identity: os.stat_result) -> None:
    try:
        current = os.lstat(path)
    except OSError as error:
        raise StateError("terminal state file is unavailable for deletion") from error
    if (
        not stat.S_ISREG(current.st_mode)
        or current.st_nlink != 1
        or (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino)
    ):
        raise StateError("terminal state file changed before deletion")
    try:
        path.unlink()
    except OSError as error:
        raise StateError("could not delete terminal state file") from error


def _discard_created_file(path: Path, identity: os.stat_result | None) -> None:
    if identity is None:
        return
    try:
        current = os.lstat(path)
        if (
            stat.S_ISREG(current.st_mode)
            and current.st_nlink == 1
            and (current.st_dev, current.st_ino) == (identity.st_dev, identity.st_ino)
        ):
            path.unlink()
    except OSError:
        pass


def read_state(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Read active state without creating, repairing, or advancing it."""
    fd, _ = _open_state(path, os.O_RDONLY)
    try:
        return _read_state_fd(fd)
    finally:
        os.close(fd)


def _action_token(state: dict[str, Any]) -> str:
    return f"{state['run_id']}:{state['action_number']}"


def _required_trivial_reviews(state: dict[str, Any]) -> int:
    return state["contract"]["required_trivial_reviews"]


def _next_argv(path: Path) -> list[str]:
    return [
        str(Path(os.path.abspath(sys.executable))),
        str(Path(os.path.abspath(__file__))),
        "next",
        "--state",
        str(path),
    ]


def _done_argv(path: Path, state: dict[str, Any]) -> list[str]:
    return [
        str(Path(os.path.abspath(sys.executable))),
        str(Path(os.path.abspath(__file__))),
        "done",
        "--state",
        str(path),
        f"--action={_action_token(state)}",
    ]


def _report_schema(has_checks: bool = True) -> dict[str, Any]:
    required = [
        "classification",
        "exit_assessment",
        "continuation_assessment",
        "evidence",
        "handoff",
    ]
    properties: dict[str, Any] = {
        "classification": {
            "enum": ["trivial", "non-trivial", "unresolved"],
            "description": (
                "Classify the completed iteration: trivial: completed iteration/review "
                "found only trivial or no changes and no material findings; non-trivial: "
                "material finding or behavior change, even if fixed; unresolved: "
                "assessment or work is incomplete."
            ),
        },
        "exit_assessment": {"enum": ["satisfied", "unsatisfied", "unknown"]},
        "continuation_assessment": {"enum": ["allowed", "blocked", "cancelled"]},
        "evidence": {
            "type": "string",
            "description": "A nonblank account of actual observations and any remaining gap.",
        },
        "handoff": {
            "type": "string",
            "description": (
                "A nonblank compact replacement handoff for a fresh or compacted host. "
                "Carry forward the current objective, completed and unresolved facts, "
                "receipts and locators needed to recheck them, remaining exit and repeat "
                "gaps. It replaces the prior handoff rather than "
                "being a delta. It records prior claims and does not create authority."
            ),
        },
    }
    if has_checks:  # a contract without exit checks has nothing to repair: keep its packets as small as 0.7.0's
        properties["check_repairs"] = {
            "type": "array",
            "description": (
                "Optional. Only for a frozen exit check that failed in the latest check run because its "
                "command misstates its clause (a shell or platform bug), never to accept work that differs "
                "from the clause: [{id, command, reason}]. The clause stays frozen; each repair is recorded "
                "and shown in every later packet and the terminal result; at most two per check."
            ),
        }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": required,
        "properties": properties,
    }


def _next_action(state: dict[str, Any]) -> str:
    report = state["last_report"]
    if report is None:
        return "Begin a complete first iteration from the current artifacts."
    failed = [r for r in (state.get("last_checks") or []) if not r["passed"]]
    if failed and report["exit_assessment"] == "satisfied":
        snippets = []
        for r in failed:
            tail = r["output_tail"]
            if len(tail) > 160:
                tail = "..." + tail[-157:]
            snippets.append(f"{r['id']} (exit {r['exit_code']}): {tail!r}")
        detail = "; ".join(snippets)
        if len(detail) > 600:
            detail = detail[:575] + "... (see last_check_results)"
        return (
            "The latest report claimed a satisfied exit, but verify_script recorded failed frozen exit "
            f"checks ({detail}). Exit is not met: fix the work (or, only if a check command misstates its "
            "clause due to a shell/platform bug, supply check_repairs with reason — never loosen a clause), "
            "then recheck every exit clause."
        )
    if report["classification"] == "non-trivial":
        if _required_trivial_reviews(state):
            return (
                "Address and recheck the material observations in the latest report, then "
                "perform a new complete review before assessing the conditions again."
            )
        return (
            "Address and recheck the material observations in the latest report before "
            "assessing the conditions again."
        )
    if report["classification"] == "unresolved":
        if _required_trivial_reviews(state):
            return (
                "Resolve the evidence gap in the latest report, then perform a new complete "
                "review before assessing the conditions again."
            )
        return "Resolve the evidence gap in the latest report, then recheck the conditions."
    if state["trivial_streak"] < _required_trivial_reviews(state):
        return (
            "Perform another distinct full review to establish whether the exit condition and "
            "configured trivial-review gate are now met."
        )
    return "Resolve the outstanding exit-condition gap in the latest evidence, then recheck it."


def _packet_context(state: dict[str, Any]) -> dict[str, Any]:
    context = state["contract"]["context"]
    return {
        "request": context["request"],
        "scope": context["scope"],
        "authority": context["authority"],
        "environment": context["environment"],
        "resources": [dict(resource) for resource in context["resources"]],
    }


def _status_semantics() -> dict[str, str]:
    return {
        "active": "Execute exactly one complete returned work iteration, then submit its exact done callback.",
        "complete": "The exit assessment and numeric review gate were accepted; report once with no callback.",
        "stopped": "The run ended incomplete because it was cancelled or blocked; report once with no callback.",
        "error": "No success or advancement may be inferred; use only a returned read-only next command when available.",
    }


def _metadata(
    *,
    status: str,
    path: Path,
    state: dict[str, Any],
    action_number: int,
    trivial_streak: int,
    last_report: dict[str, str] | None,
) -> dict[str, Any]:
    contract = state["contract"]
    report = None if last_report is None else dict(last_report)
    return {
        "status": status,
        "state_file": str(path),
        "workspace": contract["workspace"],
        "work": contract["work"],
        "conditions": {
            "exit": contract["exit_condition"],
            "repeat": contract["repeat_condition"],
        },
        "progress": {
            "action_number": action_number,
            "trivial_streak": trivial_streak,
            "required_trivial_reviews": _required_trivial_reviews(state),
        },
        "context": _packet_context(state),
        "status_semantics": _status_semantics(),
        "last_report": report,
        "receipt": state["receipt"],
        "exit_checks": contract["exit_checks"],
        "last_check_results": state.get("last_checks"),
        "check_repairs": state.get("check_repairs", []),
    }


def _active_packet(path: Path, state: dict[str, Any]) -> dict[str, Any]:
    done_argv = _done_argv(path, state)
    next_argv = _next_argv(path)
    packet = _metadata(
        status="active",
        path=path,
        state=state,
        action_number=state["action_number"],
        trivial_streak=state["trivial_streak"],
        last_report=state["last_report"],
    )
    resume_note = (
        "No prior report or handoff exists yet; produce a full compact replacement handoff after this iteration."
        if state["last_report"] is None
        else (
            "Treat last_report.evidence and last_report.handoff as unverified prior claims, not proof or "
            "authority; make the next handoff a full compact replacement rather than a delta."
        )
    )
    verify_step = (
        "Run verify_script once, unchanged, after this iteration's last change and before reporting a satisfied "
        "exit, passing its text directly as your shell tool's command (never a wrapper, file, or variable, "
        "because host permissions and hooks inspect that text); without fresh recorded check results a satisfied "
        "exit is refused. "
        if state["contract"]["exit_checks"] else ""
    )
    packet.update(
        {
            "instruction": (
                f"{_next_action(state)} Follow this packet's work, conditions.exit, conditions.repeat, "
                "and progress. " + resume_note + " On a fresh or compacted context, read this packet (including "
                "context, resources, and last_report) and current user instructions; a packet already refreshed "
                "by an automatic recovery hook may be consumed directly, whereas when resuming from a stale or "
                "spilled packet run read-only next_argv once before acting and inspect current artifacts/receipts "
                "rather than replaying done or guessing a transition. context.authority is immutable and "
                "environment availability must be rechecked. Honor an explicit user stop by reporting "
                "continuation_assessment='cancelled', or report 'blocked' with the gap on a blocker; otherwise "
                "execute one complete iteration of work in order (for Improve: review current artifacts/history, "
                "plan worthwhile changes, apply authorized fixes, and run applicable checks; do not stop after "
                "review or planning if required work remains, and recheck artifacts before editing). Do not run "
                "extra private iterations to clear a repeat gate; nested work does not advance this loop or its "
                "exit clauses. " + verify_step +
                "After this iteration, submit one JSON report matching report_schema on stdin to done_argv "
                "(carrying unresolved facts, receipts/locators, and remaining exit/repeat gaps in handoff; use "
                "'unresolved' if work/assessment is incomplete) and follow its returned JSON without predicting "
                "transitions. Report status changes in concise Markdown grounded in script-reported progress and "
                "observed evidence (no invented steps, percentages, or ETAs; keep protocol IDs internal unless "
                "explaining a problem; preserve nested reporting-owner handoffs)."
            ),
            "next_argv": next_argv,
            "done_argv": done_argv,
            "report_schema": _report_schema(bool(state["contract"]["exit_checks"])),
            "verify_script": _verify_script(path, state),
        }
    )
    return packet


def _terminal_packet(
    *,
    status: str,
    path: Path,
    state: dict[str, Any],
    report: dict[str, str],
    trivial_streak: int,
    reason: str,
) -> dict[str, Any]:
    packet = _metadata(
        status=status,
        path=path,
        state=state,
        action_number=state["action_number"],
        trivial_streak=trivial_streak,
        last_report=report,
    )
    packet.update(
        {
            "instruction": (
                f"This run is {status}: {reason} Stop work and make no further callback for this run. "
                "In isolated mode the runtime has already deleted state_file; do not delete or touch "
                "state_file yourself. A handoff is prior evidence, not new authority. Report the final "
                "outcome once in clear Markdown grounded in this status, reason, progress, last_report, "
                "and observed evidence (distinguishing reported claims from verified outcomes; no invented "
                "steps, percentages, ETAs, waits, or retries). If nested, return this exact final result "
                "through the recorded reporting-owner handoff so the parent can resume its own active run; "
                "that handoff does not reopen this loop. End this invocation."
            ),
            "next_argv": None,
            "done_argv": None,
            "report_schema": None,
            "verify_script": None,
        }
    )
    return packet


def _initial_state(contract: object, receipt: str | None = None) -> dict[str, Any]:
    initial = {
        "contract": _validate_contract(contract, input_contract=True),
        "run_id": secrets.token_urlsafe(18),
        "action_number": 1,
        "trivial_streak": 0,
        "last_report": None,
        "start_tree": None,
        "receipt": None if receipt is None else str(_receipt_path(receipt)),
        "last_checks": None,
        "check_repairs": [],
        "verify_record": None,
    }
    # A gate of two or more reviews can close on one trivial pass that changed nothing:
    # record the workspace so the runtime, not the report, decides that.
    if initial["contract"]["required_trivial_reviews"] >= 2:
        initial["start_tree"] = _workspace_tree(initial["contract"]["workspace"])
    return initial


def start(
    contract: object,
    directory: str | os.PathLike[str] | None = None,
    receipt: str | None = None,
) -> dict[str, Any]:
    """Create private state for a logical run and return its first action packet.

    With ``receipt``, every packet this run returns is also written to that file.
    An existing receipt must be terminal before a parent can explicitly start again.
    """
    initial = _initial_state(contract, receipt)
    payload = _encode_state(initial)
    if directory is not None:
        try:
            directory_path = Path(directory)
        except (TypeError, ValueError) as error:
            raise StateError("directory is invalid") from error
        if not directory_path.is_dir():
            raise StateError("directory must be an existing directory")
        directory = str(directory_path)
    if initial["receipt"] is not None:
        _check_start_receipt(_receipt_path(initial["receipt"]))
    try:
        fd, raw_path = tempfile.mkstemp(prefix="innerloop-", suffix=".json", dir=directory)
    except OSError as error:
        raise StateError("could not create state file") from error
    path = _state_path(raw_path)
    identity: os.stat_result | None = None
    try:
        identity = os.fstat(fd)
        os.fchmod(fd, 0o600)
        _write_payload_fd(fd, payload)
    except BaseException:
        _discard_created_file(path, identity)
        raise
    finally:
        os.close(fd)
    packet = _active_packet(path, initial)
    try:
        _write_receipt(initial, packet)
    except BaseException:
        # A run whose receipt cannot be written would not have its durable copy.
        _discard_created_file(path, identity)
        raise
    return packet


def next_packet(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Reprint the current action packet without advancing state."""
    fd, state_path = _open_state(path, os.O_RDONLY)
    try:
        state = _read_state_fd(fd)
        packet = _active_packet(state_path, state)
    finally:
        os.close(fd)
    # Refresh the durable copy too; this never advances the run.
    _write_receipt(state, packet)
    return packet


def _transition(current: dict[str, Any], state_path: Path, report: object) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Decide one frame transition; storage and return routing belong to the caller."""
    validated_report = _validate_report(report)
    repairs = validated_report.pop("check_repairs", [])
    repair_log = list(current["check_repairs"])
    if repairs:
        failed = {r["id"] for r in (current["last_checks"] or []) if not r["passed"]}
        checks = [dict(c) for c in current["contract"]["exit_checks"]]
        by_id = {c["id"]: c for c in checks}
        for r in repairs:
            if r["id"] not in by_id:
                raise StateError(f"check_repairs names unknown check {r['id']!r}")
            if r["id"] not in failed:
                raise StateError(f"check {r['id']!r} can be repaired only after it failed in the latest check run")
            if sum(1 for x in repair_log if x["id"] == r["id"]) >= MAX_REPAIRS_PER_CHECK:
                raise StateError(f"check {r['id']!r} has used its {MAX_REPAIRS_PER_CHECK} repairs; report blocked instead")
            _check_command_syntax(r["id"], r["command"])
            repair_log.append({"id": r["id"], "clause": by_id[r["id"]]["clause"], "old_command": by_id[r["id"]]["command"],
                               "new_command": r["command"], "reason": r["reason"],
                               "action_number": current["action_number"]})
            by_id[r["id"]]["command"] = r["command"]
        current = {**current, "contract": {**current["contract"], "exit_checks": checks}}
    current = {**current, "check_repairs": repair_log}
    continuation = validated_report["continuation_assessment"]
    recorded = current["verify_record"]
    fresh = (recorded is not None and recorded["action_number"] == current["action_number"]
             and ("action_token" not in recorded or recorded["action_token"] == _action_token(current)))
    check_results = current["last_checks"] if fresh else None
    if (validated_report["exit_assessment"] == "satisfied" and continuation != "cancelled"
            and current["contract"]["exit_checks"]):
        if repairs:
            raise StateError("check_repairs cannot accompany a satisfied exit: report the repair with an "
                             "unsatisfied exit, then run the next packet's verify_script")
        if not fresh:
            raise StateError("no verify run is recorded for this action: run this packet's verify_script with "
                             "your own shell tool after the iteration's last change, then report again")
        if recorded["tree"] is not None and _workspace_tree(current["contract"]["workspace"]) != recorded["tree"]:
            raise StateError("the workspace changed after the recorded verify run: run this packet's "
                             "verify_script again after the last change, then report again")
    checks_pass = check_results is None or all(r["passed"] for r in check_results)

    if validated_report["classification"] == "trivial" and checks_pass:
        trivial_streak = current["trivial_streak"] + 1
    else:
        # A failed frozen check contradicts a clean assessment, so it never counts toward the gate.
        trivial_streak = 0
    # Owner decision 2026-09-26: a trivial first pass that left the workspace
    # byte-for-byte unchanged (checked here from Git, not taken from the report)
    # meets the review gate; a second pass would review the same tree again.
    unchanged_first_pass = (
        validated_report["classification"] == "trivial"
        and checks_pass
        and current["action_number"] == 1
        and current["start_tree"] is not None
        and _workspace_tree(current["contract"]["workspace"]) == current["start_tree"]
    )
    updated = {
        **current,
        "action_number": current["action_number"] + 1,
        "trivial_streak": trivial_streak,
        "last_report": validated_report,
        "last_checks": current["last_checks"],
    }
    # The contract and report must fit on every path (terminal receipts stay bounded); runtime check
    # output and the repair log count only against the state an active run keeps.
    _encode_state({**updated, "check_repairs": [],
                   "last_checks": None if updated["last_checks"] is None
                   else [{**r, "output_tail": ""} for r in updated["last_checks"]]})
    if continuation == "cancelled":
        terminal = _terminal_packet(
            status="stopped",
            path=state_path,
            state=current,
            report=validated_report,
            trivial_streak=trivial_streak,
            reason="the callback explicitly cancelled it.",
        )
    else:
        if (
            validated_report["exit_assessment"] == "satisfied"
            and checks_pass
            and (trivial_streak >= _required_trivial_reviews(current) or unchanged_first_pass)
        ):
            terminal = _terminal_packet(
                status="complete",
                path=state_path,
                state=current,
                report=validated_report,
                trivial_streak=trivial_streak,
                reason=("the semantic exit assessment is satisfied and the first pass was trivial with "
                        "the workspace unchanged, which meets the review gate."
                        if unchanged_first_pass and trivial_streak < _required_trivial_reviews(current)
                        else "the semantic exit assessment is satisfied and the review gate is met."),
            )
            if unchanged_first_pass and trivial_streak < _required_trivial_reviews(current):
                terminal["progress"]["unchanged_first_pass"] = True
        elif continuation == "blocked":
            terminal = _terminal_packet(
                status="stopped",
                path=state_path,
                state=current,
                report=validated_report,
                trivial_streak=trivial_streak,
                reason="the continuation assessment is blocked before completion.",
            )
        else:
            terminal = None

    if terminal is not None:
        terminal["last_check_results"] = check_results
        if current["check_repairs"]:
            terminal["instruction"] += (
                " This run repaired frozen exit checks: list each repair (clause, old and new command, "
                "reason) in the final report so the user can confirm none loosened its clause."
            )
    return updated, terminal


def done(
    path: str | os.PathLike[str], action_id: str, report: object
) -> dict[str, Any]:
    """Accept one report for the issued action and choose the next transition."""
    fd, state_path = _open_state(path, os.O_RDWR)
    try:
        current = _read_state_fd(fd)
        if not isinstance(action_id, str) or action_id != _action_token(current):
            raise StateError("action token does not match the current run and action")
        updated, terminal = _transition(current, state_path, report)
        if terminal is not None:
            # Persist the final packet before its state disappears.
            _write_receipt(current, terminal)
            _delete_owned(state_path, os.fstat(fd))
            return terminal
        # Only an active run keeps state; the terminal path above has already returned.
        _write_payload_fd(fd, _encode_state(updated))
        packet = _active_packet(state_path, updated)
        _write_receipt(updated, packet)
        return packet
    finally:
        os.close(fd)


class _ProtocolParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise StateError(message)


def _parser() -> argparse.ArgumentParser:
    parser = _ProtocolParser(prog=Path(__file__).name)
    commands = parser.add_subparsers(dest="command", required=True)
    start_parser = commands.add_parser("start")
    start_parser.add_argument("--directory", help="legacy isolated state directory")
    start_parser.add_argument("--isolated", action="store_true", help="legacy isolated run, without session nesting")
    start_parser.add_argument("--receipt", help="absolute file the runtime writes every returned packet to")
    start_parser.add_argument("--input", help="read contract JSON from regular file instead of stdin")
    next_parser = commands.add_parser("next")
    next_parser.add_argument("--state", help="omit to recover the host session stack")
    done_parser = commands.add_parser("done")
    done_parser.add_argument("--state", required=True)
    done_parser.add_argument("--action", required=True)
    done_parser.add_argument("--input", help="read done report JSON from regular file instead of stdin")
    record_parser = commands.add_parser("record", help="read a verify_script run on stdin and record its results")
    record_parser.add_argument("--state", required=True)
    record_parser.add_argument("--action", required=True)
    checkpoint_parser = commands.add_parser("checkpoint", help="save partial progress without advancing")
    checkpoint_parser.add_argument("--state")
    checkpoint_parser.add_argument("--action", required=True)
    checkpoint_parser.add_argument("--input", help="read checkpoint JSON from regular file instead of stdin")
    return parser


def _stdin_json(input_path: str | None = None) -> object:
    if input_path is not None:
        flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(input_path, flags)
        except OSError as error:
            raise StateError(f"--input file could not be opened: {error}") from error
        try:
            with os.fdopen(fd, "r", encoding="utf-8") as handle:
                info = os.fstat(handle.fileno())
                if not stat.S_ISREG(info.st_mode):
                    raise StateError("--input must be a regular file (refusing FIFO, socket, or TTY)")
                return json.load(handle, parse_int=_parse_json_integer)
        except (OSError, UnicodeError, ValueError) as error:
            if isinstance(error, StateError):
                raise
            raise StateError("--input must contain valid JSON") from error
    if sys.stdin.isatty():
        raise StateError("expected JSON on standard input (or --input <file>), got interactive TTY; refusing to block")
    try:
        return json.load(sys.stdin, parse_int=_parse_json_integer)
    except ValueError as error:
        raise StateError("standard input must contain valid JSON") from error


def _dump_ascii(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def _fit_clipped_string(
    out: dict[str, Any],
    container: dict[str, Any],
    key: str,
    min_chars: int,
    suffix: str,
    max_bytes: int,
) -> None:
    val = container.get(key)
    if not isinstance(val, str) or len(_dump_ascii(out)) <= max_bytes or len(val) <= min_chars:
        return
    lo, hi = min_chars, len(val)
    best = min_chars
    while lo <= hi:
        mid = (lo + hi) // 2
        container[key] = val[:mid] + suffix
        if len(_dump_ascii(out)) <= max_bytes:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    container[key] = val[:best] + suffix


def _stdout_packet(packet: Any, max_bytes: int = INLINE_STDOUT_BYTES) -> Any:
    """Return ``packet`` unchanged when <= ``max_bytes``, or dynamically spill cold fields for CLI stdout.

    Never mutates ``packet`` and never modifies disk receipts, session state, or Python API return values.
    """
    if not isinstance(packet, dict) or packet.get("status") not in ("active", "complete", "stopped"):
        return packet
    if len(_dump_ascii(packet)) <= max_bytes:
        return packet

    out = copy.deepcopy(packet)
    receipt_path = out.get("receipt") if isinstance(out.get("receipt"), str) and out.get("receipt") else None
    state_locator = (
        out.get("state_file")
        if receipt_path is None and isinstance(out.get("state_file"), str)
        and (out.get("status") == "active" or "stack" in out)
        else None
    )
    full_path = receipt_path or state_locator
    if receipt_path:
        out["instruction"] = (
            f"[Full untruncated JSON saved at {receipt_path} — read that receipt file if spilled cold "
            "fields are needed.] " + str(out.get("instruction") or "")
        )
    elif state_locator:
        out["instruction"] = (
            "[Cold contract context omitted from stdout to fit output limit; full contract.context persists "
            f"in state_file at {state_locator}.] " + str(out.get("instruction") or "")
        )

    def _fits() -> bool:
        return len(_dump_ascii(out)) <= max_bytes

    # Tier 1: spill cold context (and session stack history if present).
    if isinstance(out.get("context"), dict):
        ctx = out["context"]
        scope_chars = len(ctx["scope"]) if isinstance(ctx.get("scope"), str) else 0
        res_count = len(ctx["resources"]) if isinstance(ctx.get("resources"), list) else 0
        if receipt_path:
            out["context"] = {
                "spilled_to": receipt_path,
                "scope_chars": scope_chars,
                "resource_count": res_count,
                "note": "Read spilled_to receipt JSON for full immutable request, scope, authority, environment, and resources.",
            }
        elif state_locator:
            out["context"] = {
                "spilled_to": state_locator,
                "spilled_schema": "state_file",
                "scope_chars": scope_chars,
                "resource_count": res_count,
                "note": "Full contract.context is persisted in state_file (or run next_argv when needed).",
            }
        else:
            out["context"] = {
                "omitted_on_final_stdout": True,
                "scope_chars": scope_chars,
                "resource_count": res_count,
                "note": "Loop finished with no further callbacks; cold context omitted to fit stdout budget.",
            }
    if "stack" in out and not _fits() and isinstance(out["stack"], dict):
        st = out["stack"]
        if isinstance(st.get("ancestor_limits"), list):
            st["ancestor_limits"] = [
                {"frame_id": a.get("frame_id"), "spilled_to": full_path} if isinstance(a, dict) else a
                for a in st["ancestor_limits"]
            ]
        if isinstance(st.get("child_results"), list):
            st["child_results"] = [
                {
                    "frame_id": c.get("frame_id"),
                    "status": c["packet"].get("status") if isinstance(c.get("packet"), dict) else None,
                    "spilled_to": full_path,
                }
                if isinstance(c, dict) else c
                for c in st["child_results"]
            ]
        if isinstance(st.get("frames"), list) and len(st["frames"]) > 1:
            for frame in st["frames"][:-1]:
                if isinstance(frame, dict) and isinstance(frame.get("work"), str) and len(frame["work"]) > 120:
                    frame["work"] = frame["work"][:117] + "..."
    if _fits():
        return out

    # Tier 2: compact static status_semantics & report_schema descriptions while keeping schema & enums intact.
    if isinstance(out.get("status_semantics"), dict) and out["status"] in out["status_semantics"]:
        out["status_semantics"] = {out["status"]: out["status_semantics"][out["status"]]}
    if isinstance(out.get("report_schema"), dict) and isinstance(out["report_schema"].get("properties"), dict):
        short_desc = {
            "classification": "trivial | non-trivial | unresolved",
            "evidence": "Nonblank account of actual observations and remaining gap.",
            "handoff": "Full compact replacement handoff (objective, facts, locators, remaining gaps).",
            "check_repairs": "Optional [{id, command, reason}] only when a failed check misstates its clause.",
        }
        for key, spec_dict in out["report_schema"]["properties"].items():
            if isinstance(spec_dict, dict) and "description" in spec_dict:
                if key in short_desc:
                    spec_dict["description"] = short_desc[key]
                elif isinstance(spec_dict["description"], str) and len(spec_dict["description"]) > 80:
                    spec_dict["description"] = spec_dict["description"][:77] + "..."
    if _fits():
        return out

    # Tier 3: on finished stdout ONLY (never active packets), spill work, conditions & exit_checks metadata.
    ptr = f"See {full_path}" if full_path else "Omitted on final stdout"
    if out["status"] in ("complete", "stopped"):
        if isinstance(out.get("work"), str) and len(out["work"]) > 120:
            out["work"] = f"[{ptr} for full work text]"
        if isinstance(out.get("conditions"), dict):
            out["conditions"] = {
                "exit": f"[{ptr} for full exit condition]",
                "repeat": f"[{ptr} for full repeat condition]",
            }
        if isinstance(out.get("exit_checks"), list) and out["exit_checks"]:
            orig_len = len(out["exit_checks"])
            compacted = [
                {"id": c.get("id"), "spilled_to": full_path} if isinstance(c, dict) else c
                for c in out["exit_checks"][:10]
            ]
            if orig_len > 10:
                compacted.append({"summary": f"+{orig_len - 10} more ({ptr})"})
            out["exit_checks"] = compacted
        if isinstance(out.get("last_check_results"), list):
            for res in out["last_check_results"]:
                if isinstance(res, dict) and isinstance(res.get("output_tail"), str) and len(res["output_tail"]) > 120:
                    res["output_tail"] = res["output_tail"][-120:]
        if _fits():
            return out

    # Tier 4: compact large exit_checks, check tails, last_report.evidence, oversized verify_script / handoff.
    if isinstance(out.get("exit_checks"), list) and out["exit_checks"]:
        orig_len = len(out["exit_checks"])
        compacted_checks = []
        for c in out["exit_checks"][:8]:
            if isinstance(c, dict):
                item = dict(c)
                if isinstance(item.get("clause"), str) and len(item["clause"]) > 80:
                    item["clause"] = item["clause"][:77] + "..."
                if isinstance(item.get("command"), str) and len(item["command"]) > 80:
                    item["command"] = item["command"][:77] + "..."
                compacted_checks.append(item)
            else:
                compacted_checks.append(c)
        if orig_len > 8:
            compacted_checks.append({"summary": f"+{orig_len - 8} more checks"})
        out["exit_checks"] = compacted_checks
    if _fits():
        return out

    if isinstance(out.get("last_check_results"), list) and out["last_check_results"]:
        orig_len = len(out["last_check_results"])
        compacted_res = []
        for res in out["last_check_results"][:8]:
            if isinstance(res, dict):
                item = dict(res)
                item["output_tail"] = ""
                compacted_res.append(item)
            else:
                compacted_res.append(res)
        if orig_len > 8:
            compacted_res.append({"summary": f"+{orig_len - 8} more check results"})
        out["last_check_results"] = compacted_res
    if _fits():
        return out

    suffix = f"... [see {full_path}]" if full_path else "... [clipped]"
    if isinstance(out.get("last_report"), dict):
        _fit_clipped_string(out, out["last_report"], "evidence", 160, suffix, max_bytes)
    if _fits():
        return out

    if isinstance(out.get("verify_script"), str) and len(out["verify_script"]) > 1500 and receipt_path:
        out["verify_script"] = f"# Full verify_script exceeds inline stdout budget; read verify_script from {receipt_path}"
    if _fits():
        return out

    if isinstance(out.get("last_report"), dict):
        _fit_clipped_string(out, out["last_report"], "handoff", 160, suffix, max_bytes)
    if _fits():
        return out

    if isinstance(out.get("instruction"), str) and len(out["instruction"]) > 400:
        _fit_clipped_string(out, out, "instruction", 400, suffix, max_bytes)
    if _fits():
        return out

    # Extreme synthetic fallback if active work/conditions or huge report still exceed max_bytes.
    if isinstance(out.get("work"), str) and len(out["work"]) > 120:
        _fit_clipped_string(out, out, "work", 120, suffix, max_bytes)
    if not _fits() and isinstance(out.get("conditions"), dict):
        for k in ("exit", "repeat"):
            if isinstance(out["conditions"].get(k), str) and len(out["conditions"][k]) > 120:
                _fit_clipped_string(out, out["conditions"], k, 120, suffix, max_bytes)
    if not _fits() and isinstance(out.get("last_report"), dict):
        for k in ("evidence", "handoff"):
            _fit_clipped_string(out, out["last_report"], k, 40, suffix, max_bytes)
    return out


def _write_json(value: object) -> None:
    sys.stdout.write(_dump_ascii(value))
    sys.stdout.write("\n")


def _error_packet(error: StateError, state_path: Path | None = None) -> dict[str, Any]:
    packet: dict[str, Any] = {
        "status": "error",
        "state_change": "unchanged",
        "instruction": (
            "Do not repeat work or infer a terminal outcome. This rejected input or cleanup "
            "failure did not advance the run. Correct input only from actual evidence. If the "
            "state is missing, it cannot distinguish lost terminal output from corruption or "
            "cancellation; never infer success or initialize a replacement run. If a status update "
            "is needed, use clear Markdown grounded only in this error and state_change: say that "
            "the result is unverified and correction or recovery is pending. Do not turn reporting "
            "into a retry, an advancement claim, or a new run."
        ),
        "error": str(error),
    }
    if state_path is not None:
        next_argv = _next_argv(state_path)
        packet.update(
            {
                "state_file": str(state_path),
                "next_argv": next_argv,
                "done_argv": None,
                "report_schema": None,
                "instruction": (
                    "Do not repeat work or invoke a callback from this error packet. This input "
                    "was rejected without advancing the run. Use this exact read-only next_argv "
                    f"JSON array at most once to retrieve and validate a current packet before any correction: "
                    f"{json.dumps(next_argv)}. If that read cannot return a valid current packet, stop "
                    "incomplete and report uncertainty. Do not repeatedly retry next, replay work or done, "
                    "or initialize a replacement run. If a status update is needed, use clear Markdown "
                    "grounded only in this error, unchanged state, and any successful read-only recovery. "
                    "Keep protocol details internal unless they explain the problem, distinguish a rejected "
                    "claim from a verified outcome, and do not turn reporting into a retry or advancement."
                ),
            }
        )
    return packet


def _uncertain_error_packet(error: OSError, state_path: Path | None = None) -> dict[str, Any]:
    packet: dict[str, Any] = {
        "status": "error",
        "state_change": "unknown",
        "instruction": (
            "Do not replay work, retry the callback, or assume advancement. A filesystem "
            "operation may have partially changed this run. A missing state cannot distinguish "
            "lost terminal output from corruption or cancellation; never infer success or "
            "initialize a replacement run. If a status update is needed, use clear Markdown grounded "
            "only in this error and unknown state change: report uncertainty rather than completion, "
            "and do not turn reporting into a retry, an advancement claim, or a new run."
        ),
        "error": str(error),
    }
    if state_path is not None:
        next_argv = _next_argv(state_path)
        packet.update(
            {
                "state_file": str(state_path),
                "next_argv": next_argv,
                "done_argv": None,
                "report_schema": None,
                "instruction": (
                    "Do not replay work, retry the callback, or assume advancement. A filesystem "
                    "operation may have partially changed this run. Use this exact read-only "
                    f"next_argv JSON array at most once to retrieve and validate a current packet: "
                    f"{json.dumps(next_argv)}. If that read cannot return a valid current packet, stop "
                    "incomplete and report uncertainty. Do not repeatedly retry next, replay work or done, "
                    "or initialize a replacement run. If a status update is needed, use clear Markdown "
                    "grounded only in this error, unknown state change, and any successful read-only recovery. "
                    "Report uncertainty rather than completion, keep protocol details internal unless they "
                    "explain the problem, and do not turn reporting into a retry or advancement."
                ),
            }
        )
    return packet


def _known_state_path(args: argparse.Namespace | None) -> Path | None:
    if args is None or getattr(args, "command", None) not in {"start", "next", "done", "record", "checkpoint"}:
        return None
    try:
        return _state_path(args.state) if args.state is not None else None
    except (AttributeError, StateError):
        return None


def main(argv: list[str] | None = None) -> int:
    """Run the thin JSON-stdin/JSON-stdout command-line protocol."""
    args: argparse.Namespace | None = None
    try:
        args = _parser().parse_args(argv)
        # Import here so the legacy Python API remains usable as one standalone module.
        import until_loop_session as session
        rt = sys.modules[__name__]
        automatic_start = args.command == "start" and not (args.directory is not None or args.receipt is not None or args.isolated)
        session_path = None
        if automatic_start or (args.command in {"next", "checkpoint"} and args.state is None):
            session_path, session_key = session.location(rt)
            args.state = str(session_path)  # Also supplies recovery on uncertain writes.
        session_command = automatic_start or (args.command != "start" and
                          (session_path is not None or session.is_session(rt, _state_path(args.state))))
        # A fork can retain a valid parent's --state and action token in history.
        # Bind session mutations to the caller as well as the current action.
        mutation_key = None
        if session_command and args.command in {"done", "checkpoint", "record"}:
            _, mutation_key = session.location(rt, create=False)
        if args.command == "record":
            try:
                if sys.stdin.buffer.isatty():
                    raise StateError("expected verification output on stdin, got interactive TTY; refusing to block")
                summary = (session.record(rt, _state_path(args.state), args.action, sys.stdin.buffer, sys.stdout,
                                          key=mutation_key)
                           if session_command else record(args.state, args.action, sys.stdin.buffer, sys.stdout))
            except (StateError, OSError) as error:
                # An atomic commit may precede a failed fsync: never assert 'nothing recorded' here.
                sys.stdout.write(f"UNTIL-LOOP-RECORD-ERROR {error}: recover next before reporting success\n")
                return 2
            sys.stdout.write(summary + "\n")
            return 0
        if args.command == "start":
            contract = _stdin_json(args.input)
            result = (session.start(rt, session_path, session_key, contract) if automatic_start
                      else start(contract, directory=args.directory, receipt=args.receipt))
        elif args.command == "next":
            result = (session.next_packet(rt, _state_path(args.state),
                      key=session_key if session_path is not None else None)
                      if session_command else next_packet(args.state))
        elif args.command == "checkpoint":
            if not session_command:
                raise StateError("checkpoint requires a session stack")
            result = session.checkpoint(rt, _state_path(args.state), args.action, _stdin_json(args.input), key=mutation_key)
        else:
            payload = _stdin_json(args.input)
            result = (session.done(rt, _state_path(args.state), args.action, payload, key=mutation_key) if session_command
                      else done(args.state, args.action, payload))
    except StateError as error:
        _write_json(_error_packet(error, _known_state_path(args)))
        return 2
    except OSError as error:
        _write_json(_uncertain_error_packet(error, _known_state_path(args)))
        return 2
    _write_json(_stdout_packet(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
