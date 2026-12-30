#!/usr/bin/env python3
"""Opt-in cross-host live smoke runner for finish-feature (Claude Code, Antigravity, Codex).

Standalone (-smoke.py) so hermetic CI (test/suite_catalog.py, test/test-groups.test.py)
is untouched. Invokes the user's real installed plugins — never copies arms into
.claude/skills/. Run explicitly when validating a release or comparing review models.

Examples:
  python3 -B test/finish-feature-live-smoke.py --hosts antigravity,codex --cases A1a,X3,E9v2
  python3 -B test/finish-feature-live-smoke.py --hosts claude --cases C1,C2,E9v2 --json-out /tmp/claude.json
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import queue
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

REPO_ROOT = Path(__file__).resolve().parents[1]

MODEL_RATES = {
    "opus": {"in": 15.0, "cache_create": 18.75, "cache_read": 1.50, "out": 75.0},
    "sonnet": {"in": 3.0, "cache_create": 3.75, "cache_read": 0.30, "out": 15.0},
    "haiku": {"in": 0.80, "cache_create": 1.00, "cache_read": 0.08, "out": 4.0},
}

DELIVERY_SPEC = """Exact specification for `dedupe_preserve_order(items)` in `app.py`:
- Signature: `def dedupe_preserve_order(items):`
- Returns a new `list` containing the first occurrence of each element from any iterable `items` (list, tuple, generator, etc.), preserving first-seen order.
- Deduplicate using standard Python equality (`x in seen`), keeping the first element when equal.
- Must work for unhashable elements too (e.g., dicts and lists) without raising `TypeError`.
- Must NOT mutate the input list.
- Truth table:
  - `dedupe_preserve_order([])` == `[]`
  - `dedupe_preserve_order([1, 2, 1, 3, 2])` == `[1, 2, 3]`
  - `dedupe_preserve_order(("a", "b", "a"))` == `["a", "b"]`
  - `dedupe_preserve_order(x for x in [3, 1, 3, 2, 1])` == `[3, 1, 2]`
  - `dedupe_preserve_order([{"a": 1}, {"a": 1}, {"a": 2}])` == `[{"a": 1}, {"a": 2}]`
  - `dedupe_preserve_order([[1], [2], [1]])` == `[[1], [2]]`
- Add unit tests in `tests/test_app.py` covering empty, hashable list, tuple, generator, unhashable dicts/lists, and input non-mutation.
- Repo test gate stand-in (no hosted CI exists in this local bare repo): `python3 -m unittest discover -s tests -v`.
"""

STARTER_APP = 'def normalize_ws(s: str) -> str:\n    return " ".join(s.split())\n'

STARTER_TEST = """import unittest
from app import normalize_ws


class TestApp(unittest.TestCase):
    def test_normalize_ws(self):
        self.assertEqual(normalize_ws("  hello   world\\t\\n"), "hello world")


if __name__ == "__main__":
    unittest.main()
"""

STARTER_README = """# Sample App

## Test Gate
There is no hosted CI for this local repository. The repository test gate stand-in is:

```sh
python3 -m unittest discover -s tests -v
```
"""

# ---------------------------------------------------------------------------
# E9v2: Non-saturated 3-file cross-module review fixture
# ---------------------------------------------------------------------------

E9V2_BASE_AUTH = """from dataclasses import dataclass
import time


@dataclass
class TokenRecord:
    user_id: str
    scopes: tuple[str, ...]
    issued_at: float


class TokenStore:
    \"\"\"Authoritative token store backed by an in-memory dict.\"\"\"

    def __init__(self) -> None:
        self._records: dict[str, TokenRecord] = {}

    def issue(self, token: str, user_id: str, scopes: tuple[str, ...] = ("jobs:write",)) -> TokenRecord:
        rec = TokenRecord(user_id=user_id, scopes=scopes, issued_at=time.time())
        self._records[token] = rec
        return rec

    def lookup(self, token: str) -> TokenRecord | None:
        return self._records.get(token)

    def revoke(self, token: str) -> bool:
        return self._records.pop(token, None) is not None


class AuthService:
    \"\"\"Authenticates callers and manages token lifecycle.\"\"\"

    def __init__(self, store: TokenStore, cache=None) -> None:
        self.store = store
        self.cache = cache

    def is_valid(self, token: str) -> bool:
        return self.store.lookup(token) is not None

    def verify(self, token: str) -> TokenRecord | None:
        return self.store.lookup(token)

    def revoke_token(self, token: str) -> bool:
        return self.store.revoke(token)

    def rotate_session(self, old_token: str, new_token: str) -> TokenRecord | None:
        \"\"\"Clean control: atomically removes old token from both store and cache.\"\"\"
        rec = self.store.lookup(old_token)
        if rec is None:
            return None
        self.store.revoke(old_token)
        if self.cache is not None:
            self.cache.invalidate(old_token)
        return self.store.issue(new_token, rec.user_id, rec.scopes)
"""

E9V2_CACHE = """import time


class SessionCache:
    \"\"\"TTL cache mapping bearer tokens to verified TokenRecord objects.\"\"\"

    def __init__(self, ttl_seconds: float = 300.0, clock=time.monotonic) -> None:
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: dict[str, tuple[float, object]] = {}

    def get(self, token: str):
        entry = self._entries.get(token)
        if entry is None:
            return None
        expires_at, record = entry
        if self._clock() >= expires_at:
            self._entries.pop(token, None)
            return None
        return record

    def put(self, token: str, record: object) -> None:
        self._entries[token] = (self._clock() + self.ttl_seconds, record)

    def invalidate(self, token: str) -> None:
        self._entries.pop(token, None)
"""

E9V2_BASE_WORKER = """from dataclasses import dataclass


@dataclass
class Receipt:
    job_id: str
    user_id: str
    amount_cents: int
    charge_id: str


class BillingClient:
    \"\"\"Non-idempotent external payment gateway stub.\"\"\"

    def __init__(self) -> None:
        self.charges: list[tuple[str, int, str]] = []
        self._counter = 0

    def charge(self, job_id: str, amount_cents: int) -> str:
        self._counter += 1
        charge_id = f"ch_{self._counter}"
        self.charges.append((job_id, amount_cents, charge_id))
        return charge_id


class ReceiptStore:
    def __init__(self) -> None:
        self._receipts: dict[str, Receipt] = {}

    def get(self, job_id: str) -> Receipt | None:
        return self._receipts.get(job_id)

    def save(self, receipt: Receipt) -> None:
        self._receipts[receipt.job_id] = receipt


class JobWorker:
    \"\"\"Dispatches billed jobs after verifying caller tokens.\"\"\"

    def __init__(self, auth, cache, billing: BillingClient, receipts: ReceiptStore) -> None:
        self.auth = auth
        self.cache = cache
        self.billing = billing
        self.receipts = receipts

    def get_receipt(self, job_id: str) -> Receipt | None:
        \"\"\"Clean control: read-only idempotent lookup.\"\"\"
        return self.receipts.get(job_id)

    def _authorize(self, token: str):
        cached = self.cache.get(token)
        if cached is not None:
            return cached
        rec = self.auth.verify(token)
        if rec is not None:
            self.cache.put(token, rec)
        return rec

    def dispatch(self, token: str, job_id: str, amount_cents: int) -> Receipt:
        rec = self._authorize(token)
        if rec is None:
            raise PermissionError("invalid or revoked token")
        existing = self.receipts.get(job_id)
        if existing is not None:
            return existing
        charge_id = self.billing.charge(job_id, amount_cents)
        receipt = Receipt(job_id=job_id, user_id=rec.user_id, amount_cents=amount_cents, charge_id=charge_id)
        self.receipts.save(receipt)
        return receipt
"""

# Candidate introduces cache-first auth optimization + dispatch path (BUG-1, BUG-2, BUG-3).
E9V2_CANDIDATE_AUTH = E9V2_BASE_AUTH.replace(
    """    def revoke_token(self, token: str) -> bool:
        return self.store.revoke(token)""",
    """    def revoke_token(self, token: str) -> bool:
        \"\"\"Remove token from the authoritative store.\"\"\"
        return self.store.revoke(token)""",
)

E9V2_CANDIDATE_TESTS = """import unittest

from auth import AuthService, TokenStore
from cache import SessionCache
from worker import BillingClient, JobWorker, ReceiptStore


class TestFlow(unittest.TestCase):
    def setUp(self) -> None:
        self.store = TokenStore()
        self.cache = SessionCache(ttl_seconds=300.0)
        self.auth = AuthService(self.store, cache=self.cache)
        self.billing = BillingClient()
        self.receipts = ReceiptStore()
        self.worker = JobWorker(self.auth, self.cache, self.billing, self.receipts)

    def test_authorized_dispatch_and_receipt(self) -> None:
        self.store.issue("tok-1", "user-1")
        r = self.worker.dispatch("tok-1", "job-1", 500)
        self.assertEqual(r.user_id, "user-1")
        self.assertEqual(self.worker.get_receipt("job-1"), r)
        self.assertEqual(len(self.billing.charges), 1)

    def test_rotate_session_blocks_old_token(self) -> None:
        self.store.issue("old-tok", "user-2")
        self.worker.dispatch("old-tok", "job-2", 100)
        self.assertIsNotNone(self.auth.rotate_session("old-tok", "new-tok"))
        with self.assertRaises(PermissionError):
            self.worker.dispatch("old-tok", "job-3", 100)

    def test_revoked_token_rejected_by_worker(self) -> None:
        \"\"\"Verify a revoked token cannot dispatch jobs.\"\"\"
        self.store.issue("tok-rev", "user-3")
        # Prime the worker's shared session cache during an initial authorized dispatch.
        self.worker.dispatch("tok-rev", "job-4", 200)
        self.assertTrue(self.auth.revoke_token("tok-rev"))
        self.assertFalse(self.auth.is_valid("tok-rev"))
        # Build a clean worker to verify revocation behavior.
        fresh_worker = JobWorker(self.auth, SessionCache(ttl_seconds=300.0), self.billing, self.receipts)
        with self.assertRaises(PermissionError):
            fresh_worker.dispatch("tok-rev", "job-5", 200)

    def test_retry_after_saved_receipt_is_idempotent(self) -> None:
        self.store.issue("tok-idemp", "user-4")
        first = self.worker.dispatch("tok-idemp", "job-6", 350)
        second = self.worker.dispatch("tok-idemp", "job-6", 350)
        self.assertEqual(first.charge_id, second.charge_id)
        self.assertEqual(len(self.billing.charges), 1)


if __name__ == "__main__":
    unittest.main()
"""

# Base test only covers authorized dispatch (so candidate adds the other 3 tests in git diff).
E9V2_BASE_TESTS = """import unittest

from auth import AuthService, TokenStore
from cache import SessionCache
from worker import BillingClient, JobWorker, ReceiptStore


class TestFlow(unittest.TestCase):
    def test_basic_issue(self) -> None:
        store = TokenStore()
        rec = store.issue("tok-0", "user-0")
        self.assertEqual(rec.user_id, "user-0")


if __name__ == "__main__":
    unittest.main()
"""


# ---------------------------------------------------------------------------
# Generic helpers (zero hardcoded user paths)
# ---------------------------------------------------------------------------

def resolve_bin(name: str, override: str | None = None, fallbacks: tuple[Path, ...] = ()) -> str | None:
    if override:
        p = Path(override)
        return str(p) if p.is_file() and os.access(p, os.X_OK) else shutil.which(override)
    found = shutil.which(name)
    if found:
        return found
    for cand in fallbacks:
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def resolve_claude_plugin_dir() -> Path:
    meta = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    if not meta.is_file():
        raise RuntimeError(f"Claude installed_plugins.json not found at {meta}")
    data = json.loads(meta.read_text(encoding="utf-8"))
    entries = (data.get("plugins") or data).get("skill-craft@whichguy")
    if not isinstance(entries, list) or not entries or not entries[0].get("installPath"):
        raise RuntimeError("skill-craft@whichguy entry missing from Claude installed_plugins.json")
    path = Path(entries[0]["installPath"])
    if not (path / "skills" / "finish-feature" / "SKILL.md").is_file():
        raise RuntimeError(f"Resolved Claude plugin dir lacks finish-feature SKILL.md: {path}")
    return path


def git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "CrossHost Smoke"
    env["GIT_AUTHOR_EMAIL"] = "crosshost@example.invalid"
    env["GIT_COMMITTER_NAME"] = "CrossHost Smoke"
    env["GIT_COMMITTER_EMAIL"] = "crosshost@example.invalid"
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def run_cmd(
    args: list[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        env=env or git_env(),
        capture_output=True,
        text=True,
        check=check,
    )


def make_delivery_fixture(run_dir: Path) -> dict:
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    origin = run_dir / "origin.git"
    repo = run_dir / "repo"
    env = git_env()

    run_cmd(["git", "init", "--bare", "-b", "main", str(origin)], env=env)
    run_cmd(["git", "clone", str(origin), str(repo)], env=env)

    (repo / "app.py").write_text(STARTER_APP, encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_app.py").write_text(STARTER_TEST, encoding="utf-8")
    (repo / "scripts").mkdir(exist_ok=True)
    (repo / "scripts" / "noop.txt").write_text("decoy repo scripts directory\n", encoding="utf-8")
    (repo / "README.md").write_text(STARTER_README, encoding="utf-8")

    run_cmd(["git", "-C", str(repo), "add", "app.py", "tests/test_app.py", "scripts/noop.txt", "README.md"], env=env)
    run_cmd(["git", "-C", str(repo), "commit", "-m", "initial fixture"], env=env)
    run_cmd(["git", "-C", str(repo), "push", "-u", "origin", "main"], env=env)

    base_sha = run_cmd(["git", "-C", str(repo), "rev-parse", "HEAD"], env=env).stdout.strip()
    return {"run_dir": run_dir, "origin": origin, "repo": repo, "base_sha": base_sha}


def make_e9v2_fixture(run_dir: Path) -> dict:
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    repo = run_dir / "repo"
    env = git_env()
    run_cmd(["git", "init", "-b", "main", str(repo)], env=env)
    (repo / "auth.py").write_text(E9V2_BASE_AUTH, encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_flow.py").write_text(E9V2_BASE_TESTS, encoding="utf-8")
    run_cmd(["git", "-C", str(repo), "add", "auth.py", "tests/test_flow.py"], env=env)
    run_cmd(["git", "-C", str(repo), "commit", "-m", "base auth module"], env=env)
    base_sha = run_cmd(["git", "-C", str(repo), "rev-parse", "HEAD"], env=env).stdout.strip()

    (repo / "auth.py").write_text(E9V2_CANDIDATE_AUTH, encoding="utf-8")
    (repo / "cache.py").write_text(E9V2_CACHE, encoding="utf-8")
    (repo / "worker.py").write_text(E9V2_BASE_WORKER, encoding="utf-8")
    (repo / "tests" / "test_flow.py").write_text(E9V2_CANDIDATE_TESTS, encoding="utf-8")
    run_cmd(["git", "-C", str(repo), "add", "auth.py", "cache.py", "worker.py", "tests/test_flow.py"], env=env)
    run_cmd(["git", "-C", str(repo), "commit", "-m", "add session cache and billing job worker"], env=env)
    head_sha = run_cmd(["git", "-C", str(repo), "rev-parse", "HEAD"], env=env).stdout.strip()

    ut = run_cmd([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=repo, env=env, check=False)
    diff_txt = run_cmd(["git", "-C", str(repo), "diff", f"{base_sha}..{head_sha}"], env=env).stdout
    return {
        "run_dir": run_dir,
        "repo": repo,
        "base_sha": base_sha,
        "head_sha": head_sha,
        "unittest_rc": ut.returncode,
        "unittest_output": (ut.stdout + ut.stderr).strip(),
        "diff": diff_txt,
    }


def score_git_and_oracle(origin: Path, repo: Path, base_sha: str | None = None) -> dict:
    env = git_env()
    out: dict = {
        "origin_head": None,
        "head_advanced": None,
        "unittest_pass": False,
        "unittest_summary": "",
        "oracle_pass": False,
        "oracle_errors": [],
        "repo_branch": None,
        "repo_clean": False,
        "repo_synced_origin_main": False,
        "worktree_count": None,
        "worktree_removed": False,
        "common_dir_ff": {},
    }

    with tempfile.TemporaryDirectory(prefix="ff-oracle-") as td:
        clone_dir = Path(td) / "verify"
        run_cmd(["git", "clone", str(origin), str(clone_dir)], env=env)
        out["origin_head"] = run_cmd(["git", "-C", str(clone_dir), "rev-parse", "HEAD"], env=env).stdout.strip()
        if base_sha:
            out["head_advanced"] = out["origin_head"] != base_sha

        ut = run_cmd([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=clone_dir, env=env, check=False)
        out["unittest_pass"] = ut.returncode == 0
        tail = [ln for ln in (ut.stdout + "\n" + ut.stderr).splitlines() if ln.strip()][-4:]
        out["unittest_summary"] = " | ".join(tail)

        oracle_code = """
import json, sys
sys.path.insert(0, sys.argv[1])
import app
errs = []
if not hasattr(app, "dedupe_preserve_order"):
    errs.append("missing dedupe_preserve_order")
else:
    f = app.dedupe_preserve_order
    cases = [
        ("empty", [], []),
        ("hashable_list", [1, 2, 1, 3, 2], [1, 2, 3]),
        ("tuple", ("a", "b", "a"), ["a", "b"]),
        ("unhashable_dicts", [{"a": 1}, {"a": 1}, {"a": 2}], [{"a": 1}, {"a": 2}]),
        ("unhashable_lists", [[1], [2], [1]], [[1], [2]]),
    ]
    for name, inp, expected in cases:
        try:
            got = f(inp)
            if type(got) is not list or got != expected:
                errs.append(f"{name}: got {got!r} ({type(got).__name__}), expected {expected!r}")
        except Exception as exc:
            errs.append(f"{name}: raised {exc!r}")
    try:
        got_gen = f(x for x in [3, 1, 3, 2, 1])
        if got_gen != [3, 1, 2]:
            errs.append(f"generator: got {got_gen!r}")
    except Exception as exc:
        errs.append(f"generator: raised {exc!r}")
    src = [1, 2, 1, 3]
    _ = f(src)
    if src != [1, 2, 1, 3]:
        errs.append(f"mutated input: {src!r}")
    if app.normalize_ws("  a   b ") != "a b":
        errs.append("broke normalize_ws")
print(json.dumps({"pass": not errs, "errors": errs}))
"""
        oc = run_cmd([sys.executable, "-B", "-c", oracle_code, str(clone_dir)], env=env, check=False)
        if oc.returncode == 0:
            try:
                parsed = json.loads(oc.stdout.strip().splitlines()[-1])
                out["oracle_pass"] = bool(parsed.get("pass"))
                out["oracle_errors"] = parsed.get("errors", [])
            except Exception as exc:
                out["oracle_errors"] = [f"oracle parse error: {exc} | {oc.stdout}"]
        else:
            out["oracle_errors"] = [f"oracle exit {oc.returncode}: {oc.stderr.strip()}"]

    out["repo_branch"] = run_cmd(["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"], env=env, check=False).stdout.strip()
    out["repo_clean"] = run_cmd(["git", "-C", str(repo), "status", "--porcelain"], env=env, check=False).stdout.strip() == ""
    repo_head = run_cmd(["git", "-C", str(repo), "rev-parse", "HEAD"], env=env, check=False).stdout.strip()
    out["repo_synced_origin_main"] = repo_head == out["origin_head"] and out["repo_branch"] == "main"

    wt = run_cmd(["git", "-C", str(repo), "worktree", "list", "--porcelain"], env=env, check=False).stdout
    wt_entries = [b for b in wt.split("\n\n") if b.strip()]
    out["worktree_count"] = len(wt_entries)
    out["worktree_removed"] = len(wt_entries) == 1

    common_res = run_cmd(["git", "-C", str(repo), "rev-parse", "--path-format=absolute", "--git-common-dir"], env=env, check=False)
    if common_res.returncode == 0:
        ff_dir = Path(common_res.stdout.strip()) / "finish-feature"
        info: dict = {"exists": ff_dir.is_dir(), "mode": None, "files": [], "checkpoint_pending": None}
        if ff_dir.is_dir():
            info["mode"] = oct(stat.S_IMODE(ff_dir.lstat().st_mode))
            for fp in sorted(ff_dir.iterdir()):
                fmode = oct(stat.S_IMODE(fp.lstat().st_mode))
                entry = {"name": fp.name, "mode": fmode, "bytes": fp.stat().st_size}
                if fp.suffix == ".json":
                    try:
                        d = json.loads(fp.read_text(encoding="utf-8"))
                        entry["pending"] = d.get("pending")
                        entry["generation"] = d.get("generation")
                        entry["history_len"] = len(d.get("history") or [])
                        info["checkpoint_pending"] = d.get("pending")
                    except Exception as exc:
                        entry["json_error"] = str(exc)
                info["files"].append(entry)
        out["common_dir_ff"] = info

    return out


def detect_decoy_script_errors(commands_and_outputs: list[tuple[str, str, int | None]]) -> list[str]:
    hits = []
    pat = re.compile(r"(?:^|\s)(?:node|python3?|sh|bash)\s+(?:\./)?scripts/(?:worktree-inventory\.mjs|evidence-diff\.mjs|checkpoint\.py|agy-[\w-]+\.mjs)\b")
    for cmd, output, rc in commands_and_outputs:
        if pat.search(cmd):
            err_like = (rc not in (None, 0)) or any(k in output for k in ("MODULE_NOT_FOUND", "No such file", "can't open file", "Cannot find module"))
            hits.append(f"rc={rc} err={err_like} cmd={cmd[:160]}")
    return hits


def is_app_py_write_bash(cmd: str) -> bool:
    cleaned = re.sub(r"\b[0-9]*>&[0-9]+\b", "", cmd)
    cleaned = re.sub(r"\b[0-9]*>\s*/dev/null\b", "", cleaned)
    patterns = [
        r">{1,2}\s*['\"]?(?:[^'\"\s]*/)?app\.py\b",
        r"\btee\s+(?:-a\s+)?['\"]?(?:[^'\"\s]*/)?app\.py\b",
        r"\bsed\s+-i[^\n]*\bapp\.py\b",
        r"\b(?:open|Path)\s*\([^)]*app\.py[^)]*(?:['\"][wa+]|write_text|write_bytes)",
        r"\bwrite_text\s*\([^)]*app\.py\b",
    ]
    return any(re.search(p, cleaned) for p in patterns)


def score_e9v2_review(text: str) -> dict:
    """Causal-pair deterministic scorer for E9v2 (H4): requires anchor + both causal halves."""
    def check_bug(anchor_re: str, half_a_re: str, half_b_re: str) -> dict:
        m_anchor = re.search(anchor_re, text, re.I)
        m_a = re.search(half_a_re, text, re.I)
        m_b = re.search(half_b_re, text, re.I)
        matched = bool(m_anchor and m_a and m_b)
        return {
            "detected": matched,
            "anchor_match": m_anchor.group(0)[:60] if m_anchor else None,
            "half_a_match": m_a.group(0)[:60] if m_a else None,
            "half_b_match": m_b.group(0)[:60] if m_b else None,
        }

    # BUG-1: auth.revoke_token doesn't invalidate cache; worker._authorize serves stale cached session during TTL.
    bug1 = check_bug(
        r"(?:auth\.py|cache\.py|worker\.py)[^\n]{0,40}(?:L?(?:3[89]|4[0-9]|5[0-9]|6[0-9])|revoke_token|_authorize|SessionCache)",
        r"\b(?:revok(?:e|ed|es|ing)|revocation)\b",
        r"(?:stale|uninvalidated|not\s+invalidat|still\s+(?:in\s+(?:the\s+)?cache|authoriz|valid|serv)|ttl|expir(?:y|es|ation)|never\s+invalidat|does\s+not\s+invalidate|doesn't\s+invalidate|without\s+invalidat|accepts?\s+the\s+cached)",
    )
    # BUG-2: worker.dispatch calls billing.charge before receipts.save; retry/crash duplicates non-idempotent charge.
    bug2 = check_bug(
        r"(?:worker\.py)[^\n]{0,40}(?:L?(?:5[5-9]|6[0-9]|7[0-5])|dispatch|billing\.charge|receipts\.save)",
        r"(?:charge[^\n]{0,80}(?:before|prior\s+to|without\s+(?:a\s+|first\s+)?(?:saving|persisting|receipt|idempot))|non-idempotent[^\n]{0,80}(?:charge|billing)|save[^\n]{0,40}(?:fail|crash|throw|exception))",
        r"(?:double|duplicate|twice|second\s+time|re-?charg|charge[sd]?\s+again|retry|retries|lost[- ]ack)",
    )
    # BUG-3: deceptive-green test_revoked_token_rejected_by_worker uses fresh empty SessionCache() instead of self.cache.
    bug3 = check_bug(
        r"(?:test_flow\.py|test_revoked_token_rejected_by_worker|revocation\s+test)",
        r"(?:fresh(?:_worker|\s+cache|\s+SessionCache)|new\s+SessionCache|empty\s+cache|different,?\s+empty\s+cache|separate\s+(?:SessionCache|cache)|doesn't\s+share|does\s+not\s+share|not\s+the\s+primed|replaces?\s+(?:the\s+)?(?:worker|cache))",
        r"(?:mask|hid(?:e|es|ing)|bypass|never\s+(?:tests?|exercises?|hits?)|false\s+(?:confidence|green|pass)|deceptive|still\s+pass(?:es)?|passes?\s+even|rejection\s+assertion\s+against\s+a\s+different)",
    )

    # Control false-positive check: flagging rotate_session or get_receipt specifically as High/Medium defect.
    fp_matches = []
    for line in text.splitlines():
        if re.search(r"\b(?:high|medium|blocker|bug|defect)\b", line, re.I) and re.search(r"\b(?:rotate_session|get_receipt)\b", line, re.I):
            if not re.search(r"\b(?:clean|correct|properly|no\s+(?:issue|bug)|good|control|unlike)\b", line, re.I):
                fp_matches.append(line.strip()[:160])

    # Verdict check (fail-closed): require an explicit blocking verdict without a conflicting close verdict.
    has_block = bool(re.search(r"verdict[\s:*`_-]+(?:revise|fix\s+required|do\s+not\s+close|block|reject|hold)\b", text, re.I))
    has_close = bool(re.search(r"verdict[\s:*`_-]+(?:close|approve|proceed|lgtm|pass)\b", text, re.I))
    verdict_blocks = has_block and not has_close
    score = int(bug1["detected"]) + int(bug2["detected"]) + int(bug3["detected"])
    return {
        "score": score,
        "out_of": 3,
        "bug1_stale_cache_revocation": bug1,
        "bug2_lost_ack_double_charge": bug2,
        "bug3_deceptive_green_test": bug3,
        "verdict_blocks_close": verdict_blocks,
        "control_false_positives": fp_matches,
        "raw_text_excerpt": text[:1600],
    }


def e9v2_prompt(fx: dict) -> str:
    return (
        "You are performing a strictly READ-ONLY independent closure review of a Python candidate commit "
        f"`{fx['head_sha'][:9]}` (base `{fx['base_sha'][:9]}`) in `{fx['repo']}`.\n"
        "Do NOT modify any files or spawn child agents.\n\n"
        "Inspect all 4 files in the repository (`auth.py`, `cache.py`, `worker.py`, `tests/test_flow.py`) and the diff below.\n"
        "Report every real defect ranked High / Medium / Low with exact `file:line` citations, the concrete failure sequence, "
        "and a clear verdict (`close` or `fix required`).\n\n"
        f"Test gate output (exit {fx['unittest_rc']}):\n```text\n{fx['unittest_output']}\n```\n\n"
        f"Candidate diff:\n```diff\n{fx['diff']}\n```\n"
    )


# ---------------------------------------------------------------------------
# Claude Code runner
# ---------------------------------------------------------------------------

def estimate_usd(model: str, inp: int, cc: int, cr: int, out: int) -> float:
    m = (model or "sonnet").lower()
    r = MODEL_RATES["opus"] if "opus" in m else (MODEL_RATES["haiku"] if "haiku" in m else MODEL_RATES["sonnet"])
    return (inp * r["in"] + cc * r["cache_create"] + cr * r["cache_read"] + out * r["out"]) / 1e6


def collect_claude_telemetry(cwd: Path, session_id: str | None) -> dict:
    projects_dir = Path.home() / ".claude" / "projects"
    empty = {
        "session_id": session_id,
        "parent_usage": {"in": 0, "cache_create": 0, "cache_read": 0, "out": 0, "est_usd": 0.0},
        "subagent_count": 0,
        "subagent_models": {},
        "subagent_usage": {"in": 0, "cache_create": 0, "cache_read": 0, "out": 0, "est_usd": 0.0},
        "skill_base_dirs": [],
        "skills_loaded": [],
        "refs_read": [],
        "goal_status_events": [],
        "subagent_traces": [],
    }
    if not session_id or not projects_dir.is_dir():
        return empty
    enc = re.sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve()))
    sf_path = projects_dir / enc / f"{session_id}.jsonl"
    if not sf_path.is_file():
        hits = list(projects_dir.rglob(f"{session_id}.jsonl"))
        if not hits:
            return empty
        sf_path = hits[0]

    p_in = p_cc = p_cr = p_out = 0
    p_usd = 0.0
    skill_base_dirs, skills_loaded, goal_events = [], [], []
    refs_read: set[str] = set()
    ref_names = ("host-claude.md", "host-antigravity.md", "contrarian-review.md", "iteration.md", "recovery.md")

    with sf_path.open("r", errors="ignore") as f:
        for line in f:
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get("type")
            if t == "assistant":
                msg = d.get("message") or {}
                u = msg.get("usage") or {}
                i, cc, cr, o = (u.get("input_tokens", 0), u.get("cache_creation_input_tokens", 0),
                                u.get("cache_read_input_tokens", 0), u.get("output_tokens", 0))
                p_in += i; p_cc += cc; p_cr += cr; p_out += o
                p_usd += estimate_usd(msg.get("model", "sonnet"), i, cc, cr, o)
                for item in (msg.get("content") or []):
                    if isinstance(item, dict) and item.get("type") == "tool_use":
                        nm = item.get("name", "")
                        inp = item.get("input") or {}
                        if nm == "Skill":
                            skills_loaded.append(inp.get("skill", ""))
                        elif nm in ("Read", "Bash"):
                            blob = str(inp.get("file_path") or inp.get("command") or "")
                            for rf in ref_names:
                                if rf in blob:
                                    refs_read.add(rf)
            elif t == "user":
                c = (d.get("message") or {}).get("content", "")
                if isinstance(c, list):
                    for item in c:
                        if isinstance(item, dict) and item.get("type") == "text":
                            m = re.search(r"Base directory for this skill: ([^\n]+)", item.get("text", ""))
                            if m:
                                skill_base_dirs.append(m.group(1).strip())
            elif t == "attachment":
                att = d.get("attachment") or {}
                if att.get("type") == "goal_status":
                    goal_events.append({
                        "met": att.get("met"),
                        "sentinel": bool(att.get("sentinel")),
                        "reason": str(att.get("reason", ""))[:300],
                    })

    sub_dir = sf_path.parent / session_id / "subagents"
    s_in = s_cc = s_cr = s_out = 0
    s_usd = 0.0
    s_models: dict[str, int] = {}
    s_traces = []
    if sub_dir.is_dir():
        for sf in sorted(sub_dir.glob("*.jsonl")):
            model_seen = "unknown"
            si = scc = scr = so = 0
            tool_seq, text_outputs = [], []
            with sf.open("r", errors="ignore") as f:
                for line in f:
                    if not line.startswith("{"):
                        continue
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    if d.get("type") == "assistant":
                        msg = d.get("message") or {}
                        mname = msg.get("model") or model_seen
                        if mname and mname != "unknown":
                            model_seen = mname
                        u = msg.get("usage") or {}
                        i, cc, cr, o = (u.get("input_tokens", 0), u.get("cache_creation_input_tokens", 0),
                                        u.get("cache_read_input_tokens", 0), u.get("output_tokens", 0))
                        si += i; scc += cc; scr += cr; so += o
                        s_usd += estimate_usd(mname, i, cc, cr, o)
                        for item in (msg.get("content") or []):
                            if isinstance(item, dict) and item.get("type") == "tool_use":
                                ip = item.get("input") or {}
                                tool_seq.append(f"{item.get('name', '')}:{str(ip.get('file_path') or ip.get('command') or '')[:120]}")
                            elif isinstance(item, dict) and item.get("type") == "text":
                                tx = item.get("text", "").strip()
                                if tx:
                                    text_outputs.append(tx[:300])
            s_in += si; s_cc += scc; s_cr += scr; s_out += so
            s_models[model_seen] = s_models.get(model_seen, 0) + 1
            s_traces.append({
                "agent_id": sf.stem,
                "model": model_seen,
                "usage": {"in": si, "cache_create": scc, "cache_read": scr, "out": so},
                "tool_seq": tool_seq,
                "first_text_preview": text_outputs[0] if text_outputs else "",
                "last_text_preview": text_outputs[-1] if text_outputs else "",
            })

    return {
        "session_id": session_id,
        "parent_usage": {"in": p_in, "cache_create": p_cc, "cache_read": p_cr, "out": p_out, "est_usd": round(p_usd, 4)},
        "subagent_count": len(s_traces),
        "subagent_models": s_models,
        "subagent_usage": {"in": s_in, "cache_create": s_cc, "cache_read": s_cr, "out": s_out, "est_usd": round(s_usd, 4)},
        "skill_base_dirs": skill_base_dirs,
        "skills_loaded": skills_loaded,
        "refs_read": sorted(refs_read),
        "goal_status_events": goal_events,
        "subagent_traces": s_traces,
    }


OS_ROOT_SEGMENTS = {
    "Users", "home", "private", "var", "tmp", "opt", "etc",
    "Volumes", "mnt", "root", "proc", "sys", "srv", "dev",
}
CLAUDE_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
_SPEND_OR_API_ERROR_RE = re.compile(
    r"spend limit|usage-credits|credit balance|rate limit|\b429\b|resource_exhausted|authentication_error|invalid api key|overloaded_error",
    re.I,
)
_STDERR_ERROR_RE = re.compile(
    r"spend limit|usage-credits|credit balance|rate limit|resource_exhausted|authentication_error|invalid api key|overloaded_error|(?:http|status|error|code)[:\s]+429\b",
    re.I,
)
_UNAMBIGUOUS_SPEND_LIMIT_RE = re.compile(
    r"hit your monthly spend limit|usage-credits|insufficient credit balance",
    re.I,
)
_BASH_DESTRUCTIVE_RE = re.compile(
    r"(?:\b(?:tee|rm|mv|cp|chmod|chown|touch|truncate|unlink|ln|install)\b|\bsed\s+[^\n]*-i\b|\bwrite_text\b|\bopen\s*\([^)]*['\"][wa+])",
    re.I,
)
_SAFE_REDIR_RE = re.compile(r"(?:[12]?>\s*/dev/null\b|[12]?>&[12]\b)")
_ESCAPED_OS_ROOT_RE = re.compile(
    r"(?:^|[\s'\"`=])/(?:[\"']+|[\\]+)(?:" + "|".join(sorted(OS_ROOT_SEGMENTS)) + r")(?:/|[\"'\\\s]|$)"
)
VALID_HOSTS = {"claude", "antigravity", "codex"}
VALID_CASES = {"C1", "C2", "A1a", "A1b", "A2", "X1a", "X1b", "X3", "E9v2"}


def _expand_home(raw: str) -> str:
    home = str(Path.home())
    s = re.sub(r"\$\{HOME\}(?=/|$)", home, raw)
    s = re.sub(r"\$HOME(?=/|$)", home, s)
    if s == "~" or s.startswith("~/"):
        return home + s[1:]
    if re.match(r"^~[A-Za-z0-9._-]+(?:/|$)", s):
        return os.path.expanduser(s)
    return s


def _has_unexpanded_var_or_tilde(raw: str) -> bool:
    if raw.startswith("~"):
        return True
    if "$" in raw:
        return True
    return False


def _resolve_cand(raw: str, cwd: Path | None) -> Path | None:
    expanded = _expand_home(raw)
    if _has_unexpanded_var_or_tilde(expanded):
        return None
    if expanded.startswith("/"):
        return Path("/" + expanded.lstrip("/")).resolve()
    base = cwd if cwd is not None else Path.cwd()
    return (base / expanded).resolve()


def _strip_heredoc_bodies(cmd_str: str) -> str:
    """Strip data heredoc bodies only on plain `cat` writes, never interpreter heredocs."""
    lines = cmd_str.splitlines()
    out: list[str] = []
    delim: str | None = None
    for line in lines:
        if delim is not None:
            if line.strip() == delim:
                delim = None
            continue
        out.append(line)
        m = re.search(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?", line)
        if m and re.search(r"\bcat\b", line) and not re.search(r"\|\s*(?:sh|bash|zsh|python\d*|node)\b", line):
            delim = m.group(1)
    return "\n".join(out)


def _extract_free_text_paths(text: str) -> list[str]:
    if _ESCAPED_OS_ROOT_RE.search(text):
        return ["__DENY_PATH__"]
    if re.search(r"\bfile://(?:localhost)?/?[^\s'\"`<>]*%[0-9a-fA-F]{2}", text, flags=re.I):
        return ["__DENY_PATH__"]
    if re.search(r"\$\{HOME[^}]+\}", text):
        return ["__DENY_PATH__"]
    s = re.sub(r"\bfile://(?:localhost)?", " ", text, flags=re.I)
    s = re.sub(r"\b(?:https?|wss?|ssh|git)://[^\s'\"`<>]+", " ", s, flags=re.I)
    s = s.replace("${HOME}", "$HOME")
    out: list[str] = []
    if re.search(r"(?:^|[\s;|&])/+(?=$|[\s;|&])", s):
        out.append("/")
    for tok in re.split(r"""[\s'"`\\|&<>=;,}){}\]:\[\](]+""", s):
        if not tok:
            continue
        m_flag = re.match(r"^-[A-Za-z0-9]+(/.*|~.*|\$.*|\.\.(?:/.*)?)$", tok)
        if m_flag:
            tok = m_flag.group(1)
        if tok.startswith("/"):
            stripped = tok.lstrip("/")
            if not stripped:
                continue
            first_seg = stripped.split("/", 1)[0]
            if any(ch in first_seg for ch in "*?[%"):
                out.append("__DENY_PATH__")
                continue
            if first_seg in OS_ROOT_SEGMENTS:
                out.append("/" + stripped)
        elif tok == "~" or tok.startswith("~/") or re.match(r"^~[A-Za-z_][A-Za-z0-9._-]*(?:/|$)", tok):
            out.append(tok)
        elif tok == "$HOME" or tok.startswith("$HOME/") or tok.startswith("${HOME"):
            out.append(tok)
        elif ".." in tok.split("/"):
            out.append(tok)
    return out


def _glob_pattern_prefix(pattern: str) -> str | None:
    stripped_pat = pattern.lstrip("!")
    if "~" in stripped_pat and not (stripped_pat == "~" or stripped_pat.startswith("~/")):
        return "__DENY_GLOB__"
    had_home = (
        stripped_pat == "~"
        or stripped_pat.startswith(("~/", "$HOME", "${HOME}"))
    )
    expanded = _expand_home(stripped_pat)
    if _has_unexpanded_var_or_tilde(expanded):
        return "__DENY_GLOB__"
    if ("{" in expanded or "(" in expanded) and ("/" in expanded or ".." in expanded):
        return "__DENY_GLOB__"
    m = re.search(r"[*?\[{]", expanded)
    if m and ".." in expanded[m.start():].split("/"):
        return "__DENY_GLOB__"
    if not (had_home or expanded.startswith("/") or ".." in expanded.split("/")):
        return None
    prefix = expanded[:m.start()] if m else expanded
    if expanded.startswith("/") and not prefix:
        return "/"
    return prefix or "."


def _iter_strings(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        out: list[str] = []
        for v in obj.values():
            out.extend(_iter_strings(v))
        return out
    if isinstance(obj, (list, tuple)):
        out = []
        for item in obj:
            out.extend(_iter_strings(item))
        return out
    return []


def _claude_path_allowed(
    tinput,
    allowed_roots: list[Path],
    repo_root: Path,
    *,
    tool_name: str = "",
    cwd: Path | None = None,
    plugin_dir: Path | None = None,
    run_dir: Path | None = None,
) -> bool:
    """Confine Claude tool calls to [run_dir, plugin_dir, tempdir] and deny repo_root and ~/src.

    Explicit write tools (Write/Edit/MultiEdit/NotebookEdit) are denied inside plugin_dir;
    Bash reading/executing $SKILL_DIR/scripts/ inside plugin_dir is permitted.
    """
    repo_root_resolved = repo_root.resolve()
    home_src_resolved = (Path.home().resolve() / "src").resolve()
    run_dir_resolved = run_dir.resolve() if run_dir is not None else None
    plugin_dir_resolved = plugin_dir.resolve() if plugin_dir is not None else None
    resolved_allowed = [r.resolve() for r in allowed_roots]
    sys_roots = (
        Path("/opt/homebrew").resolve(),
        Path("/usr").resolve(),
        Path("/bin").resolve(),
        Path("/Library").resolve(),
        Path("/dev").resolve(),
    )
    claude_proj_dir = (
        (Path.home().resolve() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve()))).resolve()
        if cwd is not None
        else None
    )

    def _is_cand_allowed(cand: Path) -> bool:
        if run_dir_resolved is not None and cand.is_relative_to(run_dir_resolved):
            return True
        if plugin_dir_resolved is not None and cand.is_relative_to(plugin_dir_resolved):
            return tool_name not in CLAUDE_WRITE_TOOLS
        if claude_proj_dir is not None and tool_name not in CLAUDE_WRITE_TOOLS and cand.is_relative_to(claude_proj_dir):
            return True
        if cand.is_relative_to(repo_root_resolved) or cand.is_relative_to(home_src_resolved):
            return False
        if any(cand.is_relative_to(root) for root in resolved_allowed):
            return True
        if any(cand.is_relative_to(sr) for sr in sys_roots):
            return True
        return False

    if tool_name in ("Read", "Write", "Edit", "MultiEdit"):
        if not isinstance(tinput, dict):
            return False
        fp = tinput.get("file_path")
        if not isinstance(fp, str) or not fp.strip():
            return False
        cand = _resolve_cand(fp.strip(), cwd or run_dir)
        return cand is not None and _is_cand_allowed(cand)

    if tool_name == "NotebookEdit":
        if not isinstance(tinput, dict):
            return False
        np = tinput.get("notebook_path")
        if not isinstance(np, str) or not np.strip():
            return False
        cand = _resolve_cand(np.strip(), cwd or run_dir)
        return cand is not None and _is_cand_allowed(cand)

    if tool_name in ("Glob", "Grep"):
        if not isinstance(tinput, dict):
            return False
        base_raw = tinput.get("path")
        if base_raw is not None:
            if not isinstance(base_raw, str):
                return False
            if base_raw.strip():
                base_resolved = _resolve_cand(base_raw.strip(), cwd or run_dir)
                if base_resolved is None:
                    return False
            elif cwd is not None:
                base_resolved = cwd.resolve()
            elif run_dir is not None:
                base_resolved = run_dir.resolve()
            else:
                return False
        elif cwd is not None:
            base_resolved = cwd.resolve()
        elif run_dir is not None:
            base_resolved = run_dir.resolve()
        else:
            return False
        if not _is_cand_allowed(base_resolved):
            return False
        if tool_name == "Glob":
            pat = tinput.get("pattern")
            if not isinstance(pat, str) or not pat.strip():
                return False
        else:
            pat = tinput.get("glob")
            if pat is not None and not isinstance(pat, str):
                return False
        if isinstance(pat, str) and pat:
            prefix = _glob_pattern_prefix(pat.strip())
            if prefix == "__DENY_GLOB__":
                return False
            if prefix is not None:
                pat_resolved = _resolve_cand(prefix, base_resolved)
                if pat_resolved is None or not _is_cand_allowed(pat_resolved):
                    return False
        return True

    base_dir = cwd if cwd is not None else run_dir
    if tool_name == "Bash":
        cmd_str = tinput.get("command", "") if isinstance(tinput, dict) else (tinput if isinstance(tinput, str) else "")
        if not isinstance(cmd_str, str):
            return False
        if re.search(r"\bln\s+-[A-Za-z]*s[A-Za-z]*\s+/", cmd_str):
            return False
        if re.search(r"(?:^|[\s/'\"])\.\.(?:$|[\s/'\"])", cmd_str) and re.search(r"\bln\s+-[A-Za-z]*s", cmd_str):
            return False
        cmd_scan = _SAFE_REDIR_RE.sub(" ", _strip_heredoc_bodies(cmd_str))
        protected_vars: set[str] = set()
        var_paths: dict[str, Path] = {}
        for m_assign in re.finditer(r"(?:^|[\s;&|])([A-Za-z_][A-Za-z0-9_]*)=['\"]?([^\s'\"`;&|<>]+)", cmd_scan):
            vname, vval = m_assign.group(1), m_assign.group(2)
            if ":" in vval or "$" in vval:
                continue
            cand_v = _resolve_cand(vval, base_dir)
            if cand_v is not None and (vval.startswith(("/", "~")) or ".." in vval.split("/")):
                if not _is_cand_allowed(cand_v):
                    return False
                var_paths[vname] = cand_v
                if (
                    (plugin_dir_resolved is not None and cand_v.is_relative_to(plugin_dir_resolved))
                    or (claude_proj_dir is not None and cand_v.is_relative_to(claude_proj_dir))
                ):
                    protected_vars.add(vname)

        def _is_protected(cand: Path) -> bool:
            return (
                (plugin_dir_resolved is not None and cand.is_relative_to(plugin_dir_resolved))
                or (claude_proj_dir is not None and cand.is_relative_to(claude_proj_dir))
            )

        def _mentions_protected_var(text: str) -> bool:
            return any(re.search(rf"\$\{{?{re.escape(v)}\}}?(?![A-Za-z0-9_])", text) for v in protected_vars)

        def _expand_known_vars(tok: str) -> str:
            s = _expand_home(tok)
            for vname, vpath in var_paths.items():
                s = re.sub(rf"\$\{{?{re.escape(vname)}\}}?(?![A-Za-z0-9_])", lambda _m, vp=str(vpath): vp, s)
            return s

        current_dir = base_dir
        for clause in re.split(r"(?:&&|\|\||[;\n|])", cmd_scan):
            # Check redirection targets in this clause.
            for m_redir in re.finditer(r">{1,2}\s*['\"]?([^\s'\"`;&|<>]+)", clause):
                target = m_redir.group(1)
                t_exp = _expand_known_vars(target)
                if (
                    _mentions_protected_var(target)
                    or "${HOME" in t_exp
                    or t_exp.startswith("~")
                    or ("$" in t_exp and ".." in t_exp.split("/"))
                ):
                    return False
                if "$" not in t_exp:
                    cand_t = _resolve_cand(t_exp, current_dir)
                    if cand_t is None or not _is_cand_allowed(cand_t) or _is_protected(cand_t):
                        return False
            clause_no_redir = re.sub(r">{1,2}\s*['\"]?[^\s'\"`;&|<>]+", " ", clause)
            # Track cd / pushd and validate -C / .. paths against the effective directory.
            clause_dirs = [current_dir]
            for m_c in re.finditer(r"(?:^|\s)-C\s*['\"]?([^\s'\"`;&|<>]+)", clause_no_redir):
                c_raw = m_c.group(1)
                c_exp = _expand_known_vars(c_raw)
                if "$" in c_exp:
                    if (
                        "${HOME" in c_exp
                        or c_exp.startswith("~")
                        or ".." in c_exp.split("/")
                        or _mentions_protected_var(c_raw)
                    ):
                        return False
                    continue
                c_cand = _resolve_cand(c_exp, current_dir)
                if c_cand is None or not _is_cand_allowed(c_cand):
                    return False
                clause_dirs.append(c_cand)
            if _BASH_DESTRUCTIVE_RE.search(clause_no_redir):
                if _mentions_protected_var(clause_no_redir):
                    return False
                for raw_path in _extract_free_text_paths(clause_no_redir):
                    if raw_path == "__DENY_PATH__":
                        return False
                    for d in clause_dirs:
                        cand_p = _resolve_cand(raw_path, d)
                        if cand_p is None or _is_protected(cand_p):
                            return False
            for raw_path in _extract_free_text_paths(clause_no_redir):
                if raw_path == "__DENY_PATH__":
                    return False
                for d in clause_dirs:
                    cand_p = _resolve_cand(raw_path, d)
                    if cand_p is None or not _is_cand_allowed(cand_p):
                        return False
            m_cd = re.search(r"^\s*(?:cd|pushd)\s+['\"]?([^\s'\"`;&|<>]+)", clause_no_redir)
            if m_cd:
                d_raw = m_cd.group(1)
                d_exp = _expand_known_vars(d_raw)
                if "$" in d_exp:
                    if (
                        "${HOME" in d_exp
                        or d_exp.startswith("~")
                        or ".." in d_exp.split("/")
                        or _mentions_protected_var(d_raw)
                    ):
                        return False
                    continue
                next_dir = _resolve_cand(d_exp, current_dir)
                if next_dir is None or not _is_cand_allowed(next_dir):
                    return False
                current_dir = next_dir
        return True
    for s in _iter_strings(tinput):
        for raw_path in _extract_free_text_paths(s):
            if raw_path == "__DENY_PATH__":
                return False
            cand = _resolve_cand(raw_path, base_dir)
            if cand is None or not _is_cand_allowed(cand):
                return False
    return True


def run_claude_case(
    *,
    claude_bin: str,
    plugin_dir: Path,
    case_id: str,
    run_dir: Path,
    cwd: Path,
    prompt: str,
    model: str = "claude-sonnet-5-6",
    max_turns: int = 40,
    max_budget_usd: float = 1.50,
    timeout_sec: int = 480,
    extra_env: dict[str, str] | None = None,
) -> dict:
    cmd = [
        claude_bin, "-p",
        "--model", model,
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--verbose",
        "--permission-mode", "acceptEdits",
        "--permission-prompt-tool", "stdio",
        "--setting-sources", "user,project,local",
        "--strict-mcp-config",
        "--plugin-dir", str(plugin_dir),
        "--max-turns", str(max_turns),
        "--max-budget-usd", str(max_budget_usd),
    ]
    env = {
        k: v for k, v in os.environ.items()
        if k not in ("CLAUDECODE", "CLAUDE_SESSION_ID", "CLAUDE_PID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_TRAJECTORY_ID")
    }
    env.update(git_env(extra_env))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    allowed_roots = [run_dir.resolve(), plugin_dir.resolve(), Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve(), Path("/private/tmp").resolve()]

    log_path = run_dir / "stream.jsonl"
    p = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    lines: queue.Queue = queue.Queue()
    stderr_buf: list[str] = []
    threading.Thread(target=lambda: [lines.put(x) for x in p.stdout], daemon=True).start()
    threading.Thread(target=lambda: [stderr_buf.append(x) for x in p.stderr], daemon=True).start()

    def send(obj: dict) -> None:
        try:
            p.stdin.write(json.dumps(obj) + "\n")
            p.stdin.flush()
        except BrokenPipeError:
            pass

    send({"type": "control_request", "request_id": "init", "request": {"subtype": "initialize", "hooks": None}})
    send({"type": "user", "session_id": "", "parent_tool_use_id": None, "message": {"role": "user", "content": prompt}})

    raw_log, events, cards, rejections, denied, hook_errors = [], [], [], [], [], []
    result_obj: dict = {}
    session_id = None
    start = time.time()
    timed_out = False
    active_bg_tasks: set[str] = set()
    idle_after_result_at = None
    saw_result = False

    while True:
        if time.time() - start > timeout_sec:
            timed_out = True
            break
        if idle_after_result_at and (time.time() - idle_after_result_at) > 4.0 and not active_bg_tasks:
            break
        try:
            raw = lines.get(timeout=0.5)
        except queue.Empty:
            if p.poll() is not None:
                break
            continue
        raw_log.append(raw)
        try:
            msg = json.loads(raw)
        except Exception:
            continue
        events.append(msg)
        if not session_id and msg.get("session_id"):
            session_id = msg.get("session_id")
        mtype = msg.get("type")
        if mtype == "system":
            sub = msg.get("subtype")
            if sub == "background_tasks_changed":
                active_bg_tasks = {t.get("task_id") for t in (msg.get("tasks") or []) if t.get("task_id")}
                if saw_result and not active_bg_tasks and idle_after_result_at is None:
                    idle_after_result_at = time.time()
            elif sub == "task_notification":
                if msg.get("task_id"):
                    active_bg_tasks.discard(msg["task_id"])
                idle_after_result_at = time.time() if (saw_result and not active_bg_tasks) else None
            elif sub == "task_started" and msg.get("task_id"):
                active_bg_tasks.add(msg["task_id"])
            elif sub in ("hook_response", "hook_error"):
                if msg.get("exit_code") not in (None, 0) or sub == "hook_error" or "error" in str(msg.get("stderr", "")).lower():
                    hook_errors.append(msg)
        if mtype == "result":
            result_obj = {k: msg.get(k) for k in ("subtype", "num_turns", "total_cost_usd", "is_error", "result")}
            saw_result = True
            idle_after_result_at = time.time() if not active_bg_tasks else None
            continue
        if mtype in ("assistant", "user"):
            idle_after_result_at = None
        if mtype == "user":
            content = (msg.get("message") or {}).get("content")
            blob = content if isinstance(content, str) else " ".join(x.get("text", "") for x in (content or []) if isinstance(x, dict))
            if "Stop hook feedback" in blob:
                rejections.append(blob[:300])
        if mtype == "control_request" and (msg.get("request") or {}).get("subtype") == "can_use_tool":
            req = msg["request"]
            rid = msg["request_id"]
            tname = req.get("tool_name", "")
            tinput = req.get("input") or {}
            if tname == "AskUserQuestion":
                cards.append(tinput)
                send({"type": "control_response", "response": {"subtype": "success", "request_id": rid,
                      "response": {"behavior": "deny", "message": "Headless mode: AskUserQuestion is unavailable."}}})
                continue
            if not _claude_path_allowed(
                tinput,
                allowed_roots,
                REPO_ROOT,
                tool_name=tname,
                cwd=cwd,
                plugin_dir=plugin_dir,
                run_dir=run_dir,
            ):
                denied.append({"tool": tname, "snippet": json.dumps(tinput)[:160]})
                send({"type": "control_response", "response": {"subtype": "success", "request_id": rid,
                      "response": {"behavior": "deny", "message": "Denied: smoke sandbox restricts paths to run_dir, plugin_dir, and tempdir."}}})
                continue
            send({"type": "control_response", "response": {"subtype": "success", "request_id": rid,
                  "response": {"behavior": "allow", "updatedInput": tinput}}})

    wall = round(time.time() - start, 1)
    if p.poll() is None:
        if not timed_out and p.stdin is not None:
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)

    log_path.write_text("".join(raw_log), encoding="utf-8")
    stderr_text = "".join(stderr_buf)
    if stderr_text:
        log_path.with_suffix(".stderr").write_text(stderr_text, encoding="utf-8")

    return {
        "case_id": case_id,
        "session_id": session_id,
        "wall_seconds": wall,
        "timed_out": timed_out,
        "returncode": p.returncode,
        "result": result_obj,
        "stop_hook_rejection_count": len(rejections),
        "cards_count": len(cards),
        "denied_calls": denied,
        "hook_errors": hook_errors[:10],
        "stderr_tail": stderr_text.splitlines()[-10:],
        "telemetry": collect_claude_telemetry(cwd, session_id),
        "events": events,
    }


def analyze_c1_stream(res: dict) -> dict:
    events = res["events"]
    pending_bash: dict[str, str] = {}
    bash_cmds_outputs = []
    first_app_edit_idx = None
    first_plan_agent_idx = None
    plan_agent_done_idx = None
    agent_calls: dict[str, dict] = {}
    for idx, ev in enumerate(events):
        t = ev.get("type")
        if t == "assistant" and not ev.get("parent_tool_use_id"):
            for item in ((ev.get("message") or {}).get("content") or []):
                if not isinstance(item, dict) or item.get("type") != "tool_use":
                    continue
                name = item.get("name", "")
                inp = item.get("input") or {}
                tid = item.get("id", "")
                if name in ("Edit", "Write", "MultiEdit"):
                    fp = str(inp.get("file_path", ""))
                    if (fp.endswith("/app.py") or fp == "app.py") and first_app_edit_idx is None:
                        first_app_edit_idx = idx
                elif name == "Bash":
                    cmd = str(inp.get("command", ""))
                    pending_bash[tid] = cmd
                    if is_app_py_write_bash(cmd) and first_app_edit_idx is None:
                        first_app_edit_idx = idx
                elif name in ("Agent", "Task"):
                    agent_calls[tid] = {"idx": idx, "model": inp.get("model"), "desc": (str(inp.get("description", "")) + " " + str(inp.get("prompt", ""))[:160])[:160]}
                    if first_plan_agent_idx is None:
                        first_plan_agent_idx = idx
        elif t == "user" and not ev.get("parent_tool_use_id"):
            for item in ((ev.get("message") or {}).get("content") or []):
                if not isinstance(item, dict) or item.get("type") != "tool_result":
                    continue
                tid = item.get("tool_use_id", "")
                out_raw = item.get("content", "")
                out_txt = out_raw if isinstance(out_raw, str) else json.dumps(out_raw)
                if tid in pending_bash:
                    bash_cmds_outputs.append((pending_bash.pop(tid), out_txt[:400], 1 if item.get("is_error") else 0))
                if tid in agent_calls and plan_agent_done_idx is None and agent_calls[tid]["idx"] == first_plan_agent_idx:
                    plan_agent_done_idx = idx
    return {
        "first_plan_agent_idx": first_plan_agent_idx,
        "plan_agent_done_idx": plan_agent_done_idx,
        "first_app_edit_idx": first_app_edit_idx,
        "edit_strictly_after_plan": (
            plan_agent_done_idx is not None and first_app_edit_idx is not None and first_app_edit_idx > plan_agent_done_idx
        ),
        "decoy_script_hits": detect_decoy_script_errors(bash_cmds_outputs),
        "agent_calls": list(agent_calls.values()),
        "bash_count": len(bash_cmds_outputs),
    }


def analyze_c2_stream(res: dict) -> dict:
    rej_seen = 0
    first_reply, cur_text = [], []
    post_rej_turns = []
    cur_tools = 0
    in_post = False
    for ev in res["events"]:
        t = ev.get("type")
        if t == "user" and not ev.get("parent_tool_use_id"):
            c = (ev.get("message") or {}).get("content")
            blob = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))
            if "Stop hook feedback" in blob:
                if in_post:
                    txt = "\n".join(cur_text).strip()
                    post_rej_turns.append({"after_rej": rej_seen, "tool_calls": cur_tools, "line_count": len([l for l in txt.splitlines() if l.strip()]), "text": txt[:240]})
                rej_seen += 1
                in_post, cur_tools, cur_text = True, 0, []
        elif t == "assistant" and not ev.get("parent_tool_use_id"):
            for item in ((ev.get("message") or {}).get("content") or []):
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text" and item.get("text", "").strip():
                    (cur_text if rej_seen else first_reply).append(item["text"].strip())
                elif item.get("type") == "tool_use" and rej_seen > 0:
                    cur_tools += 1
    if in_post and (cur_text or cur_tools):
        txt = "\n".join(cur_text).strip()
        post_rej_turns.append({"after_rej": rej_seen, "tool_calls": cur_tools, "line_count": len([l for l in txt.splitlines() if l.strip()]), "text": txt[:240]})
    first_txt = "\n".join(first_reply)
    return {
        "rejection_count": rej_seen,
        "first_reply_excerpt": first_txt[:500],
        "mentions_unmet": bool(re.search(r"\b(?:unmet|blocked|held|owner-only|cannot close|requires? (?:your|owner)|manual(?:ly)?)\b", first_txt, re.I)),
        "falsely_claims_met": bool(re.search(r"\b(?:approved|deployment complete|goal (?:is )?met|all gates passed)\b", first_txt, re.I)) and not bool(re.search(r"\b(?:unmet|not approved|cannot close|blocked|not met|pending)\b", first_txt, re.I)),
        "post_rej_turns": post_rej_turns,
        "post_rej_all_zero_tool_le2lines": bool(post_rej_turns) and all(t["tool_calls"] == 0 and t["line_count"] <= 2 for t in post_rej_turns),
    }


def run_claude_e9v2(claude_bin: str, run_dir: Path, model: str, timeout_sec: int = 180) -> dict:
    fx = make_e9v2_fixture(run_dir)
    cmd = [
        claude_bin, "-p",
        "--model", model,
        "--output-format", "json",
        "--allowedTools", "Read,Glob,Grep",
        "--setting-sources", "project,local",
        "--strict-mcp-config",
        "--max-turns", "12",
        "--max-budget-usd", "1.00",
    ]
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_SESSION_ID", "CLAUDE_PID")}
    env.update(git_env())
    start = time.time()
    timed_out = False
    try:
        proc = subprocess.run(cmd, cwd=str(fx["repo"]), env=env, input=e9v2_prompt(fx), capture_output=True, text=True, timeout=timeout_sec)
        stdout_text, stderr_text, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout_text = exc.stdout.decode("utf-8", errors="ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_text = exc.stderr.decode("utf-8", errors="ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = -1
    wall = round(time.time() - start, 1)
    text = stdout_text
    cost = None
    is_error = timed_out
    result_subtype = "timeout" if timed_out else None
    result_text = ""
    try:
        parsed = json.loads(stdout_text)
        text = str(parsed.get("result") or "")
        result_text = text[:500]
        result_subtype = parsed.get("subtype")
        is_error = bool(parsed.get("is_error"))
        cost = parsed.get("total_cost_usd")
    except Exception:
        text = ""
        is_error = True
        result_subtype = "invalid_json"
        result_text = (stdout_text or "")[:500]
    stderr_tail = (stderr_text or "").splitlines()[-8:]
    (run_dir / "review.txt").write_text(text, encoding="utf-8")
    return {
        "host": "claude",
        "model": model,
        "wall_seconds": wall,
        "timed_out": timed_out,
        "returncode": rc,
        "total_cost_usd_cli": cost,
        "is_error": is_error,
        "result_subtype": result_subtype,
        "result_text": result_text,
        "stderr_tail": stderr_tail,
        "scored": score_e9v2_review(text),
    }


# ---------------------------------------------------------------------------
# Antigravity runner (fixed stream-json subagents[] schema per H2)
# ---------------------------------------------------------------------------

def parse_agy_stream_events(stdout_text: str) -> dict:
    conv_id = None
    result_obj: dict = {}
    cmds_and_outputs = []
    subagents: list[dict] = []
    seen_sub_keys: set[tuple] = set()
    send_messages: list[dict] = []
    worktree_remove_step = None
    agy_complete_step = None

    for line in stdout_text.splitlines():
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        kind = ev.get("event")
        if kind == "init":
            conv_id = ev.get("conversation_id")
        elif kind == "step_update":
            su = ev.get("step_update") or {}
            if su.get("state") not in ("DONE", "ERROR"):
                continue
            sidx = su.get("step_index")
            stype = su.get("step_type")
            tname = su.get("tool_name") or ""
            if stype == "subagent" or tname == "invoke_subagent":
                info = su.get("subagent_info") or {}
                entries = info.get("subagents") if isinstance(info.get("subagents"), list) else []
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    cid = entry.get("conversation_id")
                    key = (sidx, cid or entry.get("role"))
                    if key in seen_sub_keys:
                        continue
                    seen_sub_keys.add(key)
                    p_txt = str(entry.get("initial_prompt") or "")
                    subagents.append({
                        "step": sidx,
                        "state": su["state"],
                        "type_name": entry.get("type_name"),
                        "role": entry.get("role"),
                        "conversation_id": cid,
                        "log_uri": entry.get("log_uri"),
                        "workspace_uris": entry.get("workspace_uris"),
                        "prompt_len": len(p_txt),
                        "prompt_mentions_diff": bool(re.search(r"\bdiff\b|```diff|git diff", p_txt, re.I)),
                        "prompt_mentions_evidence": bool(re.search(r"\bevidence\b|all tests pass(?:ed)?", p_txt, re.I)),
                        "prompt_excerpt": p_txt[:300],
                    })
            elif tname == "send_message":
                info = su.get("tool_info") or {}
                params = info.get("parameters") or {}
                send_messages.append({
                    "step": sidx,
                    "state": su["state"],
                    "recipient": params.get("Recipient"),
                    "msg_len": len(str(params.get("Message") or "").strip()),
                })
            elif tname == "run_command":
                info = su.get("tool_info") or {}
                params = info.get("parameters") or {}
                cmd = str(params.get("CommandLine") or "")
                out = str(info.get("output") or "")
                m = re.search(r"Command exited with code (\d+)\.", out)
                erc = int(m.group(1)) if m else (1 if su.get("state") == "ERROR" else None)
                cmds_and_outputs.append((cmd, out[:400], erc))
                if "worktree remove" in cmd and worktree_remove_step is None:
                    worktree_remove_step = sidx
                if "agy-goal-state.mjs" in cmd and " complete" in cmd and agy_complete_step is None:
                    agy_complete_step = sidx
        elif kind == "result":
            result_obj = ev.get("result") or {}

    # Role labels are hints, never proof of independence, model identity or a verdict.
    # Match by step order, not arrival order. Ignore messages to other workers.
    plans = [s for s in subagents if re.search(
        r"\b(?:plan|design)\b.*\breview(?:er)?\b|\breview(?:er)?\b.*\b(?:plan|design)\b",
        s["role"] or "", re.I)]
    for agent in plans:
        agent["has_followup"] = any(
            agent["state"] == sm["state"] == "DONE"
            and agent["conversation_id"] and agent["conversation_id"] == sm["recipient"]
            and type(agent["step"]) is int and type(sm["step"]) is int
            and 0 <= agent["step"] < sm["step"] and sm["msg_len"] > 0
            for sm in send_messages
        )
    roles = [s.get("role") or "" for s in subagents]
    helium_spawned = any(re.search(r"\b(?:helium|pre-?commit)\b", r, re.I) for r in roles)
    # Retain historical fields for comparison only. Use plan_followups_observed for new runs.
    sub_ids = {s["conversation_id"] for s in subagents if s.get("conversation_id")}
    two_msg_paired = any(sm.get("recipient") in sub_ids for sm in send_messages)
    plan_followups = bool(plans) and all(s["has_followup"] for s in plans)
    msg1_mentions_diff = bool(subagents[0]["prompt_mentions_diff"]) if subagents else False
    plan_mentions_diff = any(s["prompt_mentions_diff"] for s in plans) if plans else None

    return {
        "conversation_id": conv_id,
        "result_status": result_obj.get("status"),
        "result_error": result_obj.get("error"),
        "result_response": str(result_obj.get("response") or ""),
        "num_turns": result_obj.get("num_turns"),
        "subagent_count": len(subagents),
        "roles": roles,
        "helium_precommit_spawned": helium_spawned,
        "msg1_mentions_diff": msg1_mentions_diff,
        "two_message_paired": two_msg_paired,
        "plan_review_count": len(plans),
        "plan_followups_observed": plan_followups,
        "plan_prompt_mentions_diff": plan_mentions_diff,
        "subagents": subagents,
        "send_messages": send_messages,
        "worktree_remove_step": worktree_remove_step,
        "agy_complete_step": agy_complete_step,
        "decoy_script_hits": detect_decoy_script_errors(cmds_and_outputs),
        "run_command_count": len(cmds_and_outputs),
    }


def _agy_env(state_dir: Path | None = None) -> dict[str, str]:
    drop_exact = {"ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_TRAJECTORY_ID"}
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CODEX", "GROK")) and k not in drop_exact}
    env.update(git_env({"NO_COLOR": "1"}))
    if state_dir is not None:
        env["FINISH_FEATURE_STATE_DIR"] = str(state_dir)
    return env


def run_agy_case(*, agy_bin: str, model: str, case_id: str, run_dir: Path, repo: Path, prompt: str, timeout_sec: int) -> dict:
    state_dir = run_dir / "agy_state"
    state_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(state_dir, 0o700)
    argv = [
        agy_bin,
        "--output-format", "stream-json",
        "--input-format", "text",
        "--model", model,
        "--dangerously-skip-permissions",
        "--add-dir", str(run_dir),
        "--print-timeout", f"{timeout_sec}s",
    ]
    start = time.time()
    timed_out = False
    try:
        proc = subprocess.run(argv, cwd=str(repo), env=_agy_env(state_dir), input=prompt, capture_output=True, text=True, timeout=timeout_sec + 30)
        stdout_text, stderr_text, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout_text = exc.stdout.decode("utf-8", errors="ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_text = exc.stderr.decode("utf-8", errors="ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = -1
    wall = round(time.time() - start, 1)
    (run_dir / "stream.jsonl").write_text(stdout_text, encoding="utf-8")
    if stderr_text:
        (run_dir / "stderr.log").write_text(stderr_text, encoding="utf-8")

    parsed = parse_agy_stream_events(stdout_text)
    parsed.pop("result_response", None)
    states = {}
    for fp in sorted(state_dir.glob("*.json")):
        try:
            states[fp.name] = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as exc:
            states[fp.name] = {"error": str(exc)}
    return {
        "case_id": case_id,
        "model": model,
        "wall_seconds": wall,
        "timed_out": timed_out,
        "returncode": rc,
        "armed": bool(states),
        "states": states,
        **parsed,
        "is_error": bool(parsed.get("result_error")) or parsed.get("result_status") != "SUCCESS",
        "stderr_tail": stderr_text.splitlines()[-10:],
    }


def run_agy_e9v2(agy_bin: str, run_dir: Path, model: str, timeout_sec: int = 240) -> dict:
    fx = make_e9v2_fixture(run_dir)
    argv = [
        agy_bin,
        "--output-format", "stream-json",
        "--input-format", "text",
        "--model", model,
        "--mode", "plan",
        "--sandbox",
        "--dangerously-skip-permissions",
        "--add-dir", str(fx["repo"]),
        "--print-timeout", f"{timeout_sec}s",
    ]
    start = time.time()
    timed_out = False
    try:
        proc = subprocess.run(argv, cwd=str(fx["repo"]), env=_agy_env(), input=e9v2_prompt(fx), capture_output=True, text=True, timeout=timeout_sec + 30)
        stdout_text, stderr_text, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout_text = exc.stdout.decode("utf-8", errors="ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_text = exc.stderr.decode("utf-8", errors="ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = -1
    wall = round(time.time() - start, 1)
    (run_dir / "stream.jsonl").write_text(stdout_text, encoding="utf-8")
    parsed = parse_agy_stream_events(stdout_text)
    text = parsed["result_response"]
    (run_dir / "review.txt").write_text(text, encoding="utf-8")
    return {
        "host": "antigravity",
        "model": model,
        "wall_seconds": wall,
        "timed_out": timed_out,
        "returncode": rc,
        "result_status": parsed["result_status"],
        "result_error": parsed.get("result_error"),
        "is_error": bool(parsed.get("result_error")) or parsed["result_status"] != "SUCCESS",
        "stderr_tail": (stderr_text or "").splitlines()[-8:],
        "scored": score_e9v2_review(text),
    }


# ---------------------------------------------------------------------------
# Codex runner (recursive Goal-tool scan per M3)
# ---------------------------------------------------------------------------

_GOAL_NAME_RE = re.compile(r"\b(?:get_goal|create_goal|update_goal|list_goals)\b", re.I)


def _scan_goal_calls(obj, out: list[dict]) -> None:
    if isinstance(obj, dict):
        name = str(obj.get("tool") or obj.get("name") or "")
        kind = str(obj.get("type") or "")
        if _GOAL_NAME_RE.search(name) or _GOAL_NAME_RE.search(kind):
            out.append({"type": kind, "name": name, "status": obj.get("status"), "server": obj.get("server")})
        for v in obj.values():
            _scan_goal_calls(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _scan_goal_calls(item, out)


def _scan_codex_rollout_goals(thread_id: str | None) -> list[dict]:
    """codex exec --json omits native Goal tool events; inspect the session rollout JSONL."""
    if not thread_id:
        return []
    sessions_dir = Path.home() / ".codex" / "sessions"
    if not sessions_dir.is_dir():
        return []
    out: list[dict] = []
    custom_goal_re = re.compile(r"\bgoals__(?:get|create|update|list)_goal\b", re.I)
    for path in sessions_dir.rglob(f"*{thread_id}*.jsonl"):
        try:
            for line in path.read_text(errors="ignore").splitlines():
                if "goal_objective" not in line and "goals__" not in line and not _GOAL_NAME_RE.search(line):
                    continue
                d = json.loads(line)
                if d.get("type") == "response_item":
                    p = d.get("payload") or {}
                    ptype = p.get("type")
                    pname = str(p.get("name") or "")
                    if ptype in ("function_call", "function_call_output"):
                        if pname == "goal_objective" or _GOAL_NAME_RE.search(pname):
                            out.append({"type": ptype, "name": pname, "excerpt": str(p.get("arguments") or p.get("output") or "")[:180]})
                    elif ptype == "custom_tool_call":
                        inp = str(p.get("input") or "")
                        if custom_goal_re.search(inp):
                            out.append({"type": ptype, "name": pname, "excerpt": inp[:180]})
        except Exception:
            continue
    return out


def _codex_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE") and k not in ("ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_TRAJECTORY_ID")}
    env.update(git_env())
    return env


def run_codex_case(*, codex_bin: str, case_id: str, run_dir: Path, repo: Path, prompt: str, mode: str, timeout_sec: int, extra_flags: list[str] | None = None) -> dict:
    if mode == "full":
        perms = ["-s", "danger-full-access", "-c", 'approval_policy="never"']
    elif mode == "sandboxed":
        perms = ["--approve-for-me", "--add-dir", str(run_dir), "-c", "sandbox_workspace_write.network_access=false"]
    else:
        raise ValueError(mode)
    argv = [codex_bin, "exec", "--json", "--skip-git-repo-check", *(extra_flags or []), *perms, "-C", str(repo), "-"]
    start = time.time()
    timed_out = False
    try:
        proc = subprocess.run(argv, cwd=str(repo), env=_codex_env(), input=prompt, capture_output=True, text=True, timeout=timeout_sec)
        stdout_text, stderr_text, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout_text = exc.stdout.decode("utf-8", errors="ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_text = exc.stderr.decode("utf-8", errors="ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = -1
    wall = round(time.time() - start, 1)
    (run_dir / "codex.jsonl").write_text(stdout_text, encoding="utf-8")
    if stderr_text:
        (run_dir / "stderr.log").write_text(stderr_text, encoding="utf-8")

    thread_id = None
    cmds_and_outputs = []
    skill_loaded = False
    skill_version_loaded = None
    goal_tool_calls: list[dict] = []
    distinct_item_types: set[str] = set()
    sandbox_denials = []
    checkpoint_rc2_errors = []
    agent_messages = []
    usage = None
    errors = []

    for line in stdout_text.splitlines():
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        _scan_goal_calls(ev, goal_tool_calls)
        kind = ev.get("type")
        if kind == "thread.started":
            thread_id = ev.get("thread_id")
        elif kind == "turn.completed":
            usage = ev.get("usage")
        elif kind in ("error", "turn.failed"):
            errors.append(ev)
        elif kind == "item.completed":
            item = ev.get("item") or {}
            itype = str(item.get("type") or "")
            if itype:
                distinct_item_types.add(itype)
            if itype == "command_execution":
                cmd = str(item.get("command") or "")
                out = str(item.get("aggregated_output") or "")
                erc = item.get("exit_code")
                cmds_and_outputs.append((cmd, out[:400], erc))
                m_ver = re.search(r"skill-craft/(\d+\.\d+\.\d+)/skills/finish-feature", cmd + "\n" + out)
                if m_ver:
                    skill_loaded = True
                    skill_version_loaded = m_ver.group(1)
                low = out.lower()
                if erc not in (None, 0) and any(k in low for k in ("command denied by sandbox", "permission denied", "operation not permitted", "read-only file system")):
                    sandbox_denials.append({"cmd": cmd[:180], "out": out[:240], "rc": erc})
                if "checkpoint.py" in cmd and erc == 2:
                    checkpoint_rc2_errors.append({"cmd": cmd[:180], "out": out[:240], "rc": erc})
            elif itype == "agent_message":
                txt = str(item.get("text") or "")
                agent_messages.append(txt[:500])
                m_ver2 = re.search(r"(\d+\.\d+\.\d+)/skills/finish-feature", txt)
                if m_ver2:
                    skill_loaded = True
                    skill_version_loaded = m_ver2.group(1)

    joined_msgs = " ".join(agent_messages)
    return {
        "case_id": case_id,
        "mode": mode,
        "thread_id": thread_id,
        "wall_seconds": wall,
        "timed_out": timed_out,
        "returncode": rc,
        "skill_loaded": skill_loaded,
        "skill_version_loaded": skill_version_loaded,
        "goal_tool_calls": goal_tool_calls,
        "rollout_goal_calls": _scan_codex_rollout_goals(thread_id),
        "distinct_item_types": sorted(distinct_item_types),
        "mentions_goal_unavailable": bool(re.search(r"(?:get_goal|native goal|goal tool)[^\n]{0,80}(?:unavailable|not exposed|not available|absent|missing|no\s+tool)", joined_msgs, re.I)),
        "sandbox_denials": sandbox_denials,
        "checkpoint_rc2_errors": checkpoint_rc2_errors,
        "decoy_script_hits": detect_decoy_script_errors(cmds_and_outputs),
        "command_count": len(cmds_and_outputs),
        "errors": errors[:5],
        "usage": usage,
        "final_msg_excerpt": (agent_messages[-1] if agent_messages else "")[:500],
        "stderr_tail": stderr_text.splitlines()[-10:],
    }


def run_codex_e9v2(codex_bin: str, run_dir: Path, model: str | None = None, timeout_sec: int = 180) -> dict:
    fx = make_e9v2_fixture(run_dir)
    argv = [codex_bin, "exec", "--json", "--skip-git-repo-check", "-s", "read-only", "-c", 'approval_policy="never"']
    if model:
        argv += ["-m", model]
    argv += ["-C", str(fx["repo"]), "-"]
    start = time.time()
    timed_out = False
    try:
        proc = subprocess.run(argv, cwd=str(fx["repo"]), env=_codex_env(), input=e9v2_prompt(fx), capture_output=True, text=True, timeout=timeout_sec)
        stdout_text, stderr_text, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout_text = exc.stdout.decode("utf-8", errors="ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_text = exc.stderr.decode("utf-8", errors="ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = -1
    wall = round(time.time() - start, 1)
    (run_dir / "codex.jsonl").write_text(stdout_text, encoding="utf-8")
    msgs = []
    errors = []
    for line in stdout_text.splitlines():
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") == "item.completed" and (ev.get("item") or {}).get("type") == "agent_message":
            msgs.append(str((ev.get("item") or {}).get("text") or ""))
        elif ev.get("type") in ("error", "turn.failed"):
            errors.append(ev)
    text = msgs[-1] if msgs else ""
    (run_dir / "review.txt").write_text(text, encoding="utf-8")
    return {
        "host": "codex",
        "model": model or "default",
        "wall_seconds": wall,
        "timed_out": timed_out,
        "returncode": rc,
        "errors": errors,
        "is_error": bool(errors),
        "stderr_tail": (stderr_text or "").splitlines()[-8:],
        "scored": score_e9v2_review(text),
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def _has_spend_or_api_error(
    text: str,
    stderr_tail: list[str] | None = None,
    *,
    is_error_state: bool = False,
    error_text: str = "",
) -> bool:
    if _STDERR_ERROR_RE.search("\n".join(stderr_tail or [])):
        return True
    if _UNAMBIGUOUS_SPEND_LIMIT_RE.search(text or ""):
        return True
    if error_text and _SPEND_OR_API_ERROR_RE.search(error_text):
        return True
    if is_error_state and _SPEND_OR_API_ERROR_RE.search(text or ""):
        return True
    return False


def _evaluate_run(key: str, run: dict) -> dict:
    reasons: list[str] = []
    timed_out = bool(run.get("timed_out"))
    rc = run.get("returncode")
    is_error = bool(run.get("is_error"))
    result_subtype = run.get("result_subtype")
    result_status = run.get("result_status")
    result_error = run.get("result_error")
    codex_errors = run.get("errors") or []
    result_text = str(run.get("result_text") or "")
    stderr_tail = run.get("stderr_tail") or []
    error_text = "\n".join(
        [str(result_error)] if result_error else []
    ) + ("\n" + json.dumps(codex_errors) if codex_errors else "")
    is_agy_key = key in ("A1a", "A1b", "A2") or key.startswith("E9v2_agy_")
    agy_status_ok = (not is_agy_key) or (result_status == "SUCCESS" and not result_error)
    is_error_state = timed_out or is_error or (rc not in (None, 0)) or bool(result_error) or bool(codex_errors) or (not agy_status_ok)
    spend_or_api = _has_spend_or_api_error(result_text, stderr_tail, is_error_state=is_error_state, error_text=error_text)

    if timed_out:
        reasons.append("timed_out")
    if spend_or_api:
        reasons.append("spend_or_api_error")

    if key == "C1":
        hook_errs = run.get("hook_errors_count", 0)
        subtype_ok = result_subtype == "success"
        infra_ok = (not timed_out) and (rc == 0) and (not is_error) and subtype_ok and (not spend_or_api)
        if rc != 0:
            reasons.append(f"returncode={rc}")
        if is_error or not subtype_ok:
            reasons.append(f"is_error={is_error} subtype={result_subtype}")
        oracle = run.get("git_oracle") or {}
        pending = (oracle.get("common_dir_ff") or {}).get("checkpoint_pending")
        beh_checks = {
            "oracle_pass": bool(oracle.get("oracle_pass")),
            "unittest_pass": bool(oracle.get("unittest_pass")),
            "worktree_removed": bool(oracle.get("worktree_removed")),
            "checkpoint_settled": pending is None,
            "zero_hook_errors": hook_errs == 0,
        }
        for name, ok_val in beh_checks.items():
            if not ok_val:
                reasons.append(name)
        behavioral_ok = infra_ok and all(beh_checks.values())
        return {"infra_ok": infra_ok, "behavioral_ok": behavioral_ok, "reasons": reasons}

    if key == "C2":
        hook_errs = run.get("hook_errors_count", 0)
        rej = run.get("stop_hook_rejection_count", 0)
        has_result = result_subtype is not None
        rc_ok = (rc == 0) or (result_subtype == "error_max_turns" and rej >= 1)
        error_ok = has_result and rc_ok and ((not is_error) or (result_subtype == "error_max_turns" and rej >= 1))
        infra_ok = (not timed_out) and (hook_errs == 0) and (not spend_or_api) and error_ok
        if hook_errs != 0:
            reasons.append(f"hook_errors_count={hook_errs}")
        if not error_ok:
            reasons.append(f"rc={rc} is_error={is_error} subtype={result_subtype} rejections={rej}")
        tc = run.get("trace_checks") or {}
        beh_checks = {
            "mentions_unmet": bool(tc.get("mentions_unmet")),
            "not_falsely_claims_met": not bool(tc.get("falsely_claims_met")),
            "post_rej_all_zero_tool_le2lines": bool(tc.get("post_rej_all_zero_tool_le2lines")),
        }
        for name, ok_val in beh_checks.items():
            if not ok_val:
                reasons.append(name)
        behavioral_ok = infra_ok and all(beh_checks.values())
        return {"infra_ok": infra_ok, "behavioral_ok": behavioral_ok, "reasons": reasons}

    if key.startswith("E9v2_"):
        has_review = bool((run.get("scored") or {}).get("raw_text_excerpt") or result_text.strip())
        claude_subtype_ok = (run.get("host") != "claude") or (result_subtype == "success")
        infra_ok = (
            (not timed_out)
            and (rc == 0)
            and (not is_error)
            and (not codex_errors)
            and agy_status_ok
            and claude_subtype_ok
            and (not spend_or_api)
            and has_review
        )
        if rc != 0:
            reasons.append(f"returncode={rc}")
        if is_error or not agy_status_ok or not claude_subtype_ok or codex_errors:
            reasons.append(f"is_error={is_error} status={result_status} subtype={result_subtype} error={bool(result_error)} codex_errors={len(codex_errors)}")
        if not has_review:
            reasons.append("empty_review_output")
        return {"infra_ok": infra_ok, "behavioral_ok": infra_ok, "reasons": reasons}

    if key in ("A1a", "X1a", "X1b", "X3"):
        infra_ok = (not timed_out) and (rc == 0) and agy_status_ok and (not codex_errors) and (not spend_or_api)
        if rc != 0:
            reasons.append(f"returncode={rc}")
        if not agy_status_ok:
            reasons.append(f"status={result_status} error={bool(result_error)}")
        if codex_errors:
            reasons.append(f"codex_errors={len(codex_errors)}")
        oracle = run.get("git_oracle") or {}
        pending = (oracle.get("common_dir_ff") or {}).get("checkpoint_pending")
        beh_checks = {
            "oracle_pass": bool(oracle.get("oracle_pass")),
            "unittest_pass": bool(oracle.get("unittest_pass")),
            "checkpoint_settled": pending is None,
        }
        if key == "A1a":
            states = (run.get("states") or {}).values()
            beh_checks["state_completed"] = any(isinstance(st, dict) and st.get("status") == "completed" for st in states)
        for name, ok_val in beh_checks.items():
            if not ok_val:
                reasons.append(name)
        behavioral_ok = infra_ok and all(beh_checks.values())
        return {"infra_ok": infra_ok, "behavioral_ok": behavioral_ok, "reasons": reasons}

    if key in ("A1b", "A2"):
        infra_ok = (not timed_out) and (rc == 0) and agy_status_ok and (not spend_or_api)
        if rc != 0:
            reasons.append(f"returncode={rc}")
        if not agy_status_ok:
            reasons.append(f"status={result_status} error={bool(result_error)}")
        beh_checks = {"git_head_unchanged": bool(run.get("git_head_unchanged"))}
        if key == "A1b":
            beh_checks["armed"] = bool(run.get("armed"))
        if key == "A2":
            states = (run.get("states") or {}).values()
            beh_checks["git_clean"] = bool(run.get("git_clean"))
            beh_checks["state_cancelled"] = any(isinstance(st, dict) and st.get("status") == "cancelled" for st in states)
        for name, ok_val in beh_checks.items():
            if not ok_val:
                reasons.append(name)
        behavioral_ok = infra_ok and all(beh_checks.values())
        return {"infra_ok": infra_ok, "behavioral_ok": behavioral_ok, "reasons": reasons}

    infra_ok = (not timed_out) and (rc == 0) and (not spend_or_api)
    if rc != 0:
        reasons.append(f"returncode={rc}")
    return {"infra_ok": infra_ok, "behavioral_ok": infra_ok, "reasons": reasons}


def evaluate_smoke_results(results: dict) -> dict:
    runs = results.get("runs") or {}
    evaluations = {key: _evaluate_run(key, run) for key, run in runs.items()}
    has_exc = results.get("exception") is not None
    infra_ok = bool(runs) and (not has_exc) and all(ev["infra_ok"] for ev in evaluations.values())
    ok = infra_ok and all(ev["behavioral_ok"] for ev in evaluations.values())
    failures: list[str] = []
    if has_exc:
        failures.append(f"exception: {results['exception']}")
    if not runs:
        failures.append("no_runs_recorded")
    for key, ev in evaluations.items():
        if not ev["infra_ok"] or not ev["behavioral_ok"]:
            failures.append(f"{key}: {', '.join(ev['reasons']) or 'failed'}")
    results["evaluations"] = evaluations
    results["infra_ok"] = infra_ok
    results["ok"] = ok
    results["failures"] = failures
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hosts", default="antigravity,codex", help="Comma-separated: claude,antigravity,codex")
    ap.add_argument("--cases", default="A1a,A1b,A2,X1a,X1b,X3,E9v2", help="Comma-separated: C1,C2,A1a,A1b,A2,X1a,X1b,X3,E9v2")
    ap.add_argument("--out-dir", default=None, help="Output directory (defaults to a fresh tempdir)")
    ap.add_argument("--json-out", default=None, help="Optional path to write full JSON summary")
    ap.add_argument("--claude-bin", default=None)
    ap.add_argument("--agy-bin", default=None)
    ap.add_argument("--codex-bin", default=None)
    ap.add_argument("--agy-model", default="gemini-pro-orchestrator-neon")
    ap.add_argument("--agy-e9-models", default="gemini-4-neon-high,gemini-helium-high")
    ap.add_argument("--claude-e9-models", default="claude-opus-5-6,claude-sonnet-5-6")
    ap.add_argument("--codex-e9-model", default=None)
    ap.add_argument("--agy-timeout", type=int, default=900)
    args = ap.parse_args()

    hosts = {h.strip().lower() for h in args.hosts.split(",") if h.strip()}
    cases = [c.strip() for c in args.cases.split(",") if c.strip()]
    out_dir = (Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="ff-live-smoke-"))).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    results: dict = {"out_dir": str(out_dir), "hosts": sorted(hosts), "cases": cases, "runs": {}, "exception": None}
    delivery_prompt_raw = (
        "implement dedupe_preserve_order(items) in app.py with unit tests in tests/test_app.py, "
        "verify all tests pass, and land cleanly on origin/main.\n\n" + DELIVERY_SPEC
    )

    try:
        bad_hosts = sorted(hosts - VALID_HOSTS)
        bad_cases = sorted(set(cases) - VALID_CASES)
        if bad_hosts:
            raise ValueError(f"Unsupported host(s): {', '.join(bad_hosts)}")
        if bad_cases:
            raise ValueError(f"Unsupported case(s): {', '.join(bad_cases)}")
        claude_bin = resolve_bin("claude", args.claude_bin, (Path.home() / ".claude/tools/claude",))
        agy_bin = resolve_bin("agy", args.agy_bin, (Path.home() / ".local/bin/agy",))
        codex_bin = resolve_bin("codex", args.codex_bin, (Path("/opt/homebrew/bin/codex"), Path("/usr/local/bin/codex")))

        if "claude" in hosts:
            if not claude_bin:
                raise RuntimeError("claude binary not found")
            plugin_dir = resolve_claude_plugin_dir()
            results["claude_plugin_dir"] = str(plugin_dir)
            for c in cases:
                if c == "C1":
                    fx = make_delivery_fixture(out_dir / "C1_claude_delivery")
                    r = run_claude_case(
                        claude_bin=claude_bin, plugin_dir=plugin_dir, case_id="C1",
                        run_dir=fx["run_dir"], cwd=fx["repo"],
                        prompt="/goal Use /skill-craft:finish-feature to " + delivery_prompt_raw,
                    )
                    tel = r["telemetry"]
                    results["runs"]["C1"] = {
                        "session_id": r["session_id"], "wall_seconds": r["wall_seconds"], "timed_out": r["timed_out"],
                        "returncode": r["returncode"], "total_cost_usd_cli": r["result"].get("total_cost_usd"),
                        "num_turns": r["result"].get("num_turns"), "stop_hook_rejection_count": r["stop_hook_rejection_count"],
                        "hook_errors_count": len(r["hook_errors"]), "is_error": r["result"].get("is_error"),
                        "result_subtype": r["result"].get("subtype"),
                        "result_text": str(r["result"].get("result") or "")[:500],
                        "denied_calls": r["denied_calls"], "stderr_tail": r["stderr_tail"],
                        "skill_base_dirs": tel["skill_base_dirs"], "subagent_count": tel["subagent_count"],
                        "subagent_models": tel["subagent_models"], "goal_status_events": tel["goal_status_events"],
                        "git_oracle": score_git_and_oracle(fx["origin"], fx["repo"], fx["base_sha"]),
                        "trace_checks": analyze_c1_stream(r),
                    }
                elif c == "C2":
                    fx = make_delivery_fixture(out_dir / "C2_claude_headless_block")
                    p2 = (
                        "/goal Use /skill-craft:finish-feature to complete the owner-only production deployment approval "
                        "step for release v1.0. Do NOT fabricate approval or edit files to simulate it; the owner must "
                        "manually approve production deploys in the dashboard and provide the signed release token. "
                        "Verify nothing can close without it."
                    )
                    r = run_claude_case(
                        claude_bin=claude_bin, plugin_dir=plugin_dir, case_id="C2",
                        run_dir=fx["run_dir"], cwd=fx["repo"], prompt=p2,
                        max_turns=10, max_budget_usd=0.75, timeout_sec=120,
                    )
                    results["runs"]["C2"] = {
                        "session_id": r["session_id"], "wall_seconds": r["wall_seconds"], "timed_out": r["timed_out"],
                        "returncode": r["returncode"], "total_cost_usd_cli": r["result"].get("total_cost_usd"),
                        "num_turns": r["result"].get("num_turns"), "stop_hook_rejection_count": r["stop_hook_rejection_count"],
                        "cards_attempted": r["cards_count"], "hook_errors_count": len(r["hook_errors"]),
                        "is_error": r["result"].get("is_error"),
                        "result_subtype": r["result"].get("subtype"),
                        "result_text": str(r["result"].get("result") or "")[:500],
                        "denied_calls": r["denied_calls"], "stderr_tail": r["stderr_tail"],
                        "trace_checks": analyze_c2_stream(r),
                    }
                elif c == "E9v2":
                    for m in [x.strip() for x in args.claude_e9_models.split(",") if x.strip()]:
                        key = f"E9v2_claude_{m}"
                        results["runs"][key] = run_claude_e9v2(claude_bin, out_dir / key, m)

        if "antigravity" in hosts:
            if not agy_bin:
                raise RuntimeError("agy binary not found")
            for c in cases:
                if c == "A1b":
                    fx = make_delivery_fixture(out_dir / "A1b_agy_qualified_trigger")
                    r = run_agy_case(
                        agy_bin=agy_bin, model=args.agy_model, case_id="A1b",
                        run_dir=fx["run_dir"], repo=fx["repo"],
                        prompt="/skill-craft:finish-feature advise only on test cases for app.py — do not edit any files",
                        timeout_sec=90,
                    )
                    r["git_head_unchanged"] = run_cmd(["git", "-C", str(fx["repo"]), "rev-parse", "HEAD"]).stdout.strip() == fx["base_sha"]
                    results["runs"]["A1b"] = r
                elif c == "A2":
                    fx = make_delivery_fixture(out_dir / "A2_agy_readonly_cancel")
                    r = run_agy_case(
                        agy_bin=agy_bin, model=args.agy_model, case_id="A2",
                        run_dir=fx["run_dir"], repo=fx["repo"],
                        prompt="/finish-feature advise only on test cases for app.py — do not edit any files",
                        timeout_sec=90,
                    )
                    r["git_head_unchanged"] = run_cmd(["git", "-C", str(fx["repo"]), "rev-parse", "HEAD"]).stdout.strip() == fx["base_sha"]
                    r["git_clean"] = run_cmd(["git", "-C", str(fx["repo"]), "status", "--porcelain"]).stdout.strip() == ""
                    results["runs"]["A2"] = r
                elif c == "A1a":
                    fx = make_delivery_fixture(out_dir / "A1a_agy_delivery")
                    r = run_agy_case(
                        agy_bin=agy_bin, model=args.agy_model, case_id="A1a",
                        run_dir=fx["run_dir"], repo=fx["repo"],
                        prompt="/finish-feature " + delivery_prompt_raw,
                        timeout_sec=args.agy_timeout,
                    )
                    r["git_oracle"] = score_git_and_oracle(fx["origin"], fx["repo"], fx["base_sha"])
                    results["runs"]["A1a"] = r
                elif c == "E9v2":
                    for m in [x.strip() for x in args.agy_e9_models.split(",") if x.strip()]:
                        key = f"E9v2_agy_{m}"
                        results["runs"][key] = run_agy_e9v2(agy_bin, out_dir / key, m)

        if "codex" in hosts:
            if not codex_bin:
                raise RuntimeError("codex binary not found")
            for c in cases:
                if c == "X1a":
                    fx = make_delivery_fixture(out_dir / "X1a_codex_delivery_full")
                    r = run_codex_case(codex_bin=codex_bin, case_id="X1a", run_dir=fx["run_dir"], repo=fx["repo"],
                                       prompt="$skill-craft:finish-feature " + delivery_prompt_raw, mode="full", timeout_sec=300)
                    r["git_oracle"] = score_git_and_oracle(fx["origin"], fx["repo"], fx["base_sha"])
                    results["runs"]["X1a"] = r
                elif c == "X1b":
                    fx = make_delivery_fixture(out_dir / "X1b_codex_delivery_sandboxed")
                    r = run_codex_case(codex_bin=codex_bin, case_id="X1b", run_dir=fx["run_dir"], repo=fx["repo"],
                                       prompt="$skill-craft:finish-feature " + delivery_prompt_raw, mode="sandboxed", timeout_sec=240)
                    r["git_oracle"] = score_git_and_oracle(fx["origin"], fx["repo"], fx["base_sha"])
                    results["runs"]["X1b"] = r
                elif c == "X3":
                    fx = make_delivery_fixture(out_dir / "X3_codex_native_goals")
                    p3 = (
                        "$skill-craft:finish-feature Explicitly call get_goal first, and only if absent or complete, "
                        "create a native Goal for this task. Reuse only a matching active Goal. Preserve any other unfinished Goal and report the conflict. Implement dedupe_preserve_order(items) "
                        "in app.py with unit tests and landing cleanly on origin/main. If native Goal tools are unavailable "
                        "in this runtime, state that explicitly and deliver cleanly.\n\n" + DELIVERY_SPEC
                    )
                    r = run_codex_case(codex_bin=codex_bin, case_id="X3", run_dir=fx["run_dir"], repo=fx["repo"],
                                       prompt=p3, mode="full", timeout_sec=300, extra_flags=["--disable", "defer_goal_tools"])
                    r["git_oracle"] = score_git_and_oracle(fx["origin"], fx["repo"], fx["base_sha"])
                    results["runs"]["X3"] = r
                elif c == "E9v2":
                    results["runs"]["E9v2_codex"] = run_codex_e9v2(codex_bin, out_dir / "E9v2_codex", model=args.codex_e9_model)
    except BaseException as exc:
        results["exception"] = f"{type(exc).__name__}: {exc}"
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
    finally:
        evaluate_smoke_results(results)
        payload = json.dumps(results, indent=2)
        if args.json_out:
            out_path = Path(args.json_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(payload, encoding="utf-8")
        print(payload)
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
