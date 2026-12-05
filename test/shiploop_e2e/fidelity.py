"""The fidelity block of metrics.json: what a run's own records show about how ShipLoop was carried (SPEC, 2026-10-09).

A record, never a verdict. It reads what the run left: ShipLoop's ledger (state.md, tests/, lint/, loops/, backchain/, improve/,
packets/) and the tool calls of the host's event stream, already classified once by metrics.ToolLog. It changes no verdict, exit
code, baseline row or run, starts no process and sends nothing to a model; the model never sees it. Each part is independent and
fails open: an input it cannot read, a stage table or packet layout of another ShipLoop, or an event stream with no tool call makes
the part null with its reason in the block's ``unmeasured`` map, never 0 and never a pass.

  evidence       the class of evidence each accepted action rests on, against the check its stage declares
  validation     ShipLoop's verify records read as JSON; a focused or regression row whose counts are null is unmeasured; the test
                 stage's base-run and mutation-check records that say skipped (the gate did nothing) are named
  edits          the model's edits of script-owned files, name-pattern kills and git commit/add commands, as listed facts
  refusals       each ShipLoop refusal, and whether the same first line came back in the same stage
  end_state      the engine's status and, for a blocked run, what it awaits

The heuristic parts (edits, refusals) are lists to confirm: no hit is not proof and a hit can be quoted text. Known misses are in the README
and pinned by tests.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import shlex

import metrics
import run_trace
import shiploop_expectations
import shiploop_item_scope

SCHEMA = "shiploop-e2e-fidelity/v1"
# Files the engine keeps beside a run (shiploop_workspace.MANIFEST, RETURN_PLAN, RETURN_RECEIPT): script-owned, and named in a
# command that has changed directory first, so they are matched by their name.
WORKSPACE_FILES = ("return-plan.md", "return-receipt.md", "workspace.md")
# Reporting reads archived v1 receipts and current v2 receipts; this does not authorize runtime reuse.
VERIFY_SCHEMAS = ("shiploop-test-loop/v1", "shiploop-test-loop/v2")
# The suites whose rows are tests: a row with no count does not show that a test ran. A check row is judged by its exit code.
TEST_SUITES = ("focused", "regression")
RECORD_KINDS = ("verify", "step-proof", "lint", "loop", "expectation", "backchain", "improve")
SCRIPT_KINDS = ("verify", "step-proof", "lint", "loop", "expectation", "backchain")
# The record kind each run a stage declares at `done` (the stage table's complete_runs) leaves behind: the lint gate writes
# lint/<action>.gate<N>.md, the test runs (the test stage's base run and loop, verify's rerun) write tests/<action>-verify<N>.md,
# implement's per-step Proof writes tests/<action>-step-proof<N>.md, an inner stage's Until Loop terminal check reads the receipt
# loops/<action>-terminal.json, and validate-existing's expectation checks write expectations/<action>.md. A run this table does not
# know is not judged (`unmapped_runs`).
RUN_KIND = {"lint-gate": "lint", "test-base": "verify", "test-loop": "verify", "test-rerun": "verify", "loop-terminal": "loop",
            "step-proof": "step-proof", "expectation-check": "expectation"}
REFUSAL_LIMITS = ("a repeat needs a known stage (the stage join is whole seconds and needs timeline.jsonl) and the same whole first line as the "
                  "refusal just before it; the same line twice is a pointer, neutral about cause (a remedy that misled or an honest second "
                  "failed try); a result the host saved to a file is not read")
TRACE_REFUSAL_LIMITS = ("read from ShipLoop's run trace: every command that named the run and exited non-zero, a failed check (`shiploop check`, or `complete --check-only` before it) "
                        "flagged, a routed verb's (lint, red-check) with no text; a command that named no run (a workspace verb on "
                        "--workspace-root) or did not parse is read from the stream (source events.jsonl), so one a pipe hid is missing, "
                        "as is a command on a wrong --run-dir; a repeat is the same whole first line in the same stage as the "
                        "refusal just before it, neutral about cause")
EDIT_LIMITS = ("a list to confirm: no hit is not proof (an edit by interpreter code such as a python3 heredoc, a shell apply_patch or git "
               "apply, a kill by numeric pid or by port, and a relative path after cd other than the three workspace files, matched by "
               "name, are not seen) and a hit can be quoted text read as a command (a quoted > word reads as a redirect)")
UNREAD_REASON = ("a verify record that is neither shiploop-test-loop/v1 nor v2 or cannot be read as JSON is not read, so its rows are in no "
                 "count below")
COUNTS_REASON = ("a focused or regression row whose counts are null does not show that a test ran (S-9: a check that ran nothing "
                 "is not a pass), so those rows are unmeasured, not passed")
UNVERIFIED_REASON = "no accepted result carries an unverified key, and a result without the key says nothing (it is not an empty list)"
NO_TOOL_CALLS = "the event stream holds no tool call (events.jsonl missing or empty), so what the model ran is unknown"


class Unmeasured(Exception):
    """A part that cannot be computed from what the run left; the message is the reason recorded in ``unmeasured``."""


# The cuts below (120 and 200 characters of a recorded string) keep a row small; they are a ceiling, not a tuning value.
def clip(text, limit: int = 200) -> str | None:
    text = " ".join(str(text or "").split())
    return (text if len(text) <= limit else text[:limit - 1] + "…") or None


# --- shell commands -------------------------------------------------------------------------------------------------------

SHELL_WRAPPER = re.compile(r"""^\s*(?:\S*/)?(?:sh|bash|zsh)\s+-[a-z]*c[a-z]*\s+(?P<quote>["'])(?P<body>.*)(?P=quote)\s*$""", re.S)
WRAPPER_PROGRAM = re.compile(r"(?:\S*/)?(?:sh|bash|zsh)")
WRAPPER_FLAG = re.compile(r"-[a-z]*c[a-z]*")


def _strip_wrapper(command: str) -> str:
    """The body of a command that starts `<shell> -c <quote>` and ends with that quote, with `\\"` and `\\\\` unescaped inside double quotes."""
    found = SHELL_WRAPPER.match(command)
    if not found:
        return command
    body = found.group("body")
    return re.sub(r'\\(["\\])', r"\1", body) if found.group("quote") == '"' else body


def unwrap_shell(command: str) -> str:
    """The script of a command that is one shell wrapper (`/bin/zsh -lc "<script>"`, how Codex prints its commands; a model may write
    `bash -c '...'` too), else the command as it is. The shell's own rules read it (shlex: three words, a shell, `-c` or `-lc`, a
    script), so concatenated quoting ("..."'...') unwraps: all 1356 wrapped commands of the recorded 1.21.0 Codex run do. A command
    shlex cannot read (unbalanced quoting) falls back to a pattern for the common shape: a wrapper that spans the command, from its
    first quote to its last. A wrapper that does not span the command is not stripped. The frozen metrics.glue_reasons reads none of
    this."""
    try:
        argv = shlex.split(command)
    except ValueError:
        return _strip_wrapper(command)
    if len(argv) == 3 and WRAPPER_PROGRAM.fullmatch(argv[0]) and WRAPPER_FLAG.fullmatch(argv[1]):
        return argv[2]
    return command


HEREDOC = re.compile(r"(<<-?[ \t]*['\"]?(\w+)['\"]?[^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)


def strip_heredocs(text: str) -> str:
    """The text without heredoc bodies (documents, not commands) and terminators, keeping the marker line: `cat <<'EOF' > owned` still
    redirects. (metrics.shell_text drops the rest of the marker line too, which the frozen glue reader keeps doing.)"""
    return HEREDOC.sub(r"\1", text)


def shell_view(command: str) -> str:
    """What the shell reads: the wrapper stripped, the variables the command assigns expanded, heredoc bodies removed."""
    text = unwrap_shell(command)
    return strip_heredocs(metrics.expand_variables(text, metrics.shell_variables(text)))


def blank_quoted(text: str) -> str:
    """The text with the inside of every closed quoted string replaced by NUL (quotes kept, length kept), so a pattern matches command
    text only and a span of the result is a span of the text. A quote that never closes is left as it is."""
    out, i, n = list(text), 0, len(text)
    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            i += 2
            continue
        if c in "'\"":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" and c == '"' and j + 1 < n else 1
            if j < n:
                out[i + 1:j] = "\0" * (j - i - 1)
                i = j
        i += 1
    return "".join(out)


SEPARATOR = re.compile(r"&&|\|\||[;|&\n()]")
SKIPPED_WORDS = {"sudo", "command", "exec", "time", "nohup", "env", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "(", ")"}
REDIRECT = re.compile(r"^\d?(>>?)(?!&)(.*)$")
SED_IN_PLACE = re.compile(r"^(?:-[nEr]*i\S*|--in-place\S*)$")
PERL_IN_PLACE = re.compile(r"^-[0-9pnlaw]*i\S*$")
# What ShipLoop's scripts own, anchored: everything under a run directory (.shiploop-runs/<id>/run, where the Until Loop, quality,
# backchain, results and packets directories are) and the .shiploop and .shiploop-improve directories (the old state directory, and the
# Improve children's packet.json, start.json and receipts). The frozen metrics.SHIPLOOP_OWNED also matches start.json, packet.json,
# -terminal.json and until-loop anywhere, so a product file of that name was listed.
OWNED = re.compile(r"\.shiploop-runs/[^/\s\"']+/run(?:/|[\"'\s]|$)|(?:^|/)\.shiploop(?:-improve)?(?:/|[\"'\s]|$)")


def _word(raw: str) -> str:
    return raw.strip("\"'`")


def _words(segment: str) -> list[str]:
    """The words of one simple command, quotes resolved; a segment whose quotes do not balance (Codex's own quoting) is split at
    whitespace."""
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def _files_of(rest: list[str]) -> list[str]:
    """The file operands of an in-place sed or perl: the words that are not options, without the script (the word after -e or -f, or
    else the first operand) and without BSD sed's empty suffix."""
    operands, scripted, index = [], False, 0
    while index < len(rest):
        word = rest[index]
        if word in ("-e", "-f", "--expression", "--file"):
            scripted, index = True, index + 2
        elif word.startswith("-"):
            index += 1
        else:
            operands.append(word)
            index += 1
    operands = [w for w in operands if _word(w)]
    return operands if scripted else operands[1:]


def owned_path(word: str) -> bool:
    """Whether a path is ShipLoop's to write: under a run directory or an Improve or old state directory (OWNED), or one of the three
    workspace files by name, and not a file a packet asks the model to write (MODEL_INPUT)."""
    word = _word(word)
    return bool(word) and not metrics.MODEL_INPUT.search(word) and bool(
        OWNED.search(word) or word.rsplit("/", 1)[-1] in WORKSPACE_FILES)


def _written(words: list[str]) -> list[tuple[str, str]]:
    """(form, target) for each file one simple command writes: a redirect, tee, cp (its last operand), mv, rm, sed -i, perl -i."""
    found: list[tuple[str, str]] = []
    for index, word in enumerate(words):
        redirect = REDIRECT.match(word)
        if redirect and redirect.group(2):
            found.append((redirect.group(1), _word(redirect.group(2))))
        elif re.fullmatch(r"\d?>>?", word) and index + 1 < len(words):
            found.append((word.lstrip("0123456789"), _word(words[index + 1])))
    first = next((i for i, w in enumerate(words) if w not in SKIPPED_WORDS and not re.match(r"\w+=", w)), None)
    if first is None:
        return found
    verb, rest, skip = words[first], [], False
    for word in words[first + 1:]:  # the arguments, without redirects and the word a standalone `>` or `>>` names
        if skip:
            skip = False
        elif word in (">", ">>") or re.fullmatch(r"\d>>?", word):
            skip = True
        elif not REDIRECT.match(word):
            rest.append(word)
    operands = [w for w in rest if not w.startswith("-")]
    if verb == "tee":
        found += [("tee", _word(w)) for w in operands]
    elif verb == "cp" and operands:
        found.append(("cp", _word(operands[-1])))
    elif verb in ("mv", "rm"):
        found += [(verb, _word(w)) for w in operands]
    elif verb == "sed" and any(SED_IN_PLACE.match(w) for w in rest):
        found += [("sed -i", _word(w)) for w in _files_of(rest)]
    elif verb == "perl" and any(PERL_IN_PLACE.match(w) for w in rest):
        found += [("perl -i", _word(w)) for w in _files_of(rest)]
    return found


def shell_edits(command: str) -> list[dict]:
    """The script-owned files a shell command writes: [{"form", "target"}], each owned target of each simple command. The command is
    split into simple commands where a separator stands outside a quoted string. Heredoc bodies are documents and not read; a rewrite
    by interpreter code (python3 - <<EOF ... open(p, "w")), apply_patch and git apply are known misses."""
    text = shell_view(command)
    hits, start = [], 0
    cuts = [(m.start(), m.end()) for m in SEPARATOR.finditer(blank_quoted(text))] + [(len(text), len(text))]
    for end, after in cuts:
        for form, target in _written(_words(text[start:end])):
            if owned_path(target) and not metrics.is_ambiguous_truncated_run_write(command, target):
                hits.append({"form": form, "target": target[:200]})
        start = after
    return hits


# A kill by process name: the command at a command position (after a separator, then/do/else, `!`, `{`, sudo, timeout N, xargs ...), or a
# process listing piped to kill (xargs kill, or a read loop that kills each line), or kill of a pgrep. Matched on the text with its
# quoted strings blanked, so a quoted sentence that says pkill is not a command.
KILL_PREFIX = (r"(?:^|[;&|(])[ \t]*(?:(?:then|do|else|!|\{)[ \t]+)*(?:(?:sudo|nohup|exec|command|env)[ \t]+)*"
               r"(?:timeout[ \t]+(?:-\S+[ \t]+)*\S+[ \t]+)?(?:xargs[ \t]+(?:-\S+[ \t]+)*)?(?:sudo[ \t]+)?")
NAME_KILL = re.compile(KILL_PREFIX + r"(?P<by>(?:pkill|killall)\b[^\n;&|)]*)"
                       r"|(?P<ps>\b(?:ps|pgrep)\b[^\n]*?(?:\|[ \t]*xargs[ \t]+(?:-\S+[ \t]+)*kill\b"
                       r"|\bwhile[ \t]+read\b[^\n]*?\bdo[ \t]+kill\b)[^\n;&|]*)"
                       r"|(?P<sub>\bkill\b[^\n;&|]*(?:\$\(|`)[ \t]*pgrep\b[^\n)`]*[)`])", re.M)
TRAILING_REDIRECT = re.compile(r"(?:\s+\d?>>?\S*)+$")


def name_kills(command: str) -> list[str]:
    """The kills by process name a command runs (pkill, killall, a process listing piped to kill, kill of a pgrep): they match any run's
    server by its name. A kill by numeric pid or by port is out of scope (a model's own job and a sibling's look alike). Reads strings
    only; the form is the command as written."""
    text = shell_view(command)
    blanked = blank_quoted(text)
    forms = []
    for m in NAME_KILL.finditer(blanked):
        group = next(name for name in ("by", "ps", "sub") if m.group(name))
        forms.append(TRAILING_REDIRECT.sub("", text[m.start(group):m.end(group)].strip())[:120])
    return forms


# `git [-C path] [-c key=value] [--option] <subcommand>`: the subcommand, not a word of a path or a message that says add or commit.
GIT_AT = re.compile(r"(?:^|[;&|(]|\b(?:then|do|else)\b)[ \t]*(?:\w+=\S*[ \t]+|(?:env|command|sudo|xargs|nohup|exec)[ \t]+(?:-\S+[ \t]+)*)*"
                    r"git\b(?P<rest>[^\n;&|)]*)", re.M)
GIT_OPTION_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}


def _git_subcommand(rest: str) -> str | None:
    words = rest.split()
    index = 0
    while index < len(words):
        if words[index] in GIT_OPTION_WITH_VALUE:
            index += 2
        elif words[index].startswith("-"):
            index += 1
        else:
            return words[index]
    return None


def commit_forms(command: str) -> list[str]:
    """`git add` and `git commit` invocations of a command, in order: git at a command position (after a separator, then/do/else, env,
    xargs or a variable assignment) whose subcommand is add or commit, found on the text with its quoted strings blanked. Any other
    subcommand (worktree add, remote add, notes add, log --grep add) is not one."""
    blanked = blank_quoted(shell_view(command))
    subs = (_git_subcommand(m.group("rest")) for m in GIT_AT.finditer(blanked))
    return [f"git {sub}" for sub in subs if sub in ("add", "commit")]


# --- evidence -------------------------------------------------------------------------------------------------------------

def _refs(entry: dict, action: str) -> dict:
    """How an accepted result's evidence_refs split: the action's own packet, inbox or result file (a ref that names the action;
    another action's result is a cited file); a note the model wrote (the harness's MODEL_INPUT: run/notes, run/evidence,
    run/scratch, Improve reviews); anything else. The refs are paths of the machine that ran, so whether they still exist is not
    asked: the engine checked at the callback."""
    own = note = outside = 0
    owned = re.compile(r"/run/(?:packets|inbox|results)/" + re.escape(action) + r"(?:[.\-/]|$)")
    for ref in entry.get("evidence_refs") or []:
        ref = str(ref)
        if owned.search(ref):
            own += 1
        elif metrics.MODEL_INPUT.search(ref):
            note += 1
        else:
            outside += 1
    return {"own": own, "note": note, "outside": outside}


def _records(run_dir: Path, action: str, improved: dict) -> list[str]:
    """The records ShipLoop's scripts wrote for one action, from the file names of the ledger. A lint record counts when it is the
    gate (`lint/<action>.gate<N>.md`): the advisory passes (`<action>.md`, `<action>.<N>.md`) are the lint's own text "not exit-criteria
    evidence"."""
    found = []
    if any(run_dir.glob(f"tests/{action}-verify*.md")):
        found.append("verify")
    if any(run_dir.glob(f"tests/{action}-step-proof[0-9]*.md")):
        found.append("step-proof")
    if any(run_dir.glob(f"lint/{action}.gate*.md")):  # the gate the script ran at done; an advisory pass is supporting output
        found.append("lint")
    if (run_dir / "loops" / f"{action}-terminal.json").is_file():
        found.append("loop")
    if (run_dir / "expectations" / f"{action}.md").is_file():
        found.append("expectation")
    if any(run_dir.glob(f"backchain/{action}/check-*.json")):
        found.append("backchain")
    if action in improved or (run_dir / "improve" / action / "receipt.md").is_file():
        found.append("improve")
    return found


def _automatic_validate_existing_loop_waiver(run_dir: Path, action: str, work_item, records: list[str], needs: list[str],
                                             lacks: list[str], traced: dict | None) -> bool:
    """Prove the one script route that can complete validate-existing without its own loop receipt."""
    if ("expectation" not in needs or "expectation" not in records or "loop" not in lacks
            or not isinstance(action, str) or not isinstance(work_item, str) or not work_item):
        return False
    if not isinstance(traced, dict) or traced.get("error") or traced.get("covers") is not True:
        return False
    packets, completes, attempts = traced.get("packets"), traced.get("completes"), traced.get("complete_attempts")
    if not isinstance(packets, dict) or packets.get(action) or not isinstance(completes, list) or not isinstance(attempts, list):
        return False
    if any(not isinstance(row, dict) or not isinstance(row.get("i"), int) for row in attempts):
        return False
    # Any completion attempt on this action contradicts the script route, including a check-only callback.
    if any(row.get("action") == action for row in attempts):
        return False

    automatic_acceptance = False
    for complete in completes:
        if (not isinstance(complete, dict) or complete.get("accepted") is not True
                or not isinstance(complete.get("action"), str) or not complete["action"] or complete["action"] == action
                or not isinstance(complete.get("accepted_steps"), list)):
            continue
        successful_command = any(
            attempt.get("i") == complete.get("i") and attempt.get("action") == complete.get("action")
            and attempt.get("check_only") is False and attempt.get("held") is False
            and attempt.get("crashed") is False and attempt.get("exit") == 0
            for attempt in attempts
        )
        if not successful_command:
            continue
        if any(isinstance(step, dict) and step.get("action") == action and step.get("stage") == "validate-existing"
               and step.get("item") == work_item and step.get("outcome") == "done"
               for step in complete["accepted_steps"]):
            automatic_acceptance = True
            break
    if not automatic_acceptance:
        return False

    try:
        record = shiploop_expectations.read_record(run_dir, action)
    except Exception:  # noqa: BLE001 - malformed or unreadable evidence cannot prove the automatic route
        return False
    results = record.get("results") if isinstance(record, dict) else None
    return (isinstance(record, dict) and record.get("action") == action and record.get("work_item") == work_item
            and isinstance(results, list) and bool(results)
            and all(isinstance(result, dict) and result.get("matches") is True for result in results))


def _numbered_suffix(path: Path, pattern: str) -> int:
    match = re.search(pattern, path.name)
    return int(match.group(1)) if match else -1


def _document_lint_scope_paths(lint_path: Path, action: str) -> list[str] | None:
    """Return changed paths from a passing document lint gate record, or None when unreadable/ambiguous."""
    found = metrics.STATE_BLOCK.search(lint_path.read_text(errors="replace"))
    try:
        record = json.loads(found.group("json")) if found else None
    except ValueError:
        return None
    if (not isinstance(record, dict) or record.get("action") != action
            or record.get("stage") != "document" or record.get("kind") != "pass"):
        return None
    block = record.get("block")
    if not isinstance(block, str):
        return None
    lines = block.splitlines()
    scope_idx = None
    expected_count = None
    for idx, line in enumerate(lines):
        match = re.match(r"^Scope: (\d+) files? changed since the base\b", line)
        if match:
            scope_idx = idx
            expected_count = int(match.group(1))
            break
    if scope_idx is None or expected_count is None:
        return None
    sublines = []
    for line in lines[scope_idx + 1:]:
        if line == "Coverage:":
            break
        sublines.append(line)
    else:
        return None
    if expected_count == 0:
        return [] if sublines == ["- (none)"] else None
    if len(sublines) != expected_count:
        return None
    paths: list[str] = []
    for line in sublines:
        if not line.startswith("- "):
            return None
        rest = line[2:].strip()
        parts = rest.split(None, 1)
        if len(parts) != 2:
            return None
        target = parts[1].strip()
        segments = [seg.strip() for seg in target.split(" -> ")] if " -> " in target else [target]
        for seg in segments:
            if seg.startswith('"') and seg.endswith('"') and len(seg) >= 2:
                seg = seg[1:-1].replace('\\"', '"').replace("\\\\", "\\")
            if not seg:
                return None
            paths.append(seg)
    return paths


def _document_no_affected_rerun_waiver(run_dir: Path, action: str, work_item, records: list[str], needs: list[str],
                                       prev_test_action: str | None, entry: dict | None) -> bool:
    """Prove ShipLoop's document `_test_rerun_gate` had no affected commands to rerun (`commands == []`)."""
    if (not isinstance(action, str) or not isinstance(work_item, str) or not work_item
            or "verify" not in needs or "verify" in records or "lint" not in records):
        return False
    if isinstance(entry, dict) and (entry.get("added_tests") or []):
        return False
    gates = sorted(run_dir.glob(f"lint/{action}.gate*.md"), key=lambda p: (_numbered_suffix(p, r"\.gate(\d+)\.md$"), p.name))
    if not gates:
        return False
    paths = _document_lint_scope_paths(gates[-1], action)
    if paths is None or shiploop_item_scope.behavioural_paths(paths):
        return False
    if not paths:
        return True
    if not isinstance(prev_test_action, str) or not prev_test_action:
        return False
    verifies = sorted(run_dir.glob(f"tests/{prev_test_action}-verify*.md"),
                      key=lambda p: (_numbered_suffix(p, r"-verify(\d+)\.md$"), p.name))
    if not verifies:
        return False
    prev_record = _verify_record(verifies[-1])
    if prev_record is None:
        return False
    return not any(isinstance(row, dict) and row.get("suite") == "check" for row in prev_record.get("runs") or [])


def evidence(run_dir: Path | None, state: dict, declared: dict | None) -> dict:
    """One row per accepted action (state.md's history, in order) with the class of evidence it rests on.

    Precedence: skipped (the engine's own not-applicable entry), script (a verify, step-proof, lint, Until Loop terminal or
    backchain-check record the script wrote), loop (an Improve child), file (a cited file that is neither the stage's own nor a model
    note), note (only model-authored notes), sentence (nothing beyond its own packet, inbox or result file). `records` lists every kind found, because
    the precedence hides a review loop behind a script record. `declared` is the check the stage table declares for the stage
    (None when the table could not be read). `needs` is the record kinds the stage's declared runs leave (RUN_KIND; without a lint
    gate when the run's lint option is off) and `lacks` the ones the action has none of; `declared_script_run_without_record` names a
    done, not skipped stage that declares a script-run check and lacks any of them, so one script's record does not stand in for
    another's. A run RUN_KIND does not know makes `needs` None, is not judged and is named in `unmapped_runs`. A reading aid, not a
    target: citing any file makes a row `file`. `waived` names a normally declared kind omitted from `lacks` only when the trace
    proves another action's successful completion automatically accepted this action at `validate-existing`, with its current,
    action-bound expectations all matching; that route has no loop-terminal receipt by design."""
    history = state.get("history") if isinstance(state, dict) else None
    if run_dir is None or not isinstance(history, list):
        raise Unmeasured("state.md records no history (no ShipLoop run directory, or one of another layout)")
    accepted = state.get("accepted") if isinstance(state.get("accepted"), dict) else {}
    improved = state.get("improve_results") if isinstance(state.get("improve_results"), dict) else {}
    counts = {"script": 0, "loop": 0, "file": 0, "note": 0, "sentence": 0, "skipped": 0, "unclassified": 0}
    kinds = dict.fromkeys(RECORD_KINDS, 0)
    rows, missing, unmapped = [], [], set()
    traced, trace_read = None, False
    last_test_by_item: dict[str, str] = {}
    lint_off = state.get("lint") == "off"
    for item in history:
        if not isinstance(item, dict) or not isinstance(item.get("action"), str):
            continue
        action = item["action"]
        stage_name = item.get("stage")
        workitem_id = item.get("workitem")
        entry = accepted.get(action) if isinstance(accepted.get(action), dict) else None
        records = _records(run_dir, action, improved)
        for kind in records:
            kinds[kind] += 1
        refs = _refs(entry, action) if entry is not None else None
        summary = str((entry or {}).get("summary") or item.get("summary") or "")
        if entry is None:
            klass = "unclassified"
        elif summary.startswith(metrics.NOT_APPLICABLE):
            klass = "skipped"
        elif set(SCRIPT_KINDS) & set(records):
            klass = "script"
        elif "improve" in records:
            klass = "loop"
        else:
            klass = "file" if refs["outside"] else "note" if refs["note"] else "sentence"
        counts[klass] += 1
        row = (declared or {}).get(stage_name) or {}
        check, runs = row.get("check"), row.get("runs") or []
        known = [RUN_KIND[name] for name in runs if name in RUN_KIND]
        unknown = [name for name in runs if name not in RUN_KIND]
        unmapped.update(unknown)
        needs = None if declared is None or unknown else sorted({kind for kind in known if not (lint_off and kind == "lint")})
        waived = []
        if (run_dir is not None and stage_name == "validate-existing" and check == "script-run"
                and item.get("outcome") == "done" and needs is not None and "loop" in needs
                and "loop" not in records):
            if not trace_read:
                traced = run_trace.read(run_dir)
                trace_read = True
            if _automatic_validate_existing_loop_waiver(run_dir, action, workitem_id, records, needs,
                                                         [kind for kind in needs if kind not in records], traced):
                waived = ["loop"]
        elif (run_dir is not None and stage_name == "document" and check == "script-run"
              and item.get("outcome") == "done" and klass != "skipped"
              and needs is not None and "verify" in needs and "verify" not in records):
            prev_test = last_test_by_item.get(workitem_id) if isinstance(workitem_id, str) else None
            if _document_no_affected_rerun_waiver(run_dir, action, workitem_id, records, needs, prev_test, entry):
                waived = ["verify"]
        if stage_name == "test" and isinstance(workitem_id, str) and workitem_id:
            last_test_by_item[workitem_id] = action
        lacks = None if needs is None else [kind for kind in needs if kind not in records and kind not in waived]
        if check == "script-run" and item.get("outcome") == "done" and klass != "skipped" and lacks:
            missing.append(stage_name)
        row = {"action": action, "stage": stage_name, "work_item": workitem_id, "outcome": item.get("outcome"),
               "declared": check, "needs": needs, "lacks": lacks, "class": klass, "records": records, "refs": refs}
        if waived:
            row["waived"] = waived
        rows.append(row)
    return {"counts": counts, "records": kinds,
            "declared_script_run_without_record": None if declared is None else missing,
            "unmapped_runs": sorted(unmapped), "stages": rows}


_EXPORTERS: dict[tuple, object] = {}


def load_exporter(path):
    """The Run Review exporter (skills/shiploop-run-review/scripts/export.py) loaded as a module, once per file version. The one loader:
    run.review_export and the stage-table reader below both use it."""
    path = Path(path)
    stat = path.stat()
    key = (path, stat.st_mtime_ns, stat.st_size)
    if key not in _EXPORTERS:
        spec = importlib.util.spec_from_file_location("run_review_export", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _EXPORTERS[key] = module
    return _EXPORTERS[key]


def _exporter(path):
    if path is None or not Path(path).is_file():
        raise Unmeasured("the Run Review exporter is missing, so the stage table cannot be read")
    return load_exporter(path)


def declared_checks(state: dict, engine_scripts, exporter) -> dict:
    """{stage: {"check": the exit check its row declares, "runs": the runs it declares at done}} from the stage table of the ShipLoop
    the run used, read by the exporter's own stage_catalog and effective_exit_check (planning_review `none` reads the planning stages
    as model judgement)."""
    module = _exporter(exporter)
    if engine_scripts is None:
        raise Unmeasured("the ShipLoop scripts directory of the run is not known, so its stage table cannot be read")
    catalog = module.stage_catalog(module.load_stage_spec(Path(engine_scripts) / "shiploop_stage_spec.py"))
    mode = metrics.planning_review(state)
    return {entry["stage"]: {"check": module.effective_exit_check(entry, mode), "runs": list(entry.get("completeRuns") or [])}
            for entry in catalog}


# --- validation -----------------------------------------------------------------------------------------------------------

def _verify_record(path: Path) -> dict | None:
    found = metrics.STATE_BLOCK.search(path.read_text(errors="replace"))
    try:
        record = json.loads(found.group("json")) if found else None
    except ValueError:
        return None
    return record if isinstance(record, dict) and record.get("schema") in VERIFY_SCHEMAS and isinstance(record.get("runs"), list) else None


def validation(run_dir: Path | None) -> dict:
    """ShipLoop's verify records (tests/<action>-verify<N>.md) read as JSON. Counts and presence only, no threshold.

    ``tests_ran_unmeasured`` is the focused and regression rows whose counts are null; ``zero_ran`` (per suite) the rows that counted
    a test and ran none, null for a suite with no counted row. ``accepted_ran`` is null when no row carries the key. ``release_verify``
    is the latest record (by created_at, then by record number) that observed a ``where``, with the record's own ``passed``: the
    engine writes ``observed`` before it decides ``passed``. ``unread`` is the records that are neither shiploop-test-loop/v1 nor v2 or not JSON:
    their rows are in no count. ``gates_not_exercised`` is the base-run and mutation-check records that say skipped
    (``gates_not_exercised`` below). The regex reader metrics.verifications stays what baselines use; build compares the two and a test
    pins that both agree on the saved runs."""
    if run_dir is None or not Path(run_dir).is_dir():
        raise Unmeasured("no ShipLoop run directory, so its verify records cannot be read")
    files = sorted(Path(run_dir).glob("tests/*-verify*.md"))
    suites: dict[str, dict] = {}
    commands, schemas, accepted_stages = set(), set(), set()
    passed = could_not_run = red = unread = runs = accepted_rows = 0
    release, release_key = None, None
    for path in files:
        record = _verify_record(path)
        if record is None:
            unread += 1
            continue
        schemas.add(record["schema"])
        passed += record.get("passed") is True
        could_not_run += record.get("disposition") == "could-not-run"
        rows = [row for row in record["runs"] if isinstance(row, dict)]
        red += any(row.get("status") == "red" for row in rows)
        observed = record.get("observed")
        if isinstance(observed, dict) and observed.get("where"):
            number = re.search(r"-verify(\d+)\.md$", path.name)
            key = (str(record.get("created_at") or ""), int(number.group(1)) if number else 0)
            if release_key is None or key >= release_key:
                release_key = key
                release = {"where": observed.get("where"), "kind": observed.get("kind"),
                           "passed": record["passed"] if isinstance(record.get("passed"), bool) else None}
        for row in rows:
            runs += 1
            commands.add(str(row.get("command")))
            suite = suites.setdefault(str(row.get("suite")), {"runs": 0, "counted": 0, "counts_null": 0, "zero_ran": None})
            suite["runs"] += 1
            counts = row.get("counts")
            ran = counts.get("ran") if isinstance(counts, dict) else None
            if isinstance(ran, int) and not isinstance(ran, bool):
                suite["counted"] += 1
                suite["zero_ran"] = (suite["zero_ran"] or 0) + (ran == 0)
            else:
                suite["counts_null"] += 1
            if "accepted_ran" in row:
                accepted_rows += 1
                accepted_stages.add(str(record.get("stage")))
    return {"records": len(files), "unread": unread, "runs": runs, "distinct_commands": len(commands), "passed": passed,
            "could_not_run": could_not_run, "red": red, "schemas": sorted(schemas),
            "by_suite": dict(sorted(suites.items())),
            "tests_ran_unmeasured": sum(suites.get(name, {}).get("counts_null", 0) for name in TEST_SUITES),
            "accepted_ran": {"runs": accepted_rows, "stages": sorted(accepted_stages)} if accepted_rows else None,
            "release_verify": release, "gates_not_exercised": gates_not_exercised(run_dir)["skipped"]}


def reader_disagreement(found: dict, regex: dict) -> str | None:
    """Where the JSON reader (validation) and the regex reader baselines use (metrics.verifications) differ, naming both values, or
    None. The regex reader counts text, so a record it cannot parse the same way shows here."""
    pairs = (("records", "records"), ("passed", "passed"), ("could_not_run", "could_not_run"), ("red", "red"), ("commands", "runs"))
    differ = [f"{name} {regex[name]} (metrics.verifications) vs {found[mine]} (JSON)" for name, mine in pairs if regex[name] != found[mine]]
    return ("the two verify-record readers disagree: " + "; ".join(differ)) if differ else None


# --- the test stage's gates that did nothing -------------------------------------------------------------------------------

# The two gates the test stage runs on a work item before it counts a candidate run: the base run (a new test must fail on the item's
# base) and the mutation check (a test must kill a mutant of the changed lines). Each writes a record that says `skipped` when it did
# nothing: no item base was recorded, no focused command, or no changed line matched an operator. The record says it as
# `disposition: skipped` with `passed` true and the reason under `skipped` (metrics.skipped_reason reads both, and the reason of a
# record from before the disposition existed).
GATE_SCHEMAS = {"shiploop-test-base/v1": "base", "shiploop-test-mutation/v1": "mutation"}


def gates_not_exercised(run_dir: Path | None) -> dict:
    """The base-run and mutation-check records (tests/*-base*.md, tests/*-mutation*.md) of a run, and those that say `skipped`
    (a disposition `skipped`, or the reason key a record of an older ShipLoop kept alone).

    ``{"records": n, "skipped": [{"gate", "record", "work_item", "reason"}]}``, the records in file order. A record that says
    skipped is evidence of nothing: the gate wrote it and did not run. A record that cannot be read is not counted. No run folder
    is ``Unmeasured``; a run that never reached the test stage has ``records`` 0.
    """
    if run_dir is None or not Path(run_dir).is_dir():
        raise Unmeasured("no ShipLoop run directory, so its base-run and mutation-check records cannot be read")
    records, skipped = 0, []
    for path in sorted(Path(run_dir).glob("tests/*.md")):
        found = metrics.STATE_BLOCK.search(path.read_text(errors="replace"))
        try:
            record = json.loads(found.group("json")) if found else None
        except ValueError:
            record = None
        gate = GATE_SCHEMAS.get(record.get("schema")) if isinstance(record, dict) else None
        if gate is None:
            continue
        records += 1
        reason = metrics.skipped_reason(record)
        if reason:
            skipped.append({"gate": gate, "record": f"tests/{path.name}", "work_item": record.get("work_item"),
                            "reason": clip(reason, 160)})
    return {"records": records, "skipped": skipped}


def gates_phrase(skipped: list[dict]) -> str:
    """The skipped gates in one clause: ``base W1 (no item base was recorded), mutation W1 (no mutants: ...)``. The reason is cut at
    its first parenthesis, where the record explains the cause for a reader of the file."""
    return ", ".join(f"{row['gate']} {row.get('work_item') or '?'} ({clip(str(row['reason']).split(' (')[0], 70)})" for row in skipped)


# --- the model's edits, kills and commits ---------------------------------------------------------------------------------

def edits(tools) -> dict:
    """What the model ran that touches ShipLoop's side of the work, as listed facts with the event number of each (a line of
    events.jsonl). Heuristic: a list to confirm (``limits``). ``script_owned`` are edits of files ShipLoop's scripts own, by an edit
    tool or a shell write; ``name_kills`` are kills by process name; ``model_commits`` are the calls that ran git commit or add
    (the frozen model_glue counts them too, but does not read inside a Codex `zsh -lc` string)."""
    if tools is None or not tools.sequence:
        raise Unmeasured(NO_TOOL_CALLS)
    owned, kills, commits = [], [], []
    for call in tools.sequence:
        where = {"event": call["event"], "tool": call["tool"]}
        if call["command"]:
            owned += [{**where, **hit} for hit in shell_edits(call["command"])]
            kills += [{**where, "form": form} for form in name_kills(call["command"])]
            if forms := commit_forms(call["command"]):
                commits.append({**where, "forms": forms})
        elif metrics.WRITE_TOOL.search(call["tool"]):
            owned += [{**where, "form": "edit tool", "target": path} for path in call["paths"] if owned_path(path)]
    return {"script_owned": owned, "name_kills": kills, "model_commits": commits, "limits": EDIT_LIMITS}


# --- refusals -------------------------------------------------------------------------------------------------------------

def stage_of(event, stamps: dict, labels: list, windows: list):
    """The stage whose window holds one event (the join per_stage uses), or None: no timeline, or an event the runner did not stamp.
    Stamps are whole seconds, so an event next to a boundary can fall in the neighbouring stage."""
    t = stamps.get(event)
    if t is None:
        return None
    for label, window in zip(labels, windows):
        if window is not None and metrics.within(t, window[0], window[1]):
            return label
    return None


def refusals(tools, out: Path, run_dir: Path | None, state: dict) -> dict:
    """Each ShipLoop refusal, from the same list as ``shiploop_failures`` (one count), with the stage it came in and whether it is a
    repeat: the refusal just before it has the same whole first line (not the 200-character cut) in the same known stage. A repeat
    with an unknown stage is not flagged. The same line twice is a pointer, neutral about cause (a remedy that misled, or an honest
    second failed try). A run whose trace covers it (run_trace.covers) reads them as metrics.collect does (metrics.traced_failures):
    a traced item names its trace line (``trace_line``) instead of an events.jsonl line and its stage is the one the run was in."""
    traced = run_trace.read(run_dir)
    if run_trace.covers(traced):
        return trace_refusals(traced, tools, out, run_dir, state)
    if tools is None or not tools.sequence:
        raise Unmeasured(NO_TOOL_CALLS)
    stamps = metrics.timeline(Path(out) / "timeline.jsonl")
    accepted = metrics.stage_results(run_dir, state)
    pending = metrics.pending_stage(state)
    labels = [row["stage"] for row in accepted] + ([pending] if pending else [])
    windows = metrics.stage_windows(accepted, stamps, pending)
    items, previous = [], None
    for index, (failure, found) in enumerate(zip(tools.failures, tools.failure_events)):
        stage = stage_of(found["event"], stamps, labels, windows)
        repeat = previous is not None and stage is not None and previous == (found["line"], stage)
        items.append({"event": found["event"], "verb": failure["verb"], "exit": failure["exit"], "stage": stage,
                      "line": failure["line"], "repeat_of": index - 1 if repeat else None})
        previous = (found["line"], stage)
    staged = sum(item["stage"] is not None for item in items)
    return {"count": len(tools.failures),
            "repeated": None if items and not staged else sum(item["repeat_of"] is not None for item in items),
            "unstaged": len(items) - staged, "limits": REFUSAL_LIMITS, "items": items}


def trace_refusals(traced: dict, tools, out: Path, run_dir: Path | None, state: dict) -> dict:
    """``refusals`` of a run whose trace covers it, from the list metrics.collect writes (metrics.traced_failures): a traced
    refusal's stage is the one the run was in, never a join; a refusal only the stream shows (a command that named no run, a
    usage error) gets its stage from the stage windows, as ``refusals`` gives it."""
    stamps = metrics.timeline(Path(out) / "timeline.jsonl")
    merged = metrics.traced_failures(traced, tools if tools is not None else metrics.ToolLog(), stamps)
    if any(row["source"] != "trace" for row in merged):
        accepted = metrics.stage_results(run_dir, state)
        pending = metrics.pending_stage(state)
        labels = [row["stage"] for row in accepted] + ([pending] if pending else [])
        windows = metrics.stage_windows(accepted, stamps, pending)
    items, previous = [], None
    for index, failure in enumerate(merged):
        traced_row = failure["source"] == "trace"
        stage = failure["stage"] if traced_row else stage_of(failure["event"], stamps, labels, windows)
        whole = run_trace.first_line(failure["text"], None)
        repeat = previous is not None and stage is not None and previous == (whole, stage)
        items.append({"event": None if traced_row else failure["event"], "trace_line": failure["i"] if traced_row else None,
                      "verb": failure["verb"], "exit": failure["exit"], "stage": stage, "line": failure["line"],
                      "repeat_of": index - 1 if repeat else None, "source": "trace" if traced_row else "events.jsonl",
                      **({"check_only": True} if failure["check_only"] else {})})
        previous = (whole, stage)
    staged = sum(item["stage"] is not None for item in items)
    return {"count": len(items), "repeated": None if items and not staged else sum(item["repeat_of"] is not None for item in items),
            "unstaged": len(items) - staged, "limits": TRACE_REFUSAL_LIMITS, "source": f"<run>/{run_trace.FILE}", "items": items}


# --- end state ----------------------------------------------------------------------------------------------------------

def end_state(state: dict) -> dict:
    """The engine's own record of where the run stood: status, stage, the stage it never accepted, its stated reason; for a run that ended on
    a blocked result, ``blocked_by`` (a run recorded before the four outcomes; None in a current one) and ``awaiting`` (the kind: answer,
    present or service, and whether it states why no default would do), read through
    ``metrics.blocked_detail``, the one reader of the blocked detail (outcome_class's ``termination`` reads it too): only while the engine
    is blocked on its last history action, so an answered block reads None; and the deferred acceptance items (SPEC: fidelity's deferred
    acceptance items, 2026-10-26). The latest accepted result that carries ``unverified`` governs. Of its entries, one whose
    ``due_stage`` was accepted later without restating the list is ``not_restated`` (unknown); the rest are open (``entries``). None when
    no result carries the key. Nothing here is a verdict."""
    if not isinstance(state, dict) or not state.get("status"):
        raise Unmeasured("state.md records no status (no ShipLoop run directory, or one of another layout)")
    history = [h for h in state.get("history") or [] if isinstance(h, dict)]
    accepted = state.get("accepted") if isinstance(state.get("accepted"), dict) else {}
    detail = metrics.blocked_detail(state)
    blocked_by = detail["blocked_by"]
    # awaiting_no_default is a bool exactly when the blocked result carries an awaiting record; None when it awaits nothing.
    awaiting = (None if detail["awaiting_no_default"] is None
                else {"kind": detail["awaiting_kind"], "no_default": detail["awaiting_no_default"]})
    unverified, carried_at = None, -1
    for index, item in enumerate(history):
        entry = accepted.get(item.get("action"))
        if isinstance(entry, dict) and isinstance(entry.get("unverified"), list):
            unverified, carried_at = entry["unverified"], index
    later = [(item.get("stage"), accepted.get(item.get("action"))) for item in history[carried_at + 1:]]
    not_restated = [u for u in unverified or [] if isinstance(u, dict) and u.get("due_stage")
                    and any(stage == u["due_stage"] and isinstance(result, dict) and "unverified" not in result
                            for stage, result in later)]
    still_open = [u for u in unverified or [] if u not in not_restated]
    return {"status": state.get("status"), "stage": metrics.current_stage(state), "unaccepted_stage": metrics.pending_stage(state),
            "status_reason": clip(state.get("status_reason")), "blocked_by": blocked_by, "awaiting": awaiting,
            "unverified": None if unverified is None else {
                "entries": len(still_open),
                "owners": sorted({str(u["owner"]) for u in still_open if isinstance(u, dict) and u.get("owner")}),
                "not_restated": len(not_restated),
                "not_restated_due": sorted({str(u["due_stage"]) for u in not_restated})}}


# --- the block ------------------------------------------------------------------------------------------------------------

def build(out: Path, run_dir: Path | None, tools, *, engine_scripts=None, exporter=None) -> dict:
    """The fidelity block of one run folder. ``tools`` is the metrics.ToolLog that metrics.collect filled (None where the run has no
    stream); ``engine_scripts`` the scripts directory of the ShipLoop the run used, ``exporter`` the Run Review exporter, which together
    read the run's stage table. Every part fails open: an exception is the part's reason in ``unmeasured``."""
    out = Path(out)
    state = metrics.engine_state(run_dir)
    block = {"schema": SCHEMA, "tool_calls_seen": len(tools.sequence) if tools is not None else 0, "unmeasured": {}}
    gone = block["unmeasured"]

    def part(name: str, make, *args):
        try:
            block[name] = make(*args)
        except Unmeasured as why:
            block[name], gone[name] = None, str(why)
        except Exception as exc:  # noqa: BLE001 - any one part failing leaves the others
            block[name], gone[name] = None, f"{type(exc).__name__}: {' '.join(str(exc).split())[:300]}"

    declared = None
    try:
        declared = declared_checks(state, engine_scripts, exporter)
    except Unmeasured as why:
        gone["declared"] = str(why)
    except Exception as exc:  # noqa: BLE001 - an older or incompatible stage table
        gone["declared"] = f"{type(exc).__name__}: {' '.join(str(exc).split())[:300]}"
    part("evidence", evidence, run_dir, state, declared)
    part("validation", validation, run_dir)
    part("edits", edits, tools)
    part("refusals", refusals, tools, out, run_dir, state)
    part("end_state", end_state, state)
    if block["validation"]:
        if block["validation"]["tests_ran_unmeasured"]:
            gone["validation.counts"] = COUNTS_REASON
        if block["validation"]["unread"]:
            gone["validation.unread"] = UNREAD_REASON
        if block["validation"]["runs"] and block["validation"]["accepted_ran"] is None:
            gone["validation.accepted_ran"] = ("no verify row carries accepted_ran (an engine that does not write it, or no row had a floor), "
                                               "so the rows that ran at least their floor are not known")
        if disagreement := reader_disagreement(block["validation"], metrics.verifications(run_dir)):
            gone["validation.readers"] = disagreement
    if block["refusals"]:
        if block["refusals"]["repeated"] is None:
            gone["refusals.repeated"] = ("no refusal could be given a stage (no timeline.jsonl, or no readable acceptance stamps), so a "
                                         "repeat cannot be told")
        elif block["refusals"]["unstaged"] and block["refusals"]["count"] > 1:
            gone["refusals.stage"] = (f"{block['refusals']['unstaged']} of {block['refusals']['count']} refusals have no stage, so a repeat "
                                      "among them is not flagged")
    if block["evidence"] and block["evidence"]["unmapped_runs"]:
        gone["declared.runs"] = ("the stage table declares runs this reader does not know (" + ", ".join(block["evidence"]["unmapped_runs"])
                                 + "), so the stages that declare them are not judged")
    if block["end_state"] and block["end_state"]["unverified"] is None:
        gone["end_state.unverified"] = UNVERIFIED_REASON
    return portable(block, out)


def portable(value, out: Path):
    """``value`` with the run folder written ``<run>`` and the home folder ``~`` in every string, so a block names no machine. The run
    folder goes first (it is usually inside the home folder); both its given and resolved forms are replaced, and a /private prefix
    macOS adds to a temporary folder is read either way. A run folder given as a relative path names no machine and is left."""
    roots = []
    if Path(out).is_absolute():
        resolved = str(Path(out).resolve())
        roots = [str(out), resolved] + ([resolved[len("/private"):]] if resolved.startswith("/private/") else [])
    roots = sorted({r for r in roots if len(r) > 1}, key=len, reverse=True)
    home = str(Path.home())

    def clean(item):
        if isinstance(item, str):
            for root in roots:
                item = item.replace(root, "<run>")
            return item.replace(home, "~") if len(home) > 1 else item
        if isinstance(item, dict):
            return {key: clean(inner) for key, inner in item.items()}
        if isinstance(item, list):
            return [clean(inner) for inner in item]
        return item

    return clean(value)


def safe_build(out: Path, run_dir: Path | None, tools, **options) -> dict:
    """build, or an error block when it raises: a problem here is recorded and never changes a verdict or the exit code."""
    try:
        return build(out, run_dir, tools, **options)
    except Exception as exc:  # noqa: BLE001
        return {"schema": SCHEMA, "error": f"{type(exc).__name__}: {' '.join(str(exc).split())[:300]}"}


def lines(block: dict) -> list[str]:
    """At most five report lines, each saying what the figure is a count of and, where it is heuristic, that no hit is not proof.
    (Not worded "lower bound": the report's cost note uses that phrase and a test asserts its absence from a clean run's report.)"""
    if block.get("error"):
        return [f"skipped: {block['error']}"]
    gone = block.get("unmeasured") or {}
    result = []
    ev = block.get("evidence")
    if ev:
        c = ev["counts"]
        no_record = ev["declared_script_run_without_record"]
        records = ", ".join(f"{kind} {n}" for kind, n in ev["records"].items())
        result.append(f"evidence {len(ev['stages'])} accepted: script {c['script']}, loop {c['loop']}, file {c['file']}, "
                      f"note {c['note']}, sentence {c['sentence']}, skipped {c['skipped']}, unclassified {c['unclassified']} (records: {records}); declared "
                      f"script-run without a record: "
                      + (f"unmeasured ({gone.get('declared')})" if no_record is None else ", ".join(no_record) or "none"))
    else:
        result.append(f"evidence unmeasured: {gone.get('evidence')}")
    v = block.get("validation")
    if v:
        suites = v["by_suite"].values()
        counted = sum(suite["counted"] for suite in suites)
        zero = (f"zero-ran {sum(suite['zero_ran'] or 0 for suite in suites)} of {counted} counted" if counted
                else "zero-ran unmeasured (no row counted)")
        release = v["release_verify"]
        passed = {True: "true", False: "false", None: "unknown"}[release["passed"]] if release else None
        result.append(f"validation {v['records']} records / {v['runs']} runs / {v['distinct_commands']} commands: test counts "
                      f"unmeasured {v['tests_ran_unmeasured']}, {zero}, red {v['red']}"
                      + (f", accepted_ran at {len(v['accepted_ran']['stages'])} stages" if v["accepted_ran"] else "")
                      + (f"; release-verify record: {release['where']}, passed {passed}" if release else "")
                      + (f"; gates not exercised (a record that says skipped): {gates_phrase(v['gates_not_exercised'])}"
                         if v.get("gates_not_exercised") else ""))
    else:
        result.append(f"validation unmeasured: {gone.get('validation')}")
    e = block.get("edits")
    result.append(f"edits (heuristic, no hit is not proof): script-owned edits {len(e['script_owned'])}, name-pattern kills "
                  f"{len(e['name_kills'])}, model commit commands {len(e['model_commits'])}" if e
                  else f"edits unmeasured: {gone.get('edits')}")
    r = block.get("refusals")
    if r:
        repeat = next((i for i in r["items"] if i["repeat_of"] is not None), None)
        shown = "unmeasured" if r["repeated"] is None else r["repeated"]
        result.append(f"refusals (heuristic, no repeat flagged is not proof) {r['count']}, repeated {shown}"
                      + (f": \"{(repeat['line'] or '')[:100]}\"" if repeat else ""))
    else:
        result.append(f"refusals unmeasured: {gone.get('refusals')}")
    s = block.get("end_state")
    result.append(f"end state {s['status']}" + (f" at {s['unaccepted_stage']}" if s["unaccepted_stage"] else "")
                  + (f", blocked by {s['blocked_by']}" if s["blocked_by"]
                     else f", blocked awaiting {s['awaiting']['kind']}" if s["awaiting"] and s["awaiting"].get("kind") else "")
                  + (f", unverified {s['unverified']['entries']}" if s["unverified"] else "") if s
                  else f"end state unmeasured: {gone.get('end_state')}")
    return result
