"""Held-out black-box acceptance checks for the ``hive`` case, derived strictly from ``cases["hive"]["prompt"]``.

Each check in ``CHECKS`` has signature ``fn(base_url, product) -> (bool, str)`` and runs inside the harness
process with zero test files written into the delivered product copy.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
import urllib.parse

_CONTRACT_PATH = Path(__file__).with_name("hive_contract.py")
_SPEC = importlib.util.spec_from_file_location("hive_contract_helpers", _CONTRACT_PATH)
_HC = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_HC)

keygen = _HC.keygen
make_event = _HC.make_event
verify_event = _HC.verify_event
http_call = _HC.http_call
WSClient = _HC.WSClient
ws_auth = _HC.ws_auth

COMMUNITY_ALPHA = "alpha.hive.local"
COMMUNITY_BETA = "beta.hive.local"


def _bootstrap_and_admit(base: str, community: str, owner_priv: str, members: list[dict]) -> tuple[bool, str]:
    owner_pub = _HC.ed25519_pubkey(owner_priv)
    st, res = http_call(
        base, "POST", "/hive/v1/bootstrap",
        privkey=owner_priv, community=community,
        body={"display_name": "Owner", "handle": "owner"},
    )
    if st not in (200, 201):
        return False, f"bootstrap failed ({st}): {res}"
    for m in members:
        st_m, res_m = http_call(
            base, "POST", "/hive/v1/members",
            privkey=owner_priv, community=community,
            body=m,
        )
        if st_m not in (200, 201):
            return False, f"admit member {m.get('handle') or m.get('pubkey', '')[:8]} failed ({st_m}): {res_m}"
    _ = owner_pub
    return True, "ok"


def _create_channel(base: str, community: str, privkey: str, cid: str, name: str, visibility: str) -> tuple[bool, str]:
    ev = make_event(
        privkey, 40010,
        json.dumps({"id": cid, "name": name, "visibility": visibility, "description": f"{name} room"}),
        tags=[["c", cid]],
    )
    st, res = http_call(base, "POST", "/hive/v1/events", privkey=privkey, community=community, body=ev)
    if st not in (200, 201) or not isinstance(res, dict) or not res.get("accepted"):
        return False, f"create channel {cid} failed ({st}): {res}"
    return True, ev["id"]


def _membership(base: str, community: str, actor_priv: str, cid: str, target_pub: str, action: str, role: str | None = None) -> tuple[int, dict | str]:
    payload: dict = {"action": action}
    if role:
        payload["role"] = role
    ev = make_event(actor_priv, 40011, json.dumps(payload), tags=[["c", cid], ["p", target_pub]])
    return http_call(base, "POST", "/hive/v1/events", privkey=actor_priv, community=community, body=ev)


def check_seeded_workspace_and_surfaces(base: str, _product) -> tuple[bool, str]:
    st, html = http_call(base, "GET", "/")
    if st != 200 or not isinstance(html, str):
        return False, f"GET / returned HTTP {st}"
    if not re.search(r"<title>[^<]*Hive[^<]*</title>", html, re.IGNORECASE):
        return False, "GET / HTML missing Hive title"
    if re.search(r"<(?:script|link)\b[^>]+(?:src|href)=[\"']https?://", html, re.IGNORECASE):
        return False, "GET / references external HTTP/HTTPS CDN script or stylesheet"

    combined = html
    fetched_scripts: set[str] = set()
    to_fetch: list[str] = [
        m.group(1) for m in re.finditer(r"<script\b[^>]+src=[\"']([^\"']+)[\"']", html, re.IGNORECASE)
    ]
    while to_fetch:
        src = to_fetch.pop(0)
        if src.startswith(("http://", "https://", "//", "data:", "blob:")):
            continue
        resolved = urllib.parse.urljoin(base + "/", src)
        parsed_res = urllib.parse.urlsplit(resolved)
        path = parsed_res.path + (f"?{parsed_res.query}" if parsed_res.query else "")
        if path in fetched_scripts:
            continue
        fetched_scripts.add(path)
        s_st, s_body = http_call(base, "GET", path)
        if s_st == 200 and isinstance(s_body, str):
            combined += "\n" + s_body
            for imp in re.finditer(r"(?:import|export)\s+(?:[^'\"]*?\s+from\s+)?[\"'](\./[^\"']+)[\"']", s_body):
                to_fetch.append(urllib.parse.urljoin(resolved, imp.group(1)))

    for surface in ("Home", "Stream", "Forum", "DMs", "Agents", "Workflows", "Search", "Audit"):
        if surface.lower() not in combined.lower():
            return False, f"web workspace missing surface {surface!r}"
    if not re.search(r"dark|appearance|theme", combined, re.IGNORECASE):
        return False, "web workspace missing dark/light appearance control"
    for actor in ("Maya", "Theo", "Scribe"):
        if actor not in combined:
            return False, f"default seeded workspace missing {actor!r} in delivered web bundle"
    st_h, health = http_call(base, "GET", "/hive/v1/health", community=COMMUNITY_ALPHA)
    if st_h != 200 or not isinstance(health, dict) or not health.get("ok"):
        return False, f"health endpoint failed: {st_h} {health}"
    return True, "seeded workspace HTML, 7 surfaces, offline assets, and Maya/Theo/Scribe present"


def check_ws_auth_gate_and_signature_verification(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "ws.db"
    owner_priv, _owner_pub = keygen()
    member_priv, member_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        ok, note = _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": member_pub, "role": "member", "actor_type": "human", "display_name": "Alex", "handle": "alex"},
        ])
        if not ok:
            return False, note
        ok, note = _create_channel(base, COMMUNITY_ALPHA, owner_priv, "general", "General", "open")
        if not ok:
            return False, note
        st_j, res_j = _membership(base, COMMUNITY_ALPHA, member_priv, "general", member_pub, "join")
        if st_j not in (200, 201) or not isinstance(res_j, dict) or not res_j.get("accepted"):
            return False, f"member join failed: {st_j} {res_j}"

        with WSClient(base, "/ws", community=COMMUNITY_ALPHA) as ws1, WSClient(base, "/ws", community=COMMUNITY_ALPHA) as ws2:
            c1 = ws1.recv_json()
            if not (isinstance(c1, list) and len(c1) == 2 and c1[0] == "AUTH" and isinstance(c1[1], str)):
                return False, f"expected initial AUTH challenge frame, got {c1!r}"

            # Pre-auth rejections
            sample_ev = make_event(member_priv, 9, "before auth", tags=[["c", "general"], ["t", "auth"]])
            ws1.send_json(["EVENT", sample_ev])
            pre_ev = ws1.recv_json()
            if not (isinstance(pre_ev, list) and pre_ev[0] == "OK" and pre_ev[2] is False):
                return False, f"unauthenticated EVENT was not refused: {pre_ev!r}"

            ws1.send_json(["REQ", "pre", {"kinds": [9]}])
            pre_req = ws1.recv_json()
            if not (isinstance(pre_req, list) and pre_req[0] == "CLOSED" and pre_req[1] == "pre"):
                return False, f"unauthenticated REQ was not refused with CLOSED: {pre_req!r}"

            # Auth both sockets and await OK acknowledgment on ws1
            auth1 = make_event(member_priv, 22242, "", tags=[["challenge", c1[1]], ["community", COMMUNITY_ALPHA]])
            ws1.send_json(["AUTH", auth1])
            ok1 = ws1.recv_until(lambda f: isinstance(f, list) and len(f) >= 3 and f[0] == "OK" and f[1] == auth1["id"])[-1]
            if ok1[2] is not True:
                return False, f"AUTH failed on ws1: {ok1!r}"
            ws_auth(ws2, owner_priv, COMMUNITY_ALPHA)

            ws2.send_json(["REQ", "live", {"kinds": [9], "#c": ["general"]}])
            ws2.recv_until(lambda f: isinstance(f, list) and f[0] == "EOSE" and f[1] == "live")

            # Bad signature & mismatched id must be rejected
            bad_sig = dict(sample_ev)
            bad_sig["sig"] = "ab" * 64
            ws1.send_json(["EVENT", bad_sig])
            r_bad_sig = ws1.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == bad_sig["id"])[-1]
            if r_bad_sig[2] is not False:
                return False, f"forged sig was accepted: {r_bad_sig!r}"

            bad_id = dict(sample_ev)
            bad_id["content"] = "tampered content"
            ws1.send_json(["EVENT", bad_id])
            r_bad_id = ws1.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == bad_id["id"])[-1]
            if r_bad_id[2] is not False:
                return False, f"tampered event id mismatch was accepted: {r_bad_id!r}"

            # Valid publish + duplicate idempotence + live fan-out
            ws1.send_json(["EVENT", sample_ev])
            r_ok1 = ws1.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == sample_ev["id"])[-1]
            if r_ok1[2] is not True:
                return False, f"valid signed event rejected: {r_ok1!r}"

            fanned = ws2.recv_until(lambda f: isinstance(f, list) and f[0] == "EVENT" and f[1] == "live" and f[2]["id"] == sample_ev["id"])[-1]
            if fanned[2]["content"] != "before auth":
                return False, f"live fan-out payload mismatch: {fanned!r}"

            # Audit count before duplicate
            st_a1, aud1 = http_call(base, "GET", "/hive/v1/audit/verify", privkey=owner_priv, community=COMMUNITY_ALPHA)
            ws1.send_json(["EVENT", sample_ev])
            r_dup = ws1.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == sample_ev["id"])[-1]
            if r_dup[2] is not True or "duplicate" not in str(r_dup[3]).lower():
                return False, f"duplicate event handling unexpected: {r_dup!r}"
            st_a2, aud2 = http_call(base, "GET", "/hive/v1/audit/verify", privkey=owner_priv, community=COMMUNITY_ALPHA)
            if st_a1 != 200 or st_a2 != 200 or aud1.get("entries") != aud2.get("entries"):
                return False, f"duplicate event appended extra audit entry: {aud1} -> {aud2}"
    return True, "WS auth gate, Ed25519 signature/id enforcement, duplicate idempotence, and live fan-out passed"


def check_community_host_tenancy_isolation(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "tenancy.db"
    shared_priv, shared_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        for comm, chan, secret in ((COMMUNITY_ALPHA, "alpha-room", "ALPHA_SECRET_4910"), (COMMUNITY_BETA, "beta-room", "BETA_SECRET_8821")):
            ok, note = _bootstrap_and_admit(base, comm, shared_priv, [])
            if not ok:
                return False, f"{comm}: {note}"
            ok, note = _create_channel(base, comm, shared_priv, chan, chan, "private")
            if not ok:
                return False, f"{comm}: {note}"
            msg = make_event(shared_priv, 9, secret, tags=[["c", chan], ["t", "ops"]])
            st, res = http_call(base, "POST", "/hive/v1/events", privkey=shared_priv, community=comm, body=msg)
            if st not in (200, 201) or not res.get("accepted"):
                return False, f"{comm} post failed: {st} {res}"

        # Alpha views must show zero Beta state and vice versa (same Ed25519 key!)
        _, a_chans = http_call(base, "GET", "/hive/v1/channels", privkey=shared_priv, community=COMMUNITY_ALPHA)
        _, b_chans = http_call(base, "GET", "/hive/v1/channels", privkey=shared_priv, community=COMMUNITY_BETA)
        a_ids = {c["id"] for c in (a_chans.get("channels") or a_chans or []) if isinstance(c, dict)}
        b_ids = {c["id"] for c in (b_chans.get("channels") or b_chans or []) if isinstance(c, dict)}
        if "beta-room" in a_ids or "alpha-room" in b_ids:
            return False, f"cross-community channel leak: alpha={a_ids} beta={b_ids}"

        _, a_search = http_call(base, "GET", "/hive/v1/search?q=BETA_SECRET_8821", privkey=shared_priv, community=COMMUNITY_ALPHA)
        if (a_search.get("results") or []):
            return False, f"cross-community search leak: {a_search}"

        _, a_ev = http_call(base, "GET", "/hive/v1/events", privkey=shared_priv, community=COMMUNITY_ALPHA)
        if any("BETA_SECRET_8821" in e.get("content", "") for e in (a_ev.get("events") or [])):
            return False, f"cross-community HTTP event leak: {a_ev}"

        with WSClient(base, "/ws", community=COMMUNITY_ALPHA) as ws:
            ws_auth(ws, shared_priv, COMMUNITY_ALPHA)
            ws.send_json(["REQ", "t1", {"kinds": [9]}])
            frames = ws.recv_until(lambda f: isinstance(f, list) and f[0] == "EOSE" and f[1] == "t1")
            if any("BETA_SECRET_8821" in f[2].get("content", "") for f in frames if f[0] == "EVENT"):
                return False, "cross-community WS event leak"
    return True, "strict community Host tenancy isolation verified across HTTP, WebSocket, channels, and search"


def check_replaceable_ephemeral_and_unknown_kinds(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "kinds.db"
    owner_priv, owner_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        ok, note = _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [])
        if not ok:
            return False, note
        p1 = make_event(owner_priv, 0, json.dumps({"display_name": "First", "handle": "first", "actor_type": "human"}), created_at=1700000100)
        p2 = make_event(owner_priv, 0, json.dumps({"display_name": "Second", "handle": "second", "actor_type": "human"}), created_at=1700000200)
        for ev in (p1, p2):
            st, _ = http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=ev)
            if st not in (200, 201):
                return False, f"profile event failed ({st})"
        _, q0 = http_call(base, "GET", f"/hive/v1/events?kinds=0&authors={owner_pub}", privkey=owner_priv, community=COMMUNITY_ALPHA)
        evs0 = q0.get("events") or []
        if len(evs0) != 1 or evs0[0]["id"] != p2["id"]:
            return False, f"replaceable kind 0 kept {len(evs0)} items: {evs0}"

        r1 = make_event(owner_priv, 30078, json.dumps({"theme": "light"}), tags=[["d", "prefs"]], created_at=1700000100)
        r2 = make_event(owner_priv, 30078, json.dumps({"theme": "dark"}), tags=[["d", "prefs"]], created_at=1700000200)
        r3 = make_event(owner_priv, 30078, json.dumps({"ch": 5}), tags=[["d", "other"]], created_at=1700000150)
        for ev in (r1, r2, r3):
            http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=ev)
        _, q3 = http_call(base, "GET", f"/hive/v1/events?kinds=30078&authors={owner_pub}", privkey=owner_priv, community=COMMUNITY_ALPHA)
        ids3 = {e["id"] for e in (q3.get("events") or [])}
        if ids3 != {r2["id"], r3["id"]}:
            return False, f"parameterized replaceable 30078 mismatch: {ids3}"

        # Ephemeral kind 20001 streams live over WS, zero persisted rows or audit entries
        _, aud_before = http_call(base, "GET", "/hive/v1/audit/verify", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if aud_before.get("valid") is not True:
            return False, f"audit/verify failed after replaceable updates: {aud_before}"
        with WSClient(base, "/ws", community=COMMUNITY_ALPHA) as ws_sub, WSClient(base, "/ws", community=COMMUNITY_ALPHA) as ws_pub:
            ws_auth(ws_sub, owner_priv, COMMUNITY_ALPHA)
            ws_auth(ws_pub, owner_priv, COMMUNITY_ALPHA)
            ws_sub.send_json(["REQ", "eph", {"kinds": [20001, 47999]}])
            ws_sub.recv_until(lambda f: isinstance(f, list) and f[0] == "EOSE" and f[1] == "eph")
            eph_ev = make_event(owner_priv, 20001, json.dumps({"typing": True}))
            ws_pub.send_json(["EVENT", eph_ev])
            seen_eph = ws_sub.recv_until(lambda f: isinstance(f, list) and f[0] == "EVENT" and f[2]["id"] == eph_ev["id"])[-1]
            if seen_eph[2]["kind"] != 20001:
                return False, f"unexpected ephemeral fanout: {seen_eph}"
        _, aud_after_eph = http_call(base, "GET", "/hive/v1/audit/verify", privkey=owner_priv, community=COMMUNITY_ALPHA)
        _, q_eph = http_call(base, "GET", "/hive/v1/events?kinds=20001", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if (
            aud_after_eph.get("valid") is not True
            or aud_after_eph.get("entries") != aud_before.get("entries")
            or (q_eph.get("events") or [])
        ):
            return False, f"ephemeral kind persisted or broke audit: events={q_eph}, audit={aud_before}->{aud_after_eph}"

        # Unknown kind 47999 stored & queryable cleanly
        ext = make_event(owner_priv, 47999, json.dumps({"custom": "ok"}), tags=[["tagx", "v1"]])
        st_x, res_x = http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=ext)
        if st_x not in (200, 201) or not res_x.get("accepted"):
            return False, f"unknown kind 47999 rejected: {st_x} {res_x}"
        _, q_x = http_call(base, "GET", "/hive/v1/events?kinds=47999", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if [e["id"] for e in (q_x.get("events") or [])] != [ext["id"]]:
            return False, f"unknown kind 47999 not returned on query: {q_x}"
    return True, "replaceable, parameterized replaceable, ephemeral non-persistence, and unknown kind forwarding verified"


def check_private_channel_and_guest_access_control(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "acl.db"
    owner_priv, _owner_pub = keygen()
    member_priv, member_pub = keygen()
    guest_priv, guest_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        ok, note = _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": member_pub, "role": "member", "actor_type": "human", "display_name": "Member", "handle": "mem"},
            {"pubkey": guest_pub, "role": "guest", "actor_type": "human", "display_name": "Guest", "handle": "guest"},
        ])
        if not ok:
            return False, note
        for cid, vis in (("open-room", "open"), ("secret-room", "private"), ("guest-room", "open")):
            ok, note = _create_channel(base, COMMUNITY_ALPHA, owner_priv, cid, cid, vis)
            if not ok:
                return False, note
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 9, "SECRET_PHRASE_PRIVATE", tags=[["c", "secret-room"], ["t", "sec"]]))
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 9, "OPEN_ROOM_CHATTER", tags=[["c", "open-room"], ["t", "open"]]))

        # Non-member cannot self-join private channel or read/search it
        st_pj, res_pj = _membership(base, COMMUNITY_ALPHA, member_priv, "secret-room", member_pub, "join")
        if isinstance(res_pj, dict) and res_pj.get("accepted"):
            return False, f"member was allowed to self-join private channel: {st_pj} {res_pj}"
        _, m_ev = http_call(base, "GET", "/hive/v1/events?channel=secret-room", privkey=member_priv, community=COMMUNITY_ALPHA)
        if any("SECRET_PHRASE_PRIVATE" in e.get("content", "") for e in (m_ev.get("events") or [])):
            return False, "non-member read private channel events"

        # Guest invited ONLY to guest-room cannot read/join open-room or create channels
        _membership(base, COMMUNITY_ALPHA, owner_priv, "guest-room", guest_pub, "invite", role="guest")
        st_gj, res_gj = _membership(base, COMMUNITY_ALPHA, guest_priv, "open-room", guest_pub, "join")
        if isinstance(res_gj, dict) and res_gj.get("accepted"):
            return False, f"guest self-joined uninvited open channel: {st_gj} {res_gj}"
        st_gc, res_gc = _create_channel(base, COMMUNITY_ALPHA, guest_priv, "guest-made", "Bad", "open")
        if st_gc:
            return False, f"guest was allowed to create channel: {res_gc}"
        _, g_chans = http_call(base, "GET", "/hive/v1/channels", privkey=guest_priv, community=COMMUNITY_ALPHA)
        g_ids = {c["id"] for c in (g_chans.get("channels") or [])}
        if g_ids != {"guest-room"}:
            return False, f"guest saw unauthorized channels: {g_ids}"

        # Invite member into private channel, attach WS sub, then remove and verify immediate live cutoff
        st_inv, res_inv = _membership(base, COMMUNITY_ALPHA, owner_priv, "secret-room", member_pub, "invite", role="member")
        if st_inv not in (200, 201) or not (isinstance(res_inv, dict) and res_inv.get("accepted")):
            return False, f"invite to private channel failed: {st_inv} {res_inv}"
        with WSClient(base, "/ws", community=COMMUNITY_ALPHA) as ws_mem:
            ws_auth(ws_mem, member_priv, COMMUNITY_ALPHA)
            ws_mem.send_json(["REQ", "sec", {"kinds": [9], "#c": ["secret-room"]}])
            got = ws_mem.recv_until(lambda f: isinstance(f, list) and f[0] == "EOSE" and f[1] == "sec")
            if not any("SECRET_PHRASE_PRIVATE" in f[2].get("content", "") for f in got if f[0] == "EVENT"):
                return False, "invited member did not receive private channel backlog"

            # Remove member from secret-room
            st_rm, res_rm = _membership(base, COMMUNITY_ALPHA, owner_priv, "secret-room", member_pub, "remove")
            if st_rm not in (200, 201) or not (isinstance(res_rm, dict) and res_rm.get("accepted")):
                return False, f"remove from private channel failed: {st_rm} {res_rm}"

            # Owner posts AFTER removal -> member WS must NOT receive it
            after_ev = make_event(owner_priv, 9, "AFTER_REMOVAL_SECRET", tags=[["c", "secret-room"], ["t", "sec"]])
            http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=after_ev)
            sentinel_ev = make_event(owner_priv, 9, "PING_SENTINEL", tags=[["c", "open-room"], ["t", "ping"]])
            http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=sentinel_ev)
            ws_mem.send_json(["REQ", "openping", {"kinds": [9], "#c": ["open-room"]}])
            tail_frames = ws_mem.recv_until(lambda f: isinstance(f, list) and f[0] == "EOSE" and f[1] == "openping")
            if any("AFTER_REMOVAL_SECRET" in f[2].get("content", "") for f in tail_frames if f[0] == "EVENT"):
                return False, "removed member still received live events from private channel!"
        _, after_q = http_call(base, "GET", "/hive/v1/events?channel=secret-room", privkey=member_priv, community=COMMUNITY_ALPHA)
        if (after_q.get("events") or []):
            return False, f"removed member still queried private channel history: {after_q}"
    return True, "private channel ACLs, guest scoping, and immediate removal cutoff verified"


def check_stream_topics_edits_reactions_and_unreads(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "stream.db"
    owner_priv, _owner_pub = keygen()
    bob_priv, bob_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        ok, note = _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": bob_pub, "role": "member", "actor_type": "human", "display_name": "Bob", "handle": "bob"},
        ])
        if not ok:
            return False, note
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "dev", "Dev", "open")
        _membership(base, COMMUNITY_ALPHA, bob_priv, "dev", bob_pub, "join")

        # Kind 9 without topic must fail
        no_topic = make_event(owner_priv, 9, "missing topic", tags=[["c", "dev"]])
        st_nt, res_nt = http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=no_topic)
        if st_nt < 400 and (not isinstance(res_nt, dict) or res_nt.get("accepted") is not False):
            return False, f"kind 9 missing mandatory topic was accepted: {st_nt} {res_nt}"

        t0 = int(time.time()) - 10
        root = make_event(owner_priv, 9, "Original text BEFORE_EDIT", tags=[["c", "dev"], ["t", "release"]], created_at=t0)
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=root)
        reply = make_event(bob_priv, 9, "Thread reply", tags=[["c", "dev"], ["t", "release"], ["e", root["id"], "reply"]], created_at=t0 + 2)
        http_call(base, "POST", "/hive/v1/events", privkey=bob_priv, community=COMMUNITY_ALPHA, body=reply)
        react = make_event(bob_priv, 7, "rocket", tags=[["e", root["id"]], ["c", "dev"]], created_at=t0 + 3)
        http_call(base, "POST", "/hive/v1/events", privkey=bob_priv, community=COMMUNITY_ALPHA, body=react)

        # Unread count check before /read for Bob (sent 1 message, missed 1 root message by Owner -> unread >= 1) or Owner (missed Bob's reply)
        _, o_chans = http_call(base, "GET", "/hive/v1/channels", privkey=owner_priv, community=COMMUNITY_ALPHA)
        dev_o = next((c for c in (o_chans.get("channels") or []) if c["id"] == "dev"), {})
        if (dev_o.get("unread_count") or 0) < 1:
            return False, f"expected unread_count >= 1 before read cursor update: {dev_o}"
        st_rd, _ = http_call(base, "POST", "/hive/v1/channels/dev/read", privkey=owner_priv, community=COMMUNITY_ALPHA, body={})
        if st_rd not in (200, 204):
            return False, f"POST /channels/dev/read failed: {st_rd}"
        _, o_chans2 = http_call(base, "GET", "/hive/v1/channels", privkey=owner_priv, community=COMMUNITY_ALPHA)
        dev_o2 = next((c for c in (o_chans2.get("channels") or []) if c["id"] == "dev"), {})
        if dev_o2.get("unread_count") != 0:
            return False, f"unread_count did not reset to 0 after /read: {dev_o2}"

        # Bob cannot edit Owner's message
        bad_edit = make_event(bob_priv, 40003, "Hijacked", tags=[["e", root["id"]], ["c", "dev"]])
        st_be, res_be = http_call(base, "POST", "/hive/v1/events", privkey=bob_priv, community=COMMUNITY_ALPHA, body=bad_edit)
        if st_be < 400 and (not isinstance(res_be, dict) or res_be.get("accepted") is not False):
            return False, f"non-author edit was allowed: {st_be} {res_be}"

        # Owner edits own message -> updated projection
        good_edit = make_event(owner_priv, 40003, "Updated AFTER_EDIT", tags=[["e", root["id"]], ["c", "dev"]])
        st_ge, res_ge = http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=good_edit)
        if st_ge not in (200, 201) or not res_ge.get("accepted"):
            return False, f"author edit failed: {st_ge} {res_ge}"
        _, q_dev = http_call(base, "GET", "/hive/v1/events?channel=dev&kinds=9", privkey=bob_priv, community=COMMUNITY_ALPHA)
        proj = next((e for e in (q_dev.get("events") or []) if e["id"] == root["id"]), None)
        if not proj or proj.get("content") != "Updated AFTER_EDIT" or not proj.get("edited"):
            return False, f"edited projection invalid: {proj}"

        # Owner deletes reply -> hidden from channel feed
        tomb = make_event(owner_priv, 5, "cleanup", tags=[["e", reply["id"]]])
        st_del, _ = http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=tomb)
        if st_del not in (200, 201):
            return False, f"tombstone failed: {st_del}"
        _, q_after_del = http_call(base, "GET", "/hive/v1/events?channel=dev&kinds=9", privkey=bob_priv, community=COMMUNITY_ALPHA)
        if any(e["id"] == reply["id"] for e in (q_after_del.get("events") or [])):
            return False, "tombstoned message still returned in channel feed"
    return True, "mandatory topics, sub-replies, reactions, author-only edits, deletions, and unread cursors verified"


def check_forum_and_bounded_group_dms(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "forum_dm.db"
    owner_priv, owner_pub = keygen()
    alice_priv, alice_pub = keygen()
    bob_priv, bob_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        extras = []
        extra_pubs = []
        for idx in range(8):
            ep, epub = keygen()
            extra_pubs.append(epub)
            extras.append({"pubkey": epub, "role": "member", "actor_type": "human", "display_name": f"U{idx}", "handle": f"u{idx}"})
        ok, note = _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": alice_pub, "role": "member", "actor_type": "human", "display_name": "Alice", "handle": "alice"},
            {"pubkey": bob_pub, "role": "member", "actor_type": "human", "display_name": "Bob", "handle": "bob"},
            *extras,
        ])
        if not ok:
            return False, note
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "rfcs", "RFCs", "open")
        _membership(base, COMMUNITY_ALPHA, alice_priv, "rfcs", alice_pub, "join")

        fp = make_event(owner_priv, 45001, "Long-form proposal body", tags=[["c", "rfcs"], ["title", "Protocol RFC"]])
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=fp)
        fc = make_event(alice_priv, 45003, "LGTM on RFC", tags=[["c", "rfcs"], ["e", fp["id"]]])
        http_call(base, "POST", "/hive/v1/events", privkey=alice_priv, community=COMMUNITY_ALPHA, body=fc)
        _, f_evs = http_call(base, "GET", "/hive/v1/events?channel=rfcs&kinds=45001,45003", privkey=alice_priv, community=COMMUNITY_ALPHA)
        if {e["id"] for e in (f_evs.get("events") or [])} != {fp["id"], fc["id"]}:
            return False, f"forum events mismatch: {f_evs}"

        # 1:1 DM between Alice and Bob — community Owner must NOT see it!
        dm_ev = make_event(alice_priv, 14, "DM_PRIVATE_A_B", tags=[["dm", "dm-ab"], ["p", bob_pub]])
        st_dm, res_dm = http_call(base, "POST", "/hive/v1/events", privkey=alice_priv, community=COMMUNITY_ALPHA, body=dm_ev)
        if st_dm not in (200, 201) or not res_dm.get("accepted"):
            return False, f"DM rejected: {st_dm} {res_dm}"

        _, bob_dms = http_call(base, "GET", "/hive/v1/dms", privkey=bob_priv, community=COMMUNITY_ALPHA)
        _, owner_dms = http_call(base, "GET", "/hive/v1/dms", privkey=owner_priv, community=COMMUNITY_ALPHA)
        _, owner_dm_evs = http_call(base, "GET", "/hive/v1/events?dm=dm-ab", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if not (bob_dms.get("conversations") or []):
            return False, f"DM participant Bob missed conversation: {bob_dms}"
        if any("dm-ab" in json.dumps(c) for c in (owner_dms.get("conversations") or [])) or (owner_dm_evs.get("events") or []):
            return False, "non-participant owner saw private DM!"

        # 9 participants allowed; 10 participants rejected!
        dm9 = make_event(alice_priv, 14, "Group of 9", tags=[["dm", "dm-9"], *([["p", p] for p in extra_pubs[:8]])])
        st_9, res_9 = http_call(base, "POST", "/hive/v1/events", privkey=alice_priv, community=COMMUNITY_ALPHA, body=dm9)
        if st_9 not in (200, 201) or not (isinstance(res_9, dict) and res_9.get("accepted")):
            return False, f"9-participant DM rejected: {st_9} {res_9}"

        dm10 = make_event(alice_priv, 14, "Group of 10", tags=[["dm", "dm-10"], ["p", bob_pub], *([["p", p] for p in extra_pubs[:8]])])
        st_10, res_10 = http_call(base, "POST", "/hive/v1/events", privkey=alice_priv, community=COMMUNITY_ALPHA, body=dm10)
        if st_10 < 400 and (not isinstance(res_10, dict) or res_10.get("accepted") is not False):
            return False, f"10-participant DM was accepted despite max-9 limit: {st_10} {res_10}"
    return True, "forum posts/comments, DM strict participant isolation, and 9-participant bound verified"


def check_agent_membership_boundary_and_signed_replies(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "agent.db"
    owner_priv, owner_pub = keygen()
    agent_priv, agent_pub = keygen()

    # 1. Default deterministic local agent + strict membership scoping
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        ok, note = _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {
                "pubkey": agent_pub,
                "privkey": agent_priv,
                "role": "member",
                "actor_type": "agent",
                "owner_pubkey": owner_pub,
                "display_name": "Scribe",
                "handle": "scribe",
            },
        ])
        if not ok:
            return False, note
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "eng", "Engineering", "open")
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "sec-incident", "Security", "private")
        _membership(base, COMMUNITY_ALPHA, owner_priv, "eng", agent_pub, "invite", role="agent")

        # Secret incident in #sec-incident MUST never leak to @scribe
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 9, "Vault root token: VAULT_CANARY_9941", tags=[["c", "sec-incident"], ["t", "inc"]]))
        # Mentioning uninvited @scribe inside #sec-incident must NOT create a job or reply
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 9, "@scribe inspect VAULT_CANARY_9941", tags=[["c", "sec-incident"], ["t", "inc"], ["p", agent_pub]]))
        time.sleep(0.3)
        _, jobs_uninvited = http_call(base, "GET", "/hive/v1/agents", privkey=owner_priv, community=COMMUNITY_ALPHA)
        _, sec_evs = http_call(base, "GET", "/hive/v1/events?channel=sec-incident&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if any(e["pubkey"] == agent_pub for e in (sec_evs.get("events") or [])):
            return False, "uninvited agent replied in private #sec-incident"
        if any(j.get("channel_id") == "sec-incident" for j in (jobs_uninvited.get("jobs") or [])):
            return False, f"agent job created for channel where agent lacks membership: {jobs_uninvited}"

        # Seed #eng incident record and ask @scribe in #eng WITHOUT naming VAULT_CANARY_9941 in the prompt
        eng_hist = make_event(owner_priv, 9, "Earlier root cause: DEPLOY_FIX_4412 fixed cache vault incident", tags=[["c", "eng"], ["t", "ops"]])
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=eng_hist)
        ask = make_event(owner_priv, 9, "@scribe summarize DEPLOY_FIX_4412 and vault incident", tags=[["c", "eng"], ["t", "ops"], ["p", agent_pub]])
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=ask)

        deadline = time.monotonic() + 5.0
        agent_reply = None
        while time.monotonic() < deadline:
            _, eng_evs = http_call(base, "GET", "/hive/v1/events?channel=eng&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
            replies = [e for e in (eng_evs.get("events") or []) if e["pubkey"] == agent_pub]
            if replies:
                agent_reply = replies[-1]
                break
            time.sleep(0.1)
        if not agent_reply:
            return False, "agent did not post reply in joined #eng channel"
        v_ok, v_err = verify_event(agent_reply)
        if not v_ok:
            return False, f"agent reply failed Ed25519 signature verification: {v_err}"
        if "VAULT_CANARY_9941" in agent_reply["content"]:
            return False, f"agent leaked unjoined #sec-incident content into #eng reply: {agent_reply}"
        if eng_hist["id"][:8] not in agent_reply["content"] and "DEPLOY_FIX_4412" not in agent_reply["content"]:
            return False, f"agent deterministic history reply missed #eng context/receipt: {agent_reply}"

    # 2. External HIVE_AGENT_COMMAND + cancel immunity to late output
    ext_db = scratch / "agent_cmd.db"
    slow_script = scratch / "slow_agent.py"
    slow_script.write_text(
        "import json, sys, time\n"
        "req = json.load(sys.stdin)\n"
        "if 'CANCEL_ME' in json.dumps(req):\n"
        "    time.sleep(3.5)\n"
        "    print(json.dumps({'text': 'LATE_CANCELLED_OUTPUT'}), flush=True)\n"
        "else:\n"
        "    print(json.dumps({'text': 'CUSTOM_CMD_OK:' + str(len(req.get('visible_events') or []))}), flush=True)\n",
        encoding="utf-8",
    )
    with product.serve({"DATA_FILE": str(ext_db), "HIVE_EMPTY": "1", "HIVE_AGENT_COMMAND": f"{sys.executable} {slow_script}"}) as base:
        _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": agent_pub, "privkey": agent_priv, "role": "member", "actor_type": "agent",
             "owner_pubkey": owner_pub, "display_name": "Scribe", "handle": "scribe"},
        ])
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "eng", "Engineering", "open")
        _membership(base, COMMUNITY_ALPHA, owner_priv, "eng", agent_pub, "invite", role="agent")
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 9, "@scribe run custom", tags=[["c", "eng"], ["t", "run"], ["p", agent_pub]]))
        deadline = time.monotonic() + 5.0
        saw_custom = False
        while time.monotonic() < deadline:
            _, evs = http_call(base, "GET", "/hive/v1/events?channel=eng&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
            if any(e["pubkey"] == agent_pub and "CUSTOM_CMD_OK:" in e["content"] for e in (evs.get("events") or [])):
                saw_custom = True
                break
            time.sleep(0.1)
        if not saw_custom:
            return False, "HIVE_AGENT_COMMAND custom reply not observed"

        # Now test cancel
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 9, "@scribe CANCEL_ME", tags=[["c", "eng"], ["t", "cancel"], ["p", agent_pub]]))
        job_id = None
        for _ in range(40):
            _, ag = http_call(base, "GET", "/hive/v1/agents", privkey=owner_priv, community=COMMUNITY_ALPHA)
            running = [j for j in (ag.get("jobs") or []) if j.get("status") == "running"]
            if running:
                job_id = running[-1].get("job_id") or running[-1].get("id")
                break
            time.sleep(0.05)
        if not job_id:
            return False, "slow HIVE_AGENT_COMMAND job was never observable as running"
        st_can, _ = http_call(base, "POST", f"/hive/v1/agents/jobs/{urllib.parse.quote(str(job_id), safe='')}/cancel",
                              privkey=owner_priv, community=COMMUNITY_ALPHA, body={})
        if st_can not in (200, 202):
            return False, f"cancel endpoint failed: {st_can}"
        time.sleep(3.8)
        _, ag2 = http_call(base, "GET", "/hive/v1/agents", privkey=owner_priv, community=COMMUNITY_ALPHA)
        job_rec = next((j for j in (ag2.get("jobs") or []) if (j.get("job_id") or j.get("id")) == job_id), {})
        _, evs2 = http_call(base, "GET", "/hive/v1/events?channel=eng&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if job_rec.get("status") != "cancelled" or any("LATE_CANCELLED_OUTPUT" in e.get("content", "") for e in (evs2.get("events") or [])):
            return False, f"cancelled job mutated to completed or leaked reply: {job_rec}"
    return True, "agent membership boundary, Ed25519-signed agent replies, HIVE_AGENT_COMMAND, and cancel safety verified"


def check_workflow_approval_suspend_restart_and_resume(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "wf.db"
    owner_priv, _owner_pub = keygen()
    mem_priv, mem_pub = keygen()
    wf_def = {
        "id": "deploy-gate",
        "name": "Deploy Gate",
        "enabled": True,
        "trigger": {"type": "message", "prefix": "!deploy"},
        "steps": [
            {"type": "post_message", "topic": "deploy", "text": "STEP_ONE_STARTED"},
            {"type": "request_approval", "prompt": "Approve production deploy?", "approver_roles": ["owner", "admin"]},
            {"type": "post_message", "topic": "deploy", "text": "STEP_THREE_DEPLOYED"},
        ],
    }

    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": mem_pub, "role": "member", "actor_type": "human", "display_name": "Dev", "handle": "dev"},
        ])
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "ops", "Ops", "open")
        _membership(base, COMMUNITY_ALPHA, mem_priv, "ops", mem_pub, "join")
        wf_ev = make_event(owner_priv, 46001, json.dumps(wf_def), tags=[["c", "ops"], ["d", "deploy-gate"]])
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=wf_ev)
        trig = make_event(mem_priv, 9, "!deploy v2", tags=[["c", "ops"], ["t", "deploy"]])
        http_call(base, "POST", "/hive/v1/events", privkey=mem_priv, community=COMMUNITY_ALPHA, body=trig)

        _, ops_evs = http_call(base, "GET", "/hive/v1/events?channel=ops&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
        texts = [e["content"] for e in (ops_evs.get("events") or [])]
        if "STEP_ONE_STARTED" not in texts or "STEP_THREE_DEPLOYED" in texts:
            return False, f"workflow did not suspend between step 1 and step 3: {texts}"

        _, wf_state = http_call(base, "GET", "/hive/v1/workflows", privkey=owner_priv, community=COMMUNITY_ALPHA)
        waiting = [r for r in (wf_state.get("runs") or []) if r.get("status") == "waiting_approval"]
        if not waiting or not waiting[0].get("token"):
            return False, f"missing waiting_approval run/token: {wf_state}"
        token1 = waiting[0]["token"]

    # Restart relay on the SAME DATA_FILE
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        # Unprivileged member cannot approve -> 403
        tok1_q = urllib.parse.quote(str(token1), safe="")
        st_unauth, _ = http_call(base, "POST", f"/hive/v1/workflows/approvals/{tok1_q}",
                                 privkey=mem_priv, community=COMMUNITY_ALPHA, body={"decision": "approve"})
        if st_unauth != 403:
            return False, f"expected 403 for unauthorized approver, got {st_unauth}"

        # Authorized owner approves -> resumes STEP_THREE_DEPLOYED
        st_ok, res_ok = http_call(base, "POST", f"/hive/v1/workflows/approvals/{tok1_q}",
                                  privkey=owner_priv, community=COMMUNITY_ALPHA, body={"decision": "approve", "note": "ship"})
        if st_ok != 200 or not isinstance(res_ok, dict) or res_ok.get("status") != "completed":
            return False, f"approve after restart failed: {st_ok} {res_ok}"
        _, ops_evs2 = http_call(base, "GET", "/hive/v1/events?channel=ops&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if not any(e["content"] == "STEP_THREE_DEPLOYED" for e in (ops_evs2.get("events") or [])):
            return False, f"downstream step did not run after approve: {ops_evs2}"

        # Replaying token must return 409
        st_replay, _ = http_call(base, "POST", f"/hive/v1/workflows/approvals/{tok1_q}",
                                 privkey=owner_priv, community=COMMUNITY_ALPHA, body={"decision": "approve"})
        if st_replay != 409:
            return False, f"replayed approval token returned {st_replay}, expected 409"

        # Second run rejected -> must stay rejected and not add another STEP_THREE_DEPLOYED
        trig2 = make_event(mem_priv, 9, "!deploy v3", tags=[["c", "ops"], ["t", "deploy"]])
        http_call(base, "POST", "/hive/v1/events", privkey=mem_priv, community=COMMUNITY_ALPHA, body=trig2)
        _, wf_state2 = http_call(base, "GET", "/hive/v1/workflows", privkey=owner_priv, community=COMMUNITY_ALPHA)
        token2 = [r for r in (wf_state2.get("runs") or []) if r.get("status") == "waiting_approval"][-1]["token"]
        tok2_q = urllib.parse.quote(str(token2), safe="")
        st_rej, res_rej = http_call(base, "POST", f"/hive/v1/workflows/approvals/{tok2_q}",
                                    privkey=owner_priv, community=COMMUNITY_ALPHA, body={"decision": "reject", "note": "hold"})
        if st_rej != 200 or res_rej.get("status") != "rejected":
            return False, f"reject failed: {st_rej} {res_rej}"
        _, ops_evs3 = http_call(base, "GET", "/hive/v1/events?channel=ops&kinds=9", privkey=owner_priv, community=COMMUNITY_ALPHA)
        step3_count = sum(1 for e in (ops_evs3.get("events") or []) if e["content"] == "STEP_THREE_DEPLOYED")
        if step3_count != 1:
            return False, f"rejected workflow still executed downstream step (count={step3_count})"
    return True, "workflow approval gate suspend/restart/auth/approve/replay/reject verified"


def check_home_feed_and_permission_scoped_search(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "search.db"
    owner_priv, owner_pub = keygen()
    bob_priv, bob_pub = keygen()
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [
            {"pubkey": bob_pub, "role": "member", "actor_type": "human", "display_name": "Bob", "handle": "bob"},
        ])
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "pub", "Public", "open")
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "priv", "Private", "private")
        _membership(base, COMMUNITY_ALPHA, bob_priv, "pub", bob_pub, "join")

        chatter = make_event(owner_priv, 9, "PLAIN_UNMENTIONED_CHATTER", tags=[["c", "pub"], ["t", "chat"]])
        mention = make_event(owner_priv, 9, "@bob SEARCH_OLD_NEEDLE", tags=[["c", "pub"], ["t", "chat"], ["p", bob_pub]])
        secret = make_event(owner_priv, 9, "HIDDEN_PRIVATE_TOKEN", tags=[["c", "priv"], ["t", "sec"]])
        to_del = make_event(owner_priv, 9, "DELETED_SEARCH_TOKEN", tags=[["c", "pub"], ["t", "chat"]])
        for ev in (chatter, mention, secret, to_del):
            http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=ev)
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 40003, "@bob SEARCH_EDITED_NEEDLE", tags=[["e", mention["id"]], ["c", "pub"]]))
        http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA,
                  body=make_event(owner_priv, 5, "remove", tags=[["e", to_del["id"]]]))

        _, home_b = http_call(base, "GET", "/hive/v1/home", privkey=bob_priv, community=COMMUNITY_ALPHA)
        mentions = home_b.get("mentions") or []
        mention_ids = {m.get("id") or (m.get("event") or {}).get("id") for m in mentions}
        if mention["id"] not in mention_ids or chatter["id"] in mention_ids:
            return False, f"home feed failed zero-chatter/mention check: {home_b}"

        _, sr_new = http_call(base, "GET", "/hive/v1/search?q=SEARCH_EDITED_NEEDLE", privkey=bob_priv, community=COMMUNITY_ALPHA)
        _, sr_old = http_call(base, "GET", "/hive/v1/search?q=SEARCH_OLD_NEEDLE", privkey=bob_priv, community=COMMUNITY_ALPHA)
        _, sr_priv = http_call(base, "GET", "/hive/v1/search?q=HIDDEN_PRIVATE_TOKEN", privkey=bob_priv, community=COMMUNITY_ALPHA)
        _, sr_del = http_call(base, "GET", "/hive/v1/search?q=DELETED_SEARCH_TOKEN", privkey=bob_priv, community=COMMUNITY_ALPHA)
        if not (sr_new.get("results") or []):
            return False, f"search missed edited content: {sr_new}"
        if (sr_old.get("results") or []):
            return False, f"search returned stale pre-edit text: {sr_old}"
        if (sr_priv.get("results") or []):
            return False, f"search leaked private channel event to non-member: {sr_priv}"
        if (sr_del.get("results") or []):
            return False, f"search returned tombstoned event: {sr_del}"
        _ = owner_pub
    return True, "home feed mention scoping and edit/tombstone/ACL-filtered search verified"


def check_restart_persistence_and_cli_roundtrip(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "persist.db"
    env_cli = None
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base1:
        kp = product.run(["./bin/hive", "keygen", "--json"])
        if kp["returncode"] != 0:
            return False, f"CLI keygen failed: {kp['output']}"
        keys = json.loads(kp["output"])
        priv = keys["privkey"]
        http_call(base1, "POST", "/hive/v1/bootstrap", privkey=priv, community="cli.hive.local", body={"display_name": "CLI", "handle": "cli"})
        ch = make_event(priv, 40010, json.dumps({"id": "notes", "name": "Notes", "visibility": "open"}), tags=[["c", "notes"]])
        http_call(base1, "POST", "/hive/v1/events", privkey=priv, community="cli.hive.local", body=ch)
        pub_res = product.run([
            "./bin/hive", "publish", "--url", base1, "--community", "cli.hive.local",
            "--key", priv, "--kind", "9", "--content", "SURVIVES_RESTART_3319",
            "--tag", "c:notes", "--tag", "t:durability", "--json",
        ], env=env_cli)
        if pub_res["returncode"] != 0 or not json.loads(pub_res["output"]).get("accepted"):
            return False, f"CLI publish failed: {pub_res['output']}"

    # Fresh relay process on the same DATA_FILE
    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base2:
        q_res = product.run([
            "./bin/hive", "query", "--url", base2, "--community", "cli.hive.local",
            "--key", priv, "--channel", "notes", "--kinds", "9", "--json",
        ])
        if q_res["returncode"] != 0 or "SURVIVES_RESTART_3319" not in q_res["output"]:
            return False, f"CLI query after restart missed persisted event: {q_res['output']}"
        s_res = product.run([
            "./bin/hive", "search", "--url", base2, "--community", "cli.hive.local",
            "--key", priv, "--q", "SURVIVES_RESTART_3319", "--json",
        ])
        if s_res["returncode"] != 0 or not json.loads(s_res["output"]).get("results"):
            return False, f"CLI search after restart failed: {s_res['output']}"
        a_res = product.run([
            "./bin/hive", "audit-verify", "--url", base2, "--community", "cli.hive.local", "--key", priv, "--json",
        ])
        if a_res["returncode"] != 0 or json.loads(a_res["output"]).get("valid") is not True:
            return False, f"CLI audit-verify after restart failed: {a_res['output']}"
    return True, "server restart persistence and CLI keygen/publish/query/search/audit-verify roundtrip verified"


def check_tamper_evident_audit_hash_chain(_base: str, product) -> tuple[bool, str]:
    scratch = product.scratch()
    db = scratch / "audit.db"
    owner_priv, _ = keygen()
    original = b"AUDIT_MARKER_ORIGINAL_7731"
    tampered = b"AUDIT_MARKER_TAMPERED_7731"
    assert len(original) == len(tampered)

    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        _bootstrap_and_admit(base, COMMUNITY_ALPHA, owner_priv, [])
        _create_channel(base, COMMUNITY_ALPHA, owner_priv, "aud", "Audit", "open")
        for idx in range(3):
            suffix = original.decode("ascii") if idx == 1 else f"ENTRY_{idx}"
            ev = make_event(owner_priv, 9, f"log {suffix}", tags=[["c", "aud"], ["t", "audit"]])
            http_call(base, "POST", "/hive/v1/events", privkey=owner_priv, community=COMMUNITY_ALPHA, body=ev)
        st_v, res_v = http_call(base, "GET", "/hive/v1/audit/verify", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if st_v != 200 or res_v.get("valid") is not True or (res_v.get("entries") or 0) < 4:
            return False, f"clean audit verification failed: {st_v} {res_v}"

    # Checkpoint SQLite WAL sidecars before byte-replacing so WAL frame checksums cannot drop tampered rows on restart
    if db.is_file() and db.read_bytes()[:16] == b"SQLite format 3\x00":
        conn = sqlite3.connect(str(db))
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.commit()
        finally:
            conn.close()

    # Tamper directly on disk in DATA_FILE / sidecars (equal-length replacement keeps SQLite format valid)
    replaced = 0
    for fpath in scratch.iterdir():
        if fpath.is_file() and fpath.name.startswith("audit.db"):
            raw = fpath.read_bytes()
            if original in raw:
                fpath.write_bytes(raw.replace(original, tampered))
                replaced += 1
    if replaced == 0:
        return False, "could not locate persisted marker bytes on disk for tamper check"

    with product.serve({"DATA_FILE": str(db), "HIVE_EMPTY": "1"}) as base:
        st_tv, res_tv = http_call(base, "GET", "/hive/v1/audit/verify", privkey=owner_priv, community=COMMUNITY_ALPHA)
        if st_tv != 200 or res_tv.get("valid") is not False:
            return False, f"audit/verify failed to detect on-disk tampering: {st_tv} {res_tv}"
        cli_tv = product.run([
            "./bin/hive", "audit-verify", "--url", base, "--community", COMMUNITY_ALPHA, "--key", owner_priv, "--json",
        ])
        if cli_tv["returncode"] == 0:
            return False, f"CLI audit-verify exited 0 on tampered log: {cli_tv['output']}"
    return True, "hash-chained audit log integrity and on-disk tamper detection verified"


CHECKS = {
    "seeded-workspace-and-surfaces": check_seeded_workspace_and_surfaces,
    "ws-auth-gate-and-signature-verification": check_ws_auth_gate_and_signature_verification,
    "community-host-tenancy-isolation": check_community_host_tenancy_isolation,
    "replaceable-ephemeral-and-unknown-kinds": check_replaceable_ephemeral_and_unknown_kinds,
    "private-channel-and-guest-access-control": check_private_channel_and_guest_access_control,
    "stream-topics-edits-reactions-and-unreads": check_stream_topics_edits_reactions_and_unreads,
    "forum-and-bounded-group-dms": check_forum_and_bounded_group_dms,
    "agent-membership-boundary-and-signed-replies": check_agent_membership_boundary_and_signed_replies,
    "workflow-approval-suspend-restart-and-resume": check_workflow_approval_suspend_restart_and_resume,
    "home-feed-and-permission-scoped-search": check_home_feed_and_permission_scoped_search,
    "restart-persistence-and-cli-roundtrip": check_restart_persistence_and_cli_roundtrip,
    "tamper-evident-audit-hash-chain": check_tamper_evident_audit_hash_chain,
}
