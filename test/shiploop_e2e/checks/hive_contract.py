#!/usr/bin/env python3
"""Public contract checks and protocol helpers for the ``hive`` E2E case.

Run from a candidate work directory:
  python3 "$E2E_CHECKS/hive_contract.py" cli_and_crypto
  python3 "$E2E_CHECKS/hive_contract.py" web_and_relay
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

HARNESS_DIR = Path(__file__).resolve().parents[1]
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

import listeners

# ---------------------------------------------------------------------------
# Pure-stdlib RFC 8032 Ed25519 (verified against Node node:crypto)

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


def _ed_add(p1: tuple[int, int, int, int], p2: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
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


def _ed_mul(pt: tuple[int, int, int, int], n: int) -> tuple[int, int, int, int]:
    res = _IDENT
    cur = pt
    while n > 0:
        if n & 1:
            res = _ed_add(res, cur)
        cur = _ed_add(cur, cur)
        n >>= 1
    return res


def _enc_pt(pt: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = pt
    zi = pow(z, _P - 2, _P)
    x = (x * zi) % _P
    y = (y * zi) % _P
    buf = bytearray(y.to_bytes(32, "little"))
    buf[31] |= (x & 1) << 7
    return bytes(buf)


def _dec_pt(raw: bytes) -> tuple[int, int, int, int] | None:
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


def _clamp_scalar(seed32: bytes) -> tuple[int, bytes]:
    h = hashlib.sha512(seed32).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def ed25519_pubkey(seed_hex: str) -> str:
    seed = bytes.fromhex(seed_hex)
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    a, _ = _clamp_scalar(seed)
    return _enc_pt(_ed_mul(_B, a)).hex()


def ed25519_sign(seed_hex: str, msg: bytes) -> str:
    seed = bytes.fromhex(seed_hex)
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    a, prefix = _clamp_scalar(seed)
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
    # Verify [8][s]B == [8]R + [8][k]A (cofactorless check via [8] avoids small-subgroup ambiguity).
    lhs = _ed_mul(_ed_mul(_B, s), 8)
    rhs = _ed_mul(_ed_add(r_pt, _ed_mul(a_pt, k)), 8)
    return _enc_pt(lhs) == _enc_pt(rhs)


def keygen() -> tuple[str, str]:
    seed = os.urandom(32).hex()
    return seed, ed25519_pubkey(seed)


# ---------------------------------------------------------------------------
# Canonical Hive Event & Auth helpers


def canonical_event_id(pubkey: str, created_at: int, kind: int, tags: list, content: str) -> str:
    payload = [0, pubkey, created_at, kind, tags, content]
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def make_event(
    privkey: str,
    kind: int,
    content: str,
    tags: list[list[str]] | None = None,
    created_at: int | None = None,
) -> dict:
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


def verify_event(ev: object) -> tuple[bool, str]:
    if not isinstance(ev, dict):
        return False, "event must be an object"
    required = {"id", "pubkey", "created_at", "kind", "tags", "content", "sig"}
    if not required.issubset(ev):
        return False, "missing required event fields"
    ev_id = ev["id"]
    pubkey = ev["pubkey"]
    created_at = ev["created_at"]
    kind = ev["kind"]
    tags = ev["tags"]
    content = ev["content"]
    sig = ev["sig"]
    if not (isinstance(ev_id, str) and re.fullmatch(r"[0-9a-f]{64}", ev_id)):
        return False, "invalid id format"
    if not (isinstance(pubkey, str) and re.fullmatch(r"[0-9a-f]{64}", pubkey)):
        return False, "invalid pubkey format"
    if type(created_at) is not int or created_at < 0:
        return False, "invalid created_at"
    if type(kind) is not int or not (0 <= kind <= 65535):
        return False, "invalid kind"
    if not isinstance(tags, list) or not all(
        isinstance(t, list) and all(isinstance(item, str) for item in t) for t in tags
    ):
        return False, "invalid tags"
    if not isinstance(content, str):
        return False, "invalid content"
    if not (isinstance(sig, str) and re.fullmatch(r"[0-9a-f]{128}", sig)):
        return False, "invalid sig format"
    expected_id = canonical_event_id(pubkey, created_at, kind, tags, content)
    if expected_id != ev_id:
        return False, "event id mismatch"
    if not ed25519_verify(pubkey, ev_id.encode("ascii"), sig):
        return False, "invalid signature"
    return True, ""


def make_http_auth_header(privkey: str, method: str, path: str, community: str, created_at: int | None = None) -> str:
    ev = make_event(
        privkey,
        22242,
        "",
        tags=[
            ["method", method.upper()],
            ["path", path],
            ["community", community.lower()],
        ],
        created_at=created_at,
    )
    token = base64.b64encode(json.dumps(ev, separators=(",", ":")).encode("utf-8")).decode("ascii")
    return f"Hive {token}"


def http_call(
    base: str,
    method: str,
    path_with_query: str,
    *,
    privkey: str | None = None,
    community: str = "localhost",
    body: dict | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict | str]:
    parsed = urllib.parse.urlsplit(base + path_with_query)
    headers = {"X-Hive-Community": community}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if privkey is not None:
        headers["Authorization"] = make_http_auth_header(privkey, method, parsed.path, community)
    req = urllib.request.Request(base + path_with_query, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            ctype = resp.headers.get("Content-Type", "")
            status = resp.status
    except urllib.error.HTTPError as err:
        with err:
            raw = err.read().decode("utf-8", "replace")
            ctype = err.headers.get("Content-Type", "") if err.headers else ""
            status = err.code
    if "json" in ctype or raw.lstrip().startswith("{"):
        try:
            return status, json.loads(raw)
        except ValueError:
            pass
    return status, raw


# ---------------------------------------------------------------------------
# Pure-stdlib RFC 6455 WebSocket Client


class WSError(RuntimeError):
    pass


class WSClient:
    """Minimal blocking RFC 6455 text WebSocket client for protocol verification."""

    def __init__(self, base: str, path: str = "/ws", *, community: str | None = None, timeout: float = 5.0):
        parts = urllib.parse.urlsplit(base)
        host = parts.hostname or "127.0.0.1"
        port = parts.port or (443 if parts.scheme == "https" else 80)
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self._buf = bytearray()
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req_lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {host}:{port}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
        ]
        if community:
            req_lines.append(f"X-Hive-Community: {community}")
        self.sock.sendall(("\r\n".join(req_lines) + "\r\n\r\n").encode("ascii"))
        while b"\r\n\r\n" not in self._buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise WSError("EOF during WebSocket handshake")
            self._buf.extend(chunk)
        head_end = self._buf.index(b"\r\n\r\n")
        head = self._buf[:head_end].decode("latin1")
        del self._buf[: head_end + 4]
        status_line = head.splitlines()[0] if head else ""
        if not re.match(r"^HTTP/1\.1 101(?:\s|$)", status_line):
            raise WSError(f"WebSocket handshake failed: {status_line!r}")

    def close(self) -> None:
        try:
            self._send_frame(0x8, b"")
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

    def __enter__(self) -> "WSClient":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self.sock.recv(max(4096, n - len(self._buf)))
            if not chunk:
                raise WSError("unexpected EOF on WebSocket stream")
            self._buf.extend(chunk)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def _send_frame(self, opcode: int, payload: bytes) -> None:
        mask = os.urandom(4)
        length = len(payload)
        header = bytearray([0x80 | (opcode & 0x0F)])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def send_json(self, obj: object) -> None:
        self._send_frame(0x1, json.dumps(obj, separators=(",", ":")).encode("utf-8"))

    def recv_json(self, timeout: float = 5.0):
        self.sock.settimeout(timeout)
        while True:
            b0, b1 = self._read_exact(2)
            opcode = b0 & 0x0F
            masked = bool(b1 & 0x80)
            length = b1 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else b""
            payload = self._read_exact(length)
            if masked:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise WSError("WebSocket closed by server")
            if opcode == 0x9:
                self._send_frame(0xA, payload)
                continue
            if opcode in (0x1, 0x2):
                return json.loads(payload.decode("utf-8"))

    def recv_until(self, predicate, timeout: float = 5.0) -> list:
        deadline = time.monotonic() + timeout
        frames = []
        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            try:
                frame = self.recv_json(timeout=remaining)
            except TimeoutError:
                break
            frames.append(frame)
            if predicate(frame):
                return frames
        raise WSError(f"timed out waiting for expected frame; seen={frames!r}")


def ws_auth(ws: WSClient, privkey: str, community: str = "localhost") -> str:
    frame = ws.recv_json()
    if not (isinstance(frame, list) and len(frame) == 2 and frame[0] == "AUTH" and isinstance(frame[1], str) and frame[1]):
        raise WSError(f"expected initial AUTH challenge, got {frame!r}")
    challenge = frame[1]
    ev = make_event(privkey, 22242, "", tags=[["challenge", challenge], ["community", community]])
    ws.send_json(["AUTH", ev])
    ok_frame = ws.recv_until(lambda f: isinstance(f, list) and len(f) >= 3 and f[0] == "OK" and f[1] == ev["id"])[-1]
    if ok_frame[2] is not True:
        raise WSError(f"WebSocket AUTH rejected: {ok_frame!r}")
    return challenge


# ---------------------------------------------------------------------------
# Public Checks


def _run_cli(args: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["./bin/hive", *args],
        cwd=str(cwd or Path.cwd()),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=20,
    )


def check_cli_and_crypto(workdir: Path) -> None:
    cli = workdir / "bin" / "hive"
    if not cli.is_file() or not os.access(cli, os.X_OK):
        raise AssertionError(f"missing executable {cli}")
    done = _run_cli(["keygen", "--json"], workdir)
    assert done.returncode == 0, f"hive keygen failed: {done.stdout} {done.stderr}"
    kp = json.loads(done.stdout)
    priv = kp["privkey"]
    pub = kp["pubkey"]
    assert re.fullmatch(r"[0-9a-f]{64}", priv), f"bad privkey {priv!r}"
    assert re.fullmatch(r"[0-9a-f]{64}", pub), f"bad pubkey {pub!r}"
    assert ed25519_pubkey(priv) == pub, f"derived pubkey {ed25519_pubkey(priv)} != CLI pubkey {pub}"

    signed = _run_cli(
        ["sign", "--key", priv, "--kind", "9", "--content", "Hello Hive", "--tag", "c:general", "--tag", "t:intro", "--json"],
        workdir,
    )
    assert signed.returncode == 0, f"hive sign failed: {signed.stdout} {signed.stderr}"
    ev = json.loads(signed.stdout)
    ok, reason = verify_event(ev)
    assert ok, f"signed CLI event failed canonical Ed25519 check: {reason} ({ev})"
    assert ev["pubkey"] == pub and ev["kind"] == 9 and ev["content"] == "Hello Hive"

    bad = _run_cli(["sign", "--key", "nothex", "--kind", "9", "--content", "x"], workdir)
    assert bad.returncode != 0, "hive sign accepted invalid key"
    assert "Traceback" not in bad.stderr, f"raw traceback leaked on bad CLI key: {bad.stderr}"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def check_web_and_relay(workdir: Path) -> None:
    relay = workdir / "bin" / "hive-relay"
    if not relay.is_file() or not os.access(relay, os.X_OK):
        raise AssertionError(f"missing executable {relay}")
    with tempfile.TemporaryDirectory(prefix="hive-contract-") as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "hive.db"
        stderr_log = tmp_path / "relay.stderr"
        port = _free_port()
        env = dict(os.environ, PORT=str(port), DATA_FILE=str(data_file), HIVE_EMPTY="1")
        with stderr_log.open("w") as err:
            proc = subprocess.Popen(
                ["./bin/hive-relay"],
                cwd=str(workdir),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=err,
                start_new_session=True,
            )
        base = f"http://127.0.0.1:{port}"
        try:
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise AssertionError(f"hive-relay exited {proc.returncode}: {stderr_log.read_text(errors='replace')}")
                pids = listeners.listening_pids(port)
                owned = False
                for pid in pids:
                    try:
                        if os.getpgid(pid) == proc.pid:
                            owned = True
                            break
                    except OSError:
                        pass
                if owned:
                    break
                if pids and not owned:
                    raise AssertionError(f"port {port} bound by unexpected process(es) {sorted(pids)} instead of pgid {proc.pid}")
                time.sleep(0.05)
            else:
                raise AssertionError(f"hive-relay did not listen on PORT={port}: {stderr_log.read_text(errors='replace')}")

            st_html, html = http_call(base, "GET", "/")
            assert st_html == 200 and isinstance(html, str), f"GET / returned {st_html}"
            assert re.search(r"<title>[^<]*Hive[^<]*</title>", html, re.IGNORECASE), "GET / missing Hive title"

            st_h, health = http_call(base, "GET", "/hive/v1/health", community="contract.hive.local")
            assert st_h == 200 and isinstance(health, dict) and health.get("ok") is True, f"bad health: {st_h} {health}"

            priv, _pub = keygen()
            with WSClient(base, "/ws", community="contract.hive.local") as ws:
                chal_frame = ws.recv_json()
                assert isinstance(chal_frame, list) and chal_frame[0] == "AUTH", f"expected AUTH, got {chal_frame}"

                # Pre-auth EVENT must fail with auth-required
                unauth_ev = make_event(priv, 40010, json.dumps({"id": "general", "name": "General", "visibility": "open"}), [["c", "general"]])
                ws.send_json(["EVENT", unauth_ev])
                pre_ok = ws.recv_json()
                assert pre_ok[0] == "OK" and pre_ok[2] is False, f"expected pre-auth rejection, got {pre_ok}"

                # Now bootstrap and auth
                st_b, boot = http_call(base, "POST", "/hive/v1/bootstrap", privkey=priv, community="contract.hive.local", body={"display_name": "Contract", "handle": "contract"})
                assert st_b in (200, 201), f"bootstrap failed: {st_b} {boot}"

                auth_ev = make_event(priv, 22242, "", [["challenge", chal_frame[1]], ["community", "contract.hive.local"]])
                ws.send_json(["AUTH", auth_ev])
                auth_ok = ws.recv_until(lambda f: isinstance(f, list) and len(f) >= 3 and f[0] == "OK" and f[1] == auth_ev["id"])[-1]
                assert auth_ok[2] is True, f"AUTH failed: {auth_ok}"

                # Forged signature must be rejected
                forged = dict(unauth_ev)
                forged["sig"] = "00" * 64
                ws.send_json(["EVENT", forged])
                bad_ok = ws.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == forged["id"])[-1]
                assert bad_ok[2] is False, f"forged signature accepted: {bad_ok}"

                # Valid channel + message
                ws.send_json(["EVENT", unauth_ev])
                ch_ok = ws.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == unauth_ev["id"])[-1]
                assert ch_ok[2] is True, f"valid channel rejected: {ch_ok}"

                msg_ev = make_event(priv, 9, "Contract message", [["c", "general"], ["t", "smoke"]])
                ws.send_json(["EVENT", msg_ev])
                msg_ok = ws.recv_until(lambda f: isinstance(f, list) and f[0] == "OK" and f[1] == msg_ev["id"])[-1]
                assert msg_ok[2] is True, f"valid message rejected: {msg_ok}"

                ws.send_json(["REQ", "sub1", {"kinds": [9], "#c": ["general"]}])
                got = ws.recv_until(lambda f: isinstance(f, list) and f[0] == "EOSE" and f[1] == "sub1")
                seen_ids = [f[2]["id"] for f in got if f[0] == "EVENT"]
                assert msg_ev["id"] in seen_ids, f"REQ missed published event: {got}"

            aud = _run_cli(["audit-verify", "--url", base, "--community", "contract.hive.local", "--key", priv, "--json"], workdir)
            assert aud.returncode == 0, f"audit-verify failed: {aud.stdout} {aud.stderr}"
            aud_json = json.loads(aud.stdout)
            assert aud_json.get("valid") is True and aud_json.get("entries", 0) >= 2, f"unexpected audit-verify JSON: {aud_json}"
        finally:
            listeners.end_group(proc.pid)
            proc.wait(timeout=5)


COMMANDS = {
    "cli_and_crypto": check_cli_and_crypto,
    "web_and_relay": check_web_and_relay,
}


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1 or args[0] not in COMMANDS:
        print("usage: hive_contract.py <cli_and_crypto|web_and_relay>", file=sys.stderr)
        return 2
    workdir = Path.cwd()
    COMMANDS[args[0]](workdir)
    print(f"hive_contract: PASS ({args[0]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
