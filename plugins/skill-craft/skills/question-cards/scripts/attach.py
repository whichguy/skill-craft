"""Convert explicitly selected local visual frames into a portable round payload."""
import argparse
import base64
import hashlib
import json
import os
import stat
import sys

from render import MAX_VISUAL_BYTES, MAX_VISUAL_FRAMES, has_visual, image_mime, validate_payload


def read_frame(path, limit):
    if not isinstance(path, str) or not path or "\x00" in path:
        raise ValueError("Supply a local image path for each frame")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                raise ValueError("Visual attachments must be regular local files")
            return file.read(limit + 1)
    except OSError:
        raise ValueError("Could not read a visual attachment as a regular local file") from None


def attach(payload):
    if not isinstance(payload, dict) or not has_visual(payload.get("questions")):
        raise ValueError("Supply a decision round with visual frames")
    payload.setdefault("schemaVersion", 2)
    remaining = MAX_VISUAL_BYTES
    for row in payload["questions"]:
        if not has_visual([row]):
            continue
        visual = row[3]["visual"]
        frames = visual.get("frames") if isinstance(visual, dict) else None
        if not isinstance(frames, list) or not 1 <= len(frames) <= MAX_VISUAL_FRAMES:
            raise ValueError("Supply 1 to 12 visual frames per decision")
        for frame in frames:
            if not isinstance(frame, dict) or set(frame) != {"option", "alt", "caption", "path"}:
                raise ValueError("Supply option, alt, caption and local path for each frame")
            content = read_frame(frame["path"], remaining)
            remaining -= len(content)
            if remaining < 0:
                raise ValueError("Visual round exceeds the 512 KiB image budget")
            mime = image_mime(content)
            if mime is None:
                raise ValueError("Visual attachments must be PNG or JPEG")
            del frame["path"]
            encoded = base64.b64encode(content).decode("ascii")
            frame["src"] = f"data:{mime};base64,{encoded}"
            frame["sha256"] = hashlib.sha256(content).hexdigest()
    validate_payload(payload)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        payload = attach(json.load(sys.stdin))
    except ValueError as error:
        parser.error(str(error))
    json.dump(payload, sys.stdout)
    print()


if __name__ == "__main__":
    main()
