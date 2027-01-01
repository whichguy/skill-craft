#!/usr/bin/env python3
"""Zero-dependency stdio MCP App server for interactive SVG & storyboard annotation.

Supports:
- present_diagram: render inline (scrollable: false) in conversation
- open_diagram_pane: render in Antigravity aux_pane (hideFloatingComposer: true)
- save_annotations (app-only): atomically persist annotations.json + 2x annotated PNG(s)
- load_annotations (app-only): restore saved pins for a roundId

Stdlib-only. Never executes inspected content or follows symlinks.
"""
from __future__ import annotations

import argparse
import base64
import binascii
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
import tempfile
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

if os.name == "nt":
    import msvcrt
else:
    import fcntl

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
PLUGIN_ROOT = HERE.parent
RESOURCE_URI = "ui://diagram-annotator/app.html"
RESOURCE_MIME = "text/html;profile=mcp-app"
RESOURCE_META = {
    "ui": {"prefersBorder": False},
    "com.google.antigravity/ui": {"scrollable": False},
}
ROUND_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
FRAME_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
MAX_SVG_BYTES = 400_000
MAX_FRAMES = 8
MAX_PNG_BYTES = 6 * 1024 * 1024
MAX_ANNOTATIONS = 200
MAX_SOURCE_REFS = 24
MAX_COORD_ABS = 1_000_000.0
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
STANDBY_ROUND_ID = "da-standby"


def _build_app_html(annotator_html: str, bridge_js: str) -> str:
    if re.search(r"</script|<!--", bridge_js, flags=re.I):
        raise RuntimeError("bridge JS contains unsafe </script or <!-- substring")
    marker = "<script>"
    idx = annotator_html.find(marker)
    if idx == -1:
        raise RuntimeError("annotator.html missing <script> tag")
    bridge_tag = f"<script>{bridge_js}</script>\n"
    return annotator_html[:idx] + bridge_tag + annotator_html[idx:]


def _validate_round_id(val) -> str:
    if not isinstance(val, str) or not ROUND_ID_RE.fullmatch(val):
        raise ValueError("roundId must match ^[a-z0-9][a-z0-9_-]{0,63}$")
    return val


def _validate_frame_id(val) -> str:
    if not isinstance(val, str) or not FRAME_ID_RE.fullmatch(val):
        raise ValueError("frame id must match ^[a-z0-9][a-z0-9_-]{0,47}$")
    return val


def _source_refs(raw_refs, svg: str, prior_warnings=None, prior_warning=False) -> tuple[list[dict], list[str]]:
    """Keep explicitly authored source excerpts; never open or read their paths."""
    warnings = [value[:180] for value in prior_warnings[:24]
                if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}:[a-z-]{1,64}", value)] if isinstance(prior_warnings, list) else []
    if prior_warning and not warnings:
        warnings.append("unresolved-source-refs:preserved")
    if raw_refs is None:
        return [], warnings
    if not isinstance(raw_refs, list):
        return [], [*warnings, "sourceRefs:invalid-list"][:24]
    try:
        root = ET.fromstring(svg)
    except ET.ParseError:
        return [], [*warnings, "sourceRefs:invalid-svg"][:24]
    node_id_counts: dict[str, int] = {}
    labelled_node_ids: set[str] = set()
    for element in root.iter():
        node_id = element.get("id")
        if node_id:
            node_id_counts[node_id] = node_id_counts.get(node_id, 0) + 1
            if element.get("data-label", "").strip():
                labelled_node_ids.add(node_id)
    clean: list[dict] = []
    counts: dict[str, int] = {}
    for item in raw_refs:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            counts[item["id"]] = counts.get(item["id"], 0) + 1
    if len(raw_refs) > MAX_SOURCE_REFS:
        warnings.append("sourceRefs:too-many")
    for index, item in enumerate(raw_refs[:MAX_SOURCE_REFS]):
        if not isinstance(item, dict):
            warnings.append(f"entry-{index + 1}:invalid-entry")
            continue
        ref_id = item.get("id")
        node_id = item.get("nodeId")
        label = item.get("label")
        path = item.get("path")
        excerpt = item.get("excerpt")
        relevance = item.get("relevance")
        first = item.get("startLine")
        last = item.get("endLine")
        href = item.get("href")
        valid = (
            isinstance(ref_id, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", ref_id)
            and counts.get(ref_id, 0) == 1
            and isinstance(node_id, str) and node_id_counts.get(node_id, 0) == 1 and node_id in labelled_node_ids
            and isinstance(label, str) and 1 <= len(label.strip()) <= 120
            and isinstance(path, str) and 1 <= len(path.strip()) <= 500
            and not path.strip().startswith("/") and not re.match(r"^[A-Za-z]:[\\/]", path.strip())
            and all(part and part not in (".", "..") for part in re.split(r"[/\\]", path.strip()))
            and type(first) is int and type(last) is int and 1 <= first <= last <= 10_000_000
            and isinstance(excerpt, str) and 1 <= len(excerpt.strip()) <= 1200
            and isinstance(relevance, str) and 1 <= len(relevance.strip()) <= 600
        )
        if href is not None:
            if not isinstance(href, str) or len(href) > 2048:
                valid = False
            else:
                try:
                    parts = urlsplit(href.strip())
                    valid = valid and parts.scheme == "https" and bool(parts.hostname) and not parts.username and not parts.password
                except ValueError:
                    valid = False
        if not valid:
            reason = (
                "duplicate-id" if isinstance(ref_id, str) and counts.get(ref_id, 0) > 1 else
                "ambiguous-node" if isinstance(node_id, str) and node_id_counts.get(node_id, 0) > 1 else
                "missing-node" if isinstance(node_id, str) and not node_id_counts.get(node_id) else
                "unlabelled-node" if isinstance(node_id, str) and node_id in node_id_counts and node_id not in labelled_node_ids else
                "invalid-path" if not isinstance(path, str) or path.strip().startswith("/") or re.match(r"^[A-Za-z]:[\\/]", str(path)) else
                "invalid-link" if href is not None else "invalid-fields"
            )
            warnings.append(f"{ref_id if isinstance(ref_id, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', ref_id) else f'entry-{index + 1}'}:{reason}")
            continue
        ref = {
            "id": ref_id,
            "label": label.strip(),
            "nodeId": node_id,
            "path": path.strip(),
            "startLine": first,
            "endLine": last,
            "excerpt": excerpt.strip(),
            "relevance": relevance.strip(),
        }
        if href is not None:
            ref["href"] = href.strip()
        clean.append(ref)
    return clean, list(dict.fromkeys(warnings))[:24]


def _ensure_private_dir(path: Path) -> None:
    """Create missing directories level-by-level with 0o700 without chmodding pre-existing dirs."""
    missing: list[Path] = []
    cur = path
    while True:
        if cur.is_symlink():
            raise ValueError(f"refusing symlink storage folder: {cur.name}")
        if cur.exists():
            if not cur.is_dir():
                raise ValueError(f"storage path is not a directory: {cur.name}")
            break
        missing.append(cur)
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    for folder in reversed(missing):
        folder.mkdir(mode=0o700, exist_ok=True)


def _atomic_write_bytes(base: Path, target: Path, raw: bytes) -> None:
    if target.is_symlink():
        raise ValueError(f"refusing symlink target: {target.name}")
    _ensure_private_dir(target.parent)
    target.parent.resolve().relative_to(base)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.tmp.", dir=str(target.parent))
    try:
        os.chmod(tmp_name, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _safe_read_json(base: Path, target: Path) -> dict | None:
    if target.is_symlink():
        raise ValueError("refusing symlink file")
    try:
        mode = target.stat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError("refusing non-regular file")
    target.resolve().relative_to(base)
    value = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected a JSON object in {target.name}")
    return value


def _finite_coord(val, field: str) -> float:
    if isinstance(val, bool):
        raise ValueError(f"{field} must be a finite number")
    try:
        num = float(val)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a finite number") from None
    if not math.isfinite(num) or abs(num) > MAX_COORD_ABS:
        raise ValueError(f"{field} out of valid finite range")
    return round(num, 1)


def _draft_generation(doc: dict | None) -> int:
    if doc is None:
        return 0
    generation = doc.get("draftGeneration", 0)
    if type(generation) is not int or generation < 0:
        raise ValueError("invalid stored draft generation")
    return generation


class DraftConflict(ValueError):
    def __init__(self, revision: int, generation: int):
        super().__init__("The saved diagram or draft changed. Reload the latest diagram and draft before retrying.")
        self.state = {"code": "DRAFT_CONFLICT", "revision": revision, "draftGeneration": generation}


def _decode_png_data_url(data_url: str) -> bytes:
    if not isinstance(data_url, str) or not data_url.startswith("data:image/png;base64,"):
        raise ValueError("pngDataUrl must start with data:image/png;base64,")
    b64 = data_url[len("data:image/png;base64,"):]
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"invalid PNG base64: {exc}") from None
    if len(raw) > MAX_PNG_BYTES:
        raise ValueError(f"PNG exceeds {MAX_PNG_BYTES} byte limit")
    if not raw.startswith(PNG_MAGIC):
        raise ValueError("decoded payload is not a valid PNG")
    return raw


def _default_server_version() -> str:
    """Read version from sibling SKILL.md frontmatter so serverInfo stays in sync."""
    skill_md = PLUGIN_ROOT / "SKILL.md"
    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError:
        return "0.5.0"
    m = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, flags=re.S)
    if not m:
        return "0.5.0"
    vm = re.search(r"^version:\s*[\"']?([^\"'\s#]+)[\"']?\s*$", m.group(1), flags=re.M)
    return vm.group(1) if vm else "0.5.0"


class DiagramAnnotatorServer:
    def __init__(self, data_dir: Path, server_version: str | None = None):
        if data_dir.is_symlink():
            raise ValueError(f"data dir must not be a symlink: {data_dir}")
        self.base = data_dir.resolve()
        self.storage = self.base / "diagram-annotator"
        self.rounds_dir = self.storage / "rounds"
        self.ann_dir = self.storage / "annotations"
        self.locks_dir = self.storage / "locks"
        self.server_version = server_version if server_version is not None else _default_server_version()
        html_path = PLUGIN_ROOT / "assets" / "annotator.html"
        bridge_path = PLUGIN_ROOT / "assets" / "diagram-annotator-ext-apps-bridge.min.js"
        self.app_html = _build_app_html(
            html_path.read_text(encoding="utf-8"),
            bridge_path.read_text(encoding="utf-8"),
        )

    def _round_file(self, round_id: str) -> Path:
        return self.rounds_dir / f"{round_id}.json"

    def _ann_round_dir(self, round_id: str) -> Path:
        return self.ann_dir / round_id

    def _ensure_private_dirs(self, *extra: Path) -> None:
        for folder in (self.base, self.storage, self.rounds_dir, self.ann_dir, self.locks_dir, *extra):
            _ensure_private_dir(folder)

    @contextmanager
    def _round_lock(self, round_id: str):
        for folder in (self.base, self.storage, self.rounds_dir, self.ann_dir, self.locks_dir, self._ann_round_dir(round_id)):
            if folder.is_symlink():
                raise ValueError(f"refusing symlink storage folder: {folder.name}")
        self._ensure_private_dirs()
        lock = self.locks_dir / f"{round_id}.lock"
        if lock.is_symlink():
            raise ValueError("refusing symlink lock file")
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("refusing non-regular lock file")
            if os.name == "nt":
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(fd, fcntl.LOCK_EX)
                yield
        finally:
            os.close(fd)

    def _write_json(self, path: Path, doc: dict) -> None:
        _atomic_write_bytes(self.base, path, json.dumps(doc, ensure_ascii=False, indent=2).encode("utf-8"))

    def _read_state(self, round_id: str) -> tuple[dict | None, dict | None]:
        """Read under the round lock and finish any interrupted resolve transaction."""
        diagram = _safe_read_json(self.base, self._round_file(round_id))
        if diagram is not None and (
            type(diagram.get("revision")) is not int or diagram["revision"] < 1
        ):
            raise ValueError("invalid stored diagram revision")
        draft_path = self._ann_round_dir(round_id) / "annotations.json"
        pending_path = draft_path.with_name("pending-resolution.json")
        pending = _safe_read_json(self.base, pending_path)
        if pending is not None:
            # Replacing the round is the commit point. A crash before it leaves
            # the previous draft intact. A crash after it is replayed here.
            if diagram is not None and pending.get("revision") == diagram["revision"]:
                self._write_json(draft_path, pending)
            pending_path.unlink()
        draft = _safe_read_json(self.base, draft_path)
        if draft is not None:
            if not isinstance(draft.get("annotations"), list):
                raise ValueError("invalid stored annotations array")
            _draft_generation(draft)
        return diagram, draft

    def _standby_result(self) -> dict:
        return {
            "content": [{"type": "text", "text": "Diagram Annotator standby pane opened. Call `present_diagram` or `open_diagram_pane` with `roundId` and `svg` or `frames`, or pass `{\"roundId\": \"<id>\"}` alone to reopen an existing round."}],
            "structuredContent": {"roundId": STANDBY_ROUND_ID, "title": "Diagram Annotator (Standby)", "description": "", "frames": []},
        }

    def _reopen(self, round_id: str) -> dict:
        if round_id == STANDBY_ROUND_ID:
            return self._standby_result()
        with self._round_lock(round_id):
            diagram, _ = self._read_state(round_id)
        if diagram is None:
            raise ValueError(f"Unknown roundId: {round_id}")
        return {
            "content": [{"type": "text", "text": f"Reopened diagram round `{round_id}`."}],
            "structuredContent": diagram,
        }

    def _pins_from_resolve_packet(
        self, round_id: str, revision: int, draft: dict | None, packet_id: str, pin_ids: list[int],
    ) -> list[dict]:
        """Bind a resolution to the recorded pin under the round lock."""
        packets = self._ann_round_dir(round_id) / "packets"
        packet_dir = packets / packet_id
        if packets.is_symlink() or packet_dir.is_symlink():
            raise ValueError("refusing symlink packet folder")
        packet = _safe_read_json(self.base, packet_dir / "packet.json")
        if packet is None or packet.get("roundId") != round_id or packet.get("packetId") != packet_id:
            raise ValueError("Resolve packet not found for this round. Use a packet saved by the hosted workbench.")
        if packet.get("revision") != revision:
            raise ValueError("Resolve packet belongs to a different diagram revision. Reopen the current diagram and re-challenge the pin.")
        focus = packet.get("focusPinId")
        held_ids = packet.get("heldPinIds", [])
        if not isinstance(held_ids, list) or any(type(pin_id) is not int or pin_id < 1 for pin_id in held_ids):
            raise ValueError("Resolve packet has an invalid held-pin list.")
        if set(pin_ids).intersection(held_ids):
            raise ValueError("A held pin cannot be resolved from this packet. Reopen the current draft and review the held pin directly.")
        if focus is not None and pin_ids != [focus]:
            raise ValueError("Only the focused pin of a challenge packet can be resolved from it.")

        captured = packet.get("annotations")
        if not isinstance(captured, list):
            raise ValueError("Resolve packet has no valid saved annotations.")
        current = draft["annotations"] if draft is not None else []

        def identity(pin: dict) -> dict:
            # Delivery changes status without changing the observation. Legacy
            # records omitted kind for ordinary pins.
            return {"kind": "pin", **{key: value for key, value in pin.items() if key != "status"}}

        matches = []
        for pin_id in pin_ids:
            original = [pin for pin in captured if isinstance(pin, dict) and pin.get("id") == pin_id]
            live = [pin for pin in current if isinstance(pin, dict) and pin.get("id") == pin_id]
            if len(original) != 1 or len(live) != 1 or identity(original[0]) != identity(live[0]):
                raise ValueError(
                    f"Pin #{pin_id} does not match the resolve packet. Reopen the current draft and re-challenge the intended pin."
                )
            matches.append(live[0])
        return matches

    def _handle_present(self, args: dict, *, allow_empty: bool) -> dict:
        if not args and allow_empty:
            return self._standby_result()

        raw_id = args.get("roundId")
        if raw_id is None:
            raise ValueError("roundId is required")
        round_id = _validate_round_id(raw_id)

        resolve_pins = args.get("resolvePins", [])
        if not isinstance(resolve_pins, list) or not all(type(pin) is int and pin > 0 for pin in resolve_pins):
            raise ValueError("resolvePins must be a list of positive integer pin IDs")
        if len(resolve_pins) > MAX_ANNOTATIONS or len(set(resolve_pins)) != len(resolve_pins):
            raise ValueError("resolvePins must contain distinct pin IDs within the annotation limit")
        resolve_packet_id = args.get("resolvePacketId")
        if resolve_pins and (not isinstance(resolve_packet_id, str) or not FRAME_ID_RE.fullmatch(resolve_packet_id)):
            raise ValueError("resolvePins requires resolvePacketId from the hosted workbench")
        if resolve_packet_id is not None and not resolve_pins:
            raise ValueError("resolvePacketId requires resolvePins")

        # Reopen existing round by roundId alone (or standby for STANDBY_ROUND_ID).
        if "svg" not in args and "frames" not in args:
            if resolve_pins:
                raise ValueError("Resolving pins requires revised svg or frames.")
            return self._reopen(round_id)

        if round_id == STANDBY_ROUND_ID:
            raise ValueError(f'roundId "{STANDBY_ROUND_ID}" is reserved for standby')

        title = str(args.get("title") or "Interactive Diagram").strip()[:160]
        description = str(args.get("description") or "").strip()[:500]
        goal = str(args.get("goal") or "").strip()[:300]
        outcome = str(args.get("outcome") or "").strip()[:300]
        frames_out: list[dict] = []

        if "frames" in args and args["frames"] is not None:
            raw_frames = args["frames"]
            if not isinstance(raw_frames, list) or not (1 <= len(raw_frames) <= MAX_FRAMES):
                raise ValueError(f"frames must be a list of 1..{MAX_FRAMES} items")
            seen_ids: set[str] = set()
            for item in raw_frames:
                if not isinstance(item, dict):
                    raise ValueError("each frame must be an object")
                fid = _validate_frame_id(item.get("id"))
                if fid in seen_ids:
                    raise ValueError(f"duplicate frame id: {fid}")
                seen_ids.add(fid)
                svg = item.get("svg")
                if not isinstance(svg, str) or "<svg" not in svg.lower():
                    raise ValueError(f"frame {fid} missing valid <svg> string")
                if len(svg.encode("utf-8")) > MAX_SVG_BYTES:
                    raise ValueError(f"frame {fid} svg exceeds {MAX_SVG_BYTES} bytes")
                raw_story = item.get("story") if isinstance(item.get("story"), dict) else {}
                story = {
                    "what": str(raw_story.get("what") or "")[:320],
                    "why": str(raw_story.get("why") or "")[:320],
                    "consequence": str(raw_story.get("consequence") or "")[:320],
                    "dissent": str(raw_story.get("dissent") or "")[:320],
                }
                source_refs, source_refs_warnings = _source_refs(
                    item.get("sourceRefs"), svg, item.get("sourceRefsWarnings"), item.get("sourceRefsWarning") is True,
                )
                frames_out.append({
                    "id": fid,
                    "label": str(item.get("label") or fid).strip()[:80],
                    "caption": str(item.get("caption") or "").strip()[:240],
                    "story": story,
                    "svg": svg,
                    "sourceRefs": source_refs,
                    "sourceRefsWarnings": source_refs_warnings,
                    "sourceRefsWarning": bool(source_refs_warnings),
                })
        else:
            svg = args.get("svg")
            if not isinstance(svg, str) or "<svg" not in svg.lower():
                raise ValueError("svg must be a string containing <svg>")
            if len(svg.encode("utf-8")) > MAX_SVG_BYTES:
                raise ValueError(f"svg exceeds {MAX_SVG_BYTES} bytes")
            source_refs, source_refs_warnings = _source_refs(
                args.get("sourceRefs"), svg, args.get("sourceRefsWarnings"), args.get("sourceRefsWarning") is True,
            )
            frames_out.append({
                "id": "main",
                "label": title[:40] or "Main",
                "caption": description[:240],
                "svg": svg,
                "sourceRefs": source_refs,
                "sourceRefsWarnings": source_refs_warnings,
                "sourceRefsWarning": bool(source_refs_warnings),
            })

        req_rev = args.get("revision")
        if req_rev is not None and (type(req_rev) is not int or req_rev < 1):
            raise ValueError("revision must be a positive integer")
        payload = {
            "roundId": round_id,
            "title": title,
            "description": description,
            "goal": goal,
            "outcome": outcome,
            "frames": frames_out,
        }
        with self._round_lock(round_id):
            previous, draft = self._read_state(round_id)
            previous_revision = previous["revision"] if previous is not None else 0
            if req_rev is not None and req_rev <= previous_revision:
                raise ValueError(f"revision must exceed {previous_revision}; reopen the latest diagram or omit revision to increment it")
            revision = req_rev if req_rev is not None else previous_revision + 1
            payload["revision"] = revision
            pending_path = self._ann_round_dir(round_id) / "pending-resolution.json"
            changed = False
            if resolve_pins:
                matched = self._pins_from_resolve_packet(round_id, previous_revision, draft, resolve_packet_id, resolve_pins)
                for pin in matched:
                    if pin.get("status") != "resolved":
                        pin["status"] = "resolved"
                        changed = True
                if changed:
                    draft.update(revision=revision, draftGeneration=_draft_generation(draft) + 1)
                    self._write_json(pending_path, draft)
            self._write_json(self._round_file(round_id), payload)
            if changed:
                self._read_state(round_id)
        return {
            "content": [{
                "type": "text",
                "text": (
                    f"Opened diagram `{round_id}` ({len(frames_out)} frame{'s' if len(frames_out) != 1 else ''}). "
                    "User can toggle Annotate, click nodes/edges to drop corner-snapped pins, and click Finish & Send."
                ),
            }],
            "structuredContent": payload,
        }

    def _handle_save_annotations(self, args: dict) -> dict:
        round_id = _validate_round_id(args.get("roundId"))
        if round_id == STANDBY_ROUND_ID:
            raise ValueError(f'roundId "{STANDBY_ROUND_ID}" is reserved for standby')
        annotations = args.get("annotations")
        if not isinstance(annotations, list) or len(annotations) > MAX_ANNOTATIONS:
            raise ValueError(f"annotations must be a list of 0..{MAX_ANNOTATIONS} items")

        clean_ann: list[dict] = []
        seen_ids: set[int] = set()
        for idx, item in enumerate(annotations, 1):
            if not isinstance(item, dict):
                raise ValueError("each annotation must be an object")
            raw_id = item.get("id", idx)
            if isinstance(raw_id, bool) or not isinstance(raw_id, int) or not (1 <= raw_id < 2**53 - 1):
                raise ValueError(f"annotation id must be a positive safe integer below MAX_SAFE_INTEGER: {raw_id!r}")
            if raw_id in seen_ids:
                raise ValueError(f"duplicate annotation id: {raw_id}")
            seen_ids.add(raw_id)
            has_orig_x = item.get("origX") is not None
            has_orig_y = item.get("origY") is not None
            if has_orig_x != has_orig_y:
                raise ValueError("origX and origY must both be provided or both omitted")
            status = str(item.get("status") or "open")
            if status not in ("open", "reviewing", "resolved"):
                status = "open"
            kind = str(item.get("kind") or "pin")
            if kind not in ("pin", "region", "arrow", "ink"):
                kind = "pin"
            rec: dict = {
                "id": raw_id,
                "kind": kind,
                "frameId": _validate_frame_id(item.get("frameId") or "main"),
                "frameLabel": str(item.get("frameLabel") or "")[:80],
                "x": _finite_coord(item.get("x", 0), "x"),
                "y": _finite_coord(item.get("y", 0), "y"),
                "pinX": _finite_coord(item.get("pinX", item.get("x", 0)), "pinX"),
                "pinY": _finite_coord(item.get("pinY", item.get("y", 0)), "pinY"),
                "targetId": str(item.get("targetId") or "")[:120],
                "targetLabel": str(item.get("targetLabel") or "")[:160],
                "status": status,
                "orphan": bool(item.get("orphan", False)),
                "comment": str(item.get("comment") or "")[:1000],
            }
            if has_orig_x and has_orig_y:
                rec["origX"] = _finite_coord(item.get("origX"), "origX")
                rec["origY"] = _finite_coord(item.get("origY"), "origY")
            if kind == "region":
                if not isinstance(item.get("region"), dict):
                    raise ValueError("region annotation requires a region geometry object")
                rg = item["region"]
                raw_ids = rg.get("enclosedIds") if isinstance(rg.get("enclosedIds"), list) else []
                raw_lbls = rg.get("enclosedLabels") if isinstance(rg.get("enclosedLabels"), list) else []
                rec["region"] = {
                    "x": _finite_coord(rg.get("x", 0), "region.x"),
                    "y": _finite_coord(rg.get("y", 0), "region.y"),
                    "w": max(0.0, _finite_coord(rg.get("w", 0), "region.w")),
                    "h": max(0.0, _finite_coord(rg.get("h", 0), "region.h")),
                    "enclosedIds": [str(v)[:120] for v in raw_ids[:40]],
                    "enclosedLabels": [str(v)[:160] for v in raw_lbls[:40]],
                }
            elif kind == "arrow":
                if not isinstance(item.get("arrow"), dict):
                    raise ValueError("arrow annotation requires an arrow geometry object")
                ar = item["arrow"]
                rec["arrow"] = {
                    "x1": _finite_coord(ar.get("x1", 0), "arrow.x1"),
                    "y1": _finite_coord(ar.get("y1", 0), "arrow.y1"),
                    "x2": _finite_coord(ar.get("x2", 0), "arrow.x2"),
                    "y2": _finite_coord(ar.get("y2", 0), "arrow.y2"),
                    "fromId": str(ar.get("fromId") or "canvas")[:120],
                    "fromLabel": str(ar.get("fromLabel") or "canvas")[:160],
                    "toId": str(ar.get("toId") or "canvas")[:120],
                    "toLabel": str(ar.get("toLabel") or "canvas")[:160],
                }
            elif kind == "ink":
                if not isinstance(item.get("points"), list):
                    raise ValueError("ink annotation requires a points list")
                pts: list[list[float]] = []
                for pt in item["points"][:80]:
                    if isinstance(pt, (list, tuple)) and len(pt) == 2:
                        pts.append([_finite_coord(pt[0], "points.x"), _finite_coord(pt[1], "points.y")])
                if len(pts) < 2:
                    raise ValueError("ink annotation requires at least 2 finite [x, y] points")
                rec["points"] = pts
            if rec["orphan"] and item.get("orphanReason") in ("missing-frame", "missing-target"):
                rec["orphanReason"] = item["orphanReason"]
            clean_ann.append(rec)

        out_dir = self._ann_round_dir(round_id)

        # Decode and validate ALL PNG inputs BEFORE creating packet_dir or writing any file,
        # so a later validation error cannot leave a partially written packet.
        main_png_raw = _decode_png_data_url(args["pngDataUrl"]) if args.get("pngDataUrl") else None
        frame_pngs_decoded: list[tuple[str, bytes]] = []
        frame_pngs = args.get("framePngs") or []
        if frame_pngs:
            if not isinstance(frame_pngs, list) or len(frame_pngs) > MAX_FRAMES:
                raise ValueError(f"framePngs must be a list of 0..{MAX_FRAMES} items")
            seen_fids: set[str] = set()
            for fp in frame_pngs:
                if not isinstance(fp, dict):
                    raise ValueError("each framePng entry must be an object")
                fid = _validate_frame_id(fp.get("frameId"))
                if fid in seen_fids:
                    raise ValueError(f"duplicate frameId in framePngs: {fid}")
                seen_fids.add(fid)
                frame_pngs_decoded.append((fid, _decode_png_data_url(fp.get("pngDataUrl"))))

        rev_num = args.get("revision", 1)
        if type(rev_num) is not int or rev_num < 1:
            raise ValueError("revision must be a positive integer")
        raw_packet_id = args.get("packetId")
        if raw_packet_id is not None and (
            not isinstance(raw_packet_id, str) or not FRAME_ID_RE.fullmatch(raw_packet_id)
        ):
            raise ValueError("packetId must match ^[a-z0-9][a-z0-9_-]{0,47}$")
        has_export = main_png_raw is not None or bool(frame_pngs_decoded) or raw_packet_id is not None
        update_latest = args.get("updateLatest", not has_export)
        if type(update_latest) is not bool:
            raise ValueError("updateLatest must be a boolean")
        make_packet = has_export or not update_latest
        packet_metadata = {"action", "route", "focusFrameId", "heldPinIds", "historicalEvidence"}
        metadata_present = packet_metadata.intersection(args)
        if metadata_present and (not make_packet or metadata_present != packet_metadata):
            raise ValueError("Review packets require action, route, focusFrameId, heldPinIds and historicalEvidence fields together")
        if metadata_present:
            action = args["action"]
            route = args["route"]
            if action not in ("export", "feedback", "challenge_pin", "challenge_diagram"):
                raise ValueError("action must identify a supported review packet action")
            if route is not None and route not in ("forked", "independent"):
                raise ValueError("route must be null, forked or independent")
            if action.startswith("challenge_") != (route is not None):
                raise ValueError("challenge actions require a review route and other actions must omit it")
            focus_frame = args["focusFrameId"]
            _validate_frame_id(focus_frame)
            focus_id = args.get("focusPinId")
            if (action == "challenge_pin") != (focus_id is not None):
                raise ValueError("Only challenge_pin requires a focused annotation")
            if action == "challenge_pin":
                focused = [pin for pin in clean_ann if pin["id"] == focus_id]
                if len(focused) != 1 or focused[0]["frameId"] != focus_frame:
                    raise ValueError("challenge_pin focus must match one annotation on the focused frame")
            held = args["heldPinIds"]
            if (not isinstance(held, list) or len(held) > MAX_ANNOTATIONS or
                    not all(type(pin_id) is int and pin_id > 0 for pin_id in held) or len(set(held)) != len(held)):
                raise ValueError("heldPinIds must contain distinct positive annotation IDs")
            expected_held = [
                pin["id"] for pin in clean_ann if pin["id"] != focus_id and pin["status"] != "resolved"
                and (action.startswith("challenge_") or pin["status"] == "reviewing")
            ]
            if held != expected_held:
                raise ValueError("heldPinIds must match unresolved pins in the immutable review snapshot")
            history = args["historicalEvidence"]
            if history is not None:
                if (action != "challenge_pin" or not isinstance(history, dict) or
                        set(history) != {"packetId", "roundId", "frameId", "revision"} or
                        not isinstance(history["packetId"], str) or not FRAME_ID_RE.fullmatch(history["packetId"]) or
                        not isinstance(history["roundId"], str) or not ROUND_ID_RE.fullmatch(history["roundId"]) or
                        not isinstance(history["frameId"], str) or not FRAME_ID_RE.fullmatch(history["frameId"]) or
                        type(history["revision"]) is not int or history["revision"] < 1 or history["revision"] >= rev_num or
                        history["roundId"] != round_id or history["frameId"] != focus_frame):
                    raise ValueError("historicalEvidence must be a prior same-round frame reference only")
        if "focusPinId" in args:
            focus = args["focusPinId"]
            if update_latest or type(focus) is not int or focus < 1 or sum(pin["id"] == focus for pin in clean_ann) != 1:
                raise ValueError("focusPinId must identify exactly one annotation in a snapshot")
        if update_latest and (
            "revision" not in args or type(args.get("draftGeneration")) is not int or args["draftGeneration"] < 0
        ):
            raise ValueError("latest draft saves require revision and draftGeneration")

        with self._round_lock(round_id):
            generation = None
            verified_frame_ids = None
            diagram, draft = self._read_state(round_id) if (update_latest or metadata_present) else (None, None)
            if update_latest or metadata_present:
                if diagram is None:
                    raise ValueError(f"Unknown roundId: {round_id}")
            if update_latest:
                generation = _draft_generation(draft)
                if rev_num != diagram["revision"] or args["draftGeneration"] != generation:
                    raise DraftConflict(diagram["revision"], generation)
                generation += 1
            elif metadata_present and rev_num != diagram["revision"]:
                raise ValueError("Review packet revision must match the current hosted diagram")
            if metadata_present:
                verified_frame_ids = [frame["id"] for frame in diagram.get("frames", [])]
                frame_ids = set(verified_frame_ids)
                png_ids = {fid for fid, _ in frame_pngs_decoded}
                if png_ids != frame_ids:
                    raise ValueError("Review packet PNG frames must match the current hosted diagram")
                if args["focusFrameId"] not in frame_ids and args["action"] != "challenge_pin":
                    raise ValueError("Only a focused pin can reference a removed frame")
                if args["focusFrameId"] in frame_ids and args["historicalEvidence"] is not None:
                    raise ValueError("Historical frame reference is only valid when the focus frame was removed")
            return self._store_annotations(
                args, clean_ann, main_png_raw, frame_pngs_decoded, out_dir, rev_num, make_packet, generation,
                verified_frame_ids,
            )

    def _store_annotations(
        self, args: dict, annotations: list[dict], main_png_raw: bytes | None,
        frame_pngs: list[tuple[str, bytes]], out_dir: Path, revision: int,
        make_packet: bool, draft_generation: int | None, verified_frame_ids: list[str] | None = None,
    ) -> dict:
        round_id = out_dir.name
        packet_id = ""
        packet_dir = None
        staging_dir = None
        png_path = ""
        frame_png_paths: list[dict] = []
        if make_packet:
            packets_root = out_dir / "packets"
            if packets_root.is_symlink():
                raise ValueError("refusing symlink packets folder")
            self._ensure_private_dirs(out_dir, packets_root)
            raw_packet_id = args.get("packetId")
            if isinstance(raw_packet_id, str) and raw_packet_id:
                packet_id = raw_packet_id
                packet_dir = packets_root / packet_id
                if packet_dir.exists() or packet_dir.is_symlink():
                    raise ValueError(f"packetId already exists and is immutable: {packet_id}")
            else:
                for _ in range(8):
                    candidate = f"pkt-r{revision}-{secrets.token_hex(4)}"
                    cand_dir = packets_root / candidate
                    if not cand_dir.exists() and not cand_dir.is_symlink():
                        packet_id = candidate
                        packet_dir = cand_dir
                        break
                if packet_dir is None:
                    raise RuntimeError("could not allocate unique packetId")
            # Stage files inside a temporary sibling directory and rename once complete,
            # so a mid-write crash cannot leave a partial folder occupying an immutable packetId.
            staging_dir = packets_root / f".staging-{packet_id}-{secrets.token_hex(4)}"
            staging_dir.mkdir(mode=0o700, exist_ok=False)
            staging_dir.resolve().relative_to(self.base)

        try:
            if main_png_raw is not None:
                _atomic_write_bytes(self.base, staging_dir / "annotated.png", main_png_raw)
                png_path = str((packet_dir / "annotated.png").resolve())

            for fid, raw in frame_pngs:
                _atomic_write_bytes(self.base, staging_dir / f"frame-{fid}.png", raw)
                frame_png_paths.append({"frameId": fid, "path": str((packet_dir / f"frame-{fid}.png").resolve())})

            json_doc = {
                "roundId": round_id,
                "revision": revision,
                "packetId": packet_id,
                **({"focusPinId": args["focusPinId"]} if "focusPinId" in args else {}),
                **({
                    "action": args["action"], "route": args["route"], "focusFrameId": args["focusFrameId"],
                    "focusPinId": args.get("focusPinId"), "heldPinIds": args["heldPinIds"],
                    "historicalEvidence": args["historicalEvidence"],
                } if "action" in args else {}),
                **({"frameIds": verified_frame_ids} if verified_frame_ids is not None else {}),
                "title": str(args.get("title") or "")[:160],
                "annotations": annotations,
                "pngPath": png_path,
                "framePngPaths": frame_png_paths,
            }
            latest_path = out_dir / "annotations.json"
            if staging_dir is not None and packet_dir is not None:
                self._write_json(staging_dir / "packet.json", json_doc)
                if packet_dir.exists() or packet_dir.is_symlink():
                    raise ValueError(f"packetId already exists and is immutable: {packet_id}")
                os.rename(staging_dir, packet_dir)
                staging_dir = None
                output_path = packet_dir / "packet.json"
            else:
                output_path = latest_path
            # Immutable packet images are also the references in the latest JSON.
            # The single JSON replace commits the entire new draft generation.
            if draft_generation is not None:
                self._write_json(latest_path, {**json_doc, "draftGeneration": draft_generation})
        except BaseException:
            if staging_dir is not None and staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            raise

        # Keep the legacy convenience PNG after the draft commits. If this
        # copy fails, the committed draft still references the immutable PNG.
        if draft_generation is not None and main_png_raw is not None:
            _atomic_write_bytes(self.base, out_dir / "annotated.png", main_png_raw)

        return {
            "content": [{"type": "text", "text": f"Saved {len(annotations)} annotations for {round_id}."}],
            "structuredContent": {
                "ok": True,
                "roundId": round_id,
                "revision": revision,
                **({"draftGeneration": draft_generation} if draft_generation is not None else {}),
                "packetId": packet_id,
                "count": len(annotations),
                "pngPath": png_path,
                "framePngPaths": frame_png_paths,
                "jsonPath": str(output_path),
                "latestJsonPath": str(latest_path),
            },
        }

    def _handle_load_annotations(self, args: dict) -> dict:
        round_id = _validate_round_id(args.get("roundId"))
        if round_id == STANDBY_ROUND_ID:
            raise ValueError(f'roundId "{STANDBY_ROUND_ID}" is reserved for standby')
        with self._round_lock(round_id):
            diagram, draft = self._read_state(round_id)
        if diagram is None:
            raise ValueError(f"Unknown roundId: {round_id}")
        annotations = draft["annotations"] if draft is not None else []
        return {
            "content": [{"type": "text", "text": (
                f"Loaded {len(annotations)} annotations." if draft is not None else "No saved annotations."
            )}],
            "structuredContent": {
                **(draft or {}),
                "found": draft is not None,
                "annotations": annotations,
                "roundId": round_id,
                "revision": diagram["revision"],
                "draftGeneration": _draft_generation(draft),
            },
        }

    def tools(self) -> list[dict]:
        diagram_props = {
            "roundId": {"type": "string", "description": "Stable ID matching ^[a-z0-9][a-z0-9_-]{0,63}$."},
            "revision": {"type": "integer", "minimum": 1, "description": "Optional revision greater than the current round revision (auto-increments if omitted)."},
            "resolvePins": {"type": "array", "items": {"type": "integer", "minimum": 1}, "description": "Approved pin IDs from resolvePacketId. Other pins keep their status."},
            "resolvePacketId": {"type": "string", "description": "Required with resolvePins. Immutable packet from the current hosted round and revision whose pin must match the current draft."},
            "title": {"type": "string", "description": "Short diagram title."},
            "description": {"type": "string", "description": "One-sentence takeaway caption."},
            "goal": {"type": "string", "description": "What we are trying to do (shown in the top brief strip)."},
            "outcome": {"type": "string", "description": "What this diagram should achieve / help decide."},
            "svg": {"type": "string", "description": "Single self-contained <svg> markup (use explicit hex colors and data-label/id on nodes for best pin snapping)."},
            "sourceRefs": {
                "type": "array",
                "description": "Optional author-provided source excerpts for nodes in a single SVG. The app never fetches the source path.",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "nodeId": {"type": "string"},
                        "path": {"type": "string"},
                        "startLine": {"type": "integer", "minimum": 1},
                        "endLine": {"type": "integer", "minimum": 1},
                        "href": {"type": "string", "description": "Optional HTTPS link to the exact source. Local files use the displayed path and line range instead."},
                        "excerpt": {"type": "string"},
                        "relevance": {"type": "string"},
                    },
                    "required": ["id", "label", "nodeId", "path", "startLine", "endLine", "excerpt", "relevance"],
                    "additionalProperties": False,
                },
            },
            "sourceRefsWarnings": {"type": "array", "items": {"type": "string", "maxLength": 180}, "maxItems": 24,
                                    "description": "Preserved source-reference warnings from a prior frame export."},
            "sourceRefsWarning": {"type": "boolean", "description": "Legacy warning marker retained for prior exports."},
            "frames": {
                "type": "array",
                "description": "Optional 1..8 storyboard frames ({id, label, caption, story:{what,why,consequence,dissent}, sourceRefs, svg}). sourceRefs are author-provided excerpts linked to node IDs, with a source path, exact line range and a node-specific relevance explanation. They are not fetched.",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "caption": {"type": "string"},
                        "story": {
                            "type": "object",
                            "properties": {
                                "what": {"type": "string"},
                                "why": {"type": "string"},
                                "consequence": {"type": "string"},
                                "dissent": {"type": "string"},
                            },
                        },
                        "svg": {"type": "string"},
                        "sourceRefs": {
                            "type": "array",
                            "description": "Optional author-provided source excerpts for visible node context. The app never fetches the source path.",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "label": {"type": "string"},
                                    "nodeId": {"type": "string"},
                                    "path": {"type": "string"},
                                    "startLine": {"type": "integer", "minimum": 1},
                                    "endLine": {"type": "integer", "minimum": 1},
                                    "href": {"type": "string", "description": "Optional HTTPS link to the exact source. Local files use the displayed path and line range instead."},
                                    "excerpt": {"type": "string"},
                                    "relevance": {"type": "string"},
                                },
                                "required": ["id", "label", "nodeId", "path", "startLine", "endLine", "excerpt", "relevance"],
                                "additionalProperties": False,
                            },
                        },
                        "sourceRefsWarnings": {"type": "array", "items": {"type": "string", "maxLength": 180}, "maxItems": 24},
                        "sourceRefsWarning": {"type": "boolean"},
                    },
                    "required": ["id", "svg"],
                },
            },
        }
        return [
            {
                "name": "present_diagram",
                "description": "Render an interactive, click-to-annotate SVG diagram (or multi-frame storyboard) inline in the conversation.",
                "inputSchema": {"type": "object", "properties": diagram_props, "additionalProperties": False},
                "_meta": {"ui": {"resourceUri": RESOURCE_URI}},
            },
            {
                "name": "open_diagram_pane",
                "description": "Open an interactive SVG diagram or multi-frame storyboard in the side pane (aux_pane) with Finish & Send back to the conversation. Empty {} opens standby; pass {\"roundId\": \"<id>\"} alone to reopen an existing round.",
                "inputSchema": {"type": "object", "properties": diagram_props, "additionalProperties": False},
                "_meta": {
                    "ui": {"resourceUri": RESOURCE_URI},
                    "com.google.antigravity/ui": {
                        "entrypoints": [
                            {
                                "type": "aux_pane",
                                "title": "Diagram Annotator",
                                "hideFloatingComposer": True,
                            }
                        ]
                    },
                },
            },
            {
                "name": "save_annotations",
                "description": "App-only: save pin annotations JSON and optional 2x annotated PNG(s) atomically to disk.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "roundId": {"type": "string"},
                        "revision": {"type": "integer", "minimum": 1, "description": "Mounted diagram revision. Required when updating the draft."},
                        "draftGeneration": {"type": "integer", "minimum": 0, "description": "Last loaded or acknowledged draft generation. Required when updating the draft."},
                        "updateLatest": {"type": "boolean", "description": "Set false for an immutable snapshot, or true to update the draft with matching revision and draftGeneration. Defaults to true for annotation-only saves without a packetId."},
                        "packetId": {"type": "string", "description": "Optional immutable snapshot ID."},
                        "focusPinId": {"type": "integer", "minimum": 1, "description": "Optional challenged pin ID for an immutable snapshot."},
                        "action": {"type": "string", "enum": ["export", "feedback", "challenge_pin", "challenge_diagram"]},
                        "route": {"type": ["string", "null"], "enum": ["forked", "independent", None]},
                        "focusFrameId": {"type": "string"},
                        "heldPinIds": {"type": "array", "items": {"type": "integer", "minimum": 1}},
                        "historicalEvidence": {"type": ["object", "null"]},
                        "title": {"type": "string"},
                        "annotations": {"type": "array"},
                        "pngDataUrl": {"type": "string"},
                        "framePngs": {"type": "array"},
                    },
                    "required": ["roundId", "annotations"],
                    "additionalProperties": False,
                },
                "_meta": {"ui": {"visibility": ["app"]}},
            },
            {
                "name": "load_annotations",
                "description": "App-only: load previously saved annotations for a roundId.",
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
        if not isinstance(msg, dict) or "id" not in msg or msg["id"] is None:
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
                        "serverInfo": {"name": "diagram-annotator", "version": self.server_version},
                    },
                }
            if method == "ping":
                return {"jsonrpc": "2.0", "id": req_id, "result": {}}
            if method == "resources/list":
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "resources": [{
                            "uri": RESOURCE_URI,
                            "name": "Diagram Annotator UI",
                            "mimeType": RESOURCE_MIME,
                            "_meta": RESOURCE_META,
                        }]
                    },
                }
            if method == "resources/templates/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"resourceTemplates": []}}
            if method == "resources/read":
                if params.get("uri") != RESOURCE_URI:
                    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32002, "message": f"Resource not found: {params.get('uri')}"}}
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"contents": [{"uri": RESOURCE_URI, "mimeType": RESOURCE_MIME, "text": self.app_html, "_meta": RESOURCE_META}]},
                }
            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self.tools()}}
            if method == "tools/call":
                name = params.get("name")
                args = params.get("arguments") or {}
                if not isinstance(args, dict):
                    return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": "Arguments must be an object."}]}}
                if name == "present_diagram":
                    res = self._handle_present(args, allow_empty=False)
                elif name == "open_diagram_pane":
                    res = self._handle_present(args, allow_empty=True)
                elif name == "save_annotations":
                    res = self._handle_save_annotations(args)
                elif name == "load_annotations":
                    res = self._handle_load_annotations(args)
                else:
                    res = {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}
                return {"jsonrpc": "2.0", "id": req_id, "result": res}
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        except DraftConflict as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": {
                "isError": True,
                "content": [{"type": "text", "text": str(exc)}],
                "structuredContent": exc.state,
            }}
        except (ValueError, OSError, KeyError, TypeError) as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]}}
        except Exception as exc:
            sys.stderr.write(f"[diagram-annotator-mcp] internal error in {method}: {exc}\n")
            sys.stderr.flush()
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": str(exc)}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    default_data_dir = Path.home() / ".gemini" / "antigravity" / "plugin_data" / "skill-craft"
    parser.add_argument("--data-dir", type=str, default="")
    args = parser.parse_args()
    raw = args.data_dir.strip()
    data_dir = default_data_dir if (not raw or raw == "${PLUGIN_DATA}") else Path(raw)
    server = DiagramAnnotatorServer(data_dir)
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            msg = json.loads(text)
        except ValueError as exc:
            sys.stderr.write(f"[diagram-annotator-mcp] invalid JSON: {exc}\n")
            sys.stderr.flush()
            continue
        resp = server.dispatch(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
