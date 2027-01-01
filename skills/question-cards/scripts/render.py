"""Build a single self-contained question round from plain-text JSON."""
import argparse
import base64
import binascii
import hashlib
import html
import json
import re
import secrets
import sys
from pathlib import Path


def _check(condition, hint):
    if not condition:
        raise ValueError(hint)


def require(condition, hint):
    if not condition:
        raise SystemExit(hint)


def strings(values):
    return all(isinstance(x, str) and x.strip() and len(x) <= 600 for x in values)


def escape_tree(x):
    if isinstance(x, dict):
        return {k: escape_tree(v) for k, v in x.items()}
    if isinstance(x, list):
        return [escape_tree(y) for y in x]
    return html.escape(" ".join(x.split())) if isinstance(x, str) else x


ACTUAL_ROUTES = ("forked", "independent", "same-chat", "subagent")
REVIEWER_REF_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
LEGACY_SCHEMA_VERSION = 1
CURRENT_SCHEMA_VERSION = 2
MAX_VISUAL_BYTES = 512 * 1024
MAX_VISUAL_FRAMES = 12
VISUAL_SRC_RE = re.compile(r"data:(image/png|image/jpeg);base64,([A-Za-z0-9+/]+={0,2})")


def unescape_tree(x):
    if isinstance(x, dict):
        return {k: unescape_tree(v) for k, v in x.items()}
    if isinstance(x, list):
        return [unescape_tree(y) for y in x]
    return html.unescape(x) if isinstance(x, str) else x


def resolve_schema_version(data, default=LEGACY_SCHEMA_VERSION):
    """Resolve and validate explicit schemaVersion (1=legacy, 2=strict current)."""
    if isinstance(data, dict) and "schemaVersion" in data:
        sv = data["schemaVersion"]
        _check(
            type(sv) is int and sv in (LEGACY_SCHEMA_VERSION, CURRENT_SCHEMA_VERSION),
            "Unsupported schemaVersion (expected integer 1 for legacy or 2 for current rounds)",
        )
        return sv
    return default


def compute_version(encoded_questions, encoded_brief):
    return hashlib.sha256((encoded_questions + encoded_brief).encode()).hexdigest()


def image_mime(content):
    if (len(content) >= 45 and content.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            and content.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")):
        return "image/png"
    if len(content) >= 4 and content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9"):
        return "image/jpeg"
    return None


def has_visual(questions):
    return isinstance(questions, list) and any(
        isinstance(row, list) and len(row) == 4 and isinstance(row[3], dict) and "visual" in row[3]
        for row in questions
    )


def validate_visual(visual, option_count, byte_budget, question):
    hint = f"Invalid visual manifest at question {question}"
    _check(isinstance(visual, dict) and set(visual) == {"id", "revision", "frames"}, hint)
    _check(all(isinstance(visual[k], str) and 0 < len(visual[k]) <= 128
               and visual[k] == " ".join(visual[k].split()) for k in ("id", "revision")), hint)
    frames = visual["frames"]
    _check(isinstance(frames, list) and 1 <= len(frames) <= MAX_VISUAL_FRAMES, hint)
    covered = set()
    digests = set()
    for index, frame in enumerate(frames, 1):
        hint = f"Invalid visual frame {index} at question {question}"
        _check(isinstance(frame, dict) and set(frame) == {"option", "alt", "caption", "src", "sha256"}, hint)
        _check(strings([frame["alt"], frame["caption"]]), hint)
        option = frame["option"]
        if option is not None:
            _check(type(option) is int and 0 <= option < option_count, hint)
            covered.add(option)
        digest = frame["sha256"]
        _check(isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest) and digest not in digests,
               f"{hint}. Supply a unique lowercase SHA-256 digest")
        src = frame["src"]
        _check(isinstance(src, str), hint)
        _check(len(src) <= 4 * ((byte_budget + 2) // 3) + len("data:image/jpeg;base64,"),
               "Visual round exceeds the 512 KiB image budget")
        match = VISUAL_SRC_RE.fullmatch(src)
        _check(match, f"{hint}. Supply a PNG or JPEG base64 data URI")
        mime, encoded = match.groups()
        try:
            content = base64.b64decode(encoded, validate=True)
        except binascii.Error as error:
            raise ValueError(f"{hint}. Invalid base64") from error
        _check(base64.b64encode(content).decode("ascii") == encoded and image_mime(content) == mime,
               f"{hint}. Image bytes must match the declared PNG or JPEG format")
        _check(hashlib.sha256(content).hexdigest() == digest, f"{hint}. Image digest mismatch")
        byte_budget -= len(content)
        _check(byte_budget >= 0, "Visual round exceeds the 512 KiB image budget")
        digests.add(digest)
    _check(not covered or covered == set(range(option_count)),
           f"Visual frames at question {question} must cover every option or be shared only")
    return byte_budget


def validate_visual_source(questions, brief, comparisons, schema_version):
    """Revalidate a decoded visual source before using a review or reopen snapshot."""
    if has_visual(questions):
        validate_payload({
            "schemaVersion": schema_version, "brief": brief,
            "questions": questions, "comparisons": comparisons,
        })


def validate_payload(data, *, default_schema_version=LEGACY_SCHEMA_VERSION):
    """Validate a plain-text round payload and return (brief, questions, comparisons, show_comparison).

    When schemaVersion resolves to 2 (strict current-round contract), newly authored
    non-empty rounds require brief, comparisons, 4-field question rows, explicit
    handling, basis, comparison, and weights (rejecting deprecated routine/confidence).
    When schemaVersion resolves to 1 (legacy), historical 3-field/unweighted rounds
    remain valid without mutating input rows.
    Raises ValueError with a concise hint on any schema violation (never SystemExit).
    """
    schema_version = resolve_schema_version(data, default=default_schema_version)
    strict = schema_version >= CURRENT_SCHEMA_VERSION
    if strict:
        _check(isinstance(data, dict), "schemaVersion 2 requires a JSON object with brief and questions")
    brief = data.get("brief") if isinstance(data, dict) else None
    comparisons = data.get("comparisons") if isinstance(data, dict) else None
    show = isinstance(data, dict) and data.get("showComparison") is True
    questions = data.get("questions", []) if isinstance(data, dict) else data
    if strict:
        _check(brief is not None, "schemaVersion 2 requires a brief with goal and plan")
    if brief is not None:
        _check(isinstance(brief, dict) and set(brief) <= {"goal", "plan", "mode", "term", "definition", "demo", "autoSubmit"}
               and strings([brief.get("goal"), brief.get("plan")])
               and brief.get("mode", "standard") in ("standard", "grill-me", "grill-with-docs")
               and type(brief.get("demo", False)) is bool
               and type(brief.get("autoSubmit", False)) is bool, "Supply a goal, plan and valid interview mode")
        if "term" in brief or "definition" in brief:
            _check(strings([brief.get("term"), brief.get("definition")]), "Supply both term and definition")
    _check(isinstance(questions, list) and (len(questions) > 0 or brief), "Supply decisions or a standalone brief")
    if strict and len(questions) > 0:
        _check(comparisons is not None, "schemaVersion 2 requires comparisons (one [altIndex, case] per question)")
    if comparisons is not None:
        _check(isinstance(comparisons, list) and len(comparisons) == len(questions), "Supply one comparison per question")
    visual_ids = set()
    visual_budget = MAX_VISUAL_BYTES
    for i, row in enumerate(questions, 1):
        _check(isinstance(row, list) and len(row) in (3, 4) and strings(row[:2]), f"Question {i} needs topic, title and options")
        if strict:
            _check(len(row) == 4, f"Question {i} requires a 4th metadata object under schemaVersion 2")
        if len(row) == 4:
            meta = row[3]
            _check(isinstance(meta, dict) and set(meta) <= {"confidence", "basis", "handling", "routine", "source", "destination", "comparison", "weights", "visual"}
                   and ("weights" not in meta or "comparison" in meta)
                   and strings([meta.get("basis")] + [meta[k] for k in ("source", "destination") if k in meta])
                   and ("confidence" not in meta or type(meta["confidence"]) is int and 0 <= meta["confidence"] <= 100)
                   and meta.get("handling", "ask") in ("decide", "disclose", "ask")
                   and type(meta.get("routine", False)) is bool and not ("handling" in meta and "routine" in meta),
                   f"Invalid decision metadata at question {i}")
            if strict:
                _check("routine" not in meta and "confidence" not in meta,
                       f"Question {i} uses deprecated routine/confidence fields disallowed under schemaVersion 2")
                _check("handling" in meta, f"Question {i} requires explicit handling ('decide', 'disclose', or 'ask') under schemaVersion 2")
                _check("comparison" in meta, f"Question {i} requires comparison metadata under schemaVersion 2")
                _check("weights" in meta, f"Question {i} requires recommendation weights under schemaVersion 2")
        options = row[2]
        _check(isinstance(options, list) and 2 <= len(options) <= 4, f"Supply 2–4 options at question {i}")
        if len(row) == 4 and "visual" in meta:
            _check(strict and brief.get("autoSubmit") is False and meta.get("handling") == "ask",
                   f"Visual question {i} requires schemaVersion 2, brief.autoSubmit false and handling ask")
            visual = meta["visual"]
            visual_budget = validate_visual(visual, len(options), visual_budget, i)
            _check(visual["id"] not in visual_ids, f"Duplicate visual id at question {i}")
            visual_ids.add(visual["id"])
        if len(row) == 4 and "comparison" in meta:
            c = meta["comparison"]
            _check("confidence" not in meta and isinstance(c, dict)
                   and set(c) == {"strength", "priority", "confidence", "evidence", "options"}
                   and c["strength"] in ("Clear", "Narrow", "Tie")
                   and c["confidence"] in ("Low", "Medium", "High")
                   and strings([c["priority"], c["evidence"]])
                   and isinstance(c["options"], list) and len(c["options"]) == len(options)
                   and all(isinstance(pair, list) and len(pair) == 2 and strings(pair)
                           and pair[0] in ("Strong", "Moderate", "Conditional") for pair in c["options"]),
                   f"Question {i} needs strength, priority, evidence confidence and fit with a condition for each option")
            if "weights" in meta:
                weights = meta["weights"]
                _check(isinstance(weights, list) and len(weights) == len(options)
                       and all(type(w) is int and 0 <= w <= 100 for w in weights)
                       and sum(weights) == 100 and weights[0] == max(weights),
                       f"Question {i} needs one integer weight per option totaling 100, with A leading or tied")
                # An even three-way split needs one rounding point (including with a 0-weight 4th option in any non-leader slot).
                tied = weights[0] == max(weights[1:]) or sorted(weights, reverse=True) in ([34, 33, 33], [34, 33, 33, 0])
                _check(tied == (c["strength"] == "Tie"), f"Question {i} weights disagree with tie status")
        for j, option in enumerate(options, 1):
            _check(isinstance(option, list) and len(option) == 7 and strings(option),
                   f"Question {i}, option {j} needs seven nonempty strings of at most 600 characters")
        if comparisons is not None:
            pair = comparisons[i - 1]
            allowed = ", ".join(str(n) for n in range(1, len(options)))
            _check(isinstance(pair, list) and len(pair) == 2 and type(pair[0]) is int
                   and 0 < pair[0] < len(options) and strings(pair[1:]), f"Invalid counterargument for question {i}. Use [altIndex, case] with a nonempty case. "
                   f"Valid alternative indices are {allowed}. Option 0 is the starting option.")
    return brief, questions, comparisons, show


def validate_fact(data, *, legacy=False):
    fields = set(data)
    if legacy and fields == {"shortAnswer"} and strings(data.values()):
        return
    _check(fields == {"shortAnswer", "evidence", "impact"} and strings(data.values()),
           "Give one owner-only fact, what you checked and what depends on it. No approval or options.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", choices=("", "question-cards", "skill-craft:question-cards"), default="")
    parser.add_argument("--strict", action="store_true", help="Enforce schemaVersion 2 validation when schemaVersion is omitted")
    parser.add_argument("output", type=Path)
    parser.add_argument("original", nargs="?", type=Path)
    args = parser.parse_args()
    out = args.output
    require(out.is_absolute() and re.fullmatch(r"[a-z0-9-]+\.html", out.name), "Use an absolute path and lowercase slug.html")
    data = json.load(sys.stdin)
    if isinstance(data, dict) and "shortAnswer" in data:
        require(not args.original, "Facts cannot replace a decision round")
        try:
            validate_fact(data, legacy=True)
        except ValueError as error:
            parser.error(str(error))
        context = ""
        if "evidence" in data:
            context = (f'<p><strong>What I checked</strong><br>{escape_tree(data["evidence"])}</p>'
                       f'<p><strong>Why I need your input</strong><br>{escape_tree(data["impact"])}</p>')
        template = Path(__file__).resolve().parents[1] / "assets" / "short-answer.html"
        fragment = template.read_text(encoding="utf8").replace("bb-interview", "qc-" + secrets.token_hex(6))
        with out.open("x", encoding="utf8") as file:
            file.write(fragment.replace("__QUESTION__", escape_tree(data["shortAnswer"])).replace("<!--assessment-->", context))
        print("visualize" + json.dumps({"path": str(out)}) + "")
        return
    resume = None
    brief = data.get("brief") if isinstance(data, dict) else None
    comparisons = data.get("comparisons") if isinstance(data, dict) else None
    show = isinstance(data, dict) and data.get("showComparison") is True
    notes = None
    default_sv = CURRENT_SCHEMA_VERSION if args.strict else LEGACY_SCHEMA_VERSION
    if args.original:
        from review import load
        notes = data.get('perQuestion')
        show = data.get('showComparison', True) is True
        request, findings = data["request"], data["findings"]
        preferred = data.get("afterReview")
        actual_route = data.get("actualRoute")
        reviewer_ref = data.get("reviewerRef")
        has_actual_route = "actualRoute" in data and actual_route is not None
        has_reviewer_ref = "reviewerRef" in data and reviewer_ref is not None
        require(args.original.suffix == ".html", "Codex render.py review return requires an .html original fragment")
        data = load(args.original, request)
        original = Path(args.original).read_text(encoding="utf8")
        header = re.search(r"^const brief=(.*);$", original, re.M)
        brief = unescape_tree(json.loads(header[1])) if header else None
        orig_sv_match = re.search(r"^const schemaVersion=([12]);$", original, re.M)
        orig_sv = int(orig_sv_match[1]) if orig_sv_match else LEGACY_SCHEMA_VERSION
        # Preserve the queue of pre-migration cards only when reopening their exact review.
        if not header and "resume" in request:
            for row in data:
                if len(row) == 4 and "routine" in row[3]:
                    meta = row[3]
                    previously_skipped = meta.pop("routine") and meta.get("confidence", 0) >= 95
                    meta["handling"] = "decide" if previously_skipped else "ask"
        if "docs" in request:
            require(type(request["docs"]) is bool, "Invalid preview mode")
        if "deep" in request:
            require(type(request["deep"]) is bool, "Invalid deep flag")
        require(isinstance(findings, list) and len(findings) == 3 and strings(findings), "Expected objection, alternative and assessment")
        resume = {k: request[k] for k in ("index", "answers", "scope", "mode")}
        resume["originRoundId"] = request["round"]
        if "version" in request:
            resume["originVersion"] = request["version"]
        if has_actual_route:
            require(isinstance(actual_route, str) and actual_route in ACTUAL_ROUTES,
                    "Invalid actualRoute")
            resume["actualRoute"] = actual_route
        if has_reviewer_ref:
            require(isinstance(reviewer_ref, str) and bool(REVIEWER_REF_RE.fullmatch(reviewer_ref)),
                    "Invalid reviewerRef")
            resume["reviewerRef"] = escape_tree(reviewer_ref)
        if "resume" in request:
            resume["resume"] = request["resume"]
            if "docs" in request:
                resume["docs"] = request["docs"]
        if comparisons is None:
            previous = re.search(r"^const comparisons=(.*);$", original, re.M)
            if previous and previous[1] != "[]":
                comparisons = [[i, html.unescape(text)] for i, text in json.loads(previous[1])]
        if "view" in request:
            resume["view"] = dict(request["view"], drafts=[html.escape(d) for d in request["view"]["drafts"]])
        if "picked" in request:
            resume["picked"] = request["picked"]
        resume["deep"] = request.get("deep", False)
        if "custom" in request:
            resume["custom"] = request["custom"]
        if preferred is not None:
            require(request["scope"] != "round" and type(preferred) is int and
                    0 <= preferred < len(data[request["index"]][2]), "Invalid post-review recommendation")
            resume["afterReview"] = preferred
        payload = {"schemaVersion": orig_sv, "brief": brief, "questions": data, "comparisons": comparisons, "showComparison": show}
        schema_version = orig_sv
    else:
        payload = data
        try:
            schema_version = resolve_schema_version(payload, default=default_sv)
        except ValueError as exc:
            raise SystemExit(str(exc))
    try:
        brief, data, comparisons, show = validate_payload(payload, default_schema_version=schema_version)
    except ValueError as exc:
        raise SystemExit(str(exc))
    template = (Path(__file__).resolve().parents[1] / "assets" / "cards.html").read_text(encoding="utf8")
    encoded = json.dumps(escape_tree(data))
    fragment = template.replace("bb-interview", "qc-" + secrets.token_hex(6))
    header = json.dumps(escape_tree(brief))
    version = compute_version(encoded, header)
    if resume and has_visual(data):
        require(version == request.get("version"), "Visual source changed. Request a new review on the current card.")
    version_line = f"const version='{version}';"
    if schema_version == CURRENT_SCHEMA_VERSION:
        fragment = fragment.replace("const version='__VERSION__';", f"{version_line}\nconst schemaVersion=2;", 1)
    else:
        fragment = fragment.replace("__VERSION__", version)
    if resume:
        if "custom" in resume:
            resume["custom"] = [html.escape(s) for s in resume["custom"]]
        resume["findings"] = escape_tree(findings)
        if notes is not None:
            require(resume["scope"] == "round" and isinstance(notes, list) and len(notes) == len(data)
                    and strings(notes), "Supply one note per question for a whole-round review")
            resume["perQuestion"] = escape_tree(notes)
    values = {"__BINDING__": json.dumps(args.skill), "__BRIEF__": header, "__QUESTIONS__": encoded, "__REVIEW__": json.dumps(resume),
              "__COMPARISONS__": json.dumps([[n, escape_tree(t)] for n, t in comparisons] if comparisons else []),
              "__SHOW_COMPARISON__": json.dumps(show)}
    fragment = re.sub("|".join(values), lambda m: values[m[0]], fragment)
    require(len(fragment.encode()) < 1000000, "Shorten the question text")
    with out.open("x", encoding="utf8") as file:
        file.write(fragment)
    print("visualize" + json.dumps({"path": str(out)}) + "")


if __name__ == "__main__":
    main()
