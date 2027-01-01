#!/usr/bin/env python3
"""Hermetic test suite for antigravity-skill-refresh-hook.py and antigravity-refresh-gate.py.

Run with:
    python3 -IS -B test/antigravity-skill-refresh.test.py
Pass `--bench` to include the opt-in real-transcript timing benchmark.
"""

from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock
import urllib.error
import zipfile

sys.dont_write_bytecode = True

PY = sys.executable
REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK = str(REPO_ROOT / "scripts" / "antigravity-skill-refresh-hook.py")
GATE = str(REPO_ROOT / "scripts" / "antigravity-refresh-gate.py")


def load_module(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_env(root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["SKILL_REFRESH_PLUGINS_DIR"] = str(root / "plugins")
    env["SKILL_REFRESH_LEDGER_PATH"] = str(root / "sidecar" / "skill-versions.json")
    env["SKILL_REFRESH_LOCK_PATH"] = str(root / "sidecar" / ".refresh.lock")
    env["SKILL_REFRESH_LEDGER_LOCK_PATH"] = str(root / "sidecar" / ".skill-versions.lock")
    env["SKILL_REFRESH_FALLBACK_STATE_DIR"] = str(root / "fallback")
    env["SKILL_REFRESH_STATUS_PATH"] = str(root / "sidecar" / "last-status.json")
    env["SKILL_REFRESH_BRAIN_DIR"] = str(root / "brain")
    return env


def write_skill(
    root: Path,
    plugin: str,
    leaf: str,
    version: str | None,
    body: str = "body\n",
    *,
    name: str | None = None,
    mtime: float | None = None,
    plugin_mtime: float | None = None,
) -> Path:
    sdir = root / "plugins" / plugin / "skills" / leaf
    sdir.mkdir(parents=True, exist_ok=True)
    fm_name = leaf if name is None else name
    lines = ["---", f"name: {fm_name}"]
    if version is not None:
        lines.append(f"version: {version}")
    lines.append("description: test skill")
    lines.append("---")
    text = "\n".join(lines) + "\n" + body
    sf = sdir / "SKILL.md"
    sf.write_text(text, encoding="utf-8")
    if mtime is not None:
        os.utime(sf, (mtime, mtime))
    pj = root / "plugins" / plugin / ".antigravity-plugin" / "plugin.json"
    pj.parent.mkdir(parents=True, exist_ok=True)
    if not pj.exists():
        pj.write_text(json.dumps({"name": plugin, "version": "1.0.0"}) + "\n", encoding="utf-8")
    if plugin_mtime is not None:
        os.utime(pj, (plugin_mtime, plugin_mtime))
    return sf


def run_hook(env: dict[str, str], payload: dict | bytes) -> dict:
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
    done = subprocess.run([PY, "-IS", "-B", HOOK], input=raw, capture_output=True, env=env, timeout=10, check=False)
    assert done.returncode == 0, f"hook exit {done.returncode}: {done.stderr!r}"
    return json.loads(done.stdout.decode("utf-8"))


def run_cli(env: dict[str, str], *flags: str) -> tuple[int, str, str]:
    done = subprocess.run([PY, "-IS", "-B", HOOK, *flags], capture_output=True, text=True, env=env, timeout=10, check=False)
    return done.returncode, done.stdout, done.stderr


def run_reconcile(env: dict[str, str], *flags: str) -> tuple[int, dict]:
    rc, out, err = run_cli(env, "--reconcile", *flags)
    assert out.strip(), f"empty reconcile output (rc={rc}, err={err})"
    return rc, json.loads(out)


def mk_read_pair(
    step_idx: int,
    path: str,
    name: str,
    version: str | None,
    ts: str,
    *,
    start_line: object = None,
    byte_offset: object = None,
    end_line: object = None,
    header_override: str | None = None,
    body: str = "",
) -> list[dict]:
    args: dict = {"Path": json.dumps(path)}
    if start_line is not None:
        args["StartLine"] = start_line
    if byte_offset is not None:
        args["ByteOffset"] = byte_offset
    if end_line is not None:
        args["EndLine"] = end_line
    pr = {
        "step_index": step_idx,
        "type": "PLANNER_RESPONSE",
        "created_at": ts,
        "tool_calls": [{"name": "read_file", "args": args}],
    }
    fm_lines = ["---", f"name: {name}"]
    if version is not None:
        fm_lines.append(f"version: {version}")
    fm_lines.append("---")
    hdr = header_override or f"Created At: {ts}\nCompleted At: {ts}\nShowing lines 1-10 of 10\n"
    gen = {
        "step_index": step_idx + 1,
        "type": "GENERIC",
        "created_at": ts,
        "content": hdr + "\n".join(fm_lines) + "\n" + body,
    }
    return [pr, gen]


def write_jsonl(path: Path, objs: list[dict], *, trailing_nl: bool = True, append: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "ab" if append else "wb"
    data = b"\n".join(json.dumps(o).encode("utf-8") for o in objs)
    if trailing_nl:
        data += b"\n"
    with open(path, mode) as fh:
        fh.write(data)


def make_plugin_zip(zip_path: Path, plugin_name: str, version: str, extra_files: dict[str, tuple[bytes, int]] | None = None) -> str:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
        di = zipfile.ZipInfo(".antigravity-plugin/")
        di.external_attr = (stat.S_IFDIR | 0o755) << 16
        zf.writestr(di, b"")
        mi = zipfile.ZipInfo(".antigravity-plugin/plugin.json")
        mi.external_attr = (stat.S_IFREG | 0o644) << 16
        zf.writestr(mi, json.dumps({"name": plugin_name, "version": version}).encode("utf-8"))
        if extra_files:
            for rel, (content, mode) in extra_files.items():
                zi = zipfile.ZipInfo(rel)
                zi.external_attr = mode << 16
                zf.writestr(zi, content)
    return hashlib.sha256(zip_path.read_bytes()).hexdigest()


def test_cold_start_and_bounded_two_notice_pilot() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        p_shape = write_skill(root, "skill-craft", "shape-and-ship", "0.4.1", mtime=1700000100)
        p_cards = write_skill(root, "skill-craft", "question-cards", "0.5.2", mtime=1700000100)
        rc, rec = run_reconcile(env, "--force")
        assert rc == 0 and rec["skill_count"] == 2
        art = root / "art"
        art.mkdir()
        tp = root / "transcript.jsonl"
        write_jsonl(
            tp,
            mk_read_pair(1, str(p_shape), "shape-and-ship", "0.3.2", "2023-11-14T22:13:20Z")
            + mk_read_pair(3, str(p_cards), "question-cards", "0.5.2", "2023-11-14T22:13:21Z"),
        )
        # Notice #1 mid-turn (invocationNum=1)
        out = run_hook(env, {"conversationId": "c1", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 1, "cwd": str(root)})
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "skill-craft/shape-and-ship (0.3.2 -> 0.4.1)" in msg
        assert "question-cards" not in msg
        assert out["terminationBehavior"] == ""
        sp = art / "scratch" / ".skill_refresh_state.json"
        assert stat.S_IMODE(sp.stat().st_mode) == 0o600
        assert stat.S_IMODE(Path(env["SKILL_REFRESH_LEDGER_PATH"]).stat().st_mode) == 0o600
        st1 = json.loads(sp.read_text(encoding="utf-8"))
        assert st1["schema_version"] == 2
        assert st1["notice_state"]["skill-craft/shape-and-ship"]["count"] == 1
        assert st1["notice_state"]["skill-craft/shape-and-ship"]["first_notice_mid_turn"] is True

        # Still mid-turn -> silent
        assert run_hook(env, {"conversationId": "c1", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 2, "cwd": str(root)}) == {}
        # /compact on invocationNum=0 must NOT consume follow-up
        assert run_hook(env, {"conversationId": "c1", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "lastUserInput": "/compact", "cwd": str(root)}) == {}
        # Next fresh turn (invocationNum=0) -> Notice #2 (final reminder)
        out2 = run_hook(env, {"conversationId": "c1", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "lastUserInput": "continue", "cwd": str(root)})
        msg2 = out2["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "final reminder" in msg2 and "[follow-up]" in msg2
        # Third turn -> capped silent forever for same sha256
        assert run_hook(env, {"conversationId": "c1", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "lastUserInput": "again", "cwd": str(root)}) == {}
        st2 = json.loads(sp.read_text(encoding="utf-8"))
        assert st2["notice_state"]["skill-craft/shape-and-ship"]["count"] == 2

        # Re-read AFTER Notice #2 clears notice_state and promotes to verified_sha256
        write_jsonl(tp, mk_read_pair(5, str(p_shape), "shape-and-ship", "0.4.1", "2023-11-14T22:16:40Z"), append=True)
        assert run_hook(env, {"conversationId": "c1", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 1, "cwd": str(root)}) == {}
        st3 = json.loads(sp.read_text(encoding="utf-8"))
        assert "skill-craft/shape-and-ship" not in st3["notice_state"]
        assert "skill-craft/shape-and-ship" in st3["verified_sha256"]

        # Turn-0 Notice #1 never retries (capped at 1)
        art_t0 = root / "art_t0"
        art_t0.mkdir()
        out_t0 = run_hook(env, {"conversationId": "t0", "transcriptPath": str(tp), "artifactDirectoryPath": str(art_t0), "invocationNum": 0, "cwd": str(root)})
        # Advance version to trigger stale read on t0
        write_skill(root, "skill-craft", "shape-and-ship", "0.4.2", mtime=1700000200, plugin_mtime=1700000200)
        out_t0b = run_hook(env, {"conversationId": "t0", "transcriptPath": str(tp), "artifactDirectoryPath": str(art_t0), "invocationNum": 0, "cwd": str(root)})
        assert out_t0 == {}
        assert "0.4.1 -> 0.4.2" in out_t0b["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert run_hook(env, {"conversationId": "t0", "transcriptPath": str(tp), "artifactDirectoryPath": str(art_t0), "invocationNum": 0, "cwd": str(root)}) == {}

        # Fresh re-read with observation-delay skew suppresses cleanly
        write_jsonl(tp, mk_read_pair(7, str(p_shape), "shape-and-ship", "0.4.2", "2023-11-14T22:16:40Z"), append=True)
        assert run_hook(env, {"conversationId": "t0", "transcriptPath": str(tp), "artifactDirectoryPath": str(art_t0), "invocationNum": 1, "cwd": str(root)}) == {}


def test_v1_to_v2_migration_and_busy_pending_committed() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        now_s = int(time.time())
        p_case4 = write_skill(root, "skill-craft", "case4", "0.1.2", mtime=now_s - 50, plugin_mtime=now_s - 50)
        p_stale = write_skill(root, "skill-craft", "stale", "0.2.0", mtime=now_s - 10, plugin_mtime=now_s - 10)
        run_reconcile(env, "--force")
        ledger = json.loads(Path(env["SKILL_REFRESH_LEDGER_PATH"]).read_text(encoding="utf-8"))
        assert ledger["schema_version"] == 1
        sha_case4 = ledger["skills"]["skill-craft/case4"]["sha256"]
        sha_stale = ledger["skills"]["skill-craft/stale"]["sha256"]

        art = root / "art"
        (art / "scratch").mkdir(parents=True)
        tp = root / "t.jsonl"
        # Read case4 BEFORE file mtime (simulates live Case 4 initial seed) and stale at 0.1.0
        write_jsonl(
            tp,
            mk_read_pair(1, str(p_case4), "case4", "0.1.2", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 200)))
            + mk_read_pair(3, str(p_stale), "stale", "0.1.0", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 200))),
        )
        # Seed legacy v1 state file
        v1_state = {
            "transcript_inode": None,
            "transcript_offset": 0,
            "pending_plugin_reads": {},
            "pending_positional": [],
            "read_skills": {},
            "notified_sha256": {
                "skill-craft/case4": sha_case4,
                "skill-craft/stale": sha_stale,
            },
        }
        sp = art / "scratch" / ".skill_refresh_state.json"
        sp.write_text(json.dumps(v1_state), encoding="utf-8")

        # While .refresh.lock is held and plugin.json drift exists (same bytes for case4!), Step A MUST preserve schema_version=1 & notified_sha256!
        write_skill(root, "skill-craft", "case4", "0.1.2", mtime=now_s - 50, plugin_mtime=now_s - 5)
        lock_path = Path(env["SKILL_REFRESH_LOCK_PATH"])
        with open(lock_path, "a+") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            assert run_hook(env, {"conversationId": "mig", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "cwd": str(root)}) == {}
            mid_st = json.loads(sp.read_text(encoding="utf-8"))
            assert mid_st["schema_version"] == 1
            assert mid_st["notified_sha256"]["skill-craft/stale"] == sha_stale
            # Incremental versioned-bump read while still busy -> persisted in pending_committed across a second busy turn
            t_bump = now_s - 2
            write_skill(root, "skill-craft", "stale", "0.2.1", body="newbody\n", mtime=t_bump, plugin_mtime=t_bump)
            ts_bump = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t_bump))
            write_jsonl(tp, mk_read_pair(5, str(p_stale), "stale", "0.2.1", ts_bump), append=True)
            assert run_hook(env, {"conversationId": "mig", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 1, "cwd": str(root)}) == {}
            assert "skill-craft/stale" in json.loads(sp.read_text(encoding="utf-8"))["pending_committed"]
            # Second busy turn with non-skill transcript advance must UNION (not clear) pending_committed!
            write_jsonl(tp, [{"step_index": 7, "type": "USER_INPUT", "content": "note"}], append=True)
            assert run_hook(env, {"conversationId": "mig", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 1, "cwd": str(root)}) == {}
            assert "skill-craft/stale" in json.loads(sp.read_text(encoding="utf-8"))["pending_committed"]

        # Release lock: stale was freshly read in same second as versioned bump (pending_committed), case4 stays quiet (Case 4)!
        assert run_hook(env, {"conversationId": "mig", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "cwd": str(root)}) == {}
        final_st = json.loads(sp.read_text(encoding="utf-8"))
        assert final_st["schema_version"] == 2
        assert "notified_sha256" not in final_st
        assert final_st["pending_committed"] == []
        assert "skill-craft/case4" in final_st["verified_sha256"]
        assert "skill-craft/stale" in final_st["verified_sha256"]

        # Astra #5: exact same-second same-version tie (read_at == changed_at) during busy MUST remain conservatively stale!
        t_tie = now_s
        ts_tie = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t_tie))
        with open(lock_path, "a+") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            write_skill(root, "skill-craft", "stale", "0.2.1", body="same-ver-tie-body\n", mtime=t_tie, plugin_mtime=t_tie)
            write_jsonl(tp, mk_read_pair(9, str(p_stale), "stale", "0.2.1", ts_tie), append=True)
            assert run_hook(env, {"conversationId": "mig", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 1, "cwd": str(root)}) == {}
            assert "skill-craft/stale" in json.loads(sp.read_text(encoding="utf-8"))["pending_committed"]
        out_tie = run_hook(env, {"conversationId": "mig", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "cwd": str(root)})
        tie_msg = out_tie.get("injectSteps", [{}])[0].get("systemMessage", {}).get("systemMessage", "")
        assert "0.2.1 (content updated)" in tie_msg, f"expected conservative stale notice on same-version tie, got {out_tie!r}"
        tie_ledger = json.loads(Path(env["SKILL_REFRESH_LEDGER_PATH"]).read_text(encoding="utf-8"))
        new_tie_sha = tie_ledger["skills"]["skill-craft/stale"]["sha256"]
        tie_st = json.loads(sp.read_text(encoding="utf-8"))
        assert tie_st["verified_sha256"].get("skill-craft/stale") != new_tie_sha

        # Separate v1 stale session gets 1 legacy_unknown_delivery follow-up on invocationNum==0, and case4 stays quiet
        art2 = root / "art2"
        (art2 / "scratch").mkdir(parents=True)
        tp2 = root / "t2.jsonl"
        write_jsonl(
            tp2,
            mk_read_pair(1, str(p_case4), "case4", "0.1.2", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 200)))
            + mk_read_pair(3, str(p_stale), "stale", "0.1.0", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 200))),
        )
        ledger2 = json.loads(Path(env["SKILL_REFRESH_LEDGER_PATH"]).read_text(encoding="utf-8"))
        sp2 = art2 / "scratch" / ".skill_refresh_state.json"
        sp2.write_text(json.dumps({
            "read_skills": {},
            "notified_sha256": {
                "skill-craft/case4": ledger2["skills"]["skill-craft/case4"]["sha256"],
                "skill-craft/stale": ledger2["skills"]["skill-craft/stale"]["sha256"],
            },
        }), encoding="utf-8")
        out_leg = run_hook(env, {"conversationId": "leg", "transcriptPath": str(tp2), "artifactDirectoryPath": str(art2), "invocationNum": 0, "cwd": str(root)})
        msg = out_leg["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "skill-craft/stale" in msg and "follow-up" in msg
        assert "case4" not in msg
        # Next turn capped silent
        assert run_hook(env, {"conversationId": "leg", "transcriptPath": str(tp2), "artifactDirectoryPath": str(art2), "invocationNum": 0, "cwd": str(root)}) == {}


def test_start_line_byte_offset_and_failed_reads() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        p1 = write_skill(root, "skill-craft", "s1", "1.1.0", mtime=1700000100)
        p2 = write_skill(root, "skill-craft", "s2", "1.1.0", mtime=1700000100)
        p3 = write_skill(root, "skill-craft", "s3", "1.1.0", mtime=1700000100)
        p4 = write_skill(root, "skill-craft", "s4", "1.1.0", mtime=1700000100)
        run_reconcile(env, "--force")
        art = root / "art"
        art.mkdir()
        tp = root / "transcript.jsonl"
        write_jsonl(
            tp,
            mk_read_pair(1, str(p1), "s1", "1.0.0", "2023-11-14T22:13:20Z", start_line="1")
            + mk_read_pair(3, str(p2), "s2", "1.0.0", "2023-11-14T22:13:20Z", start_line="50")
            + mk_read_pair(5, str(p3), "s3", "1.0.0", "2023-11-14T22:13:20Z", start_line="1", byte_offset="46080")
            + mk_read_pair(7, str(p4), "s4", "1.0.0", "2023-11-14T22:13:20Z", header_override="Command exited with code 0\n"),
        )
        out = run_hook(env, {"conversationId": "c2", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "cwd": str(root)})
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "skill-craft/s1" in msg
        for excluded in ("s2", "s3", "s4"):
            assert f"skill-craft/{excluded}" not in msg, f"unexpected {excluded} in {msg!r}"


def test_h2_relative_path_and_parallel_step_index_pairing() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        p = write_skill(root, "skill-craft", "compare-prompts", "0.1.4", mtime=1700000100)
        repo_skill = root / "repo" / "plugins" / "skill-craft" / "skills" / "compare-prompts" / "SKILL.md"
        repo_skill.parent.mkdir(parents=True, exist_ok=True)
        repo_skill.write_text("---\nname: compare-prompts\nversion: 0.9.9\n---\n", encoding="utf-8")
        run_reconcile(env, "--force")
        art = root / "art"
        art.mkdir()
        tp = root / "transcript.jsonl"
        objs = [
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "created_at": "2023-11-14T22:13:20Z",
                "tool_calls": [{"name": "read_file", "args": {"Path": json.dumps("plugins/skill-craft/skills/compare-prompts/SKILL.md")}}],
            },
            {
                "step_index": 2,
                "type": "GENERIC",
                "created_at": "2023-11-14T22:13:20Z",
                "content": "Created At: x\nCompleted At: x\nShowing lines 1-5 of 5\n---\nname: compare-prompts\nversion: 0.9.9\n---\n",
            },
            {
                "step_index": 10,
                "type": "PLANNER_RESPONSE",
                "created_at": "2023-11-14T22:13:25Z",
                "tool_calls": [
                    {"name": "read_file", "args": {"Path": json.dumps(str(repo_skill))}},
                    {"name": "read_file", "args": {"Path": json.dumps(str(p))}},
                ],
            },
            {
                "step_index": 11,
                "type": "GENERIC",
                "created_at": "2023-11-14T22:13:25Z",
                "content": "Created At: x\nCompleted At: x\nShowing lines 1-5 of 5\n---\nname: compare-prompts\nversion: 0.9.9\n---\n",
            },
            {
                "step_index": 12,
                "type": "GENERIC",
                "created_at": "2023-11-14T22:13:25Z",
                "content": "Created At: x\nCompleted At: x\nShowing lines 1-5 of 5\n---\nname: compare-prompts\nversion: 0.1.4\n---\n",
            },
        ]
        write_jsonl(tp, objs)
        assert run_hook(env, {"conversationId": "h2", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "cwd": str(root / "repo")}) == {}
        state = json.loads((art / "scratch" / ".skill_refresh_state.json").read_text(encoding="utf-8"))
        assert state["read_skills"]["skill-craft/compare-prompts"]["read_version"] == "0.1.4"


def test_user_input_clears_pending_positional_and_fallback_lock_determinism() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        p = write_skill(root, "skill-craft", "pos", "0.2.0", mtime=1700000100)
        run_reconcile(env, "--force")
        tp = root / "transcript.jsonl"
        write_jsonl(
            tp,
            [
                {"type": "PLANNER_RESPONSE", "created_at": "2023-11-14T22:13:20Z", "tool_calls": [{"name": "read_file", "args": {"Path": json.dumps(str(p))}}]},
                {"type": "USER_INPUT", "content": "interrupt"},
                {"type": "GENERIC", "created_at": "2023-11-14T22:13:21Z", "content": "Created At: x\nCompleted At: x\nShowing lines 1-5 of 5\n---\nname: pos\nversion: 0.1.0\n---\n"},
            ],
        )
        assert run_hook(env, {"conversationId": "../evil/id", "transcriptPath": str(tp), "invocationNum": 0, "cwd": str(root)}) == {}
        fb = Path(env["SKILL_REFRESH_FALLBACK_STATE_DIR"])
        assert stat.S_IMODE(fb.stat().st_mode) == 0o700
        assert stat.S_IMODE((fb / ".locks").stat().st_mode) == 0o700
        files = list(fb.glob("*.json"))
        assert len(files) == 1 and len(files[0].stem) == 64
        # Verify deterministic lock slot mapping across imports
        mod = load_module("sr_mod_det", HOOK)
        expected_slot = hashlib.sha256(files[0].stem.encode("utf-8")).digest()[0] % 16
        assert (fb / ".locks" / f"slot-{expected_slot:02d}.lock").is_file()
        assert mod.safe_conv_id("../evil/id") == files[0].stem


def test_dynamic_tracked_plugins_and_0skill_ignored() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        write_skill(root, "skill-craft", "a", "1.0.0")
        write_skill(root, "extra-skills", "b", "2.0.0")
        # 0-skill MCP plugin dir MUST be ignored cleanly
        mcp_dir = root / "plugins" / "question-cards-ui" / ".antigravity-plugin"
        mcp_dir.mkdir(parents=True)
        (mcp_dir / "plugin.json").write_text(json.dumps({"name": "question-cards-ui", "version": "1.0.0"}))
        # Unrelated plugin NOT in status/plugins MUST be ignored
        write_skill(root, "unrelated-plugin", "c", "9.9.9")

        status_path = Path(env["SKILL_REFRESH_STATUS_PATH"])
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_path.write_text(json.dumps({
            "status": "noop",
            "adopted_plugins": ["skill-craft", "question-cards-ui"],
            "available_unadopted": [{"name": "extra-skills", "version": "2.0.0"}],
        }), encoding="utf-8")
        rc, rec = run_reconcile(env, "--force")
        assert rc == 0
        assert sorted(rec["skills"].keys()) == ["extra-skills/b", "skill-craft/a"]
        ledger = json.loads(Path(env["SKILL_REFRESH_LEDGER_PATH"]).read_text(encoding="utf-8"))
        assert "question-cards-ui" not in ledger["plugin_mtimes"]
        assert "unrelated-plugin" not in ledger["plugin_mtimes"]


def test_m2_edge_cases_formats_yaml_and_cli_guards() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        now_s = int(time.time())

        # Line-numbered (1: ---), duplicated Created/Completed headers, EndLine=20 peek vs EndLine=250 load, quoted #, null
        p_num = write_skill(root, "skill-craft", "numbered", "0.2.0", mtime=now_s - 10)
        p_dup = write_skill(root, "skill-craft", "duphdr", "0.2.0", mtime=now_s - 10)
        p_peek = write_skill(root, "skill-craft", "peek", "0.2.0", mtime=now_s - 10)
        p_bnd = write_skill(root, "skill-craft", "bounded", "0.2.0", mtime=now_s - 10)
        p_cmp = write_skill(root, "skill-craft", "cmp", None, mtime=now_s - 10)
        p_cmp.write_text('---\nname: cmp\nversion: "0.2.0#hot"  # comment\n---\nbody\n', encoding="utf-8")
        p_null = write_skill(root, "skill-craft", "cnull", None, mtime=now_s - 10)
        p_null.write_text("---\nname: cnull\nversion: # tbd\n---\nbody\n", encoding="utf-8")
        run_reconcile(env, "--force")
        art = root / "art"
        art.mkdir()
        tp = root / "formats.jsonl"
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 50))
        write_jsonl(
            tp,
            [
                {
                    "step_index": 1,
                    "type": "PLANNER_RESPONSE",
                    "created_at": ts,
                    "tool_calls": [
                        {"name": "read_file", "args": {"Path": json.dumps(str(p_num))}},
                        {"name": "read_file", "args": {"Path": json.dumps(str(p_dup))}},
                        {"name": "read_file", "args": {"Path": json.dumps(str(p_peek)), "EndLine": "20"}},
                        {"name": "read_file", "args": {"Path": json.dumps(str(p_bnd)), "StartLine": "1", "EndLine": "250"}},
                        {"name": "read_file", "args": {"Path": json.dumps(str(p_cmp))}},
                        {"name": "read_file", "args": {"Path": json.dumps(str(p_null))}},
                    ],
                },
                {"step_index": 2, "type": "GENERIC", "created_at": ts, "content": f"Created At: {ts}\nCompleted At: {ts}\nShowing lines 1-10 of 10\n1: ---\n2: name: numbered\n3: version: 0.1.0\n4: ---\n5: body\n"},
                {"step_index": 3, "type": "GENERIC", "created_at": ts, "content": f"Created At: {ts}\nCompleted At: {ts}\nCreated At: {ts}\nCompleted At: {ts}\nShowing lines 1-10 of 10\n---\nname: duphdr\nversion: 0.1.0\n---\nbody\n"},
                {"step_index": 4, "type": "GENERIC", "created_at": ts, "content": f"Created At: {ts}\nCompleted At: {ts}\nShowing lines 1-20 of 120\n---\nname: peek\nversion: 0.1.0\n---\nbody\n"},
                {"step_index": 5, "type": "GENERIC", "created_at": ts, "content": f"Created At: {ts}\nCompleted At: {ts}\nShowing lines 1-250 of 400\n---\nname: bounded\nversion: 0.1.0\n---\nbody\n"},
                {"step_index": 6, "type": "GENERIC", "created_at": ts, "content": f"Created At: {ts}\nCompleted At: {ts}\nShowing lines 1-50 of 50\n---\nname: cmp\nversion: \"0.1.0#old\" # note\n---\nintro\n<truncated 500 bytes>\n---\nfooter\n"},
                {"step_index": 7, "type": "GENERIC", "created_at": ts, "content": f"Created At: {ts}\nCompleted At: {ts}\nShowing lines 1-5 of 5\n---\nname: cnull\nversion: null\n---\nbody\n"},
            ],
        )
        out = run_hook(env, {"conversationId": "fmt", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 0, "lastUserInput": "/compact-summary", "cwd": str(root)})
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "skill-craft/numbered (0.1.0 -> 0.2.0)" in msg
        assert "skill-craft/duphdr (0.1.0 -> 0.2.0)" in msg
        assert "skill-craft/bounded (0.1.0 -> 0.2.0)" in msg
        assert "skill-craft/cmp (0.1.0#old -> 0.2.0#hot)" in msg
        assert "skill-craft/peek" not in msg
        assert "skill-craft/cnull" not in msg

        # Deleted skill causes zero perpetual ledger rewrites
        shutil.rmtree(root / "plugins/skill-craft/skills/numbered")
        run_reconcile(env, "--force")
        lp = Path(env["SKILL_REFRESH_LEDGER_PATH"])
        lm1 = lp.stat().st_mtime_ns
        assert run_hook(env, {"conversationId": "fmt", "transcriptPath": str(tp), "artifactDirectoryPath": str(art), "invocationNum": 1, "cwd": str(root)}) == {}
        assert lp.stat().st_mtime_ns == lm1

        # Rollback 0.2.0 -> 0.1.0 -> 0.2.0 triggers when read_at < changed_at
        write_skill(root, "skill-craft", "rb", "0.2.0", body="v1\n", mtime=now_s - 200, plugin_mtime=now_s - 200)
        run_reconcile(env, "--force")
        art_rb = root / "art_rb"
        art_rb.mkdir()
        tp_rb = root / "rb.jsonl"
        write_jsonl(tp_rb, mk_read_pair(1, str(root / "plugins/skill-craft/skills/rb/SKILL.md"), "rb", "0.2.0", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 190))))
        assert run_hook(env, {"conversationId": "rb", "transcriptPath": str(tp_rb), "artifactDirectoryPath": str(art_rb), "invocationNum": 0, "cwd": str(root)}) == {}
        write_skill(root, "skill-craft", "rb", "0.1.0", body="v2\n", mtime=now_s - 50, plugin_mtime=now_s - 50)
        run_reconcile(env, "--force")
        write_skill(root, "skill-craft", "rb", "0.2.0", body="v3\n", mtime=now_s - 5, plugin_mtime=now_s - 5)
        run_reconcile(env, "--force")
        out_rb = run_hook(env, {"conversationId": "rb", "transcriptPath": str(tp_rb), "artifactDirectoryPath": str(art_rb), "invocationNum": 1, "cwd": str(root)})
        assert "skill-craft/rb" in out_rb["injectSteps"][0]["systemMessage"]["systemMessage"]

        # Same-version direct edit triggers without touching plugin.json mtime
        write_skill(root, "skill-craft", "sv", "1.0.0", body="a\n", mtime=now_s - 100, plugin_mtime=now_s - 100)
        run_reconcile(env, "--force")
        art_sv = root / "art_sv"
        art_sv.mkdir()
        tp_sv = root / "sv.jsonl"
        write_jsonl(tp_sv, mk_read_pair(1, str(root / "plugins/skill-craft/skills/sv/SKILL.md"), "sv", "1.0.0", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s - 90))))
        assert run_hook(env, {"conversationId": "sv", "transcriptPath": str(tp_sv), "artifactDirectoryPath": str(art_sv), "invocationNum": 0, "cwd": str(root)}) == {}
        write_skill(root, "skill-craft", "sv", "1.0.0", body="b-edited\n", mtime=now_s - 2, plugin_mtime=now_s - 100)
        out_sv = run_hook(env, {"conversationId": "sv", "transcriptPath": str(tp_sv), "artifactDirectoryPath": str(art_sv), "invocationNum": 1, "cwd": str(root)})
        assert "skill-craft/sv (1.0.0 (content updated))" in out_sv["injectSteps"][0]["systemMessage"]["systemMessage"]

        # Ledger rebuild preserves same-version detection via prev_seen_sha
        Path(env["SKILL_REFRESH_LEDGER_PATH"]).unlink()
        write_skill(root, "skill-craft", "sv", "1.0.0", body="c-edited\n", mtime=now_s - 1, plugin_mtime=now_s - 1)
        out_sv2 = run_hook(env, {"conversationId": "sv", "transcriptPath": str(tp_sv), "artifactDirectoryPath": str(art_sv), "invocationNum": 1, "cwd": str(root)})
        assert "skill-craft/sv (1.0.0 (content updated))" in out_sv2["injectSteps"][0]["systemMessage"]["systemMessage"]

        # Invalid stdin fails open
        assert run_hook(env, b"{bad-stdin") == {}
        # CLI guards
        rc_h, out_h, _ = run_cli(env, "--help")
        assert rc_h == 0 and "--status" in out_h
        rc_f, _, _ = run_cli(env, "--force")
        assert rc_f == 2
        rc_m, _, _ = run_cli(env, "--status", "--reconcile")
        assert rc_m == 2
        rc_s, _, _ = run_cli(env, "--status", "--force")
        assert rc_s == 2
        rc_r, _, _ = run_cli(env, "--reconcile", "--hours", "6")
        assert rc_r == 2
        for bad_h in ("0", "-1", "nan", "inf"):
            rc_b, _, _ = run_cli(env, "--status", "--hours", bad_h)
            assert rc_b == 2, f"expected exit 2 for --hours {bad_h}"


def test_status_strictly_read_only_and_classification() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        now_s = int(time.time())
        write_skill(root, "skill-craft", "changed", "0.2.0", body="v1\n", mtime=now_s - 120)
        write_skill(root, "skill-craft", "seeded", "0.1.0", body="seed\n", mtime=now_s - 60)
        run_reconcile(env, "--force")
        write_skill(root, "skill-craft", "changed", "0.3.0", body="v2\n", mtime=now_s - 30)
        run_reconcile(env, "--force")
        ledger = json.loads(Path(env["SKILL_REFRESH_LEDGER_PATH"]).read_text(encoding="utf-8"))
        cur_sha = ledger["skills"]["skill-craft/changed"]["sha256"]

        # Create brain + fallback state files (including duplicate conv_id where brain wins)
        brain = Path(env["SKILL_REFRESH_BRAIN_DIR"])
        fb = Path(env["SKILL_REFRESH_FALLBACK_STATE_DIR"])
        fb.mkdir(parents=True)
        for cid, doc in [
            ("c_reread", {"schema_version": 2, "read_skills": {"skill-craft/changed": {"read_version": "0.3.0", "last_read_at_s": now_s - 10}}, "verified_sha256": {"skill-craft/changed": cur_sha}, "notice_state": {}}),
            ("c_pending", {"schema_version": 2, "read_skills": {"skill-craft/changed": {"read_version": "0.2.0", "last_read_at_s": now_s - 90}}, "verified_sha256": {}, "notice_state": {"skill-craft/changed": {"sha256": cur_sha, "count": 1, "first_notice_mid_turn": True, "legacy_unknown_delivery": False}}}),
            ("c_turn0_ex", {"schema_version": 2, "read_skills": {"skill-craft/changed": {"read_version": "0.2.0", "last_read_at_s": now_s - 90}}, "verified_sha256": {}, "notice_state": {"skill-craft/changed": {"sha256": cur_sha, "count": 1, "first_notice_mid_turn": False, "legacy_unknown_delivery": False}}}),
            ("c_v1_stale", {"read_skills": {"skill-craft/changed": {"read_version": "0.2.0", "last_read_at_s": now_s - 90}}, "notified_sha256": {"skill-craft/changed": "oldsha"}}),
        ]:
            sf = brain / cid / "scratch" / ".skill_refresh_state.json"
            sf.parent.mkdir(parents=True)
            sf.write_text(json.dumps(doc), encoding="utf-8")
        # Duplicate c_reread in fallback (brain must win) + unique c_fb_v1
        (fb / "c_reread.json").write_text(json.dumps({"schema_version": 2, "read_skills": {"skill-craft/changed": {"read_version": "0.2.0", "last_read_at_s": now_s - 90}}, "verified_sha256": {}, "notice_state": {}}), encoding="utf-8")
        (fb / "c_fb_v1.json").write_text(json.dumps({"read_skills": {"skill-craft/changed": {"read_version": "0.2.0", "last_read_at_s": now_s - 90}}, "notified_sha256": {"skill-craft/changed": cur_sha}}), encoding="utf-8")
        # Dotfile and .locks must be skipped
        (fb / ".locks").mkdir()
        (fb / ".hidden.json").write_text("{}", encoding="utf-8")

        before_snapshot = {str(p): p.stat().st_mtime_ns for p in root.rglob("*")}
        rc, out, err = run_cli(env, "--status", "--hours", "6")
        assert rc == 0, err
        after_snapshot = {str(p): p.stat().st_mtime_ns for p in root.rglob("*")}
        assert before_snapshot == after_snapshot, "--status must perform zero writes or lock creation!"
        data = json.loads(out)
        assert data["ledger_has_drift"] is False, data
        assert data["recently_changed_skills"] == ["skill-craft/changed"], data
        assert data["sessions_observed"] == 5, data
        ps = data["per_skill"]["skill-craft/changed"]
        assert ps == {
            "re_read_current": 1,
            "notified_pending_retry": 2,  # c_pending + c_fb_v1
            "reminders_exhausted": 1,     # c_turn0_ex
            "unnotified_stale": 1,        # c_v1_stale
        }, ps

        # L1: direct SKILL.md edit without touching plugin.json mtime must report ledger_has_drift: true
        seeded_path = root / "plugins" / "skill-craft" / "skills" / "seeded" / "SKILL.md"
        seeded_path.write_text(
            "---\nname: seeded\nversion: 0.1.0\ndescription: test skill\n---\nseed-edited\n",
            encoding="utf-8",
        )
        drift_before = {str(p): p.stat().st_mtime_ns for p in root.rglob("*")}
        rc_d, out_d, err_d = run_cli(env, "--status", "--hours", "6")
        assert rc_d == 0, err_d
        drift_after = {str(p): p.stat().st_mtime_ns for p in root.rglob("*")}
        assert drift_before == drift_after, "--status must stay strictly read-only on drift!"
        data_drift = json.loads(out_d)
        assert data_drift["ledger_has_drift"] is True, data_drift


def test_refresh_gate_catalog_validation_and_dry_run_zero_writes() -> None:
    rg = load_module("rg_cat", GATE)
    good = {
        "plugins": [
            {"name": "shiploop", "version": "1.7.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/shiploop-v1.7.0/shiploop-1.7.0.zip", "sha256": "a" * 64}},
            {"name": "question-cards-ui", "version": "1.0.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/question-cards-ui-v1.0.0/question-cards-ui-1.0.0.zip", "sha256": "b" * 64}},
            {"name": "skill-craft", "version": "6.17.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/skill-craft-v6.17.0/skill-craft-6.17.0.zip", "sha256": "c" * 64}},
        ]
    }
    ordered, _ = rg.parse_catalog_manifest(good)
    assert [e["name"] for e in ordered] == ["skill-craft", "shiploop", "question-cards-ui"]

    bad_cases = [
        {"plugins": []},
        {"plugins": [good["plugins"][0], good["plugins"][0]]},
        {"plugins": [{"name": "BAD_NAME", "version": "1.0.0", "source": good["plugins"][0]["source"]}]},
        {"plugins": [{"name": "x", "version": "1.0.0", "source": {"type": "archive", "url": "https://evil.example/whichguy/skill-craft/releases/download/a.zip", "sha256": "a" * 64}}]},
        {"plugins": [{"name": "x", "version": "1.0.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/../a.zip", "sha256": "a" * 64}}]},
        {"plugins": [{"name": "x", "version": "1.0.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/%2e%2e/a.zip", "sha256": "a" * 64}}]},
        {"plugins": [{"name": "x", "version": "1.0.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/tag\\a.zip", "sha256": "a" * 64}}]},
        {"plugins": [{"name": "x", "version": "1.0.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/a.zip?x=1", "sha256": "a" * 64}}]},
        {"plugins": [{"name": "x", "version": "1.0.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/a.zip", "sha256": "notsha"}}]},
    ]
    for bad in bad_cases:
        try:
            rg.parse_catalog_manifest(bad)
        except RuntimeError:
            continue
        raise AssertionError(f"expected RuntimeError for {bad}")

    # Zero-write --dry-run (does not create SIDE_DIR or .refresh.lock) & unadopted --simulate-stale fails loudly
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        side_dir = root / "nonexistent_sidecar"
        plugins_dir = root / "plugins"
        write_skill(root, "skill-craft", "s1", "6.17.0")
        (plugins_dir / "skill-craft" / ".antigravity-plugin" / "plugin.json").write_text(
            json.dumps({"name": "skill-craft", "version": "6.17.0"}) + "\n", encoding="utf-8"
        )
        old = (rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR)
        rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR = side_dir, side_dir / ".refresh.lock", side_dir / "last-status.json", plugins_dir
        try:
            buf = io.StringIO()
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="1" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(good)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", return_value={"skill-craft": {"name": "skill-craft", "version": "6.17.0", "enabled": True}}),
                redirect_stdout(buf),
            ):
                rc = rg.main(["--dry-run"])
            assert rc == 0
            assert not side_dir.exists(), "--dry-run must not create SIDE_DIR"
            out = json.loads(buf.getvalue())
            assert out["status"] == "noop"
            assert out["adopted_plugins"] == ["skill-craft"]
            assert [u["name"] for u in out["available_unadopted"]] == ["shiploop", "question-cards-ui"]

            # --simulate-stale on unadopted plugin fails loudly
            buf2 = io.StringIO()
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="1" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(good)),
                redirect_stdout(buf2),
            ):
                rc2 = rg.main(["--dry-run", "--simulate-stale", "question-cards-ui"])
            assert rc2 == 1
            err2 = json.loads(buf2.getvalue())
            assert "not adopted on disk" in err2["error"]
            assert not side_dir.exists()
        finally:
            rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR = old


def test_safe_extract_archive_checks() -> None:
    rg = load_module("rg_zip", GATE)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # Valid archive preserves 0o755 on executables and directories
        good_zip = root / "good.zip"
        make_plugin_zip(
            good_zip,
            "skill-craft",
            "1.2.3",
            {
                "scripts/": (b"", stat.S_IFDIR | 0o755),
                "scripts/run.sh": (b"#!/bin/sh\necho ok\n", stat.S_IFREG | 0o755),
                "nested/deep/dir/": (b"", stat.S_IFDIR | 0o755),
                "README.md": (b"hi\n", stat.S_IFREG | 0o644),
            },
        )
        dest = root / "out_good"
        old_umask = os.umask(0o077)
        try:
            rg.safe_extract_archive(good_zip, dest, "skill-craft", "1.2.3")
        finally:
            os.umask(old_umask)
        assert stat.S_IMODE((dest / "scripts").stat().st_mode) == 0o755
        assert stat.S_IMODE((dest / "scripts" / "run.sh").stat().st_mode) == 0o755
        for rel_dir in ("nested", "nested/deep", "nested/deep/dir"):
            assert stat.S_IMODE((dest / rel_dir).stat().st_mode) == 0o755, f"expected 0o755 for {rel_dir}"
        assert stat.S_IMODE((dest / "README.md").stat().st_mode) == 0o644

        # File colliding with subsequent directory entry must be rejected
        col_zip = root / "collide.zip"
        make_plugin_zip(
            col_zip,
            "skill-craft",
            "1.2.3",
            {
                "collide": (b"file", stat.S_IFREG | 0o644),
                "collide/sub/": (b"", stat.S_IFDIR | 0o755),
            },
        )
        try:
            rg.safe_extract_archive(col_zip, root / "out_collide", "skill-craft", "1.2.3")
            raise AssertionError("expected collision rejection")
        except RuntimeError:
            pass

        # Reverse collision (implicit parent dir from file entry followed by regular file at same path)
        rev_col_zip = root / "rev_collide.zip"
        make_plugin_zip(
            rev_col_zip,
            "skill-craft",
            "1.2.3",
            {
                "rev/sub.txt": (b"nested", stat.S_IFREG | 0o644),
                "rev": (b"file", stat.S_IFREG | 0o644),
            },
        )
        try:
            rg.safe_extract_archive(rev_col_zip, root / "out_rev_collide", "skill-craft", "1.2.3")
            raise AssertionError("expected reverse collision rejection")
        except RuntimeError as exc:
            assert "collides" in str(exc), f"unexpected reverse collision error: {exc}"

        # Reject zip-slip, dot segment, symlink, duplicate, and manifest mismatch
        bad_specs = [
            ("zipslip", "../evil.txt", stat.S_IFREG | 0o644),
            ("dot", "./evil.txt", stat.S_IFREG | 0o644),
            ("symlink", "link", stat.S_IFLNK | 0o777),
        ]
        for label, member, mode in bad_specs:
            bz = root / f"{label}.zip"
            make_plugin_zip(bz, "skill-craft", "1.2.3", {member: (b"x", mode)})
            try:
                rg.safe_extract_archive(bz, root / f"out_{label}", "skill-craft", "1.2.3")
            except RuntimeError:
                continue
            raise AssertionError(f"expected rejection for {label}")

        # Duplicate case-insensitive entry rejected
        dup_zip = root / "dup.zip"
        with zipfile.ZipFile(dup_zip, "w") as zf:
            zf.writestr("a.txt", b"1")
            zf.writestr("A.TXT", b"2")
        try:
            rg.safe_extract_archive(dup_zip, root / "out_dup", "skill-craft", "1.2.3")
            raise AssertionError("expected duplicate rejection")
        except RuntimeError:
            pass

        # Manifest version mismatch rejected
        try:
            rg.safe_extract_archive(good_zip, root / "out_mm", "skill-craft", "9.9.9")
            raise AssertionError("expected manifest mismatch rejection")
        except RuntimeError:
            pass


def test_refresh_gate_staging_mcp_reload_disablement_and_errors() -> None:
    rg = load_module("rg_full", GATE)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        side_dir = root / "sidecar"
        side_dir.mkdir()
        plugins_dir = root / "plugins"
        lock_path = side_dir / ".refresh.lock"
        status_path = side_dir / "last-status.json"
        ledger_path = side_dir / "skill-versions.json"
        ledger_lock_path = side_dir / ".skill-versions.lock"

        write_skill(root, "skill-craft", "g1", "1.0.0", mtime=1700000100, plugin_mtime=1700000100)
        write_skill(root, "shiploop", "g2", "1.0.0", mtime=1700000100, plugin_mtime=1700000100)
        qc_dir = plugins_dir / "question-cards-ui" / ".antigravity-plugin"
        qc_dir.mkdir(parents=True)
        (qc_dir / "plugin.json").write_text(json.dumps({"name": "question-cards-ui", "version": "1.0.0"}))

        z_sc = root / "sc.zip"
        z_sl = root / "sl.zip"
        z_qc = root / "qc.zip"
        sha_sc = make_plugin_zip(z_sc, "skill-craft", "1.1.0", {"skills/g1/SKILL.md": (b"---\nname: g1\nversion: 1.1.0\n---\nnew\n", stat.S_IFREG | 0o644)})
        sha_sl = make_plugin_zip(z_sl, "shiploop", "1.1.0", {"skills/g2/SKILL.md": (b"---\nname: g2\nversion: 1.1.0\n---\nnew\n", stat.S_IFREG | 0o644)})
        sha_qc = make_plugin_zip(z_qc, "question-cards-ui", "1.1.0")
        catalog = {
            "plugins": [
                {"name": "skill-craft", "version": "1.1.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/sc/sc.zip", "sha256": sha_sc}},
                {"name": "shiploop", "version": "1.1.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/sl/sl.zip", "sha256": sha_sl}},
                {"name": "question-cards-ui", "version": "1.1.0", "source": {"type": "archive", "url": "https://github.com/whichguy/skill-craft/releases/download/qc/qc.zip", "sha256": sha_qc}},
            ]
        }
        zip_map = {
            "https://github.com/whichguy/skill-craft/releases/download/sc/sc.zip": z_sc,
            "https://github.com/whichguy/skill-craft/releases/download/sl/sl.zip": z_sl,
            "https://github.com/whichguy/skill-craft/releases/download/qc/qc.zip": z_qc,
        }

        old = (rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR)
        rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR = side_dir, lock_path, status_path, plugins_dir
        test_env = {
            "SKILL_REFRESH_PLUGINS_DIR": str(plugins_dir),
            "SKILL_REFRESH_LEDGER_PATH": str(ledger_path),
            "SKILL_REFRESH_LOCK_PATH": str(lock_path),
            "SKILL_REFRESH_LEDGER_LOCK_PATH": str(ledger_lock_path),
            "SKILL_REFRESH_FALLBACK_STATE_DIR": str(root / "fallback"),
            "SKILL_REFRESH_STATUS_PATH": str(status_path),
            "SKILL_REFRESH_BRAIN_DIR": str(root / "brain"),
        }
        real_run = subprocess.run
        try:
            # 1. Transient LOCK_SH retry succeeds
            with open(lock_path, "a+") as lf:
                fcntl.flock(lf.fileno(), fcntl.LOCK_SH)
                def releaser() -> None:
                    time.sleep(0.2)
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
                t = threading.Thread(target=releaser)
                t.start()
                with open(lock_path, "a+") as lf2:
                    assert rg.acquire_refresh_lock(lf2.fileno()) is True
                t.join(timeout=5)

            # 2. All-or-nothing staging: SHA mismatch on 2nd plugin aborts BEFORE any install!
            bad_cat = json.loads(json.dumps(catalog))
            bad_cat["plugins"][1]["source"]["sha256"] = "0" * 64
            install_calls: list[list[str]] = []

            def fake_dl(url: str, expected_sha: str, dest: Path) -> None:
                shutil.copy2(zip_map[url], dest)
                if hashlib.sha256(dest.read_bytes()).hexdigest() != expected_sha:
                    raise RuntimeError(f"SHA-256 mismatch for {url}")

            def fake_subproc_stage(cmd, **kwargs):
                if "--reconcile" in cmd:
                    return real_run(cmd, env={**os.environ, **test_env}, **kwargs)
                install_calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="a" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(bad_cat)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", return_value={"skill-craft": {"name": "skill-craft", "version": "1.0.0", "enabled": True}, "shiploop": {"name": "shiploop", "version": "1.0.0", "enabled": True}, "question-cards-ui": {"name": "question-cards-ui", "version": "1.0.0", "enabled": True}}),
                mock.patch.object(rg, "scan_plugin_processes", return_value={"skill-craft": [], "shiploop": [], "question-cards-ui": []}),
                mock.patch.object(rg, "download_and_verify_archive", side_effect=fake_dl),
                mock.patch.object(rg, "notify_agent", return_value=None),
                mock.patch.object(rg.subprocess, "run", side_effect=fake_subproc_stage),
            ):
                rc_bad = rg.main([])
            assert rc_bad == 1 and install_calls == [], f"must abort before installing anything: {install_calls}"

            # 3. Partial install failure: skill-craft was intentionally disabled (must be re-disabled immediately!)
            #    shiploop fails -> changed_skills preserved, skill-craft disable called, adopted_plugins preserved!
            plugin_state = {
                "skill-craft": {"name": "skill-craft", "version": "1.0.0", "enabled": False},
                "shiploop": {"name": "shiploop", "version": "1.0.0", "enabled": True},
                "question-cards-ui": {"name": "question-cards-ui", "version": "1.0.0", "enabled": True},
            }
            disable_calls: list[str] = []
            def fake_subproc_partial(cmd, **kwargs):
                if "--reconcile" in cmd:
                    return real_run(cmd, env={**os.environ, **test_env}, **kwargs)
                if cmd[:3] == ["/fake/agy", "plugin", "disable"]:
                    plugin_state[cmd[3]]["enabled"] = False
                    disable_calls.append(cmd[3])
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                if str(cmd[-1]).endswith("/skill-craft"):
                    write_skill(root, "skill-craft", "g1", "1.1.0", mtime=1700000200, plugin_mtime=1700000200)
                    (plugins_dir / "skill-craft" / ".antigravity-plugin" / "plugin.json").write_text(json.dumps({"name": "skill-craft", "version": "1.1.0"}))
                    plugin_state["skill-craft"].update(version="1.1.0", enabled=True)
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                return subprocess.CompletedProcess(cmd, 1, "", "simulated shiploop failure")

            run_reconcile(test_env, "--force")
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="a" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", side_effect=lambda _: json.loads(json.dumps(plugin_state))),
                mock.patch.object(rg, "scan_plugin_processes", return_value={"skill-craft": [], "shiploop": [], "question-cards-ui": []}),
                mock.patch.object(rg, "download_and_verify_archive", side_effect=fake_dl),
                mock.patch.object(rg, "notify_agent", return_value=None),
                mock.patch.object(rg.subprocess, "run", side_effect=fake_subproc_partial),
            ):
                rc_p = rg.main([])
            assert rc_p == 1
            assert disable_calls == ["skill-craft"], f"expected immediate disable restore, got {disable_calls}"
            assert plugin_state["skill-craft"]["enabled"] is False
            saved_err = json.loads(status_path.read_text(encoding="utf-8"))
            assert stat.S_IMODE(status_path.stat().st_mode) == 0o600
            assert "simulated shiploop failure" in saved_err["error"]
            assert saved_err["changed_skills"] == ["skill-craft/g1"]
            assert saved_err["adopted_plugins"] == ["skill-craft", "shiploop", "question-cards-ui"]

            # 4. Resident question-cards-ui does NOT block update; emits reload_required + persists pending_reload
            #    across noop & error ticks until (pid, lstart) exits.
            stale_proc = {"pid": 424242, "lstart": "Mon Dec 28 18:00:00 2026", "command": "/fake/question-cards-ui/mcp"}
            def fake_subproc_ok(cmd, **kwargs):
                if "--reconcile" in cmd:
                    return real_run(cmd, env={**os.environ, **test_env}, **kwargs)
                if str(cmd[-1]).endswith("/shiploop"):
                    write_skill(root, "shiploop", "g2", "1.1.0", mtime=1700000300, plugin_mtime=1700000300)
                    (plugins_dir / "shiploop" / ".antigravity-plugin" / "plugin.json").write_text(json.dumps({"name": "shiploop", "version": "1.1.0"}))
                    plugin_state["shiploop"]["version"] = "1.1.0"
                elif str(cmd[-1]).endswith("/question-cards-ui"):
                    (qc_dir / "plugin.json").write_text(json.dumps({"name": "question-cards-ui", "version": "1.1.0"}))
                    plugin_state["question-cards-ui"]["version"] = "1.1.0"
                return subprocess.CompletedProcess(cmd, 0, "", "")

            buf = io.StringIO()
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="b" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", side_effect=lambda _: json.loads(json.dumps(plugin_state))),
                mock.patch.object(rg, "scan_plugin_processes", return_value={"shiploop": [], "question-cards-ui": [stale_proc]}),
                mock.patch.object(rg, "download_and_verify_archive", side_effect=fake_dl),
                mock.patch.object(rg, "notify_agent", side_effect=RuntimeError("agentapi down")) as mock_n,
                mock.patch.object(rg.subprocess, "run", side_effect=fake_subproc_ok),
                redirect_stdout(buf),
            ):
                rc_ok = rg.main([])
            assert rc_ok == 0 and mock_n.call_count == 1
            out_lines = [l for l in buf.getvalue().splitlines() if l.strip()]
            assert len(out_lines) == 1
            saved_ok = json.loads(status_path.read_text(encoding="utf-8"))
            assert saved_ok["status"] == "updated"
            assert saved_ok["reload_required"] == ["question-cards-ui"]
            assert saved_ok["pending_reload"]["question-cards-ui"]["stale_processes"] == [{"pid": 424242, "lstart": "Mon Dec 28 18:00:00 2026"}]
            assert saved_ok["disabled_plugins"] == ["skill-craft"]

            # Next noop tick while SAME (pid, lstart) still live -> retained
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="b" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", side_effect=lambda _: json.loads(json.dumps(plugin_state))),
                mock.patch.object(rg, "scan_plugin_processes", return_value={"question-cards-ui": [stale_proc]}),
                mock.patch.object(rg.subprocess, "run", side_effect=fake_subproc_ok),
            ):
                assert rg.main([]) == 0
            assert "question-cards-ui" in json.loads(status_path.read_text(encoding="utf-8"))["pending_reload"]

            # Error tick where ps fails preserves pending_reload instead of raising
            with (
                mock.patch.object(rg, "fetch_remote_sha", side_effect=RuntimeError("dns blip")),
                mock.patch.object(rg, "scan_plugin_processes", side_effect=RuntimeError("ps failed")),
                mock.patch.object(rg, "notify_agent", return_value=None),
            ):
                assert rg.main([]) == 1
            err_keep = json.loads(status_path.read_text(encoding="utf-8"))
            assert "question-cards-ui" in err_keep["pending_reload"]
            assert err_keep["adopted_plugins"] == ["skill-craft", "shiploop", "question-cards-ui"]

            # PID reuse (different lstart) clears pending_reload!
            reused_proc = {"pid": 424242, "lstart": "Mon Dec 28 19:00:00 2026", "command": "/fake/question-cards-ui/mcp"}
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="b" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", side_effect=lambda _: json.loads(json.dumps(plugin_state))),
                mock.patch.object(rg, "scan_plugin_processes", return_value={"question-cards-ui": [reused_proc]}),
                mock.patch.object(rg.subprocess, "run", side_effect=fake_subproc_ok),
            ):
                assert rg.main([]) == 0
            assert "pending_reload" not in json.loads(status_path.read_text(encoding="utf-8"))
        finally:
            rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR = old


def test_refresh_gate_deferred_live_ps_and_download() -> None:
    rg = load_module("rg_l5", GATE)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        side_dir = root / "sidecar"
        side_dir.mkdir()
        plugins_dir = root / "plugins"
        lock_path = side_dir / ".refresh.lock"
        status_path = side_dir / "last-status.json"
        write_skill(root, "skill-craft", "d1", "1.0.0", mtime=1700000100, plugin_mtime=1700000100)
        catalog = {
            "plugins": [
                {
                    "name": "skill-craft",
                    "version": "1.1.0",
                    "source": {
                        "type": "archive",
                        "url": "https://github.com/whichguy/skill-craft/releases/download/sc/sc.zip",
                        "sha256": "a" * 64,
                    },
                },
            ]
        }
        prior_pending = {
            "question-cards-ui": {
                "version": "1.0.0",
                "stale_processes": [{"pid": 515151, "lstart": "Mon Dec 28 18:00:00 2026"}],
            }
        }
        status_path.write_text(
            json.dumps({"status": "updated", "pending_reload": prior_pending}) + "\n",
            encoding="utf-8",
        )

        old = (rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR, rg.MAX_ARCHIVE_BYTES)
        rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR = side_dir, lock_path, status_path, plugins_dir
        try:
            # (a) Non-exempt live process -> status == "deferred-live", preserves pending_reload, no install, no notify
            install_calls: list[list[str]] = []

            def fake_scan(names: list[str]) -> dict[str, list[dict]]:
                res: dict[str, list[dict]] = {}
                for n in names:
                    if n == "skill-craft":
                        res[n] = [{"pid": 616161, "lstart": "Mon Dec 28 18:05:00 2026", "command": f"{plugins_dir}/skill-craft/bin/tool"}]
                    elif n == "question-cards-ui":
                        res[n] = [{"pid": 515151, "lstart": "Mon Dec 28 18:00:00 2026", "command": f"{plugins_dir}/question-cards-ui/mcp"}]
                    else:
                        res[n] = []
                return res

            def fake_run_no_install(cmd, **kwargs):
                install_calls.append(cmd)
                raise AssertionError(f"unexpected subprocess call during deferred-live: {cmd}")

            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="c" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", return_value={"skill-craft": {"name": "skill-craft", "version": "1.0.0", "enabled": True}}),
                mock.patch.object(rg, "scan_plugin_processes", side_effect=fake_scan),
                mock.patch.object(rg, "notify_agent", side_effect=AssertionError("notify_agent must not run on deferred-live")),
                mock.patch.object(rg.subprocess, "run", side_effect=fake_run_no_install),
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 0
            assert install_calls == []
            saved = json.loads(status_path.read_text(encoding="utf-8"))
            assert saved["status"] == "deferred-live", saved
            assert saved["live_processes"][0]["plugin"] == "skill-craft"
            assert saved["pending_reload"] == prior_pending

            # (b) scan_plugin_processes boundary matching, self-PID skip, UTC env
            captured_env: dict[str, str] = {}
            ps_out = "\n".join([
                f" 77777 Mon Dec 28  8:05:00 2026 /opt/bin/run {plugins_dir}/skill-craft/bin/tool --flag",
                f" 88888 Mon Dec 28 08:06:00 2026 /opt/bin/run {plugins_dir}/skill-craft-v2/bin/tool --flag",
                f" {os.getpid()} Mon Dec 28 08:07:00 2026 /opt/bin/run {plugins_dir}/skill-craft/bin/self",
            ])

            def fake_ps(cmd, **kwargs):
                captured_env.update(kwargs.get("env") or {})
                return subprocess.CompletedProcess(cmd, 0, ps_out, "")

            with mock.patch.object(rg.subprocess, "run", side_effect=fake_ps):
                hits = rg.scan_plugin_processes(["skill-craft"])
            assert captured_env.get("LC_ALL") == "C" and captured_env.get("TZ") == "UTC", captured_env
            assert len(hits["skill-craft"]) == 1, hits
            assert hits["skill-craft"][0]["pid"] == 77777
            assert hits["skill-craft"][0]["lstart"] == "Mon Dec 28 8:05:00 2026"

            # (c) download_and_verify_archive streaming, mode 0o600, SHA mismatch, and size cap
            class _FakeResp:
                def __init__(self, data: bytes, chunk_size: int = 5):
                    self._bio = io.BytesIO(data)
                    self._chunk_size = chunk_size

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

                def read(self, n: int = -1) -> bytes:
                    step = self._chunk_size if (n is None or n < 0) else min(n, self._chunk_size)
                    return self._bio.read(step)

            url = "https://github.com/whichguy/skill-craft/releases/download/sc/sc.zip"
            payload = b"0123456789abcdef"
            good_sha = hashlib.sha256(payload).hexdigest()
            dest_ok = root / "dl_ok.zip"
            dest_bad_sha = root / "dl_bad_sha.zip"
            dest_too_big = root / "dl_big.zip"

            with mock.patch.object(rg.urllib.request, "urlopen", return_value=_FakeResp(payload, chunk_size=5)):
                rg.download_and_verify_archive(url, good_sha, dest_ok)
            assert dest_ok.read_bytes() == payload
            assert stat.S_IMODE(dest_ok.stat().st_mode) == 0o600

            with mock.patch.object(rg.urllib.request, "urlopen", return_value=_FakeResp(payload, chunk_size=5)):
                try:
                    rg.download_and_verify_archive(url, "0" * 64, dest_bad_sha)
                    raise AssertionError("expected SHA-256 mismatch error")
                except RuntimeError as exc:
                    assert "SHA-256 mismatch" in str(exc)

            rg.MAX_ARCHIVE_BYTES = 16
            with mock.patch.object(rg.urllib.request, "urlopen", return_value=_FakeResp(payload + b"!", chunk_size=6)):
                try:
                    rg.download_and_verify_archive(url, hashlib.sha256(payload + b"!").hexdigest(), dest_too_big)
                    raise AssertionError("expected archive size cap error")
                except RuntimeError as exc:
                    assert "exceeds" in str(exc)
        finally:
            rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR, rg.MAX_ARCHIVE_BYTES = old


def test_refresh_gate_transient_retry_and_suppression() -> None:
    rg = load_module("rg_transient", GATE)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        side_dir = root / "sidecar"
        side_dir.mkdir()
        plugins_dir = root / "plugins"
        lock_path = side_dir / ".refresh.lock"
        status_path = side_dir / "last-status.json"
        write_skill(root, "skill-craft", "t1", "1.0.0", mtime=1700000100, plugin_mtime=1700000100)
        catalog = {
            "plugins": [
                {
                    "name": "skill-craft",
                    "version": "1.0.0",
                    "source": {
                        "type": "archive",
                        "url": "https://github.com/whichguy/skill-craft/releases/download/sc/sc.zip",
                        "sha256": "a" * 64,
                    },
                },
            ]
        }

        old = (rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR, rg.FETCH_RETRY_DELAY_S)
        rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR = side_dir, lock_path, status_path, plugins_dir
        rg.FETCH_RETRY_DELAY_S = 0.0
        try:
            # Subtest A: transient git ls-remote timeout retries once and succeeds
            ls_calls = 0

            def fake_ls_remote(cmd, **kwargs):
                nonlocal ls_calls
                ls_calls += 1
                if ls_calls == 1:
                    raise subprocess.TimeoutExpired(cmd, 20)
                return subprocess.CompletedProcess(cmd, 0, ("a" * 40) + "\trefs/heads/main\n", "")

            with (
                mock.patch.object(rg.subprocess, "run", side_effect=fake_ls_remote),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", return_value={"skill-craft": {"name": "skill-craft", "version": "1.0.0", "enabled": True}}),
                mock.patch.object(rg, "run_reconcile", return_value=[]),
                mock.patch.object(rg, "notify_agent") as mock_notify_a,
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 0
            assert ls_calls == 2, f"expected 1 retry on timeout, got {ls_calls} calls"
            assert mock_notify_a.call_count == 0
            assert json.loads(status_path.read_text(encoding="utf-8"))["status"] == "noop"

            # Subtest B: 1st transient hourly failure writes error status and suppresses notify_agent
            with (
                mock.patch.object(rg, "fetch_remote_sha", side_effect=rg.TransientNetworkError("timeout")),
                mock.patch.object(rg, "notify_agent") as mock_notify_b,
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 1
            assert mock_notify_b.call_count == 0, "first transient failure must suppress notify_agent"
            st_b = json.loads(status_path.read_text(encoding="utf-8"))
            assert st_b["status"] == "error"
            assert st_b["transient"] is True
            assert st_b["consecutive_fetch_errors"] == 1
            assert st_b["notification_suppressed"] is True

            # Subtest C: 2nd consecutive transient failure notifies immediately
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="a" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", side_effect=rg.TransientNetworkError("dns")),
                mock.patch.object(rg, "notify_agent") as mock_notify_c,
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 1
            assert mock_notify_c.call_count == 1, "second consecutive transient failure must notify"
            st_c = json.loads(status_path.read_text(encoding="utf-8"))
            assert st_c["transient"] is True
            assert st_c["consecutive_fetch_errors"] == 2
            assert "notification_suppressed" not in st_c

            # Subtest D: recovery resets streak back to 0
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="a" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", return_value={"skill-craft": {"name": "skill-craft", "version": "1.0.0", "enabled": True}}),
                mock.patch.object(rg, "run_reconcile", return_value=[]),
                mock.patch.object(rg, "notify_agent") as mock_notify_d1,
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 0
            assert mock_notify_d1.call_count == 0
            assert "consecutive_fetch_errors" not in json.loads(status_path.read_text(encoding="utf-8"))

            with (
                mock.patch.object(rg, "fetch_remote_sha", side_effect=rg.TransientNetworkError("blip again")),
                mock.patch.object(rg, "notify_agent") as mock_notify_d2,
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 1
            assert mock_notify_d2.call_count == 0
            st_d = json.loads(status_path.read_text(encoding="utf-8"))
            assert st_d["consecutive_fetch_errors"] == 1
            assert st_d["notification_suppressed"] is True

            # Subtest E: non-transient HTTP 404 does NOT retry & notifies immediately; download retries + unlinks on SHA mismatch
            http_calls = 0

            def fake_404(req, timeout=20):
                nonlocal http_calls
                http_calls += 1
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)

            with mock.patch.object(rg.urllib.request, "urlopen", side_effect=fake_404):
                try:
                    rg.fetch_remote_catalog("a" * 40)
                    raise AssertionError("expected RuntimeError on 404")
                except RuntimeError as exc:
                    assert not isinstance(exc, rg.TransientNetworkError), f"404 must be non-transient: {type(exc)}"
            assert http_calls == 1, f"404 must not retry, got {http_calls} calls"

            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="a" * 40),
                mock.patch.object(rg.urllib.request, "urlopen", side_effect=fake_404),
                mock.patch.object(rg, "notify_agent") as mock_notify_e,
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 1
            assert mock_notify_e.call_count == 1, "non-transient 404 must notify immediately"
            assert "transient" not in json.loads(status_path.read_text(encoding="utf-8"))

            class _FakeResp:
                def __init__(self, data: bytes):
                    self._bio = io.BytesIO(data)

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

                def read(self, n: int = -1) -> bytes:
                    return self._bio.read(n)

            dl_url = "https://github.com/whichguy/skill-craft/releases/download/sc/sc.zip"
            dl_bytes = b"archive-bytes"
            dl_sha = hashlib.sha256(dl_bytes).hexdigest()
            dl_calls = 0

            def fake_dl_flaky(req, timeout=60):
                nonlocal dl_calls
                dl_calls += 1
                if dl_calls == 1:
                    raise urllib.error.URLError("connection reset")
                return _FakeResp(dl_bytes)

            dest_ok = root / "retry_ok.zip"
            with mock.patch.object(rg.urllib.request, "urlopen", side_effect=fake_dl_flaky):
                rg.download_and_verify_archive(dl_url, dl_sha, dest_ok)
            assert dl_calls == 2
            assert dest_ok.read_bytes() == dl_bytes
            assert stat.S_IMODE(dest_ok.stat().st_mode) == 0o600

            dest_bad = root / "sha_fail.zip"
            with mock.patch.object(rg.urllib.request, "urlopen", return_value=_FakeResp(dl_bytes)):
                try:
                    rg.download_and_verify_archive(dl_url, "0" * 64, dest_bad)
                    raise AssertionError("expected SHA mismatch")
                except RuntimeError as exc:
                    assert not isinstance(exc, rg.TransientNetworkError)
                    assert "SHA-256 mismatch" in str(exc)
            assert not dest_bad.exists(), "SHA-mismatched download must be unlinked"

            # Astra #3A (mid-stream read failure): writes partial bytes, fails mid-stream, unlinks partial, retries cleanly
            class _FlakyStreamResp:
                def __init__(self):
                    self._calls = 0

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

                def read(self, n: int = -1) -> bytes:
                    self._calls += 1
                    if self._calls == 1:
                        return b"partial-"
                    raise ConnectionResetError("mid-stream reset")

            mid_calls = 0
            dest_mid = root / "mid_stream.zip"

            def fake_dl_mid(req, timeout=60):
                nonlocal mid_calls
                mid_calls += 1
                if mid_calls == 1:
                    return _FlakyStreamResp()
                return _FakeResp(dl_bytes)

            with mock.patch.object(rg.urllib.request, "urlopen", side_effect=fake_dl_mid):
                rg.download_and_verify_archive(dl_url, dl_sha, dest_mid)
            assert mid_calls == 2, f"expected mid-stream retry, got {mid_calls}"
            assert dest_mid.read_bytes() == dl_bytes
            assert stat.S_IMODE(dest_mid.stat().st_mode) == 0o600

            # Astra #3A (local os.write OSError): NOT retried, non-transient, partial unlinked
            local_calls = 0
            dest_local = root / "local_err.zip"

            def fake_dl_local(req, timeout=60):
                nonlocal local_calls
                local_calls += 1
                return _FakeResp(dl_bytes)

            with (
                mock.patch.object(rg.urllib.request, "urlopen", side_effect=fake_dl_local),
                mock.patch.object(rg.os, "write", side_effect=OSError(28, "No space left on device")),
            ):
                try:
                    rg.download_and_verify_archive(dl_url, dl_sha, dest_local)
                    raise AssertionError("expected local file error")
                except RuntimeError as exc:
                    assert not isinstance(exc, rg.TransientNetworkError), f"local OSError must not be transient: {type(exc)}"
                    assert "local file error" in str(exc)
            assert local_calls == 1, f"local OSError must not retry, got {local_calls}"
            assert not dest_local.exists(), "partial file after local os.write error must be unlinked"

            # Astra #3B (git permanent vs transient classification, incl. TLS cert & RPC HTTP 403/503)
            for perm_msg in (
                "fatal: Authentication failed for 'https://github.com/whichguy/skill-craft.git/'",
                "OpenSSL SSL_connect: certificate verify failed",
                "error: RPC failed; HTTP 403 curl 22 The requested URL returned error: 403",
                "error: RPC failed; HTTP 403 timeout while reading body",
            ):
                perm_calls = 0

                def fake_git_perm(cmd, _msg=perm_msg, **kwargs):
                    nonlocal perm_calls
                    perm_calls += 1
                    return subprocess.CompletedProcess(cmd, 128, "", _msg)

                with (
                    mock.patch.object(rg.subprocess, "run", side_effect=fake_git_perm),
                    mock.patch.object(rg, "notify_agent") as mock_notify_perm,
                    redirect_stdout(io.StringIO()),
                ):
                    assert rg.main([]) == 1
                assert perm_calls == 1, f"permanent git error must not retry ({perm_msg!r}), got {perm_calls}"
                assert mock_notify_perm.call_count == 1, f"permanent git error must notify immediately ({perm_msg!r})"

            for trans_msg in (
                "fatal: unable to access 'https://github.com/whichguy/skill-craft.git/': Recv failure: Operation timed out",
                "error: RPC failed; HTTP 503 curl 22 The requested URL returned error: 503",
            ):
                trans_calls = 0

                def fake_git_trans(cmd, _msg=trans_msg, **kwargs):
                    nonlocal trans_calls
                    trans_calls += 1
                    return subprocess.CompletedProcess(cmd, 128, "", _msg)

                with mock.patch.object(rg.subprocess, "run", side_effect=fake_git_trans):
                    try:
                        rg.fetch_remote_sha("git")
                        raise AssertionError(f"expected TransientNetworkError for {trans_msg!r}")
                    except rg.TransientNetworkError:
                        pass
                assert trans_calls == 2, f"transient git error must retry once ({trans_msg!r}), got {trans_calls}"

            # Astra #1: write_status_atomic OSError disables suppression and records status_write_error
            status_path.write_text(
                json.dumps({"status": "noop", "adopted_plugins": ["skill-craft"], "disabled_plugins": []}) + "\n",
                encoding="utf-8",
            )
            buf_wfail = io.StringIO()
            with (
                mock.patch.object(rg, "fetch_remote_sha", side_effect=rg.TransientNetworkError("timeout")),
                mock.patch.object(rg, "write_status_atomic", side_effect=OSError(28, "disk full")),
                mock.patch.object(rg, "notify_agent") as mock_notify_wfail,
                redirect_stdout(buf_wfail),
            ):
                assert rg.main([]) == 1
            assert mock_notify_wfail.call_count == 1, "status write failure must disable notification suppression"
            wfail_out = json.loads(buf_wfail.getvalue())
            assert "status_write_error" in wfail_out and "notification_suppressed" not in wfail_out

            # Astra #2: prior_status read AFTER LOCK_EX (status updates while waiting for lock are observed)
            status_path.write_text(
                json.dumps({"status": "noop", "adopted_plugins": ["skill-craft"]}) + "\n",
                encoding="utf-8",
            )
            race_rc: list[int] = []
            race_pending = {
                "question-cards-ui": {
                    "version": "1.0.0",
                    "stale_processes": [{"pid": 909090, "lstart": "Mon Dec 28 18:00:00 2026"}],
                }
            }
            with open(lock_path, "a+") as lock_fh:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)

                def worker() -> None:
                    with (
                        mock.patch.object(rg, "fetch_remote_sha", side_effect=rg.TransientNetworkError("timeout2")),
                        mock.patch.object(rg, "scan_plugin_processes", return_value={"question-cards-ui": [{"pid": 909090, "lstart": "Mon Dec 28 18:00:00 2026", "command": "mcp"}]}),
                        mock.patch.object(rg, "notify_agent") as mock_notify_race,
                        redirect_stdout(io.StringIO()),
                    ):
                        race_rc.append(rg.main([]))
                        assert mock_notify_race.call_count == 1, "waiting run must see consecutive_fetch_errors=1 written before lock release"

                th = threading.Thread(target=worker)
                th.start()
                time.sleep(0.25)
                status_path.write_text(
                    json.dumps({
                        "status": "error",
                        "transient": True,
                        "consecutive_fetch_errors": 1,
                        "pending_reload": race_pending,
                        "disabled_plugins": ["skill-craft"],
                    }) + "\n",
                    encoding="utf-8",
                )
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
                th.join(timeout=5)
                assert not th.is_alive()
            assert race_rc == [1]
            race_st = json.loads(status_path.read_text(encoding="utf-8"))
            assert race_st["consecutive_fetch_errors"] == 2
            assert race_st["pending_reload"] == race_pending
            # Astra #6 (prior fallback): early error before list_agy_plugins keeps prior disabled_plugins marked stale
            assert race_st["disabled_plugins"] == ["skill-craft"]
            assert race_st["disabled_plugins_stale"] is True

            # Astra #6 (fresh observation): error after list_agy_plugins saves fresh disabled_plugins without stale flag
            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="a" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest({
                    "plugins": [{
                        "name": "skill-craft",
                        "version": "1.1.0",
                        "source": {
                            "type": "archive",
                            "url": dl_url,
                            "sha256": dl_sha,
                        },
                    }]
                })),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", return_value={"skill-craft": {"name": "skill-craft", "version": "1.0.0", "enabled": False}}),
                mock.patch.object(rg, "scan_plugin_processes", side_effect=RuntimeError("ps boom")),
                mock.patch.object(rg, "notify_agent", return_value=None),
                redirect_stdout(io.StringIO()),
            ):
                assert rg.main([]) == 1
            fresh_err = json.loads(status_path.read_text(encoding="utf-8"))
            assert fresh_err["disabled_plugins"] == ["skill-craft"]
            assert "disabled_plugins_stale" not in fresh_err
        finally:
            rg.SIDE_DIR, rg.LOCK_PATH, rg.STATUS_PATH, rg.PLUGINS_DIR, rg.FETCH_RETRY_DELAY_S = old


def test_print_setup_and_portable_defaults() -> None:
    import shlex
    with tempfile.TemporaryDirectory() as td:
        cfg_dir = Path(td) / "agy-cfg"
        spaced_hook = Path(td) / "dir with space" / "hook.py"
        spaced_hook.parent.mkdir(parents=True, exist_ok=True)
        spaced_hook.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
        env = dict(os.environ)
        env["ANTIGRAVITY_CONFIG_DIR"] = str(cfg_dir)
        for key in list(env):
            if key.startswith("SKILL_REFRESH_"):
                env.pop(key)
        env["SKILL_REFRESH_HOOK_SCRIPT"] = str(spaced_hook)
        done = subprocess.run(
            [PY, "-B", GATE, "--print-setup", "--tz", "UTC"],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
            check=False,
        )
        assert done.returncode == 0, f"--print-setup failed: {done.stderr}"
        assert not cfg_dir.exists(), "--print-setup must perform zero filesystem writes"
        data = json.loads(done.stdout)
        assert data["sidecar_path"] == str(cfg_dir / "sidecars" / "antigravity-skill-craft-refresh" / "sidecar.json")
        assert data["hooks_path"] == str(cfg_dir / "hooks.json")
        args = data["sidecar_json"]["args"]
        assert len(args) == 4 and args[0] == "CRON_TZ=UTC 0 * * * *" and args[2] == "-B"
        assert "/Cellar/" not in args[1], f"python_bin should not resolve into Homebrew Cellar: {args[1]}"
        assert args[3] == str(Path(GATE).resolve())
        hook_cmd = data["hooks_entry"]["skill-refresh-notice"]["PreInvocation"][0]["command"]
        assert "-IS -B" in hook_cmd and shlex.quote(str(spaced_hook.resolve())) in hook_cmd

        # Relative config dir normalizes to absolute paths; invalid --tz and --tz without --print-setup fail
        env_rel = dict(env)
        env_rel["ANTIGRAVITY_CONFIG_DIR"] = "rel-cfg"
        rel_done = subprocess.run(
            [PY, "-B", GATE, "--print-setup"],
            capture_output=True,
            text=True,
            cwd=td,
            env=env_rel,
            timeout=10,
            check=False,
        )
        assert rel_done.returncode == 0, rel_done.stderr
        rel_data = json.loads(rel_done.stdout)
        assert os.path.isabs(rel_data["hooks_path"]) and os.path.isabs(rel_data["sidecar_path"])
        assert rel_data["sidecar_json"]["args"][0] == "CRON_TZ=America/Los_Angeles 0 * * * *"

        for bad_tz in ("", "UTC 1", "../UTC"):
            bad = subprocess.run([PY, "-B", GATE, "--print-setup", "--tz", bad_tz], capture_output=True, text=True, env=env, timeout=10, check=False)
            assert bad.returncode == 2, f"expected exit 2 for bad --tz {bad_tz!r}, got {bad.returncode}"
        no_ps = subprocess.run([PY, "-B", GATE, "--tz", "UTC"], capture_output=True, text=True, env=env, timeout=10, check=False)
        assert no_ps.returncode == 2, f"expected exit 2 for --tz without --print-setup, got {no_ps.returncode}"


def test_real_large_transcript_timing() -> None:
    home = Path.home()
    brain = home / ".gemini" / "antigravity" / "brain"
    candidates = sorted(
        brain.glob("*/.system_generated/logs/transcript.jsonl"),
        key=lambda p: p.stat().st_size,
        reverse=True,
    )
    if not candidates:
        print("timing: skipped (no transcripts)")
        return
    big = candidates[0]
    size_mb = big.stat().st_size / (1024 * 1024)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        cfg_dir = home / ".gemini" / "config"
        live_ledger = cfg_dir / "sidecars" / "antigravity-skill-craft-refresh" / "skill-versions.json"
        live_status = cfg_dir / "sidecars" / "antigravity-skill-craft-refresh" / "last-status.json"
        if live_ledger.is_file():
            env["SKILL_REFRESH_PLUGINS_DIR"] = str(cfg_dir / "plugins")
            copied_ledger = Path(env["SKILL_REFRESH_LEDGER_PATH"])
            copied_ledger.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(live_ledger, copied_ledger)
            if live_status.is_file():
                shutil.copy2(live_status, Path(env["SKILL_REFRESH_STATUS_PATH"]))
        else:
            write_skill(root, "skill-craft", "shape-and-ship", "0.4.1")
            run_reconcile(env, "--force")
        art = root / "art"
        art.mkdir()
        payload = {"conversationId": "bench", "transcriptPath": str(big), "artifactDirectoryPath": str(art), "invocationNum": 0, "cwd": str(home)}
        t0 = time.monotonic()
        run_hook(env, payload)
        cold_ms = (time.monotonic() - t0) * 1000
        t1 = time.monotonic()
        run_hook(env, payload)
        warm_ms = (time.monotonic() - t1) * 1000
        print(f"timing: {big.parent.parent.parent.name[:8]} ({size_mb:.1f} MB) cold={cold_ms:.1f}ms warm={warm_ms:.1f}ms")
        assert cold_ms < 1500, f"cold scan too slow: {cold_ms:.1f}ms"
        assert warm_ms < 150, f"warm fast-path too slow: {warm_ms:.1f}ms"


def test_refresh_gate_skill_craft_resident_mcp_exemption() -> None:
    rg = load_module("rg_mcp", GATE)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        env = make_env(root)
        plugins_dir = Path(env["SKILL_REFRESH_PLUGINS_DIR"])
        sc_dir = plugins_dir / "skill-craft" / ".antigravity-plugin"
        sc_dir.mkdir(parents=True, exist_ok=True)
        (sc_dir / "plugin.json").write_text(json.dumps({"name": "skill-craft", "version": "6.34.0"}))
        status_path = Path(env["SKILL_REFRESH_STATUS_PATH"])
        z_sc = root / "sc.zip"
        sha_sc = make_plugin_zip(z_sc, "skill-craft", "6.35.0")
        catalog = {
            "plugins": [
                {
                    "name": "skill-craft",
                    "version": "6.35.0",
                    "source": {
                        "type": "archive",
                        "url": "https://github.com/whichguy/skill-craft/releases/download/skill-craft-v6.35.0/skill-craft-6.35.0.zip",
                        "sha256": sha_sc,
                    },
                }
            ]
        }
        plugin_state = {"skill-craft": {"name": "skill-craft", "version": "6.34.0", "enabled": True}}

        # Long macOS Homebrew Framework Python command lines (>240 chars) must be classified BEFORE truncation.
        qc_cmd = (
            "/opt/homebrew/Cellar/python@3.15/3.15.3/Frameworks/Python.framework/Versions/3.15/"
            "Resources/Python.app/Contents/MacOS/Python -I -B "
            f"{plugins_dir}/skill-craft/skills/question-cards/scripts/question_cards_mcp.py "
            f"--data-dir={root}/plugin_data/skill-craft"
        )
        da_cmd = (
            "/opt/homebrew/Cellar/python@3.15/3.15.3/Frameworks/Python.framework/Versions/3.15/"
            "Resources/Python.app/Contents/MacOS/Python -I -B "
            f"{plugins_dir}/skill-craft/skills/illustrated-authoring/scripts/diagram_annotator_mcp.py "
            f"--data-dir={root}/plugin_data/skill-craft"
        )
        assert len(da_cmd) > 240
        ps_out = (
            f"4741 Thu Dec 31 16:16:59 2026 {qc_cmd}\n"
            f"4742 Thu Dec 31 16:17:00 2026 {da_cmd}\n"
        )

        side_dir = Path(env["SKILL_REFRESH_STATUS_PATH"]).parent
        side_dir.mkdir(parents=True, exist_ok=True)
        with (
            mock.patch.dict(os.environ, env, clear=False),
            mock.patch.object(rg, "GEMINI_CONFIG_DIR", root / "cfg"),
            mock.patch.object(rg, "SIDE_DIR", side_dir),
            mock.patch.object(rg, "LOCK_PATH", Path(env["SKILL_REFRESH_LOCK_PATH"])),
            mock.patch.object(rg, "STATUS_PATH", status_path),
            mock.patch.object(rg, "PLUGINS_DIR", plugins_dir),
        ):
            with mock.patch.object(rg.subprocess, "run", return_value=subprocess.CompletedProcess(["ps"], 0, ps_out, "")):
                scanned = rg.scan_plugin_processes(["skill-craft"])
            assert len(scanned["skill-craft"]) == 2
            assert all(row["exempt"] is True for row in scanned["skill-craft"])
            assert all(len(row["command"]) <= 240 for row in scanned["skill-craft"])

            def fake_dl(_url: str, _sha: str, dest: Path) -> None:
                shutil.copy2(z_sc, dest)

            def fake_subproc(cmd, **kwargs):
                if cmd and cmd[0] == rg.PS_BIN:
                    return subprocess.CompletedProcess(cmd, 0, ps_out, "")
                if "--reconcile" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, '{"changed_skills": []}\n', "")
                if str(cmd[-1]).endswith("/skill-craft"):
                    (sc_dir / "plugin.json").write_text(json.dumps({"name": "skill-craft", "version": "6.35.0"}))
                    plugin_state["skill-craft"]["version"] = "6.35.0"
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with (
                mock.patch.object(rg, "fetch_remote_sha", return_value="c" * 40),
                mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                mock.patch.object(rg, "list_agy_plugins", side_effect=lambda _: json.loads(json.dumps(plugin_state))),
                mock.patch.object(rg, "download_and_verify_archive", side_effect=fake_dl),
                mock.patch.object(rg, "notify_agent", return_value=None),
                mock.patch.object(rg.subprocess, "run", side_effect=fake_subproc),
            ):
                assert rg.main([]) == 0

            saved = json.loads(status_path.read_text(encoding="utf-8"))
            assert saved["status"] == "updated"
            assert saved["reload_required"] == ["skill-craft"]
            assert saved["pending_reload"]["skill-craft"]["stale_processes"] == [
                {"pid": 4741, "lstart": "Thu Dec 31 16:16:59 2026"},
                {"pid": 4742, "lstart": "Thu Dec 31 16:17:00 2026"},
            ]

            # Non-MCP scripts under skill-craft and shiploop processes referencing MCP paths MUST still defer.
            plugin_state["skill-craft"]["version"] = "6.34.0"
            (sc_dir / "plugin.json").write_text(json.dumps({"name": "skill-craft", "version": "6.34.0"}))
            for blocking_ps in (
                f"5001 Thu Dec 31 16:20:00 2026 python3 {plugins_dir}/skill-craft/skills/shape-and-ship/scripts/acceptance.py\n",
                f"5002 Thu Dec 31 16:20:00 2026 python3 {plugins_dir}/shiploop/skills/shiploop/scripts/shiploop inspect {plugins_dir}/skill-craft/skills/illustrated-authoring/scripts/diagram_annotator_mcp.py\n",
            ):
                def fake_block_ps(cmd, _out=blocking_ps, **kwargs):
                    if cmd and cmd[0] == rg.PS_BIN:
                        return subprocess.CompletedProcess(cmd, 0, _out, "")
                    raise AssertionError(f"unexpected subprocess call during deferred-live: {cmd}")

                with (
                    mock.patch.object(rg, "fetch_remote_sha", return_value="c" * 40),
                    mock.patch.object(rg, "fetch_remote_catalog", return_value=rg.parse_catalog_manifest(catalog)),
                    mock.patch.object(rg, "resolve_agy", return_value="/fake/agy"),
                    mock.patch.object(rg, "list_agy_plugins", side_effect=lambda _: json.loads(json.dumps(plugin_state))),
                    mock.patch.object(rg.subprocess, "run", side_effect=fake_block_ps),
                ):
                    assert rg.main([]) == 0
                deferred = json.loads(status_path.read_text(encoding="utf-8"))
                assert deferred["status"] == "deferred-live"
                assert deferred["live_processes"]
                assert all("exempt" not in row for row in deferred["live_processes"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", action="store_true", help="include opt-in real-transcript timing benchmark")
    args = parser.parse_args()
    tests = [
        test_cold_start_and_bounded_two_notice_pilot,
        test_v1_to_v2_migration_and_busy_pending_committed,
        test_start_line_byte_offset_and_failed_reads,
        test_h2_relative_path_and_parallel_step_index_pairing,
        test_user_input_clears_pending_positional_and_fallback_lock_determinism,
        test_dynamic_tracked_plugins_and_0skill_ignored,
        test_m2_edge_cases_formats_yaml_and_cli_guards,
        test_status_strictly_read_only_and_classification,
        test_refresh_gate_catalog_validation_and_dry_run_zero_writes,
        test_safe_extract_archive_checks,
        test_refresh_gate_staging_mcp_reload_disablement_and_errors,
        test_refresh_gate_skill_craft_resident_mcp_exemption,
        test_refresh_gate_deferred_live_ps_and_download,
        test_refresh_gate_transient_retry_and_suppression,
        test_print_setup_and_portable_defaults,
    ]
    if args.bench:
        tests.append(test_real_large_transcript_timing)
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"ALL {len(tests)} TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
