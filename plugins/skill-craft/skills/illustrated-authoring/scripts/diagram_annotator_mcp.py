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
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import sys
import tempfile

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


def _atomic_write_bytes(base: Path, target: Path, raw: bytes) -> None:
    if target.is_symlink():
        raise ValueError(f"refusing symlink target: {target.name}")
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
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
    if not target.exists():
        return None
    if not target.is_file():
        raise ValueError("refusing non-regular file")
    target.resolve().relative_to(base)
    return json.loads(target.read_text(encoding="utf-8"))


MAX_COORD_ABS = 1_000_000.0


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


def frame_pngs_req(args: dict) -> bool:
    fp = args.get("framePngs")
    return isinstance(fp, list) and len(fp) > 0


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


class DiagramAnnotatorServer:
    def __init__(self, data_dir: Path, server_version: str = "0.3.0"):
        if data_dir.is_symlink():
            raise ValueError(f"data dir must not be a symlink: {data_dir}")
        self.base = data_dir.resolve()
        self.rounds_dir = self.base / "diagram-annotator" / "rounds"
        self.ann_dir = self.base / "diagram-annotator" / "annotations"
        self.server_version = server_version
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

    def _handle_present(self, args: dict, *, allow_empty: bool) -> dict:
        if not args and allow_empty:
            # Reopen latest saved round if one exists; else standby.
            if self.rounds_dir.is_dir():
                files = sorted(
                    (p for p in self.rounds_dir.glob("*.json") if not p.is_symlink()),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                if files:
                    saved = _safe_read_json(self.base, files[0])
                    if isinstance(saved, dict):
                        return {
                            "content": [{"type": "text", "text": f"Reopened diagram round `{saved.get('roundId', files[0].stem)}`."}],
                            "structuredContent": saved,
                        }
            return {
                "content": [{"type": "text", "text": "Diagram Annotator standby pane opened. Call `present_diagram` or `open_diagram_pane` with `svg` or `frames`."}],
                "structuredContent": {"roundId": STANDBY_ROUND_ID, "title": "Diagram Annotator (Standby)", "description": "", "frames": []},
            }

        raw_id = args.get("roundId")
        if raw_id is None and allow_empty:
            round_id = STANDBY_ROUND_ID
        elif raw_id is None:
            raise ValueError("roundId is required")
        else:
            round_id = _validate_round_id(raw_id)

        # Reopen existing round by roundId alone.
        if "svg" not in args and "frames" not in args:
            existing = _safe_read_json(self.base, self._round_file(round_id))
            if not existing:
                raise ValueError(f"Unknown roundId: {round_id}")
            return {
                "content": [{"type": "text", "text": f"Reopened diagram round `{round_id}`."}],
                "structuredContent": existing,
            }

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
                frames_out.append({
                    "id": fid,
                    "label": str(item.get("label") or fid).strip()[:80],
                    "caption": str(item.get("caption") or "").strip()[:240],
                    "story": story,
                    "svg": svg,
                })
        else:
            svg = args.get("svg")
            if not isinstance(svg, str) or "<svg" not in svg.lower():
                raise ValueError("svg must be a string containing <svg>")
            if len(svg.encode("utf-8")) > MAX_SVG_BYTES:
                raise ValueError(f"svg exceeds {MAX_SVG_BYTES} bytes")
            frames_out.append({
                "id": "main",
                "label": title[:40] or "Main",
                "caption": description[:240],
                "svg": svg,
            })

        prev = _safe_read_json(self.base, self._round_file(round_id))
        prev_rev = int(prev.get("revision", 0)) if isinstance(prev, dict) else 0
        req_rev = args.get("revision")
        revision = int(req_rev) if isinstance(req_rev, int) and req_rev >= 1 else (prev_rev + 1)

        resolve_pins = args.get("resolvePins")
        if resolve_pins is not None:
            if not isinstance(resolve_pins, list) or not all(isinstance(x, int) for x in resolve_pins):
                raise ValueError("resolvePins must be a list of integer pin IDs")
            ann_path = self._ann_round_dir(round_id) / "annotations.json"
            ann_doc = _safe_read_json(self.base, ann_path)
            if isinstance(ann_doc, dict) and isinstance(ann_doc.get("annotations"), list):
                resolve_set = set(resolve_pins)
                for item in ann_doc["annotations"]:
                    if isinstance(item, dict) and int(item.get("id", -1)) in resolve_set:
                        item["status"] = "resolved"
                _atomic_write_bytes(
                    self.base,
                    ann_path,
                    json.dumps(ann_doc, indent=2, ensure_ascii=False).encode("utf-8"),
                )

        payload = {
            "roundId": round_id,
            "revision": revision,
            "title": title,
            "description": description,
            "goal": goal,
            "outcome": outcome,
            "frames": frames_out,
        }
        _atomic_write_bytes(
            self.base,
            self._round_file(round_id),
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        )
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
        annotations = args.get("annotations")
        if not isinstance(annotations, list) or len(annotations) > MAX_ANNOTATIONS:
            raise ValueError(f"annotations must be a list of 0..{MAX_ANNOTATIONS} items")

        clean_ann: list[dict] = []
        for idx, item in enumerate(annotations, 1):
            if not isinstance(item, dict):
                raise ValueError("each annotation must be an object")
            status = str(item.get("status") or "open")
            if status not in ("open", "reviewing", "resolved"):
                status = "open"
            kind = str(item.get("kind") or "pin")
            if kind not in ("pin", "region", "arrow", "ink"):
                kind = "pin"
            rec: dict = {
                "id": int(item.get("id", idx)),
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
            if item.get("origX") is not None and item.get("origY") is not None:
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
            clean_ann.append(rec)

        out_dir = self._ann_round_dir(round_id)
        png_path = ""
        frame_png_paths: list[dict] = []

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

        revision = args.get("revision")
        rev_num = int(revision) if isinstance(revision, int) and revision >= 1 else 1
        raw_packet_id = args.get("packetId")
        packet_id = ""
        packet_dir = None
        if main_png_raw is not None or frame_pngs_decoded:
            packets_root = out_dir / "packets"
            packets_root.mkdir(mode=0o700, parents=True, exist_ok=True)
            if isinstance(raw_packet_id, str) and raw_packet_id:
                if not FRAME_ID_RE.fullmatch(raw_packet_id):
                    raise ValueError("packetId must match ^[a-z0-9][a-z0-9_-]{0,47}$")
                packet_id = raw_packet_id
                packet_dir = packets_root / packet_id
                try:
                    packet_dir.mkdir(mode=0o700, exist_ok=False)
                except FileExistsError:
                    raise ValueError(f"packetId already exists and is immutable: {packet_id}") from None
            else:
                for _ in range(8):
                    candidate = f"pkt-r{rev_num}-{secrets.token_hex(4)}"
                    cand_dir = packets_root / candidate
                    try:
                        cand_dir.mkdir(mode=0o700, exist_ok=False)
                        packet_id = candidate
                        packet_dir = cand_dir
                        break
                    except FileExistsError:
                        continue
                if packet_dir is None:
                    raise RuntimeError("could not allocate unique packetId")
            packet_dir.resolve().relative_to(self.base)

        try:
            if main_png_raw is not None:
                pkt_png = packet_dir / "annotated.png"
                _atomic_write_bytes(self.base, pkt_png, main_png_raw)
                png_path = str(pkt_png.resolve())

            for fid, raw in frame_pngs_decoded:
                p = packet_dir / f"frame-{fid}.png"
                _atomic_write_bytes(self.base, p, raw)
                frame_png_paths.append({"frameId": fid, "path": str(p.resolve())})

            json_doc = {
                "roundId": round_id,
                "revision": rev_num,
                "packetId": packet_id,
                "title": str(args.get("title") or "")[:160],
                "annotations": clean_ann,
                "pngPath": png_path,
                "framePngPaths": frame_png_paths,
            }
            if packet_dir is not None:
                pkt_json = packet_dir / "packet.json"
                _atomic_write_bytes(
                    self.base,
                    pkt_json,
                    json.dumps(json_doc, indent=2, ensure_ascii=False).encode("utf-8"),
                )
                json_path_out = str(pkt_json.resolve())
            else:
                json_path_out = str((out_dir / "annotations.json").resolve())
        except BaseException:
            if packet_dir is not None and packet_dir.exists():
                shutil.rmtree(packet_dir, ignore_errors=True)
            raise

        # Update latest convenience copies only when requested (draft saves or explicit updateLatest=True),
        # so immutable challenge/snapshot exports never clobber concurrent draft edits.
        update_latest = bool(args.get("updateLatest", packet_dir is None))
        json_path = out_dir / "annotations.json"
        if update_latest:
            if main_png_raw is not None:
                _atomic_write_bytes(self.base, out_dir / "annotated.png", main_png_raw)
            _atomic_write_bytes(
                self.base,
                json_path,
                json.dumps(json_doc, indent=2, ensure_ascii=False).encode("utf-8"),
            )
        return {
            "content": [{"type": "text", "text": f"Saved {len(clean_ann)} annotations for {round_id}."}],
            "structuredContent": {
                "ok": True,
                "roundId": round_id,
                "packetId": packet_id,
                "count": len(clean_ann),
                "pngPath": png_path,
                "framePngPaths": frame_png_paths,
                "jsonPath": json_path_out,
                "latestJsonPath": str(json_path.resolve()),
            },
        }

    def _handle_load_annotations(self, args: dict) -> dict:
        round_id = _validate_round_id(args.get("roundId"))
        doc = _safe_read_json(self.base, self._ann_round_dir(round_id) / "annotations.json")
        if not doc:
            return {"content": [{"type": "text", "text": "No saved annotations."}], "structuredContent": {"found": False, "annotations": []}}
        return {"content": [{"type": "text", "text": f"Loaded {len(doc.get('annotations', []))} annotations."}], "structuredContent": {"found": True, **doc}}

    def tools(self) -> list[dict]:
        diagram_props = {
            "roundId": {"type": "string", "description": "Stable ID matching ^[a-z0-9][a-z0-9_-]{0,63}$."},
            "revision": {"type": "integer", "description": "Optional revision number (auto-increments per roundId if omitted)."},
            "resolvePins": {"type": "array", "items": {"type": "integer"}, "description": "Optional pin IDs to mark resolved while keeping all other open pins intact."},
            "title": {"type": "string", "description": "Short diagram title."},
            "description": {"type": "string", "description": "One-sentence takeaway caption."},
            "goal": {"type": "string", "description": "What we are trying to do (shown in the top brief strip)."},
            "outcome": {"type": "string", "description": "What this diagram should achieve / help decide."},
            "svg": {"type": "string", "description": "Single self-contained <svg> markup (use explicit hex colors and data-label/id on nodes for best pin snapping)."},
            "frames": {
                "type": "array",
                "description": "Optional 1..8 storyboard frames ({id, label, caption, story:{what,why,consequence,dissent}, svg}) for multi-step/stateful flows.",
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
                "description": "Open an interactive SVG diagram or multi-frame storyboard in the side pane (aux_pane) with Finish & Send back to the conversation.",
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
                        "revision": {"type": "integer"},
                        "packetId": {"type": "string", "description": "Optional immutable snapshot ID."},
                        "updateLatest": {"type": "boolean", "description": "Whether to update latest annotations.json/annotated.png convenience copies (defaults to false for immutable packet snapshots, true for draft saves)."},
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
        except (ValueError, OSError, KeyError, TypeError) as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]}}
        except Exception as exc:
            sys.stderr.write(f"[diagram-annotator-mcp] internal error in {method}: {exc}\n")
            sys.stderr.flush()
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": str(exc)}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    default_data_dir = Path.home() / ".gemini" / "antigravity" / "plugin_data" / "diagram-annotator"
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
