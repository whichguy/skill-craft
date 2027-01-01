#!/usr/bin/env python3
"""Zero-dependency stdio MCP App server for Question Cards (Antigravity)."""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import tempfile
import time

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
RESOURCE_URI = "ui://question-cards/app.html"
RESOURCE_MIME = "text/html;profile=mcp-app"
RESOURCE_META = {
    "ui": {"prefersBorder": False},
    "com.google.antigravity/ui": {"scrollable": False},
}
ROUND_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
STANDBY_ROUND_ID = "qc-standby"
MAX_STATE_BYTES = 64000
MAX_REVIEW_SNAPSHOT_STR = 2000
MAX_LOCK_TOKEN_LEN = 64
REVIEW_KEYS = ("request", "findings", "afterReview", "perQuestion", "actualRoute", "reviewerRef")
CREATE_KEYS = ("brief", "questions", "comparisons", "showComparison")
SHORT_ANSWER_KEYS = ("shortAnswer", "evidence", "impact")
ACTUAL_ROUTES = ("forked", "independent", "same-chat", "subagent")
REVIEWER_REF_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def _load_render_core():
    path = HERE / "render.py"
    spec = importlib.util.spec_from_file_location("qc_render_core", str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load render core from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_app_html(cards_html: str, bridge_js: str) -> str:
    if re.search(r"</script|<!--", bridge_js, flags=re.I):
        raise RuntimeError("bridge JS contains unsafe </script or <!-- substring")
    # Substitute placeholders without altering cards.html's real closing </script> tags.
    values = {
        "__BINDING__": json.dumps(""),
        "__BRIEF__": "null",
        "__QUESTIONS__": "[]",
        "__REVIEW__": "null",
        "__COMPARISONS__": "[]",
        "__SHOW_COMPARISON__": "false",
        "__VERSION__": "0" * 64,
    }
    body = re.sub("|".join(re.escape(k) for k in values), lambda m: values[m.group(0)], cards_html)
    marker = "<script>"
    idx = body.find(marker)
    if idx == -1:
        raise RuntimeError("cards.html missing <script> tag")
    bridge_tag = f"<script>{bridge_js}</script>\n"
    body = body[:idx] + bridge_tag + body[idx:]
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1" />\n'
        "<style>:root{color-scheme:light dark}html,body{margin:0;padding:0}</style>\n"
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def _unescape_tree(x):
    if isinstance(x, dict):
        return {k: _unescape_tree(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_unescape_tree(y) for y in x]
    return html.unescape(x) if isinstance(x, str) else x


def _validate_round_id(round_id) -> bool:
    return isinstance(round_id, str) and bool(ROUND_ID_RE.fullmatch(round_id))


def _validate_token(token) -> bool:
    return isinstance(token, str) and 1 <= len(token) <= MAX_LOCK_TOKEN_LEN


def _compact_json_bytes(obj: dict) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _atomic_write_json(base: Path, target: Path, obj: dict, *, exclusive: bool = False) -> int:
    if target.is_symlink():
        raise ValueError("refusing symlink target")
    target.parent.resolve().relative_to(base)
    raw = _compact_json_bytes(obj)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.tmp.", dir=str(target.parent))
    try:
        os.chmod(tmp_name, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        if exclusive:
            try:
                os.link(tmp_name, target)
            except FileExistsError:
                raise ValueError(f"Round already exists: {target.stem}") from None
            os.unlink(tmp_name)
        else:
            os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return len(raw)


def _safe_read_json(base: Path, target: Path) -> dict | None:
    if target.is_symlink():
        raise ValueError("refusing non-regular or symlink file")
    if not target.exists():
        return None
    if not target.is_file():
        raise ValueError("refusing non-regular or symlink file")
    target.resolve().relative_to(base)
    return json.loads(target.read_text(encoding="utf-8"))


class QuestionCardsServer:
    def __init__(self, data_dir: Path, server_version: str = "1.0.0"):
        if data_dir.is_symlink():
            raise ValueError(f"data dir must not be a symlink: {data_dir}")
        self.base = data_dir.resolve()
        self.qc_dir = self.base / "question-cards"
        self.rounds_dir = self.qc_dir / "rounds"
        self.state_dir = self.qc_dir / "state"
        self.server_version = server_version
        self.render_core = _load_render_core()
        cards_path = SKILL_ROOT / "assets" / "cards.html"
        bridge_path = SKILL_ROOT / "assets" / "question-cards-ext-apps-bridge.min.js"
        self.app_html = _build_app_html(
            cards_path.read_text(encoding="utf-8"),
            bridge_path.read_text(encoding="utf-8"),
        )

    def _assert_no_symlink_dirs(self) -> None:
        for sub in (self.qc_dir, self.rounds_dir, self.state_dir):
            if sub.is_symlink():
                raise ValueError(f"storage subdir must not be a symlink: {sub}")

    def _ensure_dirs(self) -> None:
        self.base.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._assert_no_symlink_dirs()
        for sub in (self.qc_dir, self.rounds_dir, self.state_dir):
            sub.mkdir(mode=0o700, exist_ok=True)

    def _round_path(self, round_id: str) -> Path:
        return self.rounds_dir / f"{round_id}.json"

    def _state_path(self, round_id: str) -> Path:
        return self.state_dir / f"{round_id}.json"

    def _state_lock_path(self, round_id: str) -> Path:
        return self.state_dir / f"{round_id}.lock"

    @contextlib.contextmanager
    def _state_lock(self, round_id: str):
        self._ensure_dirs()
        lock_path = self._state_lock_path(round_id)
        lock_path.parent.resolve().relative_to(self.qc_dir)
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise ValueError("refusing non-regular lock file")
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def _mint_round_id(self) -> str:
        return "qc-" + secrets.token_hex(6)

    def _check_round_source(self, doc: dict) -> None:
        questions = doc.get("questions")
        schema_version = doc.get("schemaVersion", self.render_core.LEGACY_SCHEMA_VERSION)
        if doc.get("kind") == "short-answer" or (
            schema_version != self.render_core.CURRENT_SCHEMA_VERSION and not self.render_core.has_visual(questions)
        ):
            return
        brief = doc.get("brief")
        version = self.render_core.compute_version(json.dumps(questions), json.dumps(brief))
        if version != doc.get("version"):
            raise ValueError("Round source changed. Request a new round.")
        self.render_core.validate_visual_source(
            _unescape_tree(questions), _unescape_tree(brief), _unescape_tree(doc.get("comparisons")),
            schema_version,
        )

    def _standby_result(self) -> dict:
        brief = {
            "mode": "standard",
            "goal": "No active Question Cards round",
            "plan": "Pass an explicit roundId to reopen an existing round, or ask the agent to present decisions with Question Cards.",
        }
        escaped_brief = self.render_core.escape_tree(brief)
        version = self.render_core.compute_version("[]", json.dumps(escaped_brief))
        sc = {
            "roundId": STANDBY_ROUND_ID,
            "schemaVersion": self.render_core.CURRENT_SCHEMA_VERSION,
            "version": version,
            "brief": escaped_brief,
            "questions": [],
            "comparisons": [],
            "showComparison": False,
            "review": None,
            "binding": "",
        }
        return {
            "content": [{"type": "text", "text": "No active Question Cards round. Pass an explicit roundId to reopen a round."}],
            "structuredContent": sc,
        }

    def _handle_reopen(self, round_id: str) -> dict:
        if not _validate_round_id(round_id):
            raise ValueError("Invalid roundId format.")
        if round_id == STANDBY_ROUND_ID:
            return self._standby_result()
        self._assert_no_symlink_dirs()
        doc = _safe_read_json(self.qc_dir, self._round_path(round_id))
        if isinstance(doc, dict) and doc.get("kind") == "short-answer":
            if (
                doc.get("roundId") != round_id
                or not isinstance(doc.get("version"), str)
                or not isinstance(doc.get("shortAnswer"), str)
                or not isinstance(doc.get("evidence"), str)
                or not isinstance(doc.get("impact"), str)
            ):
                raise ValueError(f"Unknown or invalid roundId: {round_id}")
            sc = {
                k: doc[k]
                for k in (
                    "roundId", "kind", "shortAnswer", "evidence", "impact",
                    "version", "brief", "questions", "comparisons",
                    "showComparison", "review", "binding",
                )
            }
            sc["schemaVersion"] = doc.get("schemaVersion", self.render_core.CURRENT_SCHEMA_VERSION)
            return {
                "content": [{"type": "text", "text": f"Reopened Question Cards short-answer round {round_id} in the side pane."}],
                "structuredContent": sc,
            }
        if (
            not isinstance(doc, dict)
            or doc.get("roundId") != round_id
            or not isinstance(doc.get("questions"), list)
            or not isinstance(doc.get("version"), str)
        ):
            raise ValueError(f"Unknown or invalid roundId: {round_id}")
        self._check_round_source(doc)
        sc = {k: doc[k] for k in ("roundId", "version", "brief", "questions", "comparisons", "showComparison", "review", "binding")}
        sc["schemaVersion"] = doc.get("schemaVersion", self.render_core.LEGACY_SCHEMA_VERSION)
        return {
            "content": [{"type": "text", "text": f"Reopened Question Cards round {round_id} in the side pane."}],
            "structuredContent": sc,
        }

    def _validate_review_request(self, request: dict, orig_doc: dict) -> tuple[dict, list, list]:
        self._check_round_source(orig_doc)
        if not isinstance(request, dict):
            raise ValueError("Invalid review request")
        if request.get("round") != orig_doc.get("roundId"):
            raise ValueError("Round mismatch")
        if request.get("version") != orig_doc.get("version"):
            raise ValueError("Questions changed. Request a new review on the current card.")
        raw_questions = _unescape_tree(orig_doc["questions"])
        n = len(raw_questions)
        idx = request.get("index")
        answers = request.get("answers")
        if (
            type(idx) is not int
            or not (0 <= idx < n)
            or not isinstance(answers, list)
            or len(answers) != n
            or any(type(a) is not int or not (0 <= a < len(row[2])) for a, row in zip(answers, raw_questions))
            or request.get("scope") not in ("answer", "question", "round")
            or request.get("mode") not in ("forked", "independent")
        ):
            raise ValueError("Invalid review snapshot")
        custom = request.get("custom", [""] * n)
        if not isinstance(custom, list) or len(custom) != n or any(
            not isinstance(s, str) or len(s) > MAX_REVIEW_SNAPSHOT_STR for s in custom
        ):
            raise ValueError("Invalid custom answers")
        picked = request.get("picked", [False] * n)
        if not isinstance(picked, list) or len(picked) != n or any(type(v) is not bool for v in picked):
            raise ValueError("Invalid confirmation flags")
        resume = {k: request[k] for k in ("index", "answers", "scope", "mode")}
        if "docs" in request and type(request["docs"]) is not bool:
            raise ValueError("Invalid preview mode")
        if "deep" in request and type(request["deep"]) is not bool:
            raise ValueError("Invalid deep flag")
        if "resume" in request:
            state = request["resume"]
            flags = {"editing", "returnDone", "returnDeep", "expanded", "separate", "compare", "done"}
            if (
                not isinstance(state, dict)
                or set(state) != flags | {"revision", "returnTo"}
                or any(type(state[k]) is not bool for k in flags)
                or type(state["revision"]) is not int
                or state["revision"] < 1
                or type(state["returnTo"]) is not int
                or not (0 <= state["returnTo"] < n)
                or state["done"] != (request["scope"] == "round")
                or (state["done"] and state["editing"])
            ):
                raise ValueError("Invalid return position")
            resume["resume"] = state
            if "docs" in request:
                resume["docs"] = request["docs"]
        if "view" in request:
            view = request["view"]
            if (
                not isinstance(view, dict)
                or set(view) != {"preview", "drafts", "skipped", "docsOpen", "writing"}
                or any(type(view[k]) is not bool for k in ("writing", "docsOpen"))
                or any(not isinstance(view[k], list) or len(view[k]) != n for k in ("preview", "drafts", "skipped"))
                or any(type(v) is not bool for v in view["skipped"])
                or any(not isinstance(v, str) or len(v) > MAX_REVIEW_SNAPSHOT_STR for v in view["drafts"])
                or any(type(p) is not int or not (-1 <= p < len(row[2])) for p, row in zip(view["preview"], raw_questions))
                or (request["scope"] == "answer" and view["preview"][idx] == -1 and not view["drafts"][idx].strip())
            ):
                raise ValueError("Invalid preview state")
            resume["view"] = dict(view, drafts=[html.escape(d) for d in view["drafts"]])
        resume["picked"] = picked
        resume["deep"] = request.get("deep", False)
        if "custom" in request:
            resume["custom"] = [html.escape(s) for s in custom]
        return resume, raw_questions, _unescape_tree(orig_doc.get("comparisons") or [])

    def _semantic_origin_modified(self, request: dict, orig_state_pc: dict, raw_questions: list) -> bool:
        n = len(raw_questions)
        req_answers = request.get("answers")
        state_answers = orig_state_pc.get("answers")
        if (
            not isinstance(state_answers, list)
            or len(state_answers) != n
            or any(type(v) is not int for v in state_answers)
            or state_answers != req_answers
        ):
            return True
        req_picked = request.get("picked", [False] * n)
        state_picked = orig_state_pc.get("picked")
        if state_picked is None:
            state_picked = [False] * n
        if (
            not isinstance(state_picked, list)
            or len(state_picked) != n
            or any(type(v) is not bool for v in state_picked)
            or state_picked != req_picked
        ):
            return True
        req_custom = [s.strip() for s in request.get("custom", [""] * n)]
        raw_state_custom = orig_state_pc.get("custom")
        if (
            not isinstance(raw_state_custom, list)
            or len(raw_state_custom) != n
            or any(not isinstance(s, str) for s in raw_state_custom)
            or [s.strip() for s in raw_state_custom] != req_custom
        ):
            return True
        if request.get("scope") == "answer":
            req_view = request.get("view")
            state_view = orig_state_pc.get("view")
            idx = request.get("index")
            if (
                isinstance(req_view, dict)
                and isinstance(state_view, dict)
                and type(idx) is int
                and 0 <= idx < n
                and isinstance(req_view.get("preview"), list)
                and isinstance(state_view.get("preview"), list)
                and isinstance(req_view.get("drafts"), list)
                and isinstance(state_view.get("drafts"), list)
                and len(req_view["preview"]) == n
                and len(state_view["preview"]) == n
                and len(req_view["drafts"]) == n
                and len(state_view["drafts"]) == n
                and isinstance(req_view["drafts"][idx], str)
                and isinstance(state_view["drafts"][idx], str)
            ):
                if state_view["preview"][idx] != req_view["preview"][idx]:
                    return True
                if state_view["drafts"][idx].strip() != req_view["drafts"][idx].strip():
                    return True
        return False

    def _present_review_return(self, args: dict, *, surface: str = "inline") -> dict:
        if any(k in args for k in ("brief", "questions", "schemaVersion")):
            raise ValueError("Review return cannot be combined with brief, questions, or schemaVersion.")
        request = args.get("request")
        findings = args.get("findings")
        if not isinstance(request, dict) or not _validate_round_id(request.get("round")):
            raise ValueError("Invalid review request round ID")
        new_round_id = args.get("roundId")
        if new_round_id is not None:
            if not _validate_round_id(new_round_id):
                raise ValueError("Invalid roundId format.")
            if new_round_id == STANDBY_ROUND_ID:
                raise ValueError(f"Reserved roundId: {STANDBY_ROUND_ID}")
            if new_round_id == request["round"]:
                raise ValueError("Review return roundId must differ from the original roundId.")
        else:
            new_round_id = self._mint_round_id()
        self._assert_no_symlink_dirs()
        orig_doc = _safe_read_json(self.qc_dir, self._round_path(request["round"]))
        if not orig_doc:
            raise ValueError("Original round not found")
        if orig_doc.get("kind") == "short-answer":
            raise ValueError("Short-answer rounds do not support contrarian review.")
        if not (isinstance(findings, list) and len(findings) == 3 and self.render_core.strings(findings)):
            raise ValueError("Expected objection, alternative and assessment")
        resume, raw_questions, raw_comparisons = self._validate_review_request(request, orig_doc)
        if "actualRoute" in args and args["actualRoute"] is not None:
            if not isinstance(args["actualRoute"], str) or args["actualRoute"] not in ACTUAL_ROUTES:
                raise ValueError(f"Invalid actualRoute (expected one of: {', '.join(ACTUAL_ROUTES)})")
            resume["actualRoute"] = args["actualRoute"]
        if "reviewerRef" in args and args["reviewerRef"] is not None:
            if not isinstance(args["reviewerRef"], str) or not REVIEWER_REF_RE.fullmatch(args["reviewerRef"]):
                raise ValueError("Invalid reviewerRef format.")
            resume["reviewerRef"] = self.render_core.escape_tree(args["reviewerRef"])
        resume["originRoundId"] = request["round"]
        resume["originVersion"] = request["version"]
        with self._state_lock(request["round"]):
            state_path = self._state_path(request["round"])
            if state_path.exists() or state_path.is_symlink():
                try:
                    orig_state = _safe_read_json(self.qc_dir, state_path)
                except (ValueError, OSError, json.JSONDecodeError) as exc:
                    raise ValueError(f"Original round state is unreadable or invalid: {exc}") from exc
                if not isinstance(orig_state, dict) or not isinstance(orig_state.get("privateContent"), dict):
                    raise ValueError("Original round state is unreadable or invalid.")
                epc = orig_state["privateContent"]
                if epc.get("version") == orig_doc.get("version"):
                    if epc.get("locked") is True:
                        raise ValueError(
                            f"Original round {request['round']} was already submitted (locked). Present a fresh round instead."
                        )
                    if self._semantic_origin_modified(request, epc, raw_questions):
                        resume["originModified"] = True
                        if type(epc.get("revision")) is int:
                            resume["originStateRevision"] = epc["revision"]
        resume["findings"] = self.render_core.escape_tree(findings)
        notes = args.get("perQuestion")
        if notes is not None:
            if not (resume["scope"] == "round" and isinstance(notes, list) and len(notes) == len(raw_questions)
                    and self.render_core.strings(notes)):
                raise ValueError("Supply one note per question for a whole-round review")
            resume["perQuestion"] = self.render_core.escape_tree(notes)
        preferred = args.get("afterReview")
        if preferred is not None:
            if not (resume["scope"] != "round" and type(preferred) is int
                    and 0 <= preferred < len(raw_questions[resume["index"]][2])):
                raise ValueError("Invalid post-review recommendation")
            resume["afterReview"] = preferred
        raw_brief = _unescape_tree(orig_doc.get("brief"))
        if "showComparison" in args and args["showComparison"] is not None:
            if type(args["showComparison"]) is not bool:
                raise ValueError("Invalid showComparison flag.")
            show = args["showComparison"]
        else:
            show = bool(orig_doc.get("showComparison", False))
        comparisons_to_use = args["comparisons"] if ("comparisons" in args and args["comparisons"] is not None) else (
            raw_comparisons if raw_comparisons else None
        )
        orig_sv = orig_doc.get("schemaVersion", self.render_core.LEGACY_SCHEMA_VERSION)
        if type(orig_sv) is not int or orig_sv not in (
            self.render_core.LEGACY_SCHEMA_VERSION,
            self.render_core.CURRENT_SCHEMA_VERSION,
        ):
            orig_sv = self.render_core.LEGACY_SCHEMA_VERSION
        return self._store_and_return_round(
            new_round_id,
            raw_brief,
            raw_questions,
            comparisons_to_use,
            show,
            review=resume,
            schema_version=orig_sv,
            surface=surface,
        )

    def _store_and_return_round(
        self,
        round_id: str,
        raw_brief,
        raw_questions,
        raw_comparisons,
        show: bool,
        review=None,
        *,
        schema_version: int = 2,
        surface: str = "inline",
    ) -> dict:
        if round_id == STANDBY_ROUND_ID:
            raise ValueError(f"Reserved roundId: {STANDBY_ROUND_ID}")
        brief, questions, comparisons, show_flag = self.render_core.validate_payload(
            {
                "schemaVersion": schema_version,
                "brief": raw_brief,
                "questions": raw_questions,
                "comparisons": raw_comparisons,
                "showComparison": show,
            },
            default_schema_version=schema_version,
        )
        escaped_questions = self.render_core.escape_tree(questions)
        escaped_brief = self.render_core.escape_tree(brief)
        escaped_comparisons = [[n, self.render_core.escape_tree(t)] for n, t in comparisons] if comparisons else []
        encoded_questions = json.dumps(escaped_questions)
        encoded_brief = json.dumps(escaped_brief)
        version = self.render_core.compute_version(encoded_questions, encoded_brief)
        doc = {
            "roundId": round_id,
            "schemaVersion": schema_version,
            "version": version,
            "brief": escaped_brief,
            "questions": escaped_questions,
            "comparisons": escaped_comparisons,
            "showComparison": show_flag,
            "review": review,
            "binding": "",
            "createdAtNs": time.time_ns(),
            "savedAt": time.monotonic_ns(),
        }
        self._ensure_dirs()
        _atomic_write_json(self.qc_dir, self._round_path(round_id), doc, exclusive=True)
        sc = {k: doc[k] for k in ("roundId", "schemaVersion", "version", "brief", "questions", "comparisons", "showComparison", "review", "binding")}
        label = f"{len(questions)} decision" + ("" if len(questions) == 1 else "s")
        if surface == "pane":
            text = f"Presented Question Cards round {round_id} ({label}) in the side pane."
        else:
            text = (
                f"Presented Question Cards round {round_id} ({label}) inline. "
                "Do not add summaries, tables, or option lists below the card; end the turn with one short line pointing to the card above so it stays last in view."
            )
        return {
            "content": [{"type": "text", "text": text}],
            "structuredContent": sc,
        }

    def _store_and_return_short_answer(self, round_id: str, args: dict, *, surface: str = "inline") -> dict:
        if round_id == STANDBY_ROUND_ID:
            raise ValueError(f"Reserved roundId: {STANDBY_ROUND_ID}")
        if any(k in args for k in (*REVIEW_KEYS, *CREATE_KEYS, "schemaVersion")):
            raise ValueError("shortAnswer cannot be combined with decision round or review fields.")
        extra = set(args) - (set(SHORT_ANSWER_KEYS) | {"roundId"})
        if extra:
            raise ValueError(f"Unexpected shortAnswer fields: {', '.join(sorted(extra))}")
        fact = {k: args.get(k) for k in SHORT_ANSWER_KEYS}
        self.render_core.validate_fact(fact, legacy=False)
        escaped = self.render_core.escape_tree(fact)
        version = self.render_core.compute_version(
            json.dumps(escaped, sort_keys=True),
            "short-answer",
        )
        doc = {
            "roundId": round_id,
            "kind": "short-answer",
            "schemaVersion": self.render_core.CURRENT_SCHEMA_VERSION,
            "version": version,
            "shortAnswer": escaped["shortAnswer"],
            "evidence": escaped["evidence"],
            "impact": escaped["impact"],
            "brief": None,
            "questions": [],
            "comparisons": [],
            "showComparison": False,
            "review": None,
            "binding": "",
            "createdAtNs": time.time_ns(),
            "savedAt": time.monotonic_ns(),
        }
        self._ensure_dirs()
        _atomic_write_json(self.qc_dir, self._round_path(round_id), doc, exclusive=True)
        sc = {
            k: doc[k]
            for k in (
                "roundId", "kind", "schemaVersion", "version",
                "shortAnswer", "evidence", "impact",
                "brief", "questions", "comparisons",
                "showComparison", "review", "binding",
            )
        }
        if surface == "pane":
            text = f"Presented Question Cards short-answer round {round_id} in the side pane."
        else:
            text = (
                f"Presented Question Cards short-answer round {round_id} inline. "
                "Do not add summaries, tables, or option lists below the card; end the turn with one short line pointing to the card above so it stays last in view."
            )
        return {
            "content": [{"type": "text", "text": text}],
            "structuredContent": sc,
        }

    def _handle_present(self, args: dict, *, allow_empty: bool, surface: str = "inline") -> dict:
        if not isinstance(args, dict):
            return {"isError": True, "content": [{"type": "text", "text": "Arguments must be an object."}]}
        try:
            if any(k in args for k in SHORT_ANSWER_KEYS):
                if any(k in args for k in (*REVIEW_KEYS, *CREATE_KEYS, "schemaVersion")):
                    raise ValueError("shortAnswer cannot be combined with decision round or review fields.")
                round_id = args.get("roundId")
                if round_id is not None:
                    if not _validate_round_id(round_id):
                        raise ValueError("Invalid roundId format.")
                else:
                    round_id = self._mint_round_id()
                return self._store_and_return_short_answer(round_id, args, surface=surface)
            if any(k in args for k in REVIEW_KEYS):
                return self._present_review_return(args, surface=surface)
            if allow_empty and not args:
                return self._standby_result()
            if allow_empty and set(args) == {"roundId"}:
                return self._handle_reopen(args["roundId"])
            if allow_empty and "roundId" in args and not any(k in args for k in ("brief", "questions")):
                raise ValueError("Pass roundId alone to reopen an existing round, or include brief/questions to create a new round.")
            round_id = args.get("roundId")
            if round_id is not None:
                if not _validate_round_id(round_id):
                    raise ValueError("Invalid roundId format.")
            else:
                round_id = self._mint_round_id()
            schema_version = self.render_core.resolve_schema_version(
                args, default=self.render_core.CURRENT_SCHEMA_VERSION
            )
            return self._store_and_return_round(
                round_id,
                args.get("brief"),
                args.get("questions", []),
                args.get("comparisons"),
                args.get("showComparison") is True,
                schema_version=schema_version,
                surface=surface,
            )
        except (ValueError, KeyError, TypeError) as exc:
            return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}

    def _handle_save_state(self, args: dict) -> dict:
        round_id = args.get("roundId")
        state = args.get("state")
        unlock_from = args.get("unlockFromRevision")
        unlock_token = args.get("unlockToken")
        if unlock_from is not None and (type(unlock_from) is not int or unlock_from < 0):
            return {"isError": True, "content": [{"type": "text", "text": "Invalid unlockFromRevision."}]}
        if unlock_token is not None and not _validate_token(unlock_token):
            return {"isError": True, "content": [{"type": "text", "text": "Invalid unlockToken."}]}
        if not _validate_round_id(round_id) or not isinstance(state, dict):
            return {"isError": True, "content": [{"type": "text", "text": "Invalid roundId or state."}]}
        raw_ipc = state.get("privateContent")
        if not isinstance(raw_ipc, dict):
            return {"isError": True, "content": [{"type": "text", "text": "Invalid privateContent."}]}
        ipc = raw_ipc
        self._assert_no_symlink_dirs()
        round_doc = _safe_read_json(self.qc_dir, self._round_path(round_id))
        if not round_doc:
            return {"isError": True, "content": [{"type": "text", "text": f"Unknown roundId: {round_id}"}]}
        try:
            self._check_round_source(round_doc)
        except ValueError as exc:
            return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
        if ipc.get("version") != round_doc.get("version"):
            return {"isError": True, "content": [{"type": "text", "text": "State version mismatch."}]}
        incoming_locked = ipc.get("locked") is True
        if "lockToken" in ipc:
            if incoming_locked:
                if not _validate_token(ipc.get("lockToken")):
                    return {"isError": True, "content": [{"type": "text", "text": "Invalid lockToken."}]}
            else:
                ipc = dict(ipc)
                ipc.pop("lockToken", None)
                state = dict(state, privateContent=ipc)
        encoded = _compact_json_bytes(state)
        if len(encoded) > MAX_STATE_BYTES:
            return {"isError": True, "content": [{"type": "text", "text": "State exceeds 64 KB limit."}]}
        with self._state_lock(round_id):
            existing = _safe_read_json(self.qc_dir, self._state_path(round_id))
            if isinstance(existing, dict):
                raw_epc = existing.get("privateContent")
                epc = raw_epc if isinstance(raw_epc, dict) else {}
                if epc.get("version") == round_doc.get("version"):
                    existing_locked = epc.get("locked") is True
                    existing_rev = epc.get("revision") if type(epc.get("revision")) is int else -1
                    incoming_rev = ipc.get("revision") if type(ipc.get("revision")) is int else -1
                    existing_lock_token = epc.get("lockToken") if _validate_token(epc.get("lockToken")) else None
                    token_matches = (
                        (existing_lock_token is None and unlock_token is None)
                        or (existing_lock_token is not None and unlock_token == existing_lock_token)
                    )
                    unlock_allowed = (
                        unlock_from is not None
                        and existing_locked
                        and not incoming_locked
                        and existing_rev == unlock_from
                        and incoming_rev > existing_rev
                        and token_matches
                    )
                    if (existing_locked and (incoming_locked or not unlock_allowed)) or existing_rev >= incoming_rev:
                        return {
                            "content": [{"type": "text", "text": f"Rejected stale state write for {round_id}"}],
                            "structuredContent": {"ok": False, "stale": True, "state": existing},
                        }
            written = _atomic_write_json(self.qc_dir, self._state_path(round_id), state)
        return {
            "content": [{"type": "text", "text": f"Saved state for {round_id}"}],
            "structuredContent": {"ok": True, "roundId": round_id, "bytes": written},
        }

    def _handle_load_state(self, args: dict) -> dict:
        round_id = args.get("roundId")
        if not _validate_round_id(round_id):
            return {"isError": True, "content": [{"type": "text", "text": "Invalid roundId."}]}
        self._assert_no_symlink_dirs()
        try:
            round_doc = _safe_read_json(self.qc_dir, self._round_path(round_id))
            if round_doc:
                self._check_round_source(round_doc)
        except ValueError as exc:
            return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
        state = _safe_read_json(self.qc_dir, self._state_path(round_id))
        return {
            "content": [{"type": "text", "text": f"Loaded state for {round_id}" if state else f"No state for {round_id}"}],
            "structuredContent": {"found": state is not None, "state": state},
        }

    def _handle_reset_state(self, args: dict) -> dict:
        round_id = args.get("roundId")
        if not _validate_round_id(round_id):
            return {"isError": True, "content": [{"type": "text", "text": "Invalid roundId."}]}
        self._assert_no_symlink_dirs()
        with self._state_lock(round_id):
            target = self._state_path(round_id)
            if target.is_symlink():
                raise ValueError("refusing symlink state file")
            if target.exists():
                target.resolve().relative_to(self.qc_dir)
                target.unlink()
        return {
            "content": [{"type": "text", "text": f"Reset state for {round_id}"}],
            "structuredContent": {"ok": True, "roundId": round_id},
        }

    def tools(self) -> list[dict]:
        round_props = {
            "roundId": {
                "type": "string",
                "description": "Optional round ID (lowercase a-z, 0-9, -, _, max 64 chars). Immutable on create; pass alone to open_question_cards_pane to reopen, or pass a fresh roundId on review return.",
            },
            "schemaVersion": {
                "type": "integer",
                "enum": [1, 2],
                "description": "Round schema version (default 2: requires brief, comparisons for non-empty questions, and 4-field question rows with handling, basis, comparison, and weights; 1: legacy compatibility).",
            },
            "brief": {
                "type": "object",
                "description": "Round goal, plan, interview mode, optional glossary term/definition, and demo/autoSubmit flags.",
                "properties": {
                    "goal": {"type": "string"},
                    "plan": {"type": "string"},
                    "mode": {"type": "string", "enum": ["standard", "grill-me", "grill-with-docs"]},
                    "term": {"type": "string"},
                    "definition": {"type": "string"},
                    "demo": {"type": "boolean"},
                    "autoSubmit": {"type": "boolean"},
                },
                "required": ["goal", "plan"],
                "additionalProperties": False,
            },
            "questions": {
                "type": "array",
                "description": "Question rows: [topic, title, options, meta]. Supply 2-4 complete-path options (ABCD; normally 2-3, 4th when a distinct material path would otherwise disappear). Each option is 7 plain-text strings [name, tradeoff, pro, con, consequence, insight, reconsiderIf]. Under schemaVersion 2, meta requires handling ('decide'|'disclose'|'ask'), basis, comparison ({strength, priority, confidence, evidence, options}), and weights (integers summing to 100); optional source and destination. Optional visual: {id, revision, frames: [{option, alt, caption, src, sha256}]}. Visual rows require handling 'ask', explicit brief.autoSubmit false and either shared frames (option null) or complete zero-based option coverage. Use verified PNG/JPEG base64 data URIs, at most 512 KiB decoded for the round. Local paths and remote URLs are rejected.",
                "items": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 4,
                },
            },
            "comparisons": {
                "type": "array",
                "description": "One [altIndex, case] counterargument per question (required for non-empty questions under schemaVersion 2). Index options from zero. Use 1 through the last index, never 0 (the starting option).",
                "items": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 2,
                },
            },
            "showComparison": {"type": "boolean"},
            "shortAnswer": {
                "type": "string",
                "description": "Single owner-only factual question (answer only, no options or approval). Pair with evidence and impact; do not combine with brief, questions, schemaVersion, or review fields.",
            },
            "evidence": {
                "type": "string",
                "description": "Required with shortAnswer: what was already checked before interrupting the owner.",
            },
            "impact": {
                "type": "string",
                "description": "Required with shortAnswer: why this missing fact changes the next action.",
            },
            "request": {
                "type": "object",
                "description": "Frozen review snapshot copied from a card review request when returning review findings.",
                "properties": {
                    "round": {"type": "string"},
                    "version": {"type": "string"},
                    "index": {"type": "integer"},
                    "answers": {"type": "array", "items": {"type": "integer"}},
                    "picked": {"type": "array", "items": {"type": "boolean"}},
                    "custom": {"type": "array", "items": {"type": "string"}},
                    "mode": {"type": "string", "enum": ["forked", "independent"]},
                    "scope": {"type": "string", "enum": ["answer", "question", "round"]},
                    "docs": {"type": "boolean"},
                    "deep": {"type": "boolean"},
                    "compare": {"type": "boolean"},
                    "view": {
                        "type": "object",
                        "properties": {
                            "preview": {"type": "array", "items": {"type": "integer"}},
                            "drafts": {"type": "array", "items": {"type": "string"}},
                            "skipped": {"type": "array", "items": {"type": "boolean"}},
                            "docsOpen": {"type": "boolean"},
                            "writing": {"type": "boolean"},
                        },
                        "required": ["preview", "drafts", "skipped", "docsOpen", "writing"],
                        "additionalProperties": False,
                    },
                    "resume": {
                        "type": "object",
                        "properties": {
                            "revision": {"type": "integer"},
                            "editing": {"type": "boolean"},
                            "returnTo": {"type": "integer"},
                            "returnDone": {"type": "boolean"},
                            "returnDeep": {"type": "boolean"},
                            "expanded": {"type": "boolean"},
                            "separate": {"type": "boolean"},
                            "compare": {"type": "boolean"},
                            "done": {"type": "boolean"},
                        },
                        "required": [
                            "revision", "editing", "returnTo", "returnDone",
                            "returnDeep", "expanded", "separate", "compare", "done",
                        ],
                        "additionalProperties": False,
                    },
                },
                "required": ["round", "version", "index", "answers", "mode", "scope"],
                "additionalProperties": False,
            },
            "findings": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 3,
                "maxItems": 3,
                "description": "Three plain-text strings: [objection, alternative, assessment].",
            },
            "afterReview": {
                "type": "integer",
                "description": "Optional zero-based recommended option index after single-question/answer review.",
            },
            "perQuestion": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional per-question notes (one per question) for whole-round review returns.",
            },
            "actualRoute": {
                "type": "string",
                "enum": list(ACTUAL_ROUTES),
                "description": "Actual review execution route (forked, independent, same-chat, or subagent) when returning review findings.",
            },
            "reviewerRef": {
                "type": "string",
                "description": "Optional opaque reviewer conversation/task ID (letters, digits, ., _, :, -, max 128 chars) for provenance.",
            },
        }
        return [
            {
                "name": "present_question_cards",
                "description": (
                    "Present an interactive Question Cards round inline in chat (scrollable: false). "
                    "Pass brief/questions for decision rounds, {shortAnswer, evidence, impact} for a single owner-only factual question (no options or approval), "
                    "or request+findings (plus optional fresh roundId, actualRoute, reviewerRef, comparisons, afterReview, perQuestion) for review returns. "
                    "Emit any rich context, summaries, or tables BEFORE calling this tool as the final call of the turn, and end with one short line pointing to the card above."
                ),
                "inputSchema": {"type": "object", "properties": round_props, "additionalProperties": False},
                "_meta": {"ui": {"resourceUri": RESOURCE_URI}},
            },
            {
                "name": "open_question_cards_pane",
                "description": (
                    "Open Question Cards in the side pane (aux_pane). "
                    "Empty args show standby; pass roundId alone to reopen an existing round, brief/questions to create a new round, "
                    "{shortAnswer, evidence, impact} for a single owner-only factual question, or request+findings (with optional fresh roundId) to return a review."
                ),
                "inputSchema": {"type": "object", "properties": round_props, "additionalProperties": False},
                "_meta": {
                    "ui": {"resourceUri": RESOURCE_URI},
                    "com.google.antigravity/ui": {
                        "entrypoints": [
                            {
                                "type": "aux_pane",
                                "title": "Question Cards",
                                "hideFloatingComposer": True,
                            }
                        ]
                    },
                },
            },
            {
                "name": "save_card_state",
                "description": "App-only: persist unescaped Question Cards state atomically.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "roundId": {"type": "string"},
                        "state": {"type": "object"},
                        "unlockFromRevision": {"type": "integer"},
                        "unlockToken": {"type": "string"},
                    },
                    "required": ["roundId", "state"],
                    "additionalProperties": False,
                },
                "_meta": {"ui": {"visibility": ["app"]}},
            },
            {
                "name": "load_card_state",
                "description": "App-only: load persisted Question Cards state.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"roundId": {"type": "string"}},
                    "required": ["roundId"],
                    "additionalProperties": False,
                },
                "_meta": {"ui": {"visibility": ["app"]}},
            },
            {
                "name": "reset_card_state",
                "description": "App-only: delete persisted Question Cards state.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"roundId": {"type": "string"}},
                    "required": ["roundId"],
                    "additionalProperties": False,
                },
                "_meta": {"ui": {"visibility": ["app"]}},
            },
        ]

    def dispatch(self, msg: dict) -> dict | None:
        if not isinstance(msg, dict):
            return None
        if "id" not in msg or msg["id"] is None:
            return None
        req_id = msg["id"]
        method = msg.get("method")
        params = msg.get("params") or {}
        try:
            if method == "initialize":
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": params.get("protocolVersion") or "2025-11-25",
                        "capabilities": {"tools": {}, "resources": {}},
                        "serverInfo": {"name": "question-cards", "version": self.server_version},
                    },
                }
            if method == "ping":
                return {"jsonrpc": "2.0", "id": req_id, "result": {}}
            if method == "resources/list":
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "resources": [
                            {
                                "uri": RESOURCE_URI,
                                "name": "Question Cards UI",
                                "mimeType": RESOURCE_MIME,
                                "_meta": RESOURCE_META,
                            }
                        ]
                    },
                }
            if method == "resources/templates/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"resourceTemplates": []}}
            if method == "resources/read":
                if params.get("uri") != RESOURCE_URI:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32002, "message": f"Resource not found: {params.get('uri')}"},
                    }
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": RESOURCE_URI,
                                "mimeType": RESOURCE_MIME,
                                "text": self.app_html,
                                "_meta": RESOURCE_META,
                            }
                        ]
                    },
                }
            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self.tools()}}
            if method == "tools/call":
                name = params.get("name")
                args = params.get("arguments")
                if args is None:
                    args = {}
                if not isinstance(args, dict):
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"isError": True, "content": [{"type": "text", "text": "Arguments must be an object."}]},
                    }
                if name == "present_question_cards":
                    res = self._handle_present(args, allow_empty=False, surface="inline")
                elif name == "open_question_cards_pane":
                    res = self._handle_present(args, allow_empty=True, surface="pane")
                elif name == "save_card_state":
                    res = self._handle_save_state(args)
                elif name == "load_card_state":
                    res = self._handle_load_state(args)
                elif name == "reset_card_state":
                    res = self._handle_reset_state(args)
                else:
                    res = {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}
                return {"jsonrpc": "2.0", "id": req_id, "result": res}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        except (ValueError, OSError, KeyError, TypeError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]},
            }
        except Exception as exc:  # pragma: no cover
            sys.stderr.write(f"[question-cards-mcp] internal error in {method}: {exc}\n")
            sys.stderr.flush()
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    default_data_dir = Path.home() / ".gemini" / "antigravity" / "plugin_data" / "skill-craft"
    parser.add_argument("--data-dir", type=str, default="")
    args = parser.parse_args()
    raw_dir = args.data_dir.strip()
    data_dir = default_data_dir if (not raw_dir or raw_dir == "${PLUGIN_DATA}") else Path(raw_dir)
    server = QuestionCardsServer(data_dir)
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            msg = json.loads(text)
        except ValueError as exc:
            sys.stderr.write(f"[question-cards-mcp] invalid JSON: {exc}\n")
            sys.stderr.flush()
            continue
        resp = server.dispatch(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
