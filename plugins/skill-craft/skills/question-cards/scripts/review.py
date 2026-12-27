"""Verify a card snapshot against its original fragment without executing it."""
import hashlib
import html
import json
import re
from pathlib import Path


def load(source, request):
    path = Path(source)
    if path.suffix != ".html" or path.is_symlink() or path.stat().st_size >= 1000000:
        raise SystemExit("Expected an original card fragment")
    text = path.read_text(encoding="utf8")
    key = re.search(r'<div id="(qc-[0-9a-f]{12})">', text)
    match = re.search(r'^const questions=(.*);$', text, re.M)
    if not key or not match or request.get('round') != key[1]:
        raise SystemExit("Round mismatch. Recover the correct source card.")
    version = re.search(r"^const version='([a-f0-9]{64})';$", text, re.M)
    header = re.search(r"^const brief=(.*);$", text, re.M)
    encoded = match[1] + (header[1] if header else "")
    if version or 'version' in request:
        if not version or version[1] != request.get('version') or hashlib.sha256(encoded.encode()).hexdigest() != version[1]:
            raise SystemExit("Questions changed. Request a new review on the current card.")
    def unpack(x):
        if isinstance(x, dict):
            return {k: unpack(v) for k, v in x.items()}
        if isinstance(x, list):
            return [unpack(i) for i in x]
        return html.unescape(x) if isinstance(x, str) else x
    data = unpack(json.loads(match[1]))
    q, picks = request.get('index'), request.get('answers')
    custom = request.get("custom", [""] * len(data))
    if not isinstance(custom, list) or len(custom) != len(data) or any(
            not isinstance(s, str) or len(s) > 2000 for s in custom):
        raise SystemExit("Invalid custom answers")
    if (type(q) is not int or not 0 <= q < len(data) or
            not isinstance(picks, list) or len(picks) != len(data) or
            any(type(a) is not int or not 0 <= a < len(row[2]) for a, row in zip(picks, data)) or
            request.get('scope') not in ('answer','question','round') or
            request.get('mode') not in ('forked','independent')):
        raise SystemExit("Invalid review snapshot")
    picked = request.get("picked", [False] * len(data))
    if not isinstance(picked, list) or len(picked) != len(data) or any(type(v) is not bool for v in picked):
        raise SystemExit("Invalid confirmation flags")
    if "resume" in request:
        state = request["resume"]
        flags = {"editing", "returnDone", "returnDeep", "expanded", "separate", "compare", "done"}
        if (not isinstance(state, dict) or set(state) != flags | {"revision", "returnTo"} or
                any(type(state[k]) is not bool for k in flags) or
                type(state["revision"]) is not int or state["revision"] < 1 or
                type(state["returnTo"]) is not int or not 0 <= state["returnTo"] < len(data) or
                state["done"] != (request["scope"] == "round") or
                (state["done"] and state["editing"])):
            raise SystemExit("Invalid return position")
    return data


if __name__ == '__main__':
    import sys
    req = json.load(sys.stdin)
    rows = load(sys.argv[1], req)
    brief = []
    header = re.search(r"^const brief=(.*);$", Path(sys.argv[1]).read_text(encoding="utf8"), re.M)
    intent = json.loads(header[1]) if header else None
    for i, row in enumerate(rows):
        _, question, options = row[:3]
        if req['scope'] != 'round' and i != req['index']:
            continue
        item = dict(question=question, alternatives=sorted(o[0] for o in options))
        if intent:
            item["goal"] = html.unescape(intent["goal"])
        if req['scope'] != 'question':
            if len(row) == 4:
                item["handling"] = row[3].get("handling", "ask")
            explicit = req.get("picked", [False] * len(rows))[i]
            item["status"] = "explicit choice, pending submission" if explicit else "unconfirmed preview or draft"
            item["selection" if explicit else "preview"] = req.get("custom", [""] * len(rows))[i].strip() or options[req['answers'][i]][0]
        brief.append(item)
    print(json.dumps(brief, ensure_ascii=False))
