"""Verify a card snapshot against its original fragment without executing it."""
import hashlib
import html
import json
import re
from pathlib import Path

from render import has_visual, validate_visual_source


def _unpack(x):
    if isinstance(x, dict):
        return {k: _unpack(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_unpack(i) for i in x]
    return html.unescape(x) if isinstance(x, str) else x


def _load_source_raw(source):
    path = Path(source)
    if path.suffix not in (".html", ".json") or path.is_symlink() or not path.is_file() or path.stat().st_size >= 1000000:
        raise SystemExit("Expected an original card fragment (.html) or round file (.json)")
    text = path.read_text(encoding="utf8")
    if path.suffix == ".json":
        try:
            doc = json.loads(text)
        except ValueError:
            raise SystemExit("Invalid JSON round file")
        if (
            not isinstance(doc, dict)
            or not isinstance(doc.get("roundId"), str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", doc["roundId"])
            or not isinstance(doc.get("questions"), list)
        ):
            raise SystemExit("Expected an original card round file")
        version_str = doc.get("version")
        if not isinstance(version_str, str) or not re.fullmatch(r"[a-f0-9]{64}", version_str):
            raise SystemExit("Missing or invalid round version")
        encoded = json.dumps(doc["questions"]) + json.dumps(doc.get("brief"))
        if hashlib.sha256(encoded.encode()).hexdigest() != version_str:
            raise SystemExit("Questions changed. Request a new review on the current card.")
        brief_obj = _unpack(doc.get("brief")) if isinstance(doc.get("brief"), dict) else None
        questions = _unpack(doc["questions"])
        validate_visual_source(questions, brief_obj, _unpack(doc.get("comparisons")), doc.get("schemaVersion", 1))
        return doc["roundId"], version_str, questions, brief_obj, True
    key = re.search(r'<div id="([a-z0-9][a-z0-9_-]{0,63})">', text)
    match = re.search(r'^const questions=(.*);$', text, re.M)
    if not key or not match:
        raise SystemExit("Round mismatch. Recover the correct source card.")
    version = re.search(r"^const version='([a-f0-9]{64})';$", text, re.M)
    header = re.search(r"^const brief=(.*);$", text, re.M)
    encoded = match[1] + (header[1] if header else "")
    has_version = bool(version)
    if has_version and hashlib.sha256(encoded.encode()).hexdigest() != version[1]:
        raise SystemExit("Questions changed. Request a new review on the current card.")
    raw_brief = json.loads(header[1]) if header else None
    brief_obj = _unpack(raw_brief) if isinstance(raw_brief, dict) else None
    questions = _unpack(json.loads(match[1]))
    if has_visual(questions):
        if not has_version:
            raise SystemExit("Missing visual round version. Recover the original card.")
        schema = re.search(r"^const schemaVersion=([12]);$", text, re.M)
        comparisons = re.search(r"^const comparisons=(.*);$", text, re.M)
        validate_visual_source(questions, brief_obj, _unpack(json.loads(comparisons[1])) if comparisons else None,
                               int(schema[1]) if schema else 1)
    return key[1], (version[1] if version else None), questions, brief_obj, has_version


def load(source, request):
    if not isinstance(request, dict):
        raise SystemExit("Invalid review snapshot")
    try:
        round_id, version_str, data, _, has_version = _load_source_raw(source)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    if request.get('round') != round_id:
        raise SystemExit("Round mismatch. Recover the correct source card.")
    if has_version or 'version' in request:
        if not has_version or version_str != request.get('version'):
            raise SystemExit("Questions changed. Request a new review on the current card.")
    # Versionless historical rounds predate structured weights. A weighted
    # review must never fall back to that format if both markers disappear.
    if not has_version and any(len(row) == 4 and "weights" in row[3] for row in data):
        raise SystemExit("Missing weighted round version. Recover the original card.")
    if "deep" in request and type(request["deep"]) is not bool:
        raise SystemExit("Invalid deep flag")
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
    if "view" in request:
        view = request["view"]
        if not isinstance(view, dict) or set(view) != {"preview", "drafts", "skipped", "docsOpen", "writing"}:
            raise SystemExit("Invalid preview state")
        if (any(type(view[k]) is not bool for k in ("writing", "docsOpen"))
                or any(not isinstance(view[k], list) or len(view[k]) != len(data)
                       for k in ("preview", "drafts", "skipped"))
                or any(type(v) is not bool for v in view["skipped"])
                or any(not isinstance(v, str) or len(v) > 2000 for v in view["drafts"])
                or any(type(n) is not int or not -1 <= n < len(row[2])
                       for n, row in zip(view["preview"], data))
                or (request["scope"] == "answer" and view["preview"][q] == -1
                    and not view["drafts"][q].strip())):
            raise SystemExit("Invalid preview state")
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
    _, _, _, intent, _ = _load_source_raw(sys.argv[1])
    brief = []
    for i, row in enumerate(rows):
        _, question, options = row[:3]
        if req['scope'] != 'round' and i != req['index']:
            continue
        item = dict(question=question, alternatives=sorted(o[0] for o in options))
        if intent:
            if isinstance(intent.get("goal"), str):
                item["goal"] = intent["goal"]
            if isinstance(intent.get("term"), str) and isinstance(intent.get("definition"), str):
                item["term"] = intent["term"]
                item["definition"] = intent["definition"]
        if len(row) == 4 and isinstance(row[3], dict) and isinstance(row[3].get("source"), str):
            item["source"] = row[3]["source"]
        if req['scope'] != 'question':
            if len(row) == 4 and isinstance(row[3], dict):
                item["handling"] = row[3].get("handling", "ask")
            explicit = req.get("picked", [False] * len(rows))[i]
            custom = req.get("custom", [""] * len(rows))[i].strip()
            value = custom or options[req["answers"][i]][0]
            # A single review targets the visible preview. A round reviews saved answers.
            if req["scope"] == "answer" and "view" in req:
                n = req["view"]["preview"][i]
                candidate = req["view"]["drafts"][i].strip() if n == -1 else options[n][0]
                explicit = explicit and (candidate == custom if n == -1 else not custom and n == req["answers"][i])
                value = candidate
            if explicit:
                item["status"] = "explicit choice, pending submission"
                item["selection"] = value
            elif req["scope"] == "round":
                if item.get("handling") in ("disclose", "decide"):
                    item["status"] = item["handling"]
                    item["preview"] = value
                else:
                    item["status"] = "unanswered"
            else:
                item["status"] = "unconfirmed preview or draft"
                item["preview"] = value
        brief.append(item)
    print(json.dumps(brief, ensure_ascii=False))
