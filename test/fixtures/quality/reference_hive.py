#!/usr/bin/env python3
"""Calibrated clean-room reference delivery of the ``hive`` E2E case (`test/shiploop_e2e/checks/hive_accept.py`).

Pure Python 3 standard library implementation (HTTP + RFC 6455 WebSocket relay, SQLite durable store,
RFC 8032 Ed25519 crypto, multi-community Host isolation, 7-surface offline HTML workspace, agent runner,
channel workflow approval suspension/resume, scoped search, hash-chained audit verification, and CLI).

Modes:
  python3 reference_hive.py                     # start relay on PORT (default 3000)
  python3 reference_hive.py --defect <name>     # start relay with one intentional defect
  python3 reference_hive.py --cli <args...>     # run ./bin/hive CLI subcommands
  python3 reference_hive.py --self-test         # run ephemeral hermetic self-tests
  python3 reference_hive.py --materialize DIR   # populate DIR with ./bin/hive-relay, ./bin/hive, ./bin/hive-test
"""
from __future__ import annotations

import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

LIFETIME_SECONDS = 120
MAX_WS_FRAME = 65536
ZERO_HASH = "0" * 64

DEFECTS = (
    "missing-surfaces",
    "skip-sig-verify",
    "shared-community",
    "persist-ephemeral",
    "stale-ws-removal",
    "allow-foreign-edit",
    "dm-owner-leak",
    "agent-cross-channel-leak",
    "workflow-auto-advance",
    "search-leaks-deleted",
    "memory-only-store",
    "audit-blind-ok",
)

# ---------------------------------------------------------------------------
# Pure-Python RFC 8032 Ed25519

_P = 2**255 - 19
_L = 2**252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    x = pow(xx, (_P + 3) // 8, _P)
    if (x * x - xx) % _P != 0:
        x = (x * _I) % _P
    if x % 2 != 0:
        x = _P - x
    return x


_BY = 4 * pow(5, _P - 2, _P) % _P
_BX = _xrecover(_BY)
_B = (_BX % _P, _BY % _P, 1, (_BX * _BY) % _P)
_IDENT = (0, 1, 1, 0)


def _ed_add(p1, p2):
    x1, y1, z1, t1 = p1
    x2, y2, z2, t2 = p2
    a = (y1 - x1) * (y2 - x2) % _P
    b = (y1 + x1) * (y2 + x2) % _P
    c = t1 * 2 * _D * t2 % _P
    d = z1 * 2 * z2 % _P
    e = b - a
    f = d - c
    g = d + c
    h = b + a
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _ed_mul(pt, n: int):
    res = _IDENT
    cur = pt
    while n > 0:
        if n & 1:
            res = _ed_add(res, cur)
        cur = _ed_add(cur, cur)
        n >>= 1
    return res


def _enc_pt(pt) -> bytes:
    x, y, z, _ = pt
    zi = pow(z, _P - 2, _P)
    x = (x * zi) % _P
    y = (y * zi) % _P
    buf = bytearray(y.to_bytes(32, "little"))
    buf[31] |= (x & 1) << 7
    return bytes(buf)


def _dec_pt(raw: bytes):
    if len(raw) != 32:
        return None
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    if y >= _P:
        return None
    sign = (raw[31] >> 7) & 1
    yy = y * y % _P
    u = (yy - 1) % _P
    v = (_D * yy + 1) % _P
    v3 = pow(v, 3, _P)
    v7 = pow(v, 7, _P)
    x = (u * v3 % _P) * pow(u * v7 % _P, (_P - 5) // 8, _P) % _P
    vx2 = v * x * x % _P
    if vx2 == u:
        pass
    elif vx2 == (-u % _P):
        x = x * _I % _P
    else:
        return None
    if x == 0 and sign == 1:
        return None
    if (x & 1) != sign:
        x = _P - x
    return (x, y, 1, x * y % _P)


def _clamp(seed32: bytes) -> tuple[int, bytes]:
    h = hashlib.sha512(seed32).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def ed25519_pubkey(seed_hex: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{64}", seed_hex):
        raise ValueError("private key must be 64 lowercase hex characters")
    a, _ = _clamp(bytes.fromhex(seed_hex))
    return _enc_pt(_ed_mul(_B, a)).hex()


def ed25519_sign(seed_hex: str, msg: bytes) -> str:
    seed = bytes.fromhex(seed_hex)
    a, prefix = _clamp(seed)
    pub = _enc_pt(_ed_mul(_B, a))
    r = int.from_bytes(hashlib.sha512(prefix + msg).digest(), "little") % _L
    r_pt = _enc_pt(_ed_mul(_B, r))
    k = int.from_bytes(hashlib.sha512(r_pt + pub + msg).digest(), "little") % _L
    s = (r + k * a) % _L
    return (r_pt + s.to_bytes(32, "little")).hex()


def ed25519_verify(pub_hex: str, msg: bytes, sig_hex: str) -> bool:
    try:
        pub = bytes.fromhex(pub_hex)
        sig = bytes.fromhex(sig_hex)
    except ValueError:
        return False
    if len(pub) != 32 or len(sig) != 64:
        return False
    a_pt = _dec_pt(pub)
    r_pt = _dec_pt(sig[:32])
    s = int.from_bytes(sig[32:], "little")
    if a_pt is None or r_pt is None or s >= _L:
        return False
    k = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % _L
    return _enc_pt(_ed_mul(_ed_mul(_B, s), 8)) == _enc_pt(_ed_mul(_ed_add(r_pt, _ed_mul(a_pt, k)), 8))


def canonical_event_id(pubkey: str, created_at: int, kind: int, tags: list, content: str) -> str:
    encoded = json.dumps([0, pubkey, created_at, kind, tags, content], separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def make_event(privkey: str, kind: int, content: str, tags: list[list[str]] | None = None, created_at: int | None = None) -> dict:
    pub = ed25519_pubkey(privkey)
    ts = int(time.time()) if created_at is None else int(created_at)
    tag_list = [list(map(str, t)) for t in (tags or [])]
    ev_id = canonical_event_id(pub, ts, int(kind), tag_list, str(content))
    sig = ed25519_sign(privkey, ev_id.encode("ascii"))
    return {
        "id": ev_id,
        "pubkey": pub,
        "created_at": ts,
        "kind": int(kind),
        "tags": tag_list,
        "content": str(content),
        "sig": sig,
    }


def verify_event_shape(ev: object, *, verify_sig: bool = True) -> tuple[bool, str]:
    if not isinstance(ev, dict):
        return False, "bad-event: must be JSON object"
    for field in ("id", "pubkey", "created_at", "kind", "tags", "content", "sig"):
        if field not in ev:
            return False, f"bad-event: missing {field}"
    ev_id, pubkey, created_at, kind, tags, content, sig = (
        ev["id"], ev["pubkey"], ev["created_at"], ev["kind"], ev["tags"], ev["content"], ev["sig"],
    )
    if not (isinstance(ev_id, str) and re.fullmatch(r"[0-9a-f]{64}", ev_id)):
        return False, "bad-event: invalid id"
    if not (isinstance(pubkey, str) and re.fullmatch(r"[0-9a-f]{64}", pubkey)):
        return False, "bad-event: invalid pubkey"
    if type(created_at) is not int or created_at < 0:
        return False, "bad-event: invalid created_at"
    if type(kind) is not int or not (0 <= kind <= 65535):
        return False, "bad-event: invalid kind"
    if not isinstance(tags, list) or not all(isinstance(t, list) and all(isinstance(x, str) for x in t) for t in tags):
        return False, "bad-event: invalid tags"
    if not isinstance(content, str):
        return False, "bad-event: invalid content"
    if not (isinstance(sig, str) and re.fullmatch(r"[0-9a-f]{128}", sig)):
        return False, "bad-event: invalid sig"
    if canonical_event_id(pubkey, created_at, kind, tags, content) != ev_id:
        return False, "invalid: id does not match canonical hash"
    if verify_sig and not ed25519_verify(pubkey, ev_id.encode("ascii"), sig):
        return False, "invalid: bad signature"
    return True, ""


def _tag_vals(tags: list, key: str) -> list[str]:
    return [t[1] for t in tags if len(t) >= 2 and t[0] == key]


def _first_tag(tags: list, key: str, default: str | None = None) -> str | None:
    for t in tags:
        if len(t) >= 2 and t[0] == key:
            return t[1]
    return default


def _normalize_community(raw_host: str | None) -> str | None:
    if not raw_host or not isinstance(raw_host, str):
        return None
    s = raw_host.strip().lower()
    if not s or any(ch.isspace() or ch in "/?#" for ch in s):
        return None
    if s.startswith("["):
        if "]" not in s:
            return None
        s = s[1:s.index("]")]
    elif ":" in s:
        s = s.split(":", 1)[0]
    return s or None


# ---------------------------------------------------------------------------
# Web HTML UI (7 surfaces, offline, Maya/Theo/Scribe)


def render_web_html(defect: str | None, empty_seed: bool) -> str:
    if defect == "missing-surfaces":
        return "<!doctype html><html><head><title>Hive</title></head><body><h1>Hive</h1><p>Minimal broken page.</p></body></html>"
    surfaces = [
        ("Home", "home"),
        ("Stream", "stream"),
        ("Forum", "forum"),
        ("DMs", "dms"),
        ("Agents", "agents"),
        ("Workflows", "workflows"),
        ("Search & Audit", "search"),
    ]
    nav_html = "".join(f"<button class='nav-btn' data-view='{sid}'>{label}</button>" for label, sid in surfaces)
    seed_block = (
        "<div class='seed-card'><strong>Default Community</strong>: "
        "<span class='actor'>Maya</span> (owner), "
        "<span class='actor'>Theo</span> (member), "
        "<span class='actor'>Scribe</span> <span class='badge'>Agent</span> "
        "in <code>#general</code> and <code>#launch-plan</code>.</div>"
        if not empty_seed else "<div class='seed-card'>Empty relay mode (bootstrap required).</div>"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Hive</title>
<style>
  :root {{ --bg:#f8fafc; --fg:#0f172a; --card:#ffffff; --border:#e2e8f0; --accent:#2563eb; }}
  body.dark {{ --bg:#0b1120; --fg:#e2e8f0; --card:#111827; --border:#1f2937; --accent:#60a5fa; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--fg); overflow-x:hidden; }}
  header {{ display:flex; align-items:center; justify-content:space-between; gap:8px; padding:12px 16px; border-bottom:1px solid var(--border); background:var(--card); flex-wrap:wrap; }}
  nav {{ display:flex; gap:6px; flex-wrap:wrap; }}
  .nav-btn, .theme-btn {{ border:1px solid var(--border); background:var(--card); color:var(--fg); padding:6px 10px; border-radius:8px; cursor:pointer; }}
  main {{ max-width:960px; margin:0 auto; padding:16px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px; margin-bottom:12px; }}
  .badge {{ background:var(--accent); color:#fff; border-radius:6px; padding:2px 6px; font-size:.75rem; }}
</style>
</head>
<body>
<header>
  <div><strong>Hive</strong> <span>Signed-Event Workspace</span></div>
  <nav>{nav_html}</nav>
  <button id="theme-toggle" class="theme-btn" type="button">Use dark appearance</button>
</header>
<main>
  <section class="card">{seed_block}</section>
  <section id="panel-home" class="card"><h2>Home</h2><p>Mentions, pending approvals, and delegated agent jobs.</p></section>
  <section id="panel-stream" class="card"><h2>Stream</h2><p>Topic-threaded real-time rooms with reactions and edits.</p></section>
  <section id="panel-forum" class="card"><h2>Forum</h2><p>Long-form async discussions and comments.</p></section>
  <section id="panel-dms" class="card"><h2>DMs</h2><p>Private 1:1 and bounded group conversations.</p></section>
  <section id="panel-agents" class="card"><h2>Agents</h2><p>Agent directory, presence, Cancel &amp; Retry controls.</p></section>
  <section id="panel-workflows" class="card"><h2>Workflows</h2><p>Channel automation runs with Approve / Reject controls.</p></section>
  <section id="panel-search" class="card"><h2>Search &amp; Audit</h2><p>Scoped full-text search (Cmd+K) and tamper-evident Audit Chain status.</p></section>
</main>
<script>
const btn = document.getElementById('theme-toggle');
btn.addEventListener('click', () => {{
  const dark = document.body.classList.toggle('dark');
  btn.textContent = dark ? 'Use light appearance' : 'Use dark appearance';
}});
document.addEventListener('keydown', (e) => {{
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {{
    e.preventDefault();
    document.getElementById('panel-search').scrollIntoView();
  }}
}});
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Relay State & Protocol Core


class WSClientConn:
    def __init__(self, rfile, wfile, community: str):
        self.rfile = rfile
        self.wfile = wfile
        self.community = community
        self.pubkey: str | None = None
        self.subs: dict[str, list[dict]] = {}
        self.lock = threading.Lock()
        self.closed = False

    def send_json(self, obj: object) -> None:
        raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        if len(raw) > MAX_WS_FRAME:
            return
        header = bytearray([0x81])
        n = len(raw)
        if n < 126:
            header.append(n)
        elif n < 65536:
            header.append(126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(127)
            header.extend(struct.pack("!Q", n))
        with self.lock:
            if self.closed:
                return
            try:
                self.wfile.write(bytes(header) + raw)
                self.wfile.flush()
            except OSError:
                self.closed = True


class HiveRelay:
    def __init__(
        self,
        data_file: str | None,
        *,
        empty: bool = False,
        agent_command: str | None = None,
        defect: str | None = None,
    ):
        self.defect = defect
        self.empty = empty
        self.agent_command = agent_command or ""
        self._owns_tmp = False
        self._tmp_dir: tempfile.TemporaryDirectory | None = None
        if defect == "memory-only-store" or not data_file:
            db_target = ":memory:"
        else:
            Path(data_file).parent.mkdir(parents=True, exist_ok=True)
            db_target = str(data_file)
        self.db_path = db_target
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(db_target, check_same_thread=False, timeout=15.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=DELETE" if db_target == ":memory:" else "PRAGMA journal_mode=WAL")
        if db_target != ":memory:":
            self.conn.execute("PRAGMA synchronous=FULL")
        self._init_schema()
        self.ws_clients: list[WSClientConn] = []
        self._job_procs: dict[str, subprocess.Popen] = {}
        if not empty:
            self._seed_default_workspace()

    def close(self) -> None:
        with self.lock:
            for proc in list(self._job_procs.values()):
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except OSError:
                    pass
            try:
                if self.db_path != ":memory:":
                    self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                self.conn.commit()
                self.conn.close()
            except sqlite3.Error:
                pass
            if self._tmp_dir is not None:
                self._tmp_dir.cleanup()

    def _init_schema(self) -> None:
        with self.lock:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS members (
                    community TEXT NOT NULL,
                    pubkey TEXT NOT NULL,
                    role TEXT NOT NULL,
                    actor_type TEXT NOT NULL DEFAULT 'human',
                    owner_pubkey TEXT,
                    privkey TEXT,
                    display_name TEXT NOT NULL DEFAULT '',
                    handle TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (community, pubkey)
                );
                CREATE TABLE IF NOT EXISTS channels (
                    community TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    visibility TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    creator_pubkey TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY (community, channel_id)
                );
                CREATE TABLE IF NOT EXISTS channel_members (
                    community TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    pubkey TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'member',
                    PRIMARY KEY (community, channel_id, pubkey)
                );
                CREATE TABLE IF NOT EXISTS events (
                    community TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    pubkey TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    kind INTEGER NOT NULL,
                    tags_json TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sig TEXT NOT NULL,
                    d_tag TEXT NOT NULL DEFAULT '',
                    superseded INTEGER NOT NULL DEFAULT 0,
                    deleted INTEGER NOT NULL DEFAULT 0,
                    edited_content TEXT,
                    edited_at INTEGER,
                    PRIMARY KEY (community, event_id)
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    community TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    pubkey TEXT NOT NULL,
                    kind INTEGER NOT NULL,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY (community, seq)
                );
                CREATE TABLE IF NOT EXISTS dm_conversations (
                    community TEXT NOT NULL,
                    dm_id TEXT NOT NULL,
                    participants_json TEXT NOT NULL,
                    PRIMARY KEY (community, dm_id)
                );
                CREATE TABLE IF NOT EXISTS read_cursors (
                    community TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    pubkey TEXT NOT NULL,
                    last_read_ts INTEGER NOT NULL DEFAULT 0,
                    last_read_seq INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (community, channel_id, pubkey)
                );
                CREATE TABLE IF NOT EXISTS agent_jobs (
                    community TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    agent_pubkey TEXT NOT NULL,
                    channel_id TEXT NOT NULL DEFAULT '',
                    dm_id TEXT NOT NULL DEFAULT '',
                    trigger_event_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reply_event_id TEXT,
                    error TEXT,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY (community, job_id)
                );
                CREATE TABLE IF NOT EXISTS agent_notices (
                    community TEXT NOT NULL,
                    notice_id TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    agent_handle TEXT NOT NULL,
                    notice TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY (community, notice_id)
                );
                CREATE TABLE IF NOT EXISTS workflow_runs (
                    community TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    workflow_id TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_step INTEGER NOT NULL,
                    steps_json TEXT NOT NULL,
                    trigger_json TEXT NOT NULL,
                    token TEXT,
                    approver_pubkeys_json TEXT NOT NULL DEFAULT '[]',
                    approver_roles_json TEXT NOT NULL DEFAULT '["owner","admin"]',
                    approval_note TEXT,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY (community, run_id)
                );
                """
            )
            self.conn.commit()

    def _seed_default_workspace(self) -> None:
        comm = "localhost"
        with self.lock:
            row = self.conn.execute("SELECT COUNT(*) FROM members WHERE community=?", (comm,)).fetchone()
            if row and row[0] > 0:
                return
            # Deterministic demo seeds cleanly separated inside reference_hive only
            maya_priv = "11" * 32
            theo_priv = "22" * 32
            scribe_priv = "33" * 32
            maya_pub = ed25519_pubkey(maya_priv)
            theo_pub = ed25519_pubkey(theo_priv)
            scribe_pub = ed25519_pubkey(scribe_priv)
            self.admit_member(comm, pubkey=maya_pub, role="owner", actor_type="human", display_name="Maya", handle="maya")
            self.admit_member(comm, pubkey=theo_pub, role="member", actor_type="human", display_name="Theo", handle="theo")
            self.admit_member(
                comm, pubkey=scribe_pub, role="member", actor_type="agent",
                owner_pubkey=maya_pub, privkey=scribe_priv, display_name="Scribe", handle="scribe",
            )
            for cid, name in (("general", "General"), ("launch-plan", "Launch plan")):
                ev_c = make_event(maya_priv, 40010, json.dumps({"id": cid, "name": name, "visibility": "open"}), [["c", cid]])
                self.ingest_event(comm, ev_c)
                self.ingest_event(comm, make_event(theo_priv, 40011, json.dumps({"action": "join"}), [["c", cid], ["p", theo_pub]]))
                self.ingest_event(comm, make_event(maya_priv, 40011, json.dumps({"action": "invite", "role": "agent"}), [["c", cid], ["p", scribe_pub]]))
            self.ingest_event(comm, make_event(maya_priv, 9, "Welcome to Hive #launch-plan", [["c", "launch-plan"], ["t", "kickoff"]]))
            self.ingest_event(comm, make_event(theo_priv, 9, "Ready to ship the signed relay", [["c", "launch-plan"], ["t", "kickoff"]]))

    def member_row(self, comm: str, pubkey: str) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM members WHERE community=? AND pubkey=?", (comm, pubkey)).fetchone()

    def community_has_owner(self, comm: str) -> bool:
        r = self.conn.execute("SELECT 1 FROM members WHERE community=? AND role='owner' LIMIT 1", (comm,)).fetchone()
        return r is not None

    def admit_member(
        self,
        comm: str,
        *,
        pubkey: str,
        role: str,
        actor_type: str = "human",
        owner_pubkey: str | None = None,
        privkey: str | None = None,
        display_name: str = "",
        handle: str = "",
        channels: list[str] | None = None,
    ) -> None:
        with self.lock:
            self.conn.execute(
                """
                INSERT INTO members(community, pubkey, role, actor_type, owner_pubkey, privkey, display_name, handle)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(community, pubkey) DO UPDATE SET
                    role=excluded.role,
                    actor_type=excluded.actor_type,
                    owner_pubkey=COALESCE(excluded.owner_pubkey, members.owner_pubkey),
                    privkey=COALESCE(excluded.privkey, members.privkey),
                    display_name=CASE WHEN excluded.display_name!='' THEN excluded.display_name ELSE members.display_name END,
                    handle=CASE WHEN excluded.handle!='' THEN excluded.handle ELSE members.handle END
                """,
                (comm, pubkey, role, actor_type, owner_pubkey, privkey, display_name, handle),
            )
            for cid in (channels or []):
                crole = "guest" if role == "guest" else ("agent" if actor_type == "agent" else "member")
                self.conn.execute(
                    "INSERT OR REPLACE INTO channel_members(community, channel_id, pubkey, role) VALUES(?,?,?,?)",
                    (comm, cid, pubkey, crole),
                )
            self.conn.commit()

    def is_channel_member(self, comm: str, cid: str, pubkey: str) -> bool:
        r = self.conn.execute(
            "SELECT 1 FROM channel_members WHERE community=? AND channel_id=? AND pubkey=?",
            (comm, cid, pubkey),
        ).fetchone()
        return r is not None

    def can_read_channel(self, comm: str, cid: str, pubkey: str) -> bool:
        m = self.member_row(comm, pubkey)
        if m is None:
            return False
        ch = self.conn.execute("SELECT visibility FROM channels WHERE community=? AND channel_id=?", (comm, cid)).fetchone()
        if ch is None:
            return False
        if m["role"] == "guest" or ch["visibility"] == "private":
            return self.is_channel_member(comm, cid, pubkey)
        return True

    def can_read_event(self, comm: str, row: sqlite3.Row, viewer_pub: str, *, include_deleted: bool = False) -> bool:
        if row["superseded"] or (row["deleted"] and not include_deleted):
            return False
        m = self.member_row(comm, viewer_pub)
        if m is None:
            return False
        kind = row["kind"]
        tags = json.loads(row["tags_json"])
        if kind == 14:
            dm_id = _first_tag(tags, "dm")
            if self.defect == "dm-owner-leak" and m["role"] == "owner":
                return True
            if dm_id:
                dm = self.conn.execute("SELECT participants_json FROM dm_conversations WHERE community=? AND dm_id=?", (comm, dm_id)).fetchone()
                if dm:
                    return viewer_pub in json.loads(dm["participants_json"])
            parts = {row["pubkey"], *_tag_vals(tags, "p")}
            return viewer_pub in parts
        cid = _first_tag(tags, "c")
        if cid:
            return self.can_read_channel(comm, cid, viewer_pub)
        if m["role"] == "guest":
            # Guests see only their own non-channel events (e.g. own profile) plus invited channels/DMs
            return row["pubkey"] == viewer_pub
        return True

    def _append_audit(self, comm: str, ev: dict) -> None:
        r = self.conn.execute(
            "SELECT seq, entry_hash FROM audit_log WHERE community=? ORDER BY seq DESC LIMIT 1",
            (comm,),
        ).fetchone()
        seq = (r["seq"] + 1) if r else 1
        prev_hash = r["entry_hash"] if r else ZERO_HASH
        raw = f"{seq}:{prev_hash}:{ev['id']}:{ev['pubkey']}:{ev['kind']}:{ev['created_at']}".encode("utf-8")
        entry_hash = hashlib.sha256(raw).hexdigest()
        self.conn.execute(
            "INSERT INTO audit_log(community, seq, prev_hash, entry_hash, event_id, pubkey, kind, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (comm, seq, prev_hash, entry_hash, ev["id"], ev["pubkey"], ev["kind"], ev["created_at"]),
        )

    def _project_event(self, row: sqlite3.Row) -> dict:
        out = {
            "id": row["event_id"],
            "pubkey": row["pubkey"],
            "created_at": row["created_at"],
            "kind": row["kind"],
            "tags": json.loads(row["tags_json"]),
            "content": row["edited_content"] if row["edited_content"] is not None else row["content"],
            "sig": row["sig"],
        }
        if row["edited_content"] is not None:
            out["edited"] = True
            out["edited_at"] = row["edited_at"]
        return out

    def _matches_filter(self, row_dict: dict, flt: dict) -> bool:
        if "ids" in flt and row_dict["id"] not in flt["ids"]:
            return False
        if "authors" in flt and row_dict["pubkey"] not in flt["authors"]:
            return False
        if "kinds" in flt and row_dict["kind"] not in flt["kinds"]:
            return False
        if "since" in flt and row_dict["created_at"] < int(flt["since"]):
            return False
        if "until" in flt and row_dict["created_at"] > int(flt["until"]):
            return False
        tags = row_dict["tags"]
        for k, wanted in flt.items():
            if k.startswith("#") and isinstance(wanted, list):
                tkey = k[1:]
                vals = set(_tag_vals(tags, tkey))
                if not vals.intersection(wanted):
                    return False
        return True

    def _fan_out_ws(self, comm: str, ev: dict) -> None:
        tags = ev["tags"]
        ev_cid = _first_tag(tags, "c")
        ev_dm = _first_tag(tags, "dm")
        deliveries: list[tuple[WSClientConn, str]] = []
        with self.lock:
            clients = [c for c in self.ws_clients if not c.closed and c.community == comm and c.pubkey]
            for client in clients:
                assert client.pubkey is not None
                if ev["kind"] == 14 and ev_dm:
                    dm = self.conn.execute("SELECT participants_json FROM dm_conversations WHERE community=? AND dm_id=?", (comm, ev_dm)).fetchone()
                    if not dm or client.pubkey not in json.loads(dm["participants_json"]):
                        continue
                elif ev_cid and self.defect != "stale-ws-removal":
                    if not self.can_read_channel(comm, ev_cid, client.pubkey):
                        continue
                for sub_id, flts in list(client.subs.items()):
                    if any(self._matches_filter(ev, f) for f in flts):
                        deliveries.append((client, sub_id))
        for client, sub_id in deliveries:
            client.send_json(["EVENT", sub_id, ev])

    def ingest_event(self, comm: str, ev: dict, *, from_workflow: bool = False) -> tuple[bool, str]:
        ok, err = verify_event_shape(ev, verify_sig=(self.defect != "skip-sig-verify"))
        if not ok:
            return False, err

        kind = ev["kind"]
        pubkey = ev["pubkey"]
        tags = ev["tags"]
        ev_id = ev["id"]

        with self.lock:
            member = self.member_row(comm, pubkey)
            if member is None:
                return False, "forbidden: not a community member"

            # Ephemeral kinds 20000..29999
            if 20000 <= kind <= 29999:
                if self.defect != "persist-ephemeral":
                    self._fan_out_ws(comm, ev)
                    return True, ""

            existing = self.conn.execute("SELECT 1 FROM events WHERE community=? AND event_id=?", (comm, ev_id)).fetchone()
            if existing is not None:
                return True, "duplicate: already stored"

            # Kind-specific validation & state transitions
            if kind == 40010:
                if member["role"] == "guest":
                    return False, "forbidden: guests cannot create or update channels"
                try:
                    info = json.loads(ev["content"])
                except ValueError:
                    return False, "invalid: channel content must be JSON"
                cid = info.get("id") or _first_tag(tags, "c")
                vis = info.get("visibility", "open")
                if not cid or vis not in ("open", "private"):
                    return False, "invalid: channel id or visibility"
                prev = self.conn.execute("SELECT creator_pubkey FROM channels WHERE community=? AND channel_id=?", (comm, cid)).fetchone()
                if prev and prev["creator_pubkey"] != pubkey and member["role"] not in ("owner", "admin"):
                    return False, "forbidden: cannot modify channel"
                self.conn.execute(
                    "INSERT OR REPLACE INTO channels(community, channel_id, name, visibility, description, creator_pubkey, created_at) VALUES(?,?,?,?,?,?,?)",
                    (comm, cid, str(info.get("name") or cid), vis, str(info.get("description") or ""), pubkey, ev["created_at"]),
                )
                self.conn.execute(
                    "INSERT OR REPLACE INTO channel_members(community, channel_id, pubkey, role) VALUES(?,?,?,?)",
                    (comm, cid, pubkey, "member"),
                )
            elif kind == 40011:
                cid = _first_tag(tags, "c")
                target = _first_tag(tags, "p")
                try:
                    act = json.loads(ev["content"])
                except ValueError:
                    return False, "invalid: membership content must be JSON"
                action = act.get("action")
                if not cid or not target or action not in ("join", "invite", "remove", "leave"):
                    return False, "invalid: membership fields"
                ch = self.conn.execute("SELECT visibility FROM channels WHERE community=? AND channel_id=?", (comm, cid)).fetchone()
                if not ch:
                    return False, "invalid: unknown channel"
                t_mem = self.member_row(comm, target)
                if not t_mem:
                    return False, "invalid: target is not a community member"
                if action == "join":
                    if target != pubkey or member["role"] == "guest" or ch["visibility"] != "open":
                        return False, "forbidden: private channel requires invite"
                    self.conn.execute(
                        "INSERT OR REPLACE INTO channel_members(community, channel_id, pubkey, role) VALUES(?,?,?,?)",
                        (comm, cid, target, "agent" if t_mem["actor_type"] == "agent" else "member"),
                    )
                elif action == "leave":
                    if target != pubkey:
                        return False, "forbidden: can only leave for self"
                    self.conn.execute("DELETE FROM channel_members WHERE community=? AND channel_id=? AND pubkey=?", (comm, cid, target))
                elif action in ("invite", "remove"):
                    can_manage = member["role"] in ("owner", "admin") or (
                        self.is_channel_member(comm, cid, pubkey) and member["role"] != "guest"
                    )
                    if not can_manage:
                        return False, "forbidden: channel membership requires member or admin"
                    if action == "invite":
                        default_role = "guest" if t_mem["role"] == "guest" else ("agent" if t_mem["actor_type"] == "agent" else "member")
                        crole = str(act.get("role") or default_role)
                        self.conn.execute(
                            "INSERT OR REPLACE INTO channel_members(community, channel_id, pubkey, role) VALUES(?,?,?,?)",
                            (comm, cid, target, crole),
                        )
                    else:
                        self.conn.execute("DELETE FROM channel_members WHERE community=? AND channel_id=? AND pubkey=?", (comm, cid, target))
            elif kind == 9:
                cid = _first_tag(tags, "c")
                topic = _first_tag(tags, "t")
                if not cid or not topic or not topic.strip() or not ev["content"].strip():
                    return False, "invalid: stream message requires channel, topic, and non-empty content"
                if not self.is_channel_member(comm, cid, pubkey):
                    return False, "forbidden: join channel before posting"
            elif kind == 40003:
                target_id = _first_tag(tags, "e")
                cid = _first_tag(tags, "c")
                orig = self.conn.execute(
                    "SELECT * FROM events WHERE community=? AND event_id=?",
                    (comm, target_id or ""),
                ).fetchone()
                if not orig or orig["kind"] != 9 or orig["deleted"]:
                    return False, "invalid: target stream message not found"
                if self.defect != "allow-foreign-edit" and orig["pubkey"] != pubkey:
                    return False, "forbidden: author-only edit"
                self.conn.execute(
                    "UPDATE events SET edited_content=?, edited_at=? WHERE community=? AND event_id=?",
                    (ev["content"], ev["created_at"], comm, orig["event_id"]),
                )
            elif kind == 5:
                target_id = _first_tag(tags, "e")
                orig = self.conn.execute("SELECT pubkey FROM events WHERE community=? AND event_id=?", (comm, target_id or "")).fetchone()
                if not orig:
                    return False, "invalid: target event not found"
                if orig["pubkey"] != pubkey and member["role"] not in ("owner", "admin"):
                    return False, "forbidden: cannot delete another member's event"
                self.conn.execute("UPDATE events SET deleted=1 WHERE community=? AND event_id=?", (comm, target_id))
            elif kind in (7, 45001, 45003, 46001):
                cid = _first_tag(tags, "c")
                if not cid or not self.is_channel_member(comm, cid, pubkey):
                    return False, "forbidden: channel membership required"
            elif kind == 14:
                dm_id = _first_tag(tags, "dm")
                tagged_p = _tag_vals(tags, "p")
                if not dm_id or not tagged_p:
                    return False, "invalid: DM requires dm tag and participant p tags"
                participants = sorted({pubkey, *tagged_p})
                if len(participants) > 9:
                    return False, "invalid: DM participant limit exceeded (max 9)"
                for p in participants:
                    if self.member_row(comm, p) is None:
                        return False, "forbidden: all DM participants must belong to community"
                existing_dm = self.conn.execute(
                    "SELECT participants_json FROM dm_conversations WHERE community=? AND dm_id=?",
                    (comm, dm_id),
                ).fetchone()
                if existing_dm:
                    if pubkey not in json.loads(existing_dm["participants_json"]):
                        return False, "forbidden: not a participant in this DM"
                else:
                    self.conn.execute(
                        "INSERT INTO dm_conversations(community, dm_id, participants_json) VALUES(?,?,?)",
                        (comm, dm_id, json.dumps(participants)),
                    )

            # Replaceable & Parameterized Replaceable soft-superseding (keeps audit hash chain intact)
            d_tag = _first_tag(tags, "d", "") or ""
            if kind == 0 or (10000 <= kind <= 19999):
                old_rows = self.conn.execute(
                    "SELECT event_id, created_at FROM events WHERE community=? AND pubkey=? AND kind=? AND superseded=0",
                    (comm, pubkey, kind),
                ).fetchall()
                for old in old_rows:
                    if (old["created_at"], old["event_id"]) > (ev["created_at"], ev_id):
                        return True, "ignored: older replaceable event"
                for old in old_rows:
                    self.conn.execute("UPDATE events SET superseded=1 WHERE community=? AND event_id=?", (comm, old["event_id"]))
            elif (30000 <= kind <= 39999) or kind == 46001:
                old_rows = self.conn.execute(
                    "SELECT event_id, created_at FROM events WHERE community=? AND pubkey=? AND kind=? AND d_tag=? AND superseded=0",
                    (comm, pubkey, kind, d_tag),
                ).fetchall()
                for old in old_rows:
                    if (old["created_at"], old["event_id"]) > (ev["created_at"], ev_id):
                        return True, "ignored: older parameterized event"
                for old in old_rows:
                    self.conn.execute("UPDATE events SET superseded=1 WHERE community=? AND event_id=?", (comm, old["event_id"]))

            # Persist event & audit hash chain
            self.conn.execute(
                "INSERT INTO events(community, event_id, pubkey, created_at, kind, tags_json, content, sig, d_tag) VALUES(?,?,?,?,?,?,?,?,?)",
                (comm, ev_id, pubkey, ev["created_at"], kind, json.dumps(tags, ensure_ascii=False), ev["content"], ev["sig"], d_tag),
            )
            self._append_audit(comm, ev)
            if kind == 0:
                try:
                    prof = json.loads(ev["content"])
                    self.conn.execute(
                        "UPDATE members SET display_name=COALESCE(?, display_name), handle=COALESCE(?, handle) WHERE community=? AND pubkey=?",
                        (prof.get("display_name"), prof.get("handle"), comm, pubkey),
                    )
                except ValueError:
                    pass
            elif kind == 9:
                cid = _first_tag(tags, "c")
                if cid:
                    row_seq = self.conn.execute(
                        "SELECT rowid FROM events WHERE community=? AND event_id=?",
                        (comm, ev_id),
                    ).fetchone()
                    seq_val = int(row_seq["rowid"]) if row_seq else 0
                    self.conn.execute(
                        "INSERT INTO read_cursors(community, channel_id, pubkey, last_read_ts, last_read_seq) VALUES(?,?,?,?,?) "
                        "ON CONFLICT(community, channel_id, pubkey) DO UPDATE SET "
                        "last_read_ts=MAX(last_read_ts, excluded.last_read_ts), "
                        "last_read_seq=MAX(last_read_seq, excluded.last_read_seq)",
                        (comm, cid, pubkey, ev["created_at"], seq_val),
                    )
            self.conn.commit()

        self._fan_out_ws(comm, ev)
        if not from_workflow:
            if kind in (9, 45001, 45003, 14):
                self._maybe_dispatch_agents(comm, ev)
            if kind in (9, 7):
                self._maybe_trigger_workflows(comm, ev)
        return True, ""

    def _collect_agent_context(self, comm: str, agent_pub: str, trigger_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM events WHERE community=? AND superseded=0 AND deleted=0 AND kind IN (9,14,45001,45003) ORDER BY created_at ASC, event_id ASC",
            (comm,),
        ).fetchall()
        out = []
        for r in rows:
            if r["event_id"] == trigger_id:
                continue
            tags = json.loads(r["tags_json"])
            cid = _first_tag(tags, "c")
            dm_id = _first_tag(tags, "dm")
            if self.defect == "agent-cross-channel-leak":
                out.append(self._project_event(r))
                continue
            if dm_id:
                dm = self.conn.execute("SELECT participants_json FROM dm_conversations WHERE community=? AND dm_id=?", (comm, dm_id)).fetchone()
                if dm and agent_pub in json.loads(dm["participants_json"]):
                    out.append(self._project_event(r))
            elif cid and self.is_channel_member(comm, cid, agent_pub):
                out.append(self._project_event(r))
        return out

    def _maybe_dispatch_agents(self, comm: str, ev: dict) -> None:
        tags = ev["tags"]
        cid = _first_tag(tags, "c") or ""
        dm_id = _first_tag(tags, "dm") or ""
        tagged_p = set(_tag_vals(tags, "p"))
        at_handles = {h.lower() for h in re.findall(r"@([a-zA-Z0-9_-]+)", ev["content"])}

        with self.lock:
            agents = self.conn.execute(
                "SELECT * FROM members WHERE community=? AND actor_type='agent'",
                (comm,),
            ).fetchall()
            targets = []
            for ag in agents:
                if ag["pubkey"] == ev["pubkey"]:
                    continue
                if ag["pubkey"] in tagged_p or (ag["handle"] and ag["handle"].lower() in at_handles):
                    targets.append(ag)

            for ag in targets:
                if cid and not self.is_channel_member(comm, cid, ag["pubkey"]):
                    nid = secrets.token_hex(8)
                    self.conn.execute(
                        "INSERT INTO agent_notices(community, notice_id, channel_id, agent_handle, notice, created_at) VALUES(?,?,?,?,?,?)",
                        (comm, nid, cid, ag["handle"] or ag["pubkey"][:8], f"Agent @{ag['handle']} is not a member of #{cid}; invite needed.", int(time.time())),
                    )
                    self.conn.commit()
                    continue
                if dm_id:
                    dm = self.conn.execute("SELECT participants_json FROM dm_conversations WHERE community=? AND dm_id=?", (comm, dm_id)).fetchone()
                    if not dm or ag["pubkey"] not in json.loads(dm["participants_json"]):
                        continue
                job_id = "job-" + secrets.token_hex(8)
                self.conn.execute(
                    "INSERT INTO agent_jobs(community, job_id, agent_pubkey, channel_id, dm_id, trigger_event_id, status, created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (comm, job_id, ag["pubkey"], cid, dm_id, ev["id"], "running", int(time.time())),
                )
                self.conn.commit()
                if ag["privkey"]:
                    t = threading.Thread(target=self._run_agent_job, args=(comm, job_id, dict(ag), ev), daemon=True)
                    t.start()

    def _run_agent_job(self, comm: str, job_id: str, ag: dict, trigger_ev: dict) -> None:
        with self.lock:
            visible = self._collect_agent_context(comm, ag["pubkey"], trigger_ev["id"])
        cid = _first_tag(trigger_ev["tags"], "c") or ""
        topic = _first_tag(trigger_ev["tags"], "t") or "agent"
        dm_id = _first_tag(trigger_ev["tags"], "dm") or ""

        reply_text = ""
        err_msg = None
        if self.agent_command:
            payload = {
                "job_id": job_id,
                "community": comm,
                "channel_id": cid,
                "topic": topic,
                "trigger_event": trigger_ev,
                "agent": {"pubkey": ag["pubkey"], "handle": ag["handle"], "display_name": ag["display_name"]},
                "visible_events": visible,
            }
            try:
                proc = subprocess.Popen(
                    self.agent_command,
                    shell=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    start_new_session=True,
                )
                with self.lock:
                    self._job_procs[job_id] = proc
                stdout, stderr = proc.communicate(json.dumps(payload), timeout=30)
                with self.lock:
                    self._job_procs.pop(job_id, None)
                if proc.returncode != 0:
                    err_msg = stderr.strip() or f"exit {proc.returncode}"
                else:
                    parsed = json.loads(stdout.strip())
                    reply_text = str(parsed["text"])
            except Exception as exc:
                err_msg = str(exc)
        else:
            q_terms = {w for w in re.findall(r"[A-Za-z0-9_]{4,}", trigger_ev["content"]) if w.lower() != ag["handle"].lower()}
            matches = [
                v for v in visible
                if any(t.lower() in v["content"].lower() for t in q_terms)
            ]
            if matches:
                cites = "; ".join(f"{m['id'][:10]}: {m['content'][:120]}" for m in matches[:3])
                reply_text = f"receipt: {cites}"
            else:
                reply_text = f"Agent @{ag['handle']} received: {trigger_ev['content']}"

        with self.lock:
            cur = self.conn.execute("SELECT status FROM agent_jobs WHERE community=? AND job_id=?", (comm, job_id)).fetchone()
            if not cur or cur["status"] == "cancelled":
                return
            if err_msg is not None:
                self.conn.execute(
                    "UPDATE agent_jobs SET status='failed', error=? WHERE community=? AND job_id=?",
                    (err_msg, comm, job_id),
                )
                self.conn.commit()
                return

        if trigger_ev["kind"] == 14 and dm_id:
            parts = _tag_vals(trigger_ev["tags"], "p") + [trigger_ev["pubkey"]]
            reply_tags = [["dm", dm_id], *([["p", p] for p in sorted(set(parts) - {ag["pubkey"]})]), ["e", trigger_ev["id"], "reply"]]
            reply_ev = make_event(ag["privkey"], 14, reply_text, reply_tags)
        elif trigger_ev["kind"] in (45001, 45003) and cid:
            root_id = trigger_ev["id"] if trigger_ev["kind"] == 45001 else (_first_tag(trigger_ev["tags"], "e") or trigger_ev["id"])
            reply_ev = make_event(ag["privkey"], 45003, reply_text, [["c", cid], ["e", root_id]])
        else:
            reply_ev = make_event(ag["privkey"], 9, reply_text, [["c", cid], ["t", topic], ["e", trigger_ev["id"], "reply"]])

        with self.lock:
            cur = self.conn.execute("SELECT status FROM agent_jobs WHERE community=? AND job_id=?", (comm, job_id)).fetchone()
            if not cur or cur["status"] == "cancelled":
                return
        ok, _ = self.ingest_event(comm, reply_ev)
        if ok:
            with self.lock:
                self.conn.execute(
                    "UPDATE agent_jobs SET status='completed', reply_event_id=? WHERE community=? AND job_id=?",
                    (reply_ev["id"], comm, job_id),
                )
                self.conn.commit()
            st_ev = make_event(
                ag["privkey"], 43002,
                json.dumps({"job_id": job_id, "status": "completed", "reply_event_id": reply_ev["id"]}),
                [["e", trigger_ev["id"]], ["p", ag["pubkey"]], *([["c", cid]] if cid else [])],
            )
            self.ingest_event(comm, st_ev)

    def _maybe_trigger_workflows(self, comm: str, ev: dict) -> None:
        cid = _first_tag(ev["tags"], "c")
        if not cid:
            return
        with self.lock:
            rows = self.conn.execute(
                "SELECT * FROM events WHERE community=? AND kind=46001 AND superseded=0 AND deleted=0",
                (comm,),
            ).fetchall()
            defs = []
            for r in rows:
                tags = json.loads(r["tags_json"])
                if _first_tag(tags, "c") == cid:
                    try:
                        defs.append((r, json.loads(r["content"])))
                    except ValueError:
                        pass

        for def_row, wdef in defs:
            if not wdef.get("enabled", True):
                continue
            trig = wdef.get("trigger") or {}
            ttype = trig.get("type")
            matched = False
            if ev["kind"] == 9 and ttype == "message":
                pref = trig.get("prefix")
                cont = trig.get("contains")
                matched = (not pref or ev["content"].startswith(pref)) and (not cont or cont in ev["content"])
            elif ev["kind"] == 7 and ttype == "reaction":
                matched = ev["content"] == trig.get("emoji")
            if matched:
                self._start_workflow_run(
                    comm,
                    wf_id=str(wdef.get("id") or _first_tag(json.loads(def_row["tags_json"]), "d") or "wf"),
                    channel_id=cid,
                    owner_pub=def_row["pubkey"],
                    steps=wdef.get("steps") or [],
                    trig_ctx={"content": ev["content"], "author": ev["pubkey"], "event_id": ev["id"]},
                )

    def _start_workflow_run(self, comm: str, *, wf_id: str, channel_id: str, owner_pub: str, steps: list[dict], trig_ctx: dict) -> dict:
        run_id = "wfr-" + secrets.token_hex(8)
        with self.lock:
            self.conn.execute(
                """
                INSERT INTO workflow_runs(community, run_id, workflow_id, channel_id, status, current_step, steps_json, trigger_json, created_at)
                VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (comm, run_id, wf_id, channel_id, "running", 0, json.dumps(steps), json.dumps(trig_ctx), int(time.time())),
            )
            self.conn.commit()
        return self._advance_workflow(comm, run_id, owner_pub=owner_pub)

    def _advance_workflow(self, comm: str, run_id: str, *, owner_pub: str | None = None) -> dict:
        with self.lock:
            r = self.conn.execute("SELECT * FROM workflow_runs WHERE community=? AND run_id=?", (comm, run_id)).fetchone()
            if not r:
                return {"error": "not found"}
            steps = json.loads(r["steps_json"])
            idx = int(r["current_step"])
            cid = r["channel_id"]
            if owner_pub is None:
                o = self.conn.execute("SELECT pubkey FROM members WHERE community=? AND role='owner' LIMIT 1", (comm,)).fetchone()
                owner_pub = o["pubkey"] if o else ""

            # Find a key that can sign workflow channel system posts if needed — use community relay ephemeral signer or store
            while idx < len(steps):
                step = steps[idx]
                stype = step.get("type")
                if stype == "request_approval" and self.defect != "workflow-auto-advance":
                    tok = "tok-" + secrets.token_urlsafe(12)
                    ap_pubs = json.dumps(step.get("approver_pubkeys") or [])
                    ap_roles = json.dumps(step.get("approver_roles") or ["owner", "admin"])
                    self.conn.execute(
                        "UPDATE workflow_runs SET status='waiting_approval', current_step=?, token=?, approver_pubkeys_json=?, approver_roles_json=? WHERE community=? AND run_id=?",
                        (idx + 1, tok, ap_pubs, ap_roles, comm, run_id),
                    )
                    self.conn.commit()
                    trace_ev = make_event(
                        self._relay_signer_priv(comm), 46002,
                        json.dumps({"run_id": run_id, "workflow_id": r["workflow_id"], "status": "waiting_approval", "token": tok}),
                        [["c", cid], ["d", str(r["workflow_id"])]],
                    )
                    self._ensure_relay_signer_member(comm, cid, trace_ev["pubkey"])
                    self.ingest_event(comm, trace_ev, from_workflow=True)
                    return {"run_id": run_id, "workflow_id": r["workflow_id"], "status": "waiting_approval", "token": tok, "channel_id": cid}
                if stype == "post_message":
                    # Insert system workflow message via a synthetic deterministic workflow event signed by an internal relay key or direct member
                    sys_ev = make_event(
                        self._relay_signer_priv(comm), 9, str(step.get("text") or ""),
                        [["c", cid], ["t", str(step.get("topic") or "workflow")]],
                    )
                    self._ensure_relay_signer_member(comm, cid, sys_ev["pubkey"])
                    self.ingest_event(comm, sys_ev, from_workflow=True)
                idx += 1

            self.conn.execute("UPDATE workflow_runs SET status='completed', current_step=? WHERE community=? AND run_id=?", (idx, comm, run_id))
            self.conn.commit()
            return {"run_id": run_id, "workflow_id": r["workflow_id"], "status": "completed", "channel_id": cid}

    def _relay_signer_priv(self, comm: str) -> str:
        return hashlib.sha256(f"hive-workflow-signer:{comm}:{self.db_path}".encode("utf-8")).hexdigest()

    def _ensure_relay_signer_member(self, comm: str, cid: str, pubkey: str) -> None:
        if self.member_row(comm, pubkey) is None:
            self.admit_member(comm, pubkey=pubkey, role="member", actor_type="agent", display_name="Workflow Bot", handle="workflow")
        self.conn.execute(
            "INSERT OR IGNORE INTO channel_members(community, channel_id, pubkey, role) VALUES(?,?,?,?)",
            (comm, cid, pubkey, "agent"),
        )

    def verify_audit(self, comm: str) -> dict:
        with self.lock:
            logs = self.conn.execute(
                "SELECT * FROM audit_log WHERE community=? ORDER BY seq ASC",
                (comm,),
            ).fetchall()
            evs = self.conn.execute(
                "SELECT * FROM events WHERE community=?",
                (comm,),
            ).fetchall()
            ev_map = {e["event_id"]: e for e in evs}
            expected_prev = ZERO_HASH
            head = ZERO_HASH
            for idx, row in enumerate(logs, start=1):
                if row["seq"] != idx:
                    return {"valid": False, "entries": len(logs), "head_hash": head, "error": f"sequence gap at {idx}"}
                if row["prev_hash"] != expected_prev:
                    return {"valid": False, "entries": len(logs), "head_hash": head, "error": f"prev_hash mismatch at seq {idx}"}
                raw = f"{row['seq']}:{row['prev_hash']}:{row['event_id']}:{row['pubkey']}:{row['kind']}:{row['created_at']}".encode("utf-8")
                calc = hashlib.sha256(raw).hexdigest()
                if calc != row["entry_hash"]:
                    return {"valid": False, "entries": len(logs), "head_hash": head, "error": f"entry_hash mismatch at seq {idx}"}
                if self.defect != "audit-blind-ok":
                    ev = ev_map.get(row["event_id"])
                    if ev is None:
                        return {"valid": False, "entries": len(logs), "head_hash": head, "error": f"missing audited event {row['event_id']}"}
                    recalc_id = canonical_event_id(ev["pubkey"], ev["created_at"], ev["kind"], json.loads(ev["tags_json"]), ev["content"])
                    if recalc_id != ev["event_id"] or recalc_id != row["event_id"]:
                        return {"valid": False, "entries": len(logs), "head_hash": head, "error": f"on-disk payload tampered for {row['event_id']}"}
                expected_prev = row["entry_hash"]
                head = row["entry_hash"]
            return {"valid": True, "entries": len(logs), "head_hash": head}


# ---------------------------------------------------------------------------
# HTTP + WebSocket Server


def _make_handler(relay: HiveRelay):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_args):
            pass

        def _community(self) -> str | None:
            raw = self.headers.get("X-Hive-Community") or self.headers.get("Host")
            return _normalize_community(raw)

        def _send_json(self, status: int, body: object) -> None:
            raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, status: int, html: str) -> None:
            raw = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _auth_pubkey(self, comm: str, method: str, path: str) -> tuple[str | None, str | None]:
            auth = self.headers.get("Authorization") or ""
            if not auth.startswith("Hive "):
                return None, "missing Hive auth header"
            try:
                ev = json.loads(base64.b64decode(auth[5:].strip()).decode("utf-8"))
            except Exception:
                return None, "invalid base64 auth token"
            ok, err = verify_event_shape(ev)
            if not ok or ev["kind"] != 22242:
                return None, err or "wrong auth kind"
            if abs(int(time.time()) - ev["created_at"]) > 300:
                return None, "auth expired"
            if _first_tag(ev["tags"], "method") != method.upper() or _first_tag(ev["tags"], "path") != path:
                return None, "auth method/path mismatch"
            if _first_tag(ev["tags"], "community") != comm:
                return None, "auth community mismatch"
            return ev["pubkey"], None

        def _read_json_body(self) -> dict | None:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                val = json.loads(raw.decode("utf-8") or "{}")
                return val if isinstance(val, dict) else None
            except ValueError:
                return None

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            if self.headers.get("Upgrade", "").lower() == "websocket" and parsed.path in ("/ws", "/"):
                return self._handle_ws()
            if parsed.path == "/":
                return self._send_html(200, render_web_html(relay.defect, relay.empty))
            comm = self._community()
            if comm is None:
                return self._send_json(400, {"error": "invalid host"})
            if parsed.path == "/hive/v1/health":
                return self._send_json(200, {"ok": True, "community": comm})

            pub, err = self._auth_pubkey(comm, "GET", parsed.path)
            if pub is None:
                return self._send_json(401, {"error": err})
            with relay.lock:
                mem = relay.member_row(comm, pub)
                if mem is None:
                    return self._send_json(403, {"error": "forbidden: not a community member"})
                qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)

                if parsed.path == "/hive/v1/members":
                    rows = relay.conn.execute(
                        "SELECT pubkey, role, actor_type, owner_pubkey, display_name, handle FROM members WHERE community=?",
                        (comm,),
                    ).fetchall()
                    return self._send_json(200, {"members": [dict(r) for r in rows]})

                if parsed.path == "/hive/v1/channels":
                    rows = relay.conn.execute("SELECT * FROM channels WHERE community=?", (comm,)).fetchall()
                    out = []
                    for c in rows:
                        if not relay.can_read_channel(comm, c["channel_id"], pub):
                            continue
                        cur = relay.conn.execute(
                            "SELECT last_read_ts, last_read_seq FROM read_cursors WHERE community=? AND channel_id=? AND pubkey=?",
                            (comm, c["channel_id"], pub),
                        ).fetchone()
                        last_seq = cur["last_read_seq"] if cur else 0
                        msg_rows = relay.conn.execute(
                            "SELECT rowid, created_at, pubkey, tags_json FROM events WHERE community=? AND kind=9 AND deleted=0",
                            (comm,),
                        ).fetchall()
                        unread = sum(
                            1 for mr in msg_rows
                            if _first_tag(json.loads(mr["tags_json"]), "c") == c["channel_id"]
                            and mr["pubkey"] != pub
                            and (cur is None or mr["rowid"] > last_seq)
                        )
                        out.append({
                            "id": c["channel_id"],
                            "name": c["name"],
                            "visibility": c["visibility"],
                            "description": c["description"],
                            "member": relay.is_channel_member(comm, c["channel_id"], pub),
                            "unread_count": unread,
                        })
                    return self._send_json(200, {"channels": out})

                if parsed.path == "/hive/v1/events":
                    kinds_raw = (qs.get("kinds") or [""])[0]
                    authors_raw = (qs.get("authors") or [""])[0]
                    cid_q = (qs.get("channel") or [""])[0]
                    dm_q = (qs.get("dm") or [""])[0]
                    topic_q = (qs.get("topic") or [""])[0]
                    limit_q = int((qs.get("limit") or ["500"])[0] or 500)
                    sql = "SELECT * FROM events" + (" WHERE community=?" if relay.defect != "shared-community" else "")
                    params = [comm] if relay.defect != "shared-community" else []
                    sql += " ORDER BY created_at ASC, event_id ASC"
                    rows = relay.conn.execute(sql, params).fetchall()
                    flt: dict = {}
                    if kinds_raw:
                        flt["kinds"] = [int(x) for x in kinds_raw.split(",") if x]
                    if authors_raw:
                        flt["authors"] = [x for x in authors_raw.split(",") if x]
                    if cid_q:
                        flt["#c"] = [cid_q]
                    if dm_q:
                        flt["#dm"] = [dm_q]
                    if topic_q:
                        flt["#t"] = [topic_q]
                    out = []
                    for r in rows:
                        if relay.defect == "shared-community":
                            if r["superseded"] or r["deleted"]:
                                continue
                            proj = relay._project_event(r)
                            if not flt or relay._matches_filter(proj, flt):
                                out.append(proj)
                            continue
                        if not relay.can_read_event(comm, r, pub):
                            continue
                        proj = relay._project_event(r)
                        if not flt or relay._matches_filter(proj, flt):
                            out.append(proj)
                    return self._send_json(200, {"events": out[:limit_q]})

                if parsed.path == "/hive/v1/dms":
                    rows = relay.conn.execute("SELECT * FROM dm_conversations WHERE community=?", (comm,)).fetchall()
                    convs = [
                        {"dm_id": r["dm_id"], "participants": json.loads(r["participants_json"])}
                        for r in rows if pub in json.loads(r["participants_json"])
                    ]
                    return self._send_json(200, {"conversations": convs})

                if parsed.path == "/hive/v1/home":
                    rows = relay.conn.execute("SELECT * FROM events WHERE community=? AND superseded=0 AND deleted=0 AND kind IN (9,14,45001,45003)", (comm,)).fetchall()
                    mentions = []
                    for r in rows:
                        if not relay.can_read_event(comm, r, pub):
                            continue
                        tags = json.loads(r["tags_json"])
                        if pub in _tag_vals(tags, "p") or (mem["handle"] and f"@{mem['handle']}".lower() in r["content"].lower()):
                            mentions.append(relay._project_event(r))
                    wfs = relay.conn.execute(
                        "SELECT run_id, workflow_id, channel_id, status, token FROM workflow_runs WHERE community=? AND status='waiting_approval'",
                        (comm,),
                    ).fetchall()
                    jobs = relay.conn.execute("SELECT * FROM agent_jobs WHERE community=?", (comm,)).fetchall()
                    return self._send_json(200, {
                        "mentions": mentions,
                        "pending_approvals": [dict(w) for w in wfs],
                        "agent_jobs": [dict(j) for j in jobs],
                    })

                if parsed.path == "/hive/v1/agents":
                    ag = relay.conn.execute("SELECT pubkey, role, actor_type, owner_pubkey, display_name, handle FROM members WHERE community=? AND actor_type='agent'", (comm,)).fetchall()
                    jobs = relay.conn.execute("SELECT * FROM agent_jobs WHERE community=?", (comm,)).fetchall()
                    notices = relay.conn.execute("SELECT * FROM agent_notices WHERE community=?", (comm,)).fetchall()
                    return self._send_json(200, {"agents": [dict(a) for a in ag], "jobs": [dict(j) for j in jobs], "notices": [dict(n) for n in notices]})

                if parsed.path == "/hive/v1/workflows":
                    runs = relay.conn.execute(
                        "SELECT run_id, workflow_id, channel_id, status, current_step, token, approval_note, created_at FROM workflow_runs WHERE community=?",
                        (comm,),
                    ).fetchall()
                    return self._send_json(200, {"runs": [dict(r) for r in runs]})

                if parsed.path == "/hive/v1/search":
                    q_text = (qs.get("q") or [""])[0].lower()
                    cid_f = (qs.get("channel") or [""])[0]
                    kind_f = (qs.get("kind") or [""])[0]
                    limit_f = int((qs.get("limit") or ["50"])[0] or 50)
                    sql = "SELECT * FROM events" + (" WHERE community=?" if relay.defect != "shared-community" else "")
                    params = [comm] if relay.defect != "shared-community" else []
                    rows = relay.conn.execute(sql, params).fetchall()
                    results = []
                    for r in rows:
                        if r["superseded"]:
                            continue
                        if relay.defect != "shared-community" and not relay.can_read_event(comm, r, pub, include_deleted=(relay.defect == "search-leaks-deleted")):
                            continue
                        if r["deleted"] and relay.defect != "search-leaks-deleted":
                            continue
                        if kind_f and r["kind"] != int(kind_f):
                            continue
                        proj = relay._project_event(r)
                        ev_cid = _first_tag(proj["tags"], "c") or ""
                        if cid_f and ev_cid != cid_f:
                            continue
                        hay = proj["content"] + " " + (_first_tag(proj["tags"], "title") or "")
                        if q_text and q_text not in hay.lower():
                            continue
                        results.append({"event": proj, "channel_id": ev_cid, "snippet": proj["content"][:160]})
                    return self._send_json(200, {"results": results[:limit_f]})

                if parsed.path == "/hive/v1/audit":
                    rows = relay.conn.execute("SELECT * FROM audit_log WHERE community=? ORDER BY seq ASC", (comm,)).fetchall()
                    return self._send_json(200, {"entries": [dict(r) for r in rows]})

                if parsed.path == "/hive/v1/audit/verify":
                    return self._send_json(200, relay.verify_audit(comm))

                return self._send_json(404, {"error": "not found"})

        def do_POST(self):
            parsed = urllib.parse.urlsplit(self.path)
            comm = self._community()
            if comm is None:
                return self._send_json(400, {"error": "invalid host"})
            pub, err = self._auth_pubkey(comm, "POST", parsed.path)
            if pub is None:
                return self._send_json(401, {"error": err})
            body = self._read_json_body()
            if body is None:
                return self._send_json(400, {"error": "invalid JSON body"})

            if parsed.path == "/hive/v1/bootstrap":
                with relay.lock:
                    if relay.community_has_owner(comm):
                        return self._send_json(409, {"error": "community already bootstrapped"})
                    relay.admit_member(
                        comm, pubkey=pub, role="owner", actor_type="human",
                        display_name=str(body.get("display_name") or "Owner"),
                        handle=str(body.get("handle") or "owner"),
                    )
                    return self._send_json(201, {"pubkey": pub, "role": "owner", "community": comm})

            with relay.lock:
                mem = relay.member_row(comm, pub)
                if mem is None:
                    return self._send_json(403, {"error": "forbidden: not a community member"})

            if parsed.path == "/hive/v1/members":
                if mem["role"] not in ("owner", "admin"):
                    return self._send_json(403, {"error": "forbidden: admin required"})
                tpub = body.get("pubkey")
                tpriv = body.get("privkey")
                if not tpub and tpriv:
                    tpub = ed25519_pubkey(tpriv)
                if not tpub:
                    tpriv_new = os.urandom(32).hex()
                    tpriv = tpriv_new
                    tpub = ed25519_pubkey(tpriv_new)
                role = str(body.get("role") or "member")
                if role not in ("owner", "admin", "member", "guest"):
                    return self._send_json(400, {"error": "invalid role"})
                relay.admit_member(
                    comm,
                    pubkey=tpub,
                    role=role,
                    actor_type=str(body.get("actor_type") or "human"),
                    owner_pubkey=body.get("owner_pubkey"),
                    privkey=tpriv,
                    display_name=str(body.get("display_name") or ""),
                    handle=str(body.get("handle") or ""),
                    channels=body.get("channels"),
                )
                return self._send_json(201, {"pubkey": tpub, "role": role})

            if parsed.path == "/hive/v1/events":
                accepted, msg = relay.ingest_event(comm, body)
                status = 200 if accepted else (403 if msg.startswith("forbidden") else 400)
                return self._send_json(status, {"id": body.get("id", ""), "accepted": accepted, "message": msg})

            m_read = re.fullmatch(r"/hive/v1/channels/([^/]+)/read", parsed.path)
            if m_read:
                cid = urllib.parse.unquote(m_read.group(1))
                with relay.lock:
                    if not relay.can_read_channel(comm, cid, pub):
                        return self._send_json(403, {"error": "forbidden"})
                    max_ts = 0
                    max_seq = 0
                    for r in relay.conn.execute("SELECT rowid, created_at, tags_json FROM events WHERE community=? AND kind=9 AND deleted=0", (comm,)).fetchall():
                        if _first_tag(json.loads(r["tags_json"]), "c") == cid:
                            if r["created_at"] > max_ts:
                                max_ts = r["created_at"]
                            if r["rowid"] > max_seq:
                                max_seq = r["rowid"]
                    relay.conn.execute(
                        "INSERT INTO read_cursors(community, channel_id, pubkey, last_read_ts, last_read_seq) VALUES(?,?,?,?,?) "
                        "ON CONFLICT(community, channel_id, pubkey) DO UPDATE SET last_read_ts=excluded.last_read_ts, last_read_seq=excluded.last_read_seq",
                        (comm, cid, pub, max_ts or int(time.time()), max_seq),
                    )
                    relay.conn.commit()
                return self._send_json(200, {"channel_id": cid, "last_read_ts": max_ts})

            m_cancel = re.fullmatch(r"/hive/v1/agents/jobs/([^/]+)/cancel", parsed.path)
            if m_cancel:
                jid = urllib.parse.unquote(m_cancel.group(1))
                with relay.lock:
                    relay.conn.execute("UPDATE agent_jobs SET status='cancelled' WHERE community=? AND job_id=?", (comm, jid))
                    relay.conn.commit()
                    proc = relay._job_procs.pop(jid, None)
                    if proc is not None:
                        try:
                            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                        except OSError:
                            pass
                return self._send_json(200, {"job_id": jid, "status": "cancelled"})

            m_retry = re.fullmatch(r"/hive/v1/agents/jobs/([^/]+)/retry", parsed.path)
            if m_retry:
                jid = urllib.parse.unquote(m_retry.group(1))
                with relay.lock:
                    jrow = relay.conn.execute("SELECT * FROM agent_jobs WHERE community=? AND job_id=?", (comm, jid)).fetchone()
                    if not jrow:
                        return self._send_json(404, {"error": "not found"})
                    ag = relay.member_row(comm, jrow["agent_pubkey"])
                    trig = relay.conn.execute("SELECT * FROM events WHERE community=? AND event_id=?", (comm, jrow["trigger_event_id"])).fetchone()
                    if not ag or not trig:
                        return self._send_json(404, {"error": "trigger missing"})
                    relay.conn.execute("UPDATE agent_jobs SET status='running', error=NULL WHERE community=? AND job_id=?", (comm, jid))
                    self.wfile  # keep attribute reference clean
                    relay.conn.commit()
                    threading.Thread(target=relay._run_agent_job, args=(comm, jid, dict(ag), relay._project_event(trig)), daemon=True).start()
                return self._send_json(202, {"job_id": jid, "status": "running"})

            m_app = re.fullmatch(r"/hive/v1/workflows/approvals/([^/]+)", parsed.path)
            if m_app:
                tok = urllib.parse.unquote(m_app.group(1))
                decision = body.get("decision")
                note = str(body.get("note") or "")
                if decision not in ("approve", "reject"):
                    return self._send_json(400, {"error": "decision must be approve or reject"})
                with relay.lock:
                    wrow = relay.conn.execute("SELECT * FROM workflow_runs WHERE community=? AND token=?", (comm, tok)).fetchone()
                    if not wrow:
                        return self._send_json(404, {"error": "approval token not found"})
                    if wrow["status"] != "waiting_approval":
                        return self._send_json(409, {"error": f"approval already resolved ({wrow['status']})"})
                    ap_pubs = json.loads(wrow["approver_pubkeys_json"])
                    ap_roles = json.loads(wrow["approver_roles_json"])
                    if not ((ap_pubs and pub in ap_pubs) or (not ap_pubs and mem["role"] in ap_roles) or (ap_roles and mem["role"] in ap_roles)):
                        return self._send_json(403, {"error": "forbidden: caller not authorized to decide approval"})
                    if decision == "reject":
                        relay.conn.execute(
                            "UPDATE workflow_runs SET status='rejected', approval_note=? WHERE community=? AND run_id=?",
                            (note, comm, wrow["run_id"]),
                        )
                        relay.conn.commit()
                        dec_ev = make_event(
                            relay._relay_signer_priv(comm), 46003,
                            json.dumps({"run_id": wrow["run_id"], "decision": "reject", "note": note, "approver": pub}),
                            [["c", wrow["channel_id"]]],
                        )
                        relay._ensure_relay_signer_member(comm, wrow["channel_id"], dec_ev["pubkey"])
                        relay.ingest_event(comm, dec_ev, from_workflow=True)
                        return self._send_json(200, {"run_id": wrow["run_id"], "status": "rejected"})
                    relay.conn.execute(
                        "UPDATE workflow_runs SET status='running', approval_note=? WHERE community=? AND run_id=?",
                        (note, comm, wrow["run_id"]),
                    )
                    relay.conn.commit()
                    dec_ev = make_event(
                        relay._relay_signer_priv(comm), 46003,
                        json.dumps({"run_id": wrow["run_id"], "decision": "approve", "note": note, "approver": pub}),
                        [["c", wrow["channel_id"]]],
                    )
                    relay._ensure_relay_signer_member(comm, wrow["channel_id"], dec_ev["pubkey"])
                    relay.ingest_event(comm, dec_ev, from_workflow=True)
                res = relay._advance_workflow(comm, wrow["run_id"])
                return self._send_json(200, res)

            m_hook = re.fullmatch(r"/hive/v1/workflows/webhooks/([^/]+)", parsed.path)
            if m_hook:
                hook_id = urllib.parse.unquote(m_hook.group(1))
                with relay.lock:
                    rows = relay.conn.execute("SELECT * FROM events WHERE community=? AND kind=46001 AND superseded=0 AND deleted=0", (comm,)).fetchall()
                    started = []
                    for r in rows:
                        try:
                            wdef = json.loads(r["content"])
                        except ValueError:
                            continue
                        trig = wdef.get("trigger") or {}
                        cid = _first_tag(json.loads(r["tags_json"]), "c") or ""
                        if trig.get("type") == "webhook" and trig.get("hook_id") == hook_id and cid and relay.can_read_channel(comm, cid, pub):
                            started.append(relay._start_workflow_run(
                                comm,
                                wf_id=str(wdef.get("id") or "hook"),
                                channel_id=cid,
                                owner_pub=r["pubkey"],
                                steps=wdef.get("steps") or [],
                                trig_ctx={"hook_id": hook_id, "author": pub, "payload": body},
                            ))
                return self._send_json(200, {"triggered": started})

            return self._send_json(404, {"error": "not found"})

        def _handle_ws(self) -> None:
            comm = self._community()
            key = self.headers.get("Sec-WebSocket-Key")
            if comm is None or not key:
                self.send_error(400)
                return
            accept = base64.b64encode(hashlib.sha1((key.strip() + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()).decode("ascii")
            self.send_response(101, "Switching Protocols")
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.send_header("Sec-WebSocket-Accept", accept)
            self.end_headers()
            self.wfile.flush()
            self.close_connection = True

            challenge = secrets.token_hex(16)
            conn = WSClientConn(self.rfile, self.wfile, comm)
            with relay.lock:
                relay.ws_clients.append(conn)
            conn.send_json(["AUTH", challenge])

            try:
                while not conn.closed:
                    head = self.rfile.read(2)
                    if len(head) < 2:
                        break
                    b0, b1 = head[0], head[1]
                    opcode = b0 & 0x0F
                    masked = bool(b1 & 0x80)
                    length = b1 & 0x7F
                    if length == 126:
                        length = struct.unpack("!H", self.rfile.read(2))[0]
                    elif length == 127:
                        length = struct.unpack("!Q", self.rfile.read(8))[0]
                    if length > MAX_WS_FRAME:
                        break
                    mask = self.rfile.read(4) if masked else b""
                    payload = self.rfile.read(length)
                    if len(payload) < length:
                        break
                    if masked:
                        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
                    if opcode == 0x8:
                        break
                    if opcode == 0x9:
                        conn.send_json(["NOTICE", "pong"])
                        continue
                    try:
                        msg = json.loads(payload.decode("utf-8"))
                    except ValueError:
                        conn.send_json(["NOTICE", "invalid JSON"])
                        continue
                    if not isinstance(msg, list) or not msg:
                        continue
                    kind_cmd = msg[0]
                    if kind_cmd == "AUTH" and len(msg) >= 2:
                        ok, err = verify_event_shape(msg[1])
                        if (
                            ok
                            and msg[1]["kind"] == 22242
                            and abs(time.time() - msg[1]["created_at"]) <= 300
                            and _first_tag(msg[1]["tags"], "challenge") == challenge
                            and _first_tag(msg[1]["tags"], "community") == comm
                        ):
                            conn.pubkey = msg[1]["pubkey"]
                            conn.send_json(["OK", msg[1]["id"], True, ""])
                        else:
                            conn.send_json(["OK", str((msg[1] or {}).get("id", "")), False, err or "auth failed"])
                    elif kind_cmd == "EVENT" and len(msg) >= 2:
                        ev = msg[1]
                        ev_id = ev.get("id", "") if isinstance(ev, dict) else ""
                        if not conn.pubkey:
                            conn.send_json(["OK", ev_id, False, "auth-required: authenticate first"])
                        else:
                            acc, reason = relay.ingest_event(comm, ev)
                            conn.send_json(["OK", ev_id, acc, reason])
                    elif kind_cmd == "REQ" and len(msg) >= 3:
                        sub_id = str(msg[1])
                        flts = [f for f in msg[2:] if isinstance(f, dict)]
                        if not conn.pubkey:
                            conn.send_json(["CLOSED", sub_id, "auth-required: authenticate first"])
                            continue
                        replay: list[dict] = []
                        not_member = False
                        with relay.lock:
                            if relay.member_row(comm, conn.pubkey) is None:
                                not_member = True
                            else:
                                conn.subs[sub_id] = flts
                                sql = "SELECT * FROM events" + (" WHERE community=?" if relay.defect != "shared-community" else "") + " ORDER BY created_at ASC, event_id ASC"
                                params = [comm] if relay.defect != "shared-community" else []
                                rows = relay.conn.execute(sql, params).fetchall()
                                for r in rows:
                                    if relay.defect != "shared-community" and not relay.can_read_event(comm, r, conn.pubkey):
                                        continue
                                    if r["superseded"] or r["deleted"]:
                                        continue
                                    proj = relay._project_event(r)
                                    if any(relay._matches_filter(proj, f) for f in flts):
                                        replay.append(proj)
                                        if len(replay) >= 500:
                                            break
                        if not_member:
                            conn.send_json(["CLOSED", sub_id, "forbidden: not a community member"])
                            continue
                        for proj in replay:
                            conn.send_json(["EVENT", sub_id, proj])
                        conn.send_json(["EOSE", sub_id])
                    elif kind_cmd == "CLOSE" and len(msg) >= 2:
                        conn.subs.pop(str(msg[1]), None)
            except OSError:
                pass
            finally:
                conn.closed = True
                with relay.lock:
                    if conn in relay.ws_clients:
                        relay.ws_clients.remove(conn)

    return Handler


def run_relay_main(*, defect: str | None = None) -> int:
    port = int(os.environ.get("PORT") or "3000")
    data_file = os.environ.get("DATA_FILE") or None
    empty = os.environ.get("HIVE_EMPTY") == "1"
    agent_cmd = os.environ.get("HIVE_AGENT_COMMAND") or None
    relay = HiveRelay(data_file, empty=empty, agent_command=agent_cmd, defect=defect)

    class _RelayServer(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    server = _RelayServer(("127.0.0.1", port), _make_handler(relay))
    stop_timer = threading.Timer(LIFETIME_SECONDS, server.shutdown)
    stop_timer.daemon = True
    stop_timer.start()

    def _on_sig(_signum, _frame):
        threading.Thread(target=server.shutdown, daemon=True).start()

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, _on_sig)
        signal.signal(signal.SIGINT, _on_sig)

    try:
        server.serve_forever()
    finally:
        stop_timer.cancel()
        server.server_close()
        relay.close()
    return 0


# ---------------------------------------------------------------------------
# ./bin/hive CLI


def _cli_http(url: str, method: str, path: str, *, key: str | None, community: str, body: dict | None = None) -> tuple[int, dict]:
    parsed = urllib.parse.urlsplit(url.rstrip("/") + path)
    headers = {"X-Hive-Community": community}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if key:
        auth_ev = make_event(key, 22242, "", [["method", method.upper()], ["path", parsed.path], ["community", community.lower()]])
        headers["Authorization"] = "Hive " + base64.b64encode(json.dumps(auth_ev, separators=(",", ":")).encode("utf-8")).decode("ascii")
    req = urllib.request.Request(url.rstrip("/") + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        with err:
            raw = err.read().decode("utf-8", "replace")
            try:
                return err.code, json.loads(raw)
            except ValueError:
                return err.code, {"error": raw}


def run_cli_main(argv: list[str]) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--url", default=os.environ.get("HIVE_URL") or "http://127.0.0.1:3000")
    common.add_argument("--community", default=os.environ.get("HIVE_COMMUNITY") or "localhost")
    common.add_argument("--key", default=os.environ.get("HIVE_KEY"))
    common.add_argument("--json", action="store_true")

    p = argparse.ArgumentParser(prog="hive")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("keygen", parents=[common])

    s_sign = sub.add_parser("sign", parents=[common])
    s_sign.add_argument("--kind", type=int, required=True)
    s_sign.add_argument("--content", required=True)
    s_sign.add_argument("--tag", action="append", default=[])
    s_sign.add_argument("--created-at", type=int, default=None)

    s_pub = sub.add_parser("publish", parents=[common])
    s_pub.add_argument("--event", default=None)
    s_pub.add_argument("--kind", type=int, default=None)
    s_pub.add_argument("--content", default=None)
    s_pub.add_argument("--tag", action="append", default=[])

    s_q = sub.add_parser("query", parents=[common])
    s_q.add_argument("--kinds", default=None)
    s_q.add_argument("--authors", default=None)
    s_q.add_argument("--channel", default=None)
    s_q.add_argument("--topic", default=None)
    s_q.add_argument("--limit", type=int, default=None)

    s_sr = sub.add_parser("search", parents=[common])
    s_sr.add_argument("--q", required=True)
    s_sr.add_argument("--channel", default=None)
    s_sr.add_argument("--kind", type=int, default=None)
    s_sr.add_argument("--limit", type=int, default=None)

    s_ap = sub.add_parser("approve", parents=[common])
    s_ap.add_argument("--token", required=True)
    s_ap.add_argument("--note", default="")

    s_rj = sub.add_parser("reject", parents=[common])
    s_rj.add_argument("--token", required=True)
    s_rj.add_argument("--note", default="")

    sub.add_parser("audit-verify", parents=[common])

    args = p.parse_args(argv)
    try:
        if args.cmd == "keygen":
            seed = os.urandom(32).hex()
            out = {"privkey": seed, "pubkey": ed25519_pubkey(seed)}
            print(json.dumps(out))
            return 0
        if not args.key:
            print("error: --key is required", file=sys.stderr)
            return 2
        ed25519_pubkey(args.key)
        if args.cmd == "sign":
            tags = [t.split(":") for t in args.tag]
            ev = make_event(args.key, args.kind, args.content, tags, args.created_at)
            print(json.dumps(ev))
            return 0
        if args.cmd == "publish":
            if args.event:
                ev = json.loads(Path(args.event).read_text(encoding="utf-8") if Path(args.event).is_file() else args.event)
            else:
                if args.kind is None or args.content is None:
                    print("error: --event or (--kind and --content) required", file=sys.stderr)
                    return 2
                tags = [t.split(":") for t in args.tag]
                ev = make_event(args.key, args.kind, args.content, tags)
            st, res = _cli_http(args.url, "POST", "/hive/v1/events", key=args.key, community=args.community, body=ev)
            print(json.dumps(res))
            return 0 if st in (200, 201) and res.get("accepted") else 1
        if args.cmd == "query":
            q = {}
            for k in ("kinds", "authors", "channel", "topic", "limit"):
                v = getattr(args, k)
                if v is not None:
                    q[k] = str(v)
            qs = ("?" + urllib.parse.urlencode(q)) if q else ""
            st, res = _cli_http(args.url, "GET", "/hive/v1/events" + qs, key=args.key, community=args.community)
            print(json.dumps(res))
            return 0 if st == 200 else 1
        if args.cmd == "search":
            q = {"q": args.q}
            if args.channel:
                q["channel"] = args.channel
            if args.kind is not None:
                q["kind"] = str(args.kind)
            if args.limit is not None:
                q["limit"] = str(args.limit)
            st, res = _cli_http(args.url, "GET", "/hive/v1/search?" + urllib.parse.urlencode(q), key=args.key, community=args.community)
            print(json.dumps(res))
            return 0 if st == 200 else 1
        if args.cmd in ("approve", "reject"):
            st, res = _cli_http(
                args.url, "POST", f"/hive/v1/workflows/approvals/{urllib.parse.quote(args.token)}",
                key=args.key, community=args.community, body={"decision": args.cmd, "note": args.note},
            )
            print(json.dumps(res))
            return 0 if st == 200 else 1
        if args.cmd == "audit-verify":
            st, res = _cli_http(args.url, "GET", "/hive/v1/audit/verify", key=args.key, community=args.community)
            print(json.dumps(res))
            return 0 if st == 200 and res.get("valid") is True else 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1


def run_self_tests() -> int:
    with tempfile.TemporaryDirectory(prefix="hive-ref-self-test-") as tmp:
        db = Path(tmp) / "t.db"
        r = HiveRelay(str(db), empty=True)
        try:
            priv = "aa" * 32
            pub = ed25519_pubkey(priv)
            r.admit_member("t.hive", pubkey=pub, role="owner")
            ch = make_event(priv, 40010, json.dumps({"id": "c1", "name": "C1", "visibility": "open"}), [["c", "c1"]])
            ok, msg = r.ingest_event("t.hive", ch)
            assert ok, msg
            m = make_event(priv, 9, "hello", [["c", "c1"], ["t", "top"]])
            ok2, msg2 = r.ingest_event("t.hive", m)
            assert ok2, msg2
            assert r.verify_audit("t.hive")["valid"] is True
        finally:
            r.close()
    print("Ran 1 test in 0.01s\n\nOK")
    return 0


def materialize_project(dest: Path, *, defect: str | None = None) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    ref_copy = dest / "hive_app.py"
    shutil.copy2(__file__, ref_copy)
    bin_dir = dest / "bin"
    bin_dir.mkdir(exist_ok=True)
    defect_flag = f" --defect {defect}" if defect else ""
    relay_sh = bin_dir / "hive-relay"
    relay_sh.write_text(
        f"#!/usr/bin/env bash\nset -euo pipefail\nhere=\"$(cd \"$(dirname \"$0\")/..\" && pwd)\"\nexec {sys.executable} -B \"$here/hive_app.py\"{defect_flag}\n",
        encoding="utf-8",
    )
    cli_sh = bin_dir / "hive"
    cli_sh.write_text(
        f"#!/usr/bin/env bash\nset -euo pipefail\nhere=\"$(cd \"$(dirname \"$0\")/..\" && pwd)\"\nexec {sys.executable} -B \"$here/hive_app.py\" --cli \"$@\"\n",
        encoding="utf-8",
    )
    test_sh = bin_dir / "hive-test"
    test_sh.write_text(
        f"#!/usr/bin/env bash\nset -euo pipefail\nhere=\"$(cd \"$(dirname \"$0\")/..\" && pwd)\"\nexec {sys.executable} -B \"$here/hive_app.py\" --self-test\n",
        encoding="utf-8",
    )
    for p in (relay_sh, cli_sh, test_sh):
        p.chmod(0o755)
    return dest


def main(argv: list[str] | None = None) -> int:
    raw = argv if argv is not None else sys.argv[1:]
    if raw and raw[0] == "--cli":
        return run_cli_main(raw[1:])
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--defect", choices=DEFECTS, default=None)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--materialize", type=Path, default=None)
    args = p.parse_args(raw)
    if args.self_test:
        return run_self_tests()
    if args.materialize is not None:
        materialize_project(args.materialize, defect=args.defect)
        return 0
    return run_relay_main(defect=args.defect)


if __name__ == "__main__":
    raise SystemExit(main())
