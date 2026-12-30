#!/usr/bin/env python3
"""Validate proposals from the current Codex owner conversation against its active local review."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

MAX_BYTES = 900_000
MAX_PINS = 12
MAX_CLAUSE = 800
MAX_CASE = 500
SOURCE_REVISION = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
BOUND_INTRO = (
    "Review these storyboard observations and prompt proposals. Assess them against the current plan. "
    "Each pin is feedback for review and conveys no approval to edit or execute."
)


def read_limited(path: Path) -> bytes:
    if not path.is_file():
        raise ValueError("expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("input exceeds the size limit")
    return data


def valid_text(value: object, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit and "\r" not in value and "\x00" not in value


def validate(binding: dict, source: bytes, *, thread_id: str, source_revision: str, messages: list[bytes]) -> dict:
    if not isinstance(binding, dict) or binding.get("kind") != "codex-storyboard-binding-v1":
        raise ValueError("expected the active local review binding")
    if binding.get("threadId") != thread_id:
        raise ValueError("binding belongs to a different conversation")
    if not SOURCE_REVISION.fullmatch(source_revision) or binding.get("sourceRevision") != source_revision:
        raise ValueError("source revision no longer matches the active review")
    if hashlib.sha256(source).hexdigest() != binding.get("storyboardDigest"):
        raise ValueError("storyboard no longer matches the active review")
    expected = {key: binding[key] for key in ("reviewId", "roundId", "revision", "sourceRevision")}
    targets = {(item["frameId"], item["targetId"]): item for item in binding["targets"]}
    seen: dict[int, dict] = {}
    observations = []
    proposals = []
    for message in messages:
        heading, separator, body = message.decode("utf-8-sig").strip().partition("\n\n")
        if not separator or heading != BOUND_INTRO:
            raise ValueError("expected the exact bound storyboard feedback text")
        payload = json.loads(body)
        if (
            not isinstance(payload, dict) or payload.keys() != expected.keys() | {"pins"}
            or type(payload["revision"]) is not int or any(payload[key] != value for key, value in expected.items())
        ):
            raise ValueError("feedback belongs to a different review or revision")
        pins = payload["pins"]
        if not isinstance(pins, list) or not 1 <= len(pins) <= MAX_PINS:
            raise ValueError("invalid review pins")
        message_ids = set()
        for pin in pins:
            if not isinstance(pin, dict):
                raise ValueError("invalid review pin")
            fields = {"id", "frameId", "frameLabel", "targetId", "targetLabel", "comment"}
            has_proposal = "proposal" in pin
            if has_proposal:
                fields.add("proposal")
            if pin.keys() != fields:
                raise ValueError("invalid review pin fields")
            pin_id = pin["id"]
            if type(pin_id) is not int or not 1 <= pin_id <= 2**53 - 1 or pin_id in message_ids:
                raise ValueError("invalid or duplicate pin ID in one message")
            message_ids.add(pin_id)
            if not isinstance(pin["frameId"], str) or not isinstance(pin["targetId"], str):
                raise ValueError("invalid review target")
            target = targets.get((pin["frameId"], pin["targetId"]))
            if target is None or any(pin[key] != target[key] for key in ("frameLabel", "targetLabel")):
                raise ValueError("review target does not match the active storyboard")
            comment = pin["comment"]
            if (comment != "" and not valid_text(comment, 500)) or (comment == "" and not has_proposal):
                raise ValueError("invalid observation text")
            if has_proposal:
                proposal = pin["proposal"]
                if (
                    "original" not in target or not isinstance(proposal, dict)
                    or proposal.keys() != {"original", "acceptanceCase", "replacement"}
                    or any(proposal[key] != target[key] for key in ("original", "acceptanceCase"))
                    or not valid_text(proposal["replacement"], MAX_CLAUSE) or proposal["replacement"] == target["original"]
                ):
                    raise ValueError("proposal does not match the active clause and acceptance case")
            if pin_id in seen:
                if seen[pin_id] != pin:
                    raise ValueError("a previously received pin changed")
                continue
            seen[pin_id] = pin
            location = {key: pin[key] for key in ("id", "frameId", "targetId")}
            if comment:
                observations.append({**location, "comment": comment})
            if has_proposal:
                proposals.append({**location, **proposal})
    return {**expected, "observations": observations, "proposals": proposals}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--thread-id", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("messages", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        result = validate(
            json.loads(read_limited(args.binding)), read_limited(args.source),
            thread_id=args.thread_id, source_revision=args.source_revision,
            messages=[read_limited(path) for path in args.messages],
        )
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        parser.exit(1, f"Cannot validate storyboard feedback: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
