#!/usr/bin/env python3
"""Create a Codex Visualize inspection fragment from a passive SVG or storyboard."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
import re
import sys
import uuid
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from validate_codex_feedback import BOUND_INTRO, MAX_BYTES, MAX_CASE, MAX_CLAUSE, SOURCE_REVISION, read_limited, valid_text

SVG_NS = "http://www.w3.org/2000/svg"
SVG_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,95}")
ROUND_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
FRAME_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TAGS = set("""
    svg g path rect circle ellipse line polyline polygon text tspan title desc defs
    linearGradient radialGradient stop marker clipPath
""".split())
PAINT = {"fill", "stroke", "stop-color", "color"}
REFERENCES = {"clip-path", "marker-start", "marker-mid", "marker-end"}
ARIA_IDREFS = {"aria-labelledby", "aria-describedby"}
ATTRIBUTES = PAINT | REFERENCES | ARIA_IDREFS | set("""
    id viewBox preserveAspectRatio role aria-label aria-hidden data-label data-why
    data-consequence data-dissent x y x1 y1 x2 y2 cx cy r rx ry fx fy fr dx dy
    width height d points transform vector-effect fill-opacity fill-rule
    stroke-width stroke-opacity stroke-dasharray stroke-dashoffset stroke-linecap
    stroke-linejoin stroke-miterlimit opacity paint-order font-family font-size
    font-style font-weight text-anchor dominant-baseline alignment-baseline
    letter-spacing offset stop-opacity gradientUnits gradientTransform
    spreadMethod markerWidth markerHeight refX refY orient markerUnits clipPathUnits
""".split())
PAINT_VALUE = re.compile(
    r"[A-Za-z]+|#[a-fA-F0-9]{3,8}|(?:rgb|hsl)a?\([0-9.,% /+-]+\)"
    r"|var\(--(?:foreground|background|card|card-foreground|primary|primary-foreground"
    r"|muted|muted-foreground|accent|accent-foreground|border|ring|viz-series-[1-6])\)"
)
LOCAL_URL = re.compile(r"url\(\s*(['\"]?)#([^\s'\")]+)\1\s*\)")
TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "codex-review.html"
STORY_FIELDS = ("what", "why", "consequence", "dissent")
SOURCE_FIELDS = ("id", "label", "nodeId", "path", "startLine", "endLine", "excerpt", "relevance")
MAX_SOURCE_REFS = 24


def _plain_text(record: dict, key: str, default: str = "") -> str:
    value = record.get(key, default)
    if not isinstance(value, str):
        raise ValueError(f"{key} must be plain text")
    return value


def _svg(markup: str, prefix: str) -> str:
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", markup, re.I):
        raise ValueError("SVG document types and entity declarations are unsupported")
    root = ET.fromstring(markup)
    elements = list(root.iter())
    if len(elements) > 6_000:
        raise ValueError("SVG has too many elements")
    ids: dict[str, str] = {}
    for element in elements:
        tag = element.tag.removeprefix(f"{{{SVG_NS}}}")
        if tag not in TAGS or (tag == "svg") != (element is root):
            raise ValueError(f"unsupported SVG element {element.tag!r}")
        element.tag = tag
        for name in element.attrib:
            if name not in ATTRIBUTES:
                raise ValueError(f"unsupported SVG attribute {name!r}")
        original = element.get("id")
        if original is not None:
            if not SVG_ID.fullmatch(original) or original in ids:
                raise ValueError(f"invalid or duplicate SVG ID {original!r}")
            ids[original] = f"{prefix}-{len(ids)}"
            element.set("id", ids[original])
        if "data-label" in element.attrib:
            if original is None or not element.attrib["data-label"].strip():
                raise ValueError("a selectable element needs an ID and a nonempty data-label")
            element.set("data-target-id", original)

    try:
        box = [float(part) for part in re.split(r"[\s,]+", root.get("viewBox", "").strip())]
    except ValueError:
        box = []
    if len(box) != 4 or not all(map(math.isfinite, box)) or min(box[2:]) <= 0:
        raise ValueError("SVG needs a finite viewBox with positive width and height")
    for element in elements:
        for name in PAINT | REFERENCES | ARIA_IDREFS:
            if name not in element.attrib:
                continue
            value = element.attrib[name].strip()
            if name in ARIA_IDREFS:
                source_ids = value.split()
                if not source_ids or any(ref not in ids for ref in source_ids):
                    raise ValueError(f"{name} must refer to IDs in the same SVG frame")
                element.set(name, " ".join(ids[ref] for ref in source_ids))
            elif match := LOCAL_URL.fullmatch(value):
                ref = match[2]
                if ref not in ids:
                    raise ValueError(f"{name} refers to an unknown SVG ID {ref!r}")
                element.set(name, f"url(#{ids[ref]})")
            elif value != "none" and (name in REFERENCES or not PAINT_VALUE.fullmatch(value)):
                raise ValueError(f"{name} requires a passive paint or an in-frame SVG reference")

    root.set("xmlns", SVG_NS)
    root.attrib.pop("width", None)
    root.attrib.pop("height", None)
    return ET.tostring(root, encoding="unicode")


def _source_refs(frame: dict, frame_id: str, source_ids: set[str]) -> tuple[str, list[str]]:
    refs = frame.get("sourceRefs")
    warnings: list[str] = []
    if refs is None:
        refs = []
    elif not isinstance(refs, list):
        warnings.append("sourceRefs:invalid-list")
        refs = []
    prior_warnings = frame.get("sourceRefsWarnings", [])
    warning_pattern = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}:[a-z-]{1,64}")
    if isinstance(prior_warnings, list):
        for warning in prior_warnings[:24]:
            if isinstance(warning, str) and warning_pattern.fullmatch(warning):
                warnings.append(warning[:180])
            else:
                warnings.append("sourceRefs:invalid-warning")
    elif "sourceRefsWarnings" in frame:
        warnings.append("sourceRefs:invalid-warning")
    if frame.get("sourceRefsWarning") is True and not warnings:
        warnings.append("unresolved-source-refs:preserved")
    if len(refs) > 24:
        warnings.append("sourceRefs:too-many")

    counts: dict[str, int] = {}
    for item in refs:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            counts[item["id"]] = counts.get(item["id"], 0) + 1

    templates = []
    seen: set[str] = set()
    for index, item in enumerate(refs[:24]):
        if not isinstance(item, dict):
            warnings.append(f"entry-{index + 1}:invalid-entry")
            continue
        ref_id = item.get("id")
        node_id = item.get("nodeId")
        label = item.get("label")
        path = item.get("path")
        excerpt = item.get("excerpt")
        relevance = item.get("relevance")
        start, end, href = item.get("startLine"), item.get("endLine"), item.get("href")

        valid_path = isinstance(path, str) and 1 <= len(path.strip()) <= 500
        if valid_path:
            clean_path = path.strip()
            valid_path = (
                not clean_path.startswith("/")
                and not re.match(r"^[A-Za-z]:[\\/]", clean_path)
                and all(part and part not in {".", ".."} for part in re.split(r"[/\\]", clean_path))
            )
        valid = (
            isinstance(ref_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", ref_id)
            and counts.get(ref_id, 0) == 1
            and isinstance(node_id, str) and node_id in source_ids
            and isinstance(label, str) and 1 <= len(label.strip()) <= 120
            and valid_path
            and type(start) is int and type(end) is int and 1 <= start <= end <= 10_000_000
            and isinstance(excerpt, str) and 1 <= len(excerpt.strip()) <= 1200
            and isinstance(relevance, str) and 1 <= len(relevance.strip()) <= 600
        )
        clean_href = None
        if href is not None:
            if not isinstance(href, str) or len(href) > 2048:
                valid = False
            else:
                clean_href = href.strip()
                try:
                    parts = urllib.parse.urlsplit(clean_href)
                    valid = valid and parts.scheme == "https" and bool(parts.hostname) and not parts.username and not parts.password
                except ValueError:
                    valid = False

        if not valid:
            safe_id = ref_id if isinstance(ref_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", ref_id) else f"entry-{index + 1}"
            reason = (
                "duplicate-id" if isinstance(ref_id, str) and counts.get(ref_id, 0) > 1 else
                "missing-node" if isinstance(node_id, str) and node_id not in source_ids else
                "invalid-path" if not isinstance(path, str) or path.strip().startswith("/") or re.match(r"^[A-Za-z]:[\\/]", str(path)) else
                "invalid-link" if href is not None else "invalid-fields"
            )
            warnings.append(f"{safe_id}:{reason}")
            continue

        if ref_id in seen:
            warnings.append(f"{ref_id}:duplicate-id")
            continue
        seen.add(ref_id)
        values = {
            "id": ref_id, "label": label.strip(), "nodeId": node_id, "path": clean_path,
            "startLine": start, "endLine": end, "excerpt": excerpt.strip(), "relevance": relevance.strip(),
        }
        attrs = " ".join(
            f'data-{re.sub(r"([A-Z])", lambda match: "-" + match[1].lower(), key)}="{html.escape(str(value), quote=True)}"'
            for key, value in values.items()
        )
        if clean_href is not None:
            attrs += f' data-href="{html.escape(clean_href, quote=True)}"'
        templates.append(f"<template {attrs}></template>")
    return "".join(templates), list(dict.fromkeys(warnings))[:24]

def _prompt_targets(frame: dict, selectable: dict[str, str]) -> dict[str, dict]:
    targets = frame.get("promptTargets", [])
    if not isinstance(targets, list) or len(targets) > 24:
        raise ValueError("promptTargets must have at most 24 entries per frame")
    result = {}
    for target in targets:
        if not isinstance(target, dict) or target.keys() != {"targetId", "original", "acceptanceCase"}:
            raise ValueError("prompt target needs targetId, original, and acceptanceCase")
        target_id = target["targetId"]
        if not isinstance(target_id, str) or target_id not in selectable or target_id in result:
            raise ValueError("prompt target must refer to a unique selectable SVG ID")
        if not valid_text(target["original"], MAX_CLAUSE) or not valid_text(target["acceptanceCase"], MAX_CASE):
            raise ValueError("invalid original clause or acceptance case")
        result[target_id] = {"original": target["original"], "acceptanceCase": target["acceptanceCase"]}
    return result


def render(source: Path, thread_id: str | None = None) -> tuple[str, bool, dict | None]:
    raw = read_limited(source)
    content = raw.decode("utf-8-sig")
    if source.suffix.lower() == ".svg":
        round_id = re.sub(r"[^a-z0-9]+", "-", source.stem.lower()).strip("-")[:64] or "diagram"
        document = {"roundId": round_id, "revision": 1, "frames": [{"id": "main", "svg": content}]}
    elif source.suffix.lower() == ".json":
        document = json.loads(content)
    else:
        raise ValueError("supply a .svg or .json storyboard file")
    if not isinstance(document, dict):
        raise ValueError("storyboard must be an object")
    frames = document.get("frames")
    round_id = document.get("roundId")
    revision = document.get("revision")
    if not isinstance(round_id, str) or not ROUND_ID.fullmatch(round_id):
        raise ValueError("storyboard needs a valid roundId")
    if type(revision) is not int or not 1 <= revision <= 2**53 - 1:
        raise ValueError("storyboard revision must be a positive safe integer")
    if not isinstance(frames, list) or not 1 <= len(frames) <= 8:
        raise ValueError("storyboard needs 1–8 frames")

    title = _plain_text(document, "title", round_id)
    goal = _plain_text(document, "goal")
    outcome = _plain_text(document, "outcome")
    rich = bool(goal or outcome)
    root = f"svg-review-{uuid.uuid4().hex}"
    binding = None
    if thread_id is not None:
        source_revision = document.get("sourceRevision")
        if not isinstance(source_revision, str) or not SOURCE_REVISION.fullmatch(source_revision):
            raise ValueError("bound review requires an immutable sourceRevision")
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", thread_id):
            raise ValueError("invalid current thread ID")
        binding = {
            "kind": "codex-storyboard-binding-v1", "threadId": thread_id, "reviewId": uuid.uuid4().hex,
            "roundId": round_id, "revision": revision, "sourceRevision": source_revision,
            "storyboardDigest": hashlib.sha256(raw).hexdigest(), "targets": [],
        }
    frame_ids = set()
    templates = []
    for number, frame in enumerate(frames):
        if not isinstance(frame, dict):
            raise ValueError("each frame must be an object")
        frame_id = frame.get("id")
        if not isinstance(frame_id, str) or not FRAME_ID.fullmatch(frame_id) or frame_id in frame_ids:
            raise ValueError("each frame needs a unique, valid ID")
        label = _plain_text(frame, "label", frame_id)
        caption = _plain_text(frame, "caption")
        if not label.strip():
            raise ValueError(f"frame {frame_id} needs a nonempty label")
        story = frame.get("story", {})
        if not isinstance(story, dict):
            raise ValueError(f"frame {frame_id} story must be an object")
        narrative = {field: _plain_text(story, field) for field in STORY_FIELDS}
        rich |= any(narrative.values())
        story_attrs = " ".join(f'data-{key}="{html.escape(value)}"' for key, value in narrative.items())
        markup = frame.get("svg")
        if not isinstance(markup, str):
            raise ValueError(f"frame {frame_id} needs inline SVG markup")
        try:
            diagram = _svg(markup, f"{root}-{number}")
            original_svg = ET.fromstring(markup)
            source_ids = {element.get("id") for element in original_svg.iter() if element.get("id")}
            source_refs, source_warnings = _source_refs(frame, frame_id, source_ids)
            selectable = {
                element.attrib["id"]: element.attrib["data-label"]
                for element in original_svg.iter() if "data-label" in element.attrib
            }
            prompt_targets = _prompt_targets(frame, selectable)
            if prompt_targets and binding is None:
                raise ValueError("prompt targets require a bound review")
            if binding is not None:
                if "\r" in label or "\x00" in label:
                    raise ValueError("invalid frame label for bound review")
                binding["targets"].extend(
                    {"frameId": frame_id, "frameLabel": label, "targetId": target_id, "targetLabel": target_label,
                     **prompt_targets.get(target_id, {})}
                    for target_id, target_label in selectable.items()
                )
        except (ValueError, ET.ParseError, RecursionError) as exc:
            raise ValueError(f"frame {frame_id}: {exc}") from exc
        frame_ids.add(frame_id)
        templates.append(
            f'<template data-frame="{frame_id}" data-label="{html.escape(label)}" '
            f'data-caption="{html.escape(caption)}" {story_attrs}'
            f'data-invalid-sources="{str(bool(source_warnings)).lower()}">{diagram}{source_refs}'
            + "".join(f'<template data-source-warning>{html.escape(warning)}</template>' for warning in source_warnings)
            + (f'<template data-prompt-targets>{html.escape(json.dumps(prompt_targets))}</template>' if prompt_targets else "")
            + "</template>"
        )
    if binding is not None:
        rich = True
    values = {
        "REVIEW_ID": binding["reviewId"] if binding else "",
        "SOURCE_REVISION": binding["sourceRevision"] if binding else "",
        "BOUND_INTRO": json.dumps(BOUND_INTRO),
        "ROOT": root, "ROUND": round_id, "REVISION": str(revision), "FRAMES": "\n".join(templates),
        "RICH": "true" if rich else "false", "TITLE": html.escape(title),
        "GOAL": html.escape(goal), "OUTCOME": html.escape(outcome),
    }
    fragment = re.sub(r"@(ROOT|ROUND|REVISION|FRAMES|RICH|TITLE|GOAL|OUTCOME|REVIEW_ID|SOURCE_REVISION|BOUND_INTRO)@", lambda match: values[match[1]],
                      TEMPLATE.read_text(encoding="utf-8"))
    if len(fragment.encode("utf-8")) > MAX_BYTES:
        raise ValueError("rendered fragment exceeds the size limit")
    return fragment, rich, binding


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--thread-dir", type=Path, required=True)
    parser.add_argument("--name", required=True, help="lowercase hyphenated filename without .html")
    parser.add_argument("--thread-id", help="trusted current host conversation ID for bound review")
    parser.add_argument("--binding-out", type=Path, help="new absolute private path outside the visualization directory")
    args = parser.parse_args()
    if not args.thread_dir.is_absolute() or not SLUG.fullmatch(args.name):
        parser.error("use an absolute thread directory and a lowercase hyphenated filename")
    try:
        directory = args.thread_dir.resolve(strict=True)
        output = directory / f"{args.name}.html"
        if (args.thread_id is None) != (args.binding_out is None):
            raise ValueError("supply --thread-id and --binding-out together")
        binding_path = args.binding_out
        if binding_path is not None:
            if not binding_path.is_absolute() or binding_path.resolve().is_relative_to(directory):
                raise ValueError("binding path must be absolute and outside the visualization directory")
        fragment, rich, binding = render(args.source, args.thread_id)
        if binding_path is not None:
            # Bound expansion as well as the on-disk size. Labels repeat per target.
            encoded = bytearray()
            for part in json.JSONEncoder(ensure_ascii=False).iterencode(binding):
                encoded.extend(part.encode("utf-8"))
                if len(encoded) > MAX_BYTES:
                    raise ValueError("review binding too large, split the storyboard into smaller reviews")
            descriptor = os.open(binding_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(encoded)
                with output.open("x", encoding="utf-8") as stream:
                    stream.write(fragment)
            except OSError:
                binding_path.unlink()
                raise
        else:
            with output.open("x", encoding="utf-8") as stream:
                stream.write(fragment)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f"Cannot render SVG review: {exc}\n")
    reference = {"path": str(output)}
    if rich:
        reference["mode"] = "wide"
    print("visualize" + json.dumps(reference) + "")


if __name__ == "__main__":
    main()
