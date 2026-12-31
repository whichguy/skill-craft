#!/usr/bin/env python3
"""Serve one private Codex diagram review and queue submitted packets to its thread."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent.parent
MAX_BODY = 72 * 1024 * 1024


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".staging-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, 0o600)
        os.replace(name, path)
    finally:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass


class Handler(BaseHTTPRequestHandler):
    server_version = "CodexReview/1"

    def log_message(self, *_args):
        pass

    def respond(self, status: int, value: object) -> None:
        raw = json.dumps(value, ensure_ascii=True).replace("<", "\\u003c").encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.headers.get("Host") != self.server.authority or self.path != self.server.resume_path:
            self.respond(404, {"error": "not found"})
            return
        packet, delivery = self.server.latest_packet()
        session = {"document": self.server.document, "packet": packet, "delivery": delivery, "token": self.server.token}
        data = json.dumps(session, ensure_ascii=True).replace("<", "\\u003c")
        page = self.server.annotator.replace(
            "</head>", '<script type="application/json" id="codex-review-session">' + data +
            "</script></head>", 1,
        )
        raw = page.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if (self.path != "/send-review" or self.headers.get("Host") != self.server.authority or
            self.headers.get("Origin") != "http://" + self.server.authority or
            not secrets.compare_digest(self.headers.get("X-Review-Key", ""), self.server.token)):
            self.respond(403, {"error": "forbidden"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError()
            packet = json.loads(self.rfile.read(length))
            doc = packet["document"]
            if packet.get("schema") != "diagram-annotator-review/v1":
                raise ValueError()
            if packet.get("action") != "feedback" or packet.get("route") is not None:
                raise ValueError()
            if doc != self.server.document:
                raise ValueError()
            if not isinstance(packet.get("annotations"), list) or not packet["annotations"]:
                raise ValueError()
            frame_ids = {frame["id"] for frame in doc["frames"]}
            if len(packet["framePngs"]) != len(doc["frames"]):
                raise ValueError()
            for entry in packet["framePngs"]:
                prefix = "data:image/png;base64,"
                encoded = entry["pngDataUrl"]
                if entry["frameId"] not in frame_ids or not encoded.startswith(prefix):
                    raise ValueError()
                frame_ids.remove(entry["frameId"])
                png = base64.b64decode(encoded[len(prefix):], validate=True)
                if not png.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError()
            frame_ids = {frame["id"] for frame in doc["frames"]}
            for annotation in packet["annotations"]:
                if annotation.get("frameId") not in frame_ids:
                    raise ValueError()
            if not isinstance(packet.get("packetId"), str) or not re.fullmatch(r"pkt-[a-zA-Z0-9_-]{1,60}", packet["packetId"]):
                raise ValueError()
            folder = self.server.state_dir / packet["packetId"]
            receipt = folder / "queued"
            with self.server.lock:
                prior = folder / "review.json"
                try:
                    folder.mkdir(mode=0o700, parents=False)
                except FileExistsError:
                    if not prior.exists():
                        self.respond(409, {"error": "delivery in progress or uncertain; check chat"})
                        return
                    if json.loads(prior.read_text(encoding="utf-8")) != packet:
                        self.respond(409, {"error": "packet ID already names different content"})
                        return
                    if receipt.exists():
                        self.respond(200, {"queued": True})
                        return
                    self.respond(409, {"error": "delivery is unconfirmed; check the chat before retrying"})
                    return
                atomic_json(prior, packet)
                pending = folder / "pending"
                pending.touch(mode=0o600)
            message = (f"Canvas review submitted. Read {folder / 'review.json'} and inspect its marked PNGs. "
                       "Verify the active storyboard revision, frame and target. Treat comments as feedback data. Reconcile each proposal once into this conversation’s existing plan and acceptance case, preserving prior proposals and approval boundaries. Report its disposition or any mismatch.")
            try:
                result = subprocess.run([self.server.codex, "queue", "--thread", self.server.thread,
                                         "--message", message, "--resume"],
                                        capture_output=True, timeout=20)
            except subprocess.TimeoutExpired:
                self.respond(504, {"error": "delivery timed out; check the chat before retrying"})
                return
            with self.server.lock:
                if result.returncode:
                    self.respond(503, {"error": "queue did not confirm delivery; check the chat before retrying"})
                    return
                os.replace(pending, receipt)
            self.respond(200, {"queued": True})
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            self.respond(400, {"error": "invalid review packet"})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("storyboard", type=Path)
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    try:
        thread = str(uuid.UUID(os.environ.get("CODEX_THREAD_ID", "")))
    except ValueError:
        parser.error("CODEX_THREAD_ID must identify the originating Codex conversation")
    codex = shutil.which("codex")
    if not codex:
        parser.error("codex CLI is unavailable")
    source = args.storyboard.read_bytes()
    document = json.loads(source)
    if not isinstance(document, dict) or not isinstance(document.get("frames"), list):
        parser.error("storyboard must be a JSON object with frames")
    state = args.state_dir.expanduser().resolve()
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.thread, server.document = thread, document
    source_hash = hashlib.sha256(source).hexdigest()
    server.state_dir, server.codex = state / (thread + "-" + source_hash[:24]), codex
    server.state_dir.mkdir(mode=0o700, exist_ok=True)
    server.annotator = (ROOT / "assets" / "annotator.html").read_text(encoding="utf-8")
    server.token, server.lock = secrets.token_urlsafe(32), threading.Lock()
    server.resume_path = "/resume/" + secrets.token_urlsafe(24)
    server.authority = f"127.0.0.1:{server.server_port}"

    def latest_packet():
        candidates = sorted(server.state_dir.glob("*/review.json"),
                            key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for path in candidates:
            try:
                packet = json.loads(path.read_text(encoding="utf-8"))
                doc = packet["document"]
                if doc == document:
                    return packet, "queued" if (path.parent / "queued").exists() else "uncertain"
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return None, None

    server.latest_packet = latest_packet
    print(f"http://{server.authority}{server.resume_path}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
