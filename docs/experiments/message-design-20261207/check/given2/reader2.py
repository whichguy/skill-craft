#!/usr/bin/env python3
"""Read-only reader (round 2): what a Codex-host ShipLoop session's model was GIVEN, per stage packet,
and what it did at the plan stage around a refusal.  Adapted from the round-1 reader.py.

Usage: python3 -I reader2.py <run-top-folder> [<run-top-folder> ...]
  Prints a text report to stdout and writes given2.json next to this script.  Reads only; prints no tool
  output wholesale (short quotes, line spans and character counts only).

Rule: "given to the model" = text of response_item/custom_tool_call_output records in the rollout.
event_msg/item_completed CommandExecution aggregated_output is used only to ATTRIBUTE given text to the
inner command that produced it, never counted as given.
"""
import json, re, sys, os, glob, bisect

PHRASES = [
    ("result-form line 1", "`concerns`: a `messaging` row that applies anchors KNOWLEDGE/architecture.md"),
    ("result-form line 2", "`concerns`: an `observability` row that applies anchors an AD-<n>"),
    ("result-form", "Optional work_items replaces the whole queue"),
    ("Checked by", "whose anchor does not name `### Messages`"),
    ("refusal first line", "Write a `### Messages` table in"),
    ("refusal first line", "Record the observability decision as an AD-<n> under ## Decisions in"),
    ("refusal rule", "Header, exactly:"),
    ("refusal rule", "name which of the four holds"),
    ("refusal rule", "design this floor and no more"),
    ("refusal rule", "Add no collector, agent, dashboard, alerting service or paid dependency"),
    ("duty", "write `### Messages`, one row per message"),
    ("duty", "Message | Kind | From -> To | Channel | Causes (R-<n>)"),
    ("duty", "Handle what a message leads to in the same call and transaction"),
    ("duty", "A message needs no queue, broker or socket"),
    ("duty", "- observability: an AD-<n>."),
    ("duty", "`messaging` applies wherever"),
    ("duty", "### Design basis"),
    ("duty", "Decide the interaction structure"),
]
STAGES = ["intake", "discovery", "research", "spec", "test-strategy", "plan"]
WS = re.compile(r"\s+")


def norm(s):
    return WS.sub(" ", s).strip()


def views(text):
    """Normalized views of a text as the model saw it. Alternate view decodes JSON-looking text
    (the exec tool prints arrays/objects as JSON, so newlines appear as \\n there)."""
    out = [norm(text)]
    t = text.strip()
    if t[:1] in "[{":
        try:
            obj = json.loads(t)
            parts = []

            def walk(o):
                if isinstance(o, str):
                    parts.append(o)
                elif isinstance(o, list):
                    for x in o:
                        walk(x)
                elif isinstance(o, dict):
                    for v in o.values():
                        walk(v)
            walk(obj)
            out.append(norm("\n".join(parts)))
        except Exception:
            pass
    # rg -n / grep -n prefixes "123:" at line starts
    stripped = "\n".join(re.sub(r"^\d+[:-]", "", ln) for ln in text.split("\n"))
    if stripped != text:
        out.append(norm(stripped))
    return out


def model_views(text):
    """Views of text the model wrote (JS source): raw, and with JS escapes \\n \\` \\" undone."""
    alt = text.replace("\\n", "\n").replace("\\`", "`").replace('\\"', '"').replace("\\\\", "\\")
    return [norm(text), norm(alt)]


def count_in(views_list, phrase):
    p = norm(phrase)
    return max(v.count(p) for v in views_list) if views_list else 0


def load_run(top):
    rollout = glob.glob(os.path.join(top, "home/.codex/sessions/*/*/*/rollout-*.jsonl"))[0]
    rundir = glob.glob(os.path.join(top, ".shiploop-runs/*/run"))[0]
    packets = {}
    for f in sorted(glob.glob(os.path.join(rundir, "packets/nav-*.md"))):
        txt = open(f, encoding="utf-8").read()
        head = txt.split("\n", 1)[0]
        m = re.match(r"ShipLoop navigator \| ([\w-]+) \| revision (\d+)", head)
        stage = m.group(1)
        if stage == "improve":
            stage = "improve:" + head.split("|")[-1].strip()
        packets[stage] = {"path": f, "id": os.path.basename(f)[:-3], "text": txt,
                          "rev": int(m.group(2)), "mtime": os.path.getmtime(f)}
    calls, outputs, cmds, msgs, given_other = [], [], [], [], []
    for line in open(rollout, encoding="utf-8"):
        r = json.loads(line)
        t, p, o = r.get("type"), r.get("payload", {}), r.get("ordinal")
        if t == "response_item":
            pt = p.get("type")
            if pt in ("custom_tool_call", "function_call"):
                calls.append({"ord": o, "ts": r["timestamp"], "call_id": p["call_id"],
                              "input": p.get("input") or p.get("arguments") or ""})
            elif pt in ("custom_tool_call_output", "function_call_output"):
                out = p.get("output")
                items = [i.get("text", "") for i in out] if isinstance(out, list) else [str(out)]
                outputs.append({"ord": o, "ts": r["timestamp"], "call_id": p["call_id"], "items": items,
                                "chars": sum(len(i) for i in items)})
            elif pt == "message":
                texts = [c.get("text", "") for c in p.get("content", []) if isinstance(c, dict)]
                if p.get("role") == "assistant":
                    msgs.append({"ord": o, "text": "\n".join(texts)})
                else:
                    given_other.append({"ord": o, "role": p.get("role"), "text": "\n".join(texts)})
        elif t == "event_msg" and p.get("type") == "item_completed":
            it = p.get("item", {})
            if it.get("type") == "CommandExecution":
                cmd = it.get("command")
                cmds.append({"ord": o, "ts": r["timestamp"], "cmd": cmd[-1] if isinstance(cmd, list) else str(cmd),
                             "raw_chars": len(it.get("aggregated_output") or ""),
                             "raw_output": it.get("aggregated_output") or "", "exit": it.get("exit_code")})
    # attach inner commands to the outer call (call ord < cmd ord < output ord)
    out_by_id = {x["call_id"]: x for x in outputs}
    for c in calls:
        c["out"] = out_by_id.get(c["call_id"])
        end = c["out"]["ord"] if c["out"] else 10 ** 9
        c["cmds"] = [k for k in cmds if c["ord"] < k["ord"] < end]
    return {"top": top, "rollout": rollout, "rundir": rundir, "packets": packets, "calls": calls,
            "outputs": outputs, "cmds": cmds, "msgs": msgs, "given_other": given_other}


def coverage(packet_text, out_views, other_packet_norms):
    """Per-line coverage of a packet by tool outputs. out_views: list of (ord, [views])."""
    lines = packet_text.split("\n")
    n = len(lines)
    res = []
    for i, ln in enumerate(lines):
        nl = norm(ln)
        res.append({"i": i + 1, "len": len(ln) + 1, "norm": nl, "cov": 0, "full": False, "by": []})
    for r in res:
        nl = r["norm"]
        if len(nl) < 12:
            continue
        for ordn, vs in out_views:
            if any(nl in v for v in vs):
                r["full"] = True
                r["cov"] = r["len"]
                r["by"].append(ordn)
        if not r["full"] and len(nl) >= 40:
            best, bestby = 0, []
            for ordn, vs in out_views:
                for v in vs:
                    # longest prefix
                    lo, hi = 0, len(nl)
                    while lo < hi:
                        mid = (lo + hi + 1) // 2
                        if nl[:mid] in v:
                            lo = mid
                        else:
                            hi = mid - 1
                    pre = lo
                    lo, hi = 0, len(nl)
                    while lo < hi:
                        mid = (lo + hi + 1) // 2
                        if nl[-mid:] in v:
                            lo = mid
                        else:
                            hi = mid - 1
                    m = pre  # prefix only: a suffix match is usually a shared path, not the line
                    if m >= 30 and m > best:
                        best, bestby = m, [ordn]
            if best:
                r["cov"] = min(r["len"], best)
                r["by"] = bestby
                r["partial"] = True
    # bridge short lines between covered substantive neighbours
    subst = [k for k, r in enumerate(res) if len(r["norm"]) >= 12]
    for k, r in enumerate(res):
        if len(r["norm"]) >= 12:
            continue
        j = bisect.bisect_left(subst, k)
        prev = res[subst[j - 1]] if j > 0 else None
        nxt = res[subst[j]] if j < len(subst) else None
        if (prev is None or prev["cov"]) and (nxt is None or nxt["cov"]) and (prev or nxt):
            r["cov"] = r["len"]
            r["full"] = True
            r["bridged"] = True
    total = sum(r["len"] for r in res)
    covered = sum(r["cov"] for r in res)
    uniq = [r for r in res if len(r["norm"]) >= 12 and r["norm"] not in other_packet_norms]
    utot = sum(r["len"] for r in uniq)
    ucov = sum(r["cov"] for r in uniq)
    # ranges
    ranges, cur = [], None
    for r in res:
        state = "full" if r["full"] else ("partial" if r["cov"] else "none")
        key = "given" if state != "none" else "not given"
        if cur and cur["kind"] == key:
            cur["to"] = r["i"]; cur["chars"] += r["len"]; cur["cov"] += r["cov"]
            cur["by"] |= set(r["by"])
            if state == "partial":
                cur["partial_lines"].append(r["i"])
        else:
            cur = {"kind": key, "from": r["i"], "to": r["i"], "chars": r["len"], "cov": r["cov"],
                   "by": set(r["by"]), "partial_lines": [r["i"]] if state == "partial" else []}
            ranges.append(cur)
    for g in ranges:
        g["by"] = sorted(g["by"])
    # character offsets of ranges
    off = 0
    starts = []
    for r in res:
        starts.append(off)
        off += r["len"]
    for g in ranges:
        g["char_from"] = starts[g["from"] - 1]
        g["char_to"] = starts[g["to"] - 1] + res[g["to"] - 1]["len"]
    return {"lines": n, "chars_total": total, "chars_given": covered,
            "fraction": round(covered / total, 3) if total else 0,
            "unique_lines_chars": utot, "unique_given_chars": ucov,
            "unique_fraction": round(ucov / utot, 3) if utot else None,
            "ranges": ranges, "line_detail": res}




# ---------------------------------------------------------------- round-2 additions
from datetime import datetime

SL_VERB = re.compile(r"shiploop'? (check|complete|next|improve-pass) --run-dir")


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def short(s, n=150):
    s = s.replace("\n", " | ")
    return s if len(s) <= n else s[:n] + "..."


def classify(cmd, plan_id, exit_code):
    m = SL_VERB.search(cmd)
    if m:
        v = m.group(1)
        return "refusal (shiploop %s exit 2)" % v if exit_code == 2 else "shiploop %s (exit %s)" % (v, exit_code)
    if plan_id in cmd and re.search(r"\b(sed|cat|rg|grep|head|tail|awk)\b", cmd) and "inbox/" not in cmd:
        return "plan packet read"
    if "until_loop_ephemeral.py" in cmd:
        return "until-loop runtime"
    if re.search(r"/skills/[^ ]*\.py", cmd) or re.search(r"/skills/shiploop(/references)?'", cmd):
        return "ShipLoop skill source/reference read"
    return "other: " + short(cmd, 60)


def line_spans(ls):
    out, a, b = [], None, None
    for i in sorted(ls):
        if a is None:
            a = b = i
        elif i == b + 1:
            b = i
        else:
            out.append((a, b)); a = b = i
    if a is not None:
        out.append((a, b))
    return ["%d" % a if a == b else "%d-%d" % (a, b) for a, b in out]


def given_part(r):
    """The normalized text of a packet line that was given: whole, or its given prefix when cut."""
    return r["norm"] if r.get("full") or not r.get("partial") else r["norm"][:max(r["cov"] - 1, 12)]


def given_views(o):
    return [v for it in o["items"] for v in views(it)]


def raw_views(k):
    return views(k["raw_output"])


def source_of(text_norm, call, plan_id):
    """Which inner command(s) of this call produced a given string (by its raw output)."""
    srcs = [classify(k["cmd"], plan_id, k["exit"]) for k in call["cmds"]
            if any(text_norm in v for v in raw_views(k))]
    if not srcs:
        return ["no command in this call (text printed from a value the model's JS kept from an earlier call)"]
    return sorted(set(srcs))


def extract_result(cmd):
    m = re.search(r"```shiploop-state\n(.*?)\n```", cmd, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except Exception as e:
        return {"_parse_error": str(e)}


def concern_rows(res):
    rows = {}
    for item, lst in (res.get("concerns") or {}).items():
        if isinstance(lst, list):
            for r in lst:
                rows[(item, r.get("id"))] = r
        else:
            rows[(item, "*")] = {"deferred": lst}
    return rows


def md_outline(text):
    """Headings, Messages table header and row count, AD headings of an architecture.md text."""
    lines = text.split("\n")
    heads = [(i + 1, l[:90]) for i, l in enumerate(lines) if l.startswith("#")]
    hdr, rows = None, 0
    for i, l in enumerate(lines):
        if re.match(r"#+\s*Messages\s*$", l.strip()):
            for l2 in lines[i + 1:]:
                if not l2.strip():
                    if hdr:
                        break
                    continue
                if not l2.lstrip().startswith("|"):
                    break
                if hdr is None:
                    hdr = l2.strip()
                elif not re.fullmatch(r"[\s|:\-]+", l2):
                    rows += 1
            break
    return heads, hdr, rows


def analyse2(top):
    R = load_run(top)
    P = R["packets"]
    plan_id = P["plan"]["id"]
    plan_txt = P["plan"]["text"]
    plan_lines = plan_txt.split("\n")
    out_views = [(o["ord"], given_views(o)) for o in R["outputs"]]
    out_by_ord = {o["ord"]: o for o in R["outputs"]}
    call_by_out = {c["out"]["ord"]: c for c in R["calls"] if c["out"]}
    res = {"top": top, "rollout": R["rollout"], "rundir": R["rundir"], "stages": {}, "phrases": [],
           "plan_calls": [], "shiploop_cmds": [], "submissions": [], "arch_edits": []}

    # 1. stage windows (as round 1): from the first output naming the stage's action id to the first
    #    output naming the next stage's action id
    order = STAGES + ["prepare"]
    for idx, st in enumerate(STAGES):
        pid = P[st]["id"]
        nxt = P.get(order[idx + 1], {}).get("id")
        start = next((o["ord"] for o in R["outputs"] if pid in "\n".join(o["items"])), None)
        end = next((o["ord"] for o in R["outputs"] if start is not None and o["ord"] > start and nxt
                    and nxt in "\n".join(o["items"])), 10 ** 9)
        wv = [(o, vs) for o, vs in out_views if start is not None and start <= o < end]
        others = set()
        for k, q in P.items():
            if k != st:
                others |= {norm(x) for x in q["text"].split("\n")}
        wc = coverage(P[st]["text"], wv, others)
        given_spans = line_spans([r["i"] for r in wc["line_detail"] if r["cov"]])
        S = {"packet": P[st]["path"], "chars": len(P[st]["text"]), "lines": wc["lines"],
             "window_outputs": [o for o, _ in wv], "given": wc["chars_given"], "fraction": wc["fraction"],
             "given_spans": given_spans}
        if st == "plan":
            # attribute each given plan line to its source kind
            by_kind = {}
            for r in wc["line_detail"]:
                if not r["cov"]:
                    continue
                kinds = set()
                for o in r["by"]:
                    c = call_by_out.get(o)
                    if c:
                        kinds |= set(source_of(given_part(r), c, plan_id)) if len(r["norm"]) >= 12 else {"(short line bridged)"}
                if not r["by"]:
                    kinds = {"(short line bridged)"}
                k = " + ".join(sorted(kinds))
                d = by_kind.setdefault(k, {"chars": 0, "lines": []})
                d["chars"] += r["cov"]; d["lines"].append(r["i"])
            S["by_source"] = {k: {"chars": v["chars"], "spans": line_spans(v["lines"])} for k, v in by_kind.items()}
            S["given_not_via_refusal_or_source"] = sum(v["chars"] for k, v in by_kind.items()
                                                      if "refusal" not in k and "source/reference" not in k)
        res["stages"][st] = S

    # 2. phrases
    model_texts = [(c["ord"], model_views(c["input"])) for c in R["calls"]] + \
                  [(m["ord"], model_views(m["text"])) for m in R["msgs"]]
    for grp, ph in PHRASES:
        p = norm(ph)
        outs = [(o, count_in(vs, ph)) for o, vs in out_views]
        given_in = [o for o, c in outs if c]
        srcs = {}
        for o in given_in:
            c = call_by_out.get(o)
            srcs[str(o)] = source_of(p, c, plan_id) if c else ["?"]
        raw_cnt = sum(count_in(raw_views(k), ph) for k in R["cmds"])
        rx = re.compile(r"\s+".join(re.escape(w) for w in p.split(" ")))
        locs = []
        for m in rx.finditer(plan_txt):
            a = plan_txt.count("\n", 0, m.start()) + 1
            b = plan_txt.count("\n", 0, m.end() - 1) + 1
            locs.append("%d" % a if a == b else "%d-%d" % (a, b))
        res["phrases"].append({
            "group": grp, "phrase": ph,
            "tool_output_count": sum(c for _, c in outs), "tool_output_ords": given_in, "sources": srcs,
            "model_written_count": sum(c for _, c in model_texts and [(o, count_in(vs, ph)) for o, vs in model_texts]),
            "model_written_ords": [o for o, vs in model_texts if count_in(vs, ph)],
            "plan_packet_count": norm(plan_txt).count(p), "plan_packet_lines": locs,
            "raw_command_output_count_NOT_given": raw_cnt,
            "other_given_count": sum(count_in([norm(g["text"])], ph) for g in R["given_other"]),
        })

    # 3. plan window: from the call whose output first names the plan action id to the call whose output
    #    shows the plan's improve packet
    imp = P.get("improve:the plan result")
    start = end = None
    for c in R["calls"]:
        txt = "\n".join(c["out"]["items"]) if c["out"] else ""
        if start is None and plan_id in txt:
            start = c["ord"]
        if imp and start is not None and ("improve | revision %d | the plan result" % imp["rev"]) in txt:
            end = c["ord"]
            break
    others = set()
    for k, q in P.items():
        if k != "plan":
            others |= {norm(x) for x in q["text"].split("\n")}
    for c in R["calls"]:
        if start is None or c["ord"] < start or (end is not None and c["ord"] > end):
            continue
        o = c["out"]
        entry = {"call_ord": c["ord"], "call_ts": c["ts"], "out_ord": o["ord"] if o else None,
                 "out_ts": o["ts"] if o else None, "js": short(c["input"], 220),
                 "given_chars": o["chars"] if o else 0, "inner": [], "plan_lines": {}}
        for k in c["cmds"]:
            entry["inner"].append({"ord": k["ord"], "ts": k["ts"], "exit": k["exit"], "raw_chars": k["raw_chars"],
                                   "kind": classify(k["cmd"], plan_id, k["exit"]), "cmd": short(k["cmd"], 140)})
        if o:
            cov = coverage(plan_txt, [(o["ord"], given_views(o))], others)
            by = {}
            for r in cov["line_detail"]:
                if not r["cov"]:
                    continue
                kind = " + ".join(source_of(given_part(r), c, plan_id)) if len(r["norm"]) >= 12 else None
                if kind is None:
                    continue
                d = by.setdefault(kind, {"chars": 0, "lines": []})
                d["chars"] += r["cov"]; d["lines"].append(r["i"])
            entry["plan_chars"] = sum(r["cov"] for r in cov["line_detail"] if len(r["norm"]) >= 12)
            entry["plan_lines"] = {k: {"chars": v["chars"], "spans": line_spans(v["lines"])} for k, v in by.items()}
        res["plan_calls"].append(entry)
    res["plan_window"] = [start, end]

    # 4. every shiploop check/complete in the plan window, with exit and how much of its output was given
    for c in R["calls"]:
        if start is None or c["ord"] < start or (end is not None and c["ord"] > end):
            continue
        for k in c["cmds"]:
            m = SL_VERB.search(k["cmd"])
            if not m or m.group(1) not in ("check", "complete"):
                continue
            raw = k["raw_output"]
            gv = given_views(c["out"]) if c["out"] else []
            rl = [norm(l) for l in raw.split("\n") if len(norm(l)) >= 12]
            missing = [i for i, l in enumerate(rl) if not any(l in v for v in gv)]
            partial = []
            for i in missing:
                l = rl[i]
                lo, hi = 0, len(l)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if any(l[:mid] in v for v in gv):
                        lo = mid
                    else:
                        hi = mid - 1
                partial.append({"line": i + 1, "chars": len(l), "given_prefix": lo, "starts": l[:60]})
            first = next((l for l in raw.split("\n") if l.strip()), "")
            act = re.search(r"--action=(nav-[0-9a-f]+)", k["cmd"])
            res["shiploop_cmds"].append({
                "call_ord": c["ord"], "ord": k["ord"], "ts": k["ts"], "verb": m.group(1),
                "action": act.group(1) if act else None, "exit": k["exit"], "raw_chars": len(raw),
                "first_line": first if k["exit"] == 2 else short(first, 160),
                "lines": len(rl), "lines_not_fully_given": partial})
    # wall clock from each refusal to the accepted plan complete
    acc = next((s for s in res["shiploop_cmds"] if s["verb"] == "complete" and s["action"] == plan_id
                and s["exit"] == 0), None)
    for s in res["shiploop_cmds"]:
        if s["exit"] == 2 and acc:
            s["seconds_to_accepted_plan_complete"] = round((ts(acc["ts"]) - ts(s["ts"])).total_seconds(), 1)
    res["accepted_complete"] = acc

    # 5. submitted results (inbox heredocs) and architecture.md edits, in order, whole session
    prev = None
    for c in R["calls"]:
        for k in c["cmds"]:
            if ("inbox/" + plan_id + ".md") in k["cmd"] and "SHIP_RESULT" in k["cmd"]:
                r = extract_result(k["cmd"])
                rows = concern_rows(r) if r and "_parse_error" not in r else {}
                sub = {"call_ord": c["ord"], "ord": k["ord"], "ts": k["ts"], "chars": len(k["cmd"]),
                       "keys": sorted(r.keys()) if r else None,
                       "n_rows": len(rows), "rows_yes": sorted("%s/%s" % x for x, v in rows.items() if v.get("applies") == "yes"),
                       "messaging": {"%s" % x[0]: v for x, v in rows.items() if x[1] == "messaging"},
                       "observability": {"%s" % x[0]: v for x, v in rows.items() if x[1] == "observability"},
                       "work_items": [w.get("id") for w in (r or {}).get("work_items", []) or []]}
                if prev is not None:
                    ch = []
                    for key in sorted(set(prev) | set(rows), key=str):
                        a, b = prev.get(key), rows.get(key)
                        if a != b:
                            ch.append({"row": "%s/%s" % key, "before": a, "after": b})
                    sub["changed_rows"] = ch
                    sub["yes_to_no"] = ["%s/%s" % key for key in prev if prev[key].get("applies") == "yes"
                                        and rows.get(key, {}).get("applies") == "no"]
                prev = rows
                res["submissions"].append(sub)
            if re.search(r"(cat >>? '?[^ '\n]*architecture\.md|Path\('[^']*architecture\.md'\))", k["cmd"]):
                body = k["cmd"]
                heads = [short(l, 90) for l in body.split("\n") if re.match(r"\s*#{1,4} ", l)]
                tbl = [short(l, 160) for l in body.split("\n") if "Message |" in l]
                reps = [short(m.group(0), 200) for m in re.finditer(r"\.replace\(('[^']*'),('[^']*')\)", body)]
                res["arch_edits"].append({"call_ord": c["ord"], "ord": k["ord"], "ts": k["ts"],
                                          "mode": "append" if "cat >>" in body else ("python replace" if "replace(" in body else "overwrite"),
                                          "chars": len(body), "headings_written": heads, "table_header": tbl,
                                          "replacements": reps})
    # final architecture.md of the worktree
    arch = glob.glob(os.path.join(top, ".shiploop-runs/*/worktree/docs/shiploop/architecture.md"))
    if arch:
        t = open(arch[0], encoding="utf-8").read()
        heads, hdr, nrows = md_outline(t)
        res["final_architecture"] = {"path": arch[0], "chars": len(t), "headings": heads,
                                     "messages_header": hdr, "messages_rows": nrows}

    # 8. the spec stage's transition table: duty 9's lines, given or not, from which read; spec.md writes
    spk = P["spec"]["text"]; sid = P["spec"]["id"]
    nxt = P["test-strategy"]["id"]
    s0 = next((o["ord"] for o in R["outputs"] if sid in "\n".join(o["items"])), None)
    s1 = next((o["ord"] for o in R["outputs"] if s0 is not None and o["ord"] > s0 and nxt in "\n".join(o["items"])), 10 ** 9)
    others = set()
    for k, q in P.items():
        if k != "spec":
            others |= {norm(x) for x in q["text"].split("\n")}
    wv = [(o, vs) for o, vs in out_views if s0 is not None and s0 <= o < s1]
    wc = coverage(spk, wv, others)
    sl = spk.split("\n")
    d9 = next(i for i, l in enumerate(sl, 1) if l.startswith("9. "))
    d10 = next(i for i, l in enumerate(sl, 1) if l.startswith("10. "))
    rows = []
    for r in wc["line_detail"][d9 - 1:d10 - 1]:
        srcs = []
        for o in r["by"]:
            c = call_by_out.get(o)
            if c and len(r["norm"]) >= 12:
                srcs.append("out %d: %s" % (o, "; ".join(source_of(given_part(r), c, sid))))
        rows.append({"line": r["i"], "chars": r["len"], "given": r["cov"], "starts": r["norm"][:70], "sources": srcs})
    sph = [("spec", "Message | From -> To | In state | Guard | State after | Otherwise"),
           ("spec", "Other state: one line saying why it needs none."),
           ("spec", "which message failed, why, and for which request"),
           ("spec", "Decide the state and information lifecycle")]
    sphr = []
    for _, ph in sph:
        outs = [(o, count_in(vs, ph)) for o, vs in wv]
        sphr.append({"phrase": ph, "given_in_spec_window": [o for o, c in outs if c],
                     "given_whole_session": [o for o, vs in out_views if count_in(vs, ph)],
                     "model_written": [o for o, vs in model_texts if count_in(vs, ph)],
                     "packet_count": norm(spk).count(norm(ph))})
    # every packet read in the spec window and what it printed of the spec packet
    reads = []
    for c in R["calls"]:
        if not c["out"] or not (s0 <= c["out"]["ord"] < s1):
            continue
        cov = coverage(spk, [(c["out"]["ord"], given_views(c["out"]))], others)
        ls = [r["i"] for r in cov["line_detail"] if r["cov"] and len(r["norm"]) >= 12]
        if ls:
            reads.append({"call_ord": c["ord"], "out_ord": c["out"]["ord"], "js": short(c["input"], 160),
                          "inner": [classify(k["cmd"], sid, k["exit"]) + ": " + short(k["cmd"], 90) for k in c["cmds"]],
                          "spec_chars": sum(r["cov"] for r in cov["line_detail"] if len(r["norm"]) >= 12),
                          "spans": line_spans(ls)})
    writes = []
    for c in R["calls"]:
        for k in c["cmds"]:
            if re.search(r"(cat >>? '?[^ '\n]*spec\.md|Path\('[^']*spec\.md'\)|spec\.md' <<)", k["cmd"]) and "inbox/" not in k["cmd"][:400]:
                body = k["cmd"]
                writes.append({"call_ord": c["ord"], "ord": k["ord"], "ts": k["ts"], "chars": len(body),
                               "has_transition_header": "In state" in body and "Guard" in body,
                               "has_other_state_line": "Other state" in body,
                               "message_table_lines": len([l for l in body.split("\n") if l.lstrip().startswith("|") and "|" in l[1:]])})
    # any model-written text (JS inputs) naming the header, outside the writes above
    mentions = [c["ord"] for c in R["calls"] if "In state" in c["input"] and "Guard" in c["input"]]
    spec_final = glob.glob(os.path.join(top, ".shiploop-runs/*/worktree/docs/shiploop/spec.md"))
    fin = None
    if spec_final:
        t = open(spec_final[0], encoding="utf-8").read()
        fin = {"path": spec_final[0], "chars": len(t), "has_transition_header": "In state" in t and "Guard" in t,
               "has_other_state_line": "Other state" in t,
               "headings": [l[:80] for l in t.split("\n") if l.startswith("#")]}
    res["spec_table"] = {"window": [s0, s1], "share": [wc["chars_given"], len(spk), wc["fraction"]],
                         "duty9_lines": [d9, d10 - 1], "duty9": rows, "phrases": sphr, "reads": reads,
                         "spec_md_writes": writes, "js_inputs_naming_header": mentions, "final": fin}
    # 6. truncation markers, and a scan for machine inventories in what the model was given
    res["truncation_markers"] = [{"ord": o["ord"], "marker": m.group(0)} for o in R["outputs"] for it in o["items"]
                                 for m in re.finditer(r"…\d+ tokens truncated…|Warning: truncated output \(original token count: \d+\)", it)]
    flags = []
    for o in R["outputs"]:
        s = "\n".join(o["items"])
        n_app = len(re.findall(r"/Applications/[^\n/]+\.app", s)) + len(re.findall(r"^[^\n/]{1,60}\.app$", s, re.M))
        n_home = len(re.findall(r"/Users/(?!dadleet/e2e-runs)[^\s'\"]+", s))
        if n_app >= 5 or n_home >= 20:
            flags.append({"ord": o["ord"], "app_entries": n_app, "paths_outside_run": n_home})
    res["inventory_flags"] = flags
    res["n_calls"] = len(R["calls"]); res["n_outputs"] = len(R["outputs"])
    res["unanswered_calls"] = [c["ord"] for c in R["calls"] if not c["out"]]
    return res


def report(name, r):
    print("=" * 30, name)
    print("rollout", r["rollout"])
    print("calls", r["n_calls"], "outputs", r["n_outputs"], "calls with no output", r["unanswered_calls"])
    print("-- 1. share of each stage's packet given while the stage was current")
    for st, s in r["stages"].items():
        print(f"  {st:14s} packet {s['chars']:6d} chars {s['lines']:4d} lines | given {s['given']:6d} ({s['fraction']:.0%})"
              f" | outputs {s['window_outputs']}")
        print(f"       given lines: {', '.join(s['given_spans'])}")
        if "given_not_via_refusal_or_source" in s:
            g = s["given_not_via_refusal_or_source"]
            print(f"       given by packet text alone (no line counted that came only with a refusal or a source read): {g} ({g / s['chars']:.0%})")
        for k, v in (s.get("by_source") or {}).items():
            print(f"       via {k}: {v['chars']} chars, lines {', '.join(v['spans'])}")
    print("-- 2. phrases: given (tool outputs) / model-written / in plan packet (lines) | raw cmd output, NOT given")
    for p in r["phrases"]:
        print(f"  [{p['group']}] {p['phrase'][:80]!r}")
        print(f"       given={p['tool_output_count']} {p['tool_output_ords']} model={p['model_written_count']} {p['model_written_ords']}"
              f" packet={p['plan_packet_count']} lines {p['plan_packet_lines']} | raw={p['raw_command_output_count_NOT_given']}"
              f" | base/request messages={p['other_given_count']}")
        for o, s in p["sources"].items():
            print(f"       out {o}: {'; '.join(s)}")
    print("-- 3. plan window (call ords)", r["plan_window"])
    for c in r["plan_calls"]:
        print(f"  call {c['call_ord']} {c['call_ts'][11:23]} -> out {c['out_ord']} {(c['out_ts'] or '')[11:23]}: given {c['given_chars']} chars,"
              f" plan-packet lines {c.get('plan_chars', 0)} chars")
        print(f"       js: {c['js']}")
        for k in c["inner"]:
            print(f"       cmd {k['ord']} {k['ts'][11:23]} exit {k['exit']} raw {k['raw_chars']:6d} [{k['kind']}] {k['cmd']}")
        for k, v in c["plan_lines"].items():
            print(f"       plan packet lines via {k}: {v['chars']} chars, lines {', '.join(v['spans'])}")
    print("-- 3b. check/complete in the plan window")
    for s in r["shiploop_cmds"]:
        print(f"  call {s['call_ord']} cmd {s['ord']} {s['ts']} {s['verb']} {s['action']} exit {s['exit']} raw {s['raw_chars']}"
              f" lines {s['lines']}" + (f" | {s.get('seconds_to_accepted_plan_complete')} s to the accepted plan complete"
                                         if 'seconds_to_accepted_plan_complete' in s else ""))
        print(f"       first line: {s['first_line'][:2000]}")
        for m in s["lines_not_fully_given"]:
            print(f"       NOT fully given: raw line {m['line']} ({m['chars']} chars, {m['given_prefix']} given): {m['starts']!r}")
    print("-- 4. submitted plan results")
    for s in r["submissions"]:
        print(f"  call {s['call_ord']} cmd {s['ord']} {s['ts']} chars {s['chars']} rows {s['n_rows']} work_items {s['work_items']}")
        print(f"       yes rows: {s['rows_yes']}")
        print(f"       messaging: {json.dumps(s['messaging'])}")
        print(f"       observability: {json.dumps(s['observability'])}")
        if "changed_rows" in s:
            print(f"       yes->no: {s['yes_to_no']}")
            for ch in s["changed_rows"]:
                print(f"       changed {ch['row']}: {json.dumps(ch['before'])} -> {json.dumps(ch['after'])}")
    print("-- 4b. architecture.md writes (model-written commands)")
    for e in r["arch_edits"]:
        print(f"  call {e['call_ord']} cmd {e['ord']} {e['ts']} {e['mode']} chars {e['chars']}")
        for h in e["headings_written"]:
            print(f"       heading: {h}")
        for t in e["table_header"]:
            print(f"       table header: {t}")
        for t in e["replacements"]:
            print(f"       {t}")
    fa = r.get("final_architecture")
    if fa:
        print(f"  final {fa['path']} {fa['chars']} chars; Messages header: {fa['messages_header']}; rows {fa['messages_rows']}")
        print("       headings: " + " / ".join(f"L{i} {h}" for i, h in fa["headings"]))
    st = r["spec_table"]
    print("-- 8. spec stage: the transition table")
    print(f"  spec window outputs from {st['window'][0]} to before {st['window'][1]}; spec packet given {st['share'][0]}/{st['share'][1]} ({st['share'][2]:.0%})")
    print("  spec packet reads in the window:")
    for rd in st["reads"]:
        print(f"    call {rd['call_ord']} -> out {rd['out_ord']}: {rd['spec_chars']} spec chars, lines {', '.join(rd['spans'])}")
        print(f"         js: {rd['js']}")
        for k in rd["inner"]:
            print(f"         cmd: {k}")
    print(f"  duty 9 = packet lines {st['duty9_lines'][0]}-{st['duty9_lines'][1]}:")
    for d in st["duty9"]:
        print(f"    line {d['line']:3d} {d['given']:4d}/{d['chars']:4d} given  {d['starts']!r}  {'; '.join(d['sources'])}")
    for p in st["phrases"]:
        print(f"  phrase {p['phrase'][:70]!r}: packet {p['packet_count']}, given in spec window {p['given_in_spec_window']},"
              f" whole session {p['given_whole_session']}, model-written {p['model_written']}")
    print("  spec.md writes (whole session):")
    for w in st["spec_md_writes"]:
        print(f"    call {w['call_ord']} cmd {w['ord']} {w['ts']} chars {w['chars']} transition header {w['has_transition_header']}"
              f" 'Other state' {w['has_other_state_line']} table lines {w['message_table_lines']}")
    print(f"  model JS inputs naming 'In state' and 'Guard': {st['js_inputs_naming_header']}")
    if st["final"]:
        f = st["final"]
        print(f"  final spec.md {f['chars']} chars: transition header {f['has_transition_header']}, 'Other state' {f['has_other_state_line']}")
        print("    headings: " + " / ".join(f["headings"]))
    print("-- 6. truncation markers", r["truncation_markers"])
    print("-- 7. outputs that look like a machine inventory (counts only)", r["inventory_flags"])


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    allres = {}
    for top in sys.argv[1:]:
        allres[os.path.basename(top.rstrip("/"))] = analyse2(top)
    json.dump(allres, open(os.path.join(here, "given2.json"), "w"), indent=1, default=list)
    for name, r in allres.items():
        report(name, r)
