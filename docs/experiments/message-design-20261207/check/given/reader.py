#!/usr/bin/env python3
"""Read-only reader: what a Codex-host ShipLoop session's model was GIVEN, per stage packet.

Usage: python3 -I reader.py <run-top-folder> [<run-top-folder> ...]  -> writes given.json next to this script
       and prints a text report.

Record shapes in the Codex rollout (home/.codex/sessions/.../rollout-*.jsonl):
  - response_item / custom_tool_call        : the model's tool call (tool "exec"; `input` is JS the model wrote).
  - response_item / custom_tool_call_output : what the tool returned to the model (`output` = list of
                                              {type: input_text, text}); only what the JS passed to text().
  - response_item / message role=assistant  : the model's own messages (output_text).
  - response_item / message role=developer|user : instructions given to the model (base, skills, request).
  - response_item / reasoning               : encrypted; summary empty (unreadable).
  - event_msg / item_completed CommandExecution : each inner shell command the JS ran, with its FULL
                                              aggregated_output. NOT what the model got (only text() is).
"""
import json, re, sys, os, glob, bisect

PHRASES = [
    ("spec", "Message | From -> To | In state | Guard | State after | Otherwise"),
    ("spec", "Other state: one line saying why it needs none."),
    ("spec", "which message failed, why, and for which request"),
    ("discovery", "Observability in place: none found (checked:"),
    ("plan", "write `### Messages`, one row per message"),
    ("plan", "Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost"),
    ("plan", "Handle what a message leads to in the same call and transaction, unless"),
    ("plan", "name which of the four holds"),
    ("plan", "A message needs no queue, broker or socket"),
    ("plan", "- observability: an AD-<n>."),
    ("plan", "design this floor and no more"),
    ("plan", "add no collector, agent, dashboard, alerting service or paid dependency"),
    ("plan", "`messaging` applies wherever the item sends or handles a message in `### Messages`"),
    ("plan", "### Design basis"),
    ("plan", "After a push, poll gap or reconnect, read authoritative state back."),
    ("plan", "Decide the interaction structure"),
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
                cmds.append({"ord": o, "cmd": cmd[-1] if isinstance(cmd, list) else str(cmd),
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


def section_heads(packet_text):
    """Line numbers of recognizable section markers, to name parts of a packet."""
    heads = []
    for i, ln in enumerate(packet_text.split("\n"), 1):
        if re.match(r"^(Goal:|Done when|Checked by:|Current stage guidance:|Result template:|References \(symbols|"
                    r"Owner rule:|Inputs|Stage duties|Duties|#+ |----- BEGIN|----- END|\d+\. )", ln):
            heads.append((i, ln[:90]))
    return heads


def analyse(top):
    R = load_run(top)
    P = R["packets"]
    out_views = [(o["ord"], [v for it in o["items"] for v in views(it)]) for o in R["outputs"]]
    model_texts = [(c["ord"], model_views(c["input"])) for c in R["calls"]] + \
                  [(m["ord"], model_views(m["text"])) for m in R["msgs"]]
    other_given = [(g["ord"], [norm(g["text"])]) for g in R["given_other"]]
    result = {"top": top, "rollout": R["rollout"], "rundir": R["rundir"], "stages": {}, "phrases": [],
              "plan_commands": []}
    for st in STAGES:
        pk = P[st]
        others = set()
        for k, q in P.items():
            if k != st:
                others |= {norm(x) for x in q["text"].split("\n")}
        cov = coverage(pk["text"], out_views, others)
        # how read: which calls touched the packet path or id
        reads = []
        for c in R["calls"]:
            for k in c["cmds"]:
                if pk["id"] in k["cmd"]:
                    reads.append({"call_ord": c["ord"], "cmd": k["cmd"][:300], "raw_chars": k["raw_chars"]})
        cov_by_ord = {}
        for r in cov["line_detail"]:
            for o in r["by"]:
                cov_by_ord[o] = cov_by_ord.get(o, 0) + (r["cov"] if len(r["by"]) == 1 else 0)
        result["stages"][st] = {
            "packet": pk["path"], "action": pk["id"], "chars": len(pk["text"]),
            "lines": cov["lines"], "chars_given": cov["chars_given"], "fraction": cov["fraction"],
            "unique_lines_chars": cov["unique_lines_chars"], "unique_given_chars": cov["unique_given_chars"],
            "unique_fraction": cov["unique_fraction"],
            "ranges": [{k: v for k, v in g.items()} for g in cov["ranges"]],
            "outputs_covering": sorted({o for r in cov["line_detail"] for o in r["by"]}),
            "sections": section_heads(pk["text"]),
            "commands_naming_packet": reads,
        }
        result["stages"][st]["_lines"] = [{"i": r["i"], "cov": r["cov"], "len": r["len"], "by": r["by"]}
                                          for r in cov["line_detail"]]
    # stage windows: outputs from the first that names this packet's action id up to (not including)
    # the first that names the next main stage's action id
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
        per_out = {}
        for r in wc["line_detail"]:
            for o in r["by"]:
                per_out.setdefault(o, []).append(r["i"])
        def spans(ls):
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
            return ["L%d" % a if a == b else "L%d-%d" % (a, b) for a, b in out]
        S = result["stages"][st]
        S["window_outputs"] = [o for o, _ in wv]
        S["window_chars_given"] = wc["chars_given"]
        S["window_fraction"] = wc["fraction"]
        S["window_unique_given_chars"] = wc["unique_given_chars"]
        S["window_unique_fraction"] = wc["unique_fraction"]
        S["window_ranges"] = [{k: v for k, v in g.items()} for g in wc["ranges"]]
        S["window_lines_by_output"] = {str(o): spans(ls) for o, ls in sorted(per_out.items())}
        S["_wlines"] = [{"i": r["i"], "cov": r["cov"], "len": r["len"], "by": r["by"]} for r in wc["line_detail"]]
    for st, ph in PHRASES:
        npk = norm(P[st]["text"])
        in_packets = [k for k, q in P.items() if norm(ph) in norm(q["text"])]
        outs = [(o, count_in(vs, ph)) for o, vs in out_views]
        mods = [(o, count_in(vs, ph)) for o, vs in model_texts]
        oth = [(o, count_in(vs, ph)) for o, vs in other_given]
        # which packet lines carry the phrase, and how much of those lines reached the model in the stage window
        txt = P[st]["text"]; lines = txt.split("\n"); starts = []; off = 0
        for ln in lines:
            starts.append(off); off += len(ln) + 1
        loc = []
        # map normalized-phrase position back to raw lines by searching a whitespace-flexible regex
        rx = re.compile(r"\s+".join(re.escape(w) for w in norm(ph).split(" ")))
        for m in rx.finditer(txt):
            a = bisect.bisect_right(starts, m.start()) - 1
            b = bisect.bisect_right(starts, m.end() - 1) - 1
            wl = result["stages"][st]["_wlines"]
            loc.append({"lines": [a + 1, b + 1],
                        "window_cov": [(wl[i]["cov"], wl[i]["len"], wl[i]["by"]) for i in range(a, b + 1)]})
        result["phrases"].append({
            "packet_lines": loc,
            "stage": st, "phrase": ph,
            "in_stage_packet": norm(ph) in npk,
            "stage_packet_count": npk.count(norm(ph)),
            "in_packets": in_packets,
            "tool_output_count": sum(c for _, c in outs),
            "tool_output_ords": [o for o, c in outs if c],
            "model_written_count": sum(c for _, c in mods),
            "model_written_ords": [o for o, c in mods if c],
            "other_given_count": sum(c for _, c in oth),
        })
    # plan window: from the call whose output first names the plan action to the call whose output
    # first shows the plan's improve packet (plan accepted)
    plan_id = P["plan"]["id"]
    imp = P.get("improve:the plan result")
    start = end = None
    for c in R["calls"]:
        txt = "\n".join(c["out"]["items"]) if c["out"] else ""
        if start is None and plan_id in txt:
            start = c["ord"]
        if imp and start is not None and ("improve | revision %d | the plan result" % imp["rev"]) in txt:
            end = c["ord"]
            break
    plan_lines = result["stages"]["plan"]["_lines"]
    for c in R["calls"]:
        if start is None or c["ord"] < start or (end is not None and c["ord"] > end):
            continue
        given_plan = sum(l["cov"] for l in plan_lines if c["out"] and c["out"]["ord"] in l["by"])
        result["plan_commands"].append({
            "call_ord": c["ord"], "output_ord": c["out"]["ord"] if c["out"] else None,
            "js_input": c["input"][:1200],
            "given_chars": c["out"]["chars"] if c["out"] else 0,
            "given_plan_packet_chars": given_plan,
            "inner_commands": [{"cmd": k["cmd"][:400], "raw_chars": k["raw_chars"], "exit": k["exit"]}
                               for k in c["cmds"]],
        })
    result["plan_window"] = [start, end]
    # notes: model statements about truncation / reading; truncation markers in outputs
    notes = []
    for o in R["outputs"]:
        for it in o["items"]:
            for m in re.finditer(r"…\d+ tokens truncated…|Warning: truncated output \(original token count: \d+\)", it):
                notes.append({"ord": o["ord"], "marker": m.group(0)})
    result["truncation_markers"] = notes
    result["assistant_messages"] = [{"ord": m["ord"], "text": m["text"][:600]} for m in R["msgs"]]
    result["n_calls"] = len(R["calls"])
    result["output_sizes"] = [{"ord": o["ord"], "chars": o["chars"]} for o in R["outputs"]]
    return result


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    allres = {}
    for top in sys.argv[1:]:
        res = analyse(top)
        allres[os.path.basename(top.rstrip("/"))] = res
    json.dump(allres, open(os.path.join(here, "given.json"), "w"), indent=1, default=list)
    for name, res in allres.items():
        print("=" * 30, name)
        for st, s in res["stages"].items():
            print(f"{st:14s} packet {s['chars']:6d} chars {s['lines']:4d} lines | given {s['chars_given']:6d} "
                  f"({s['fraction']:.0%}) | stage-unique lines {s['unique_given_chars']}/{s['unique_lines_chars']} "
                  f"({(s['unique_fraction'] or 0):.0%}) | outputs {s['outputs_covering']}")
            for g in s["ranges"]:
                print(f"     L{g['from']}-{g['to']} chars {g['char_from']}-{g['char_to']} {g['kind']}"
                      f" cov={g['cov']}/{g['chars']} by={g['by']} partial={g['partial_lines'][:8]}")
            for r in s["commands_naming_packet"]:
                print("     read: call", r["call_ord"], r["raw_chars"], r["cmd"][:160].replace("\n", " | "))
        print("-- windows")
        for st, s in res["stages"].items():
            print(f"{st:14s} window outputs {s['window_outputs']} given {s['window_chars_given']} ({s['window_fraction']:.0%})"
                  f" unique {s['window_unique_given_chars']}/{s['unique_lines_chars']} ({(s['window_unique_fraction'] or 0):.0%})")
            print("     given ranges: " + "; ".join(f"L{g['from']}-{g['to']}({g['cov']}/{g['chars']}c)" for g in s["window_ranges"] if g["kind"] == "given"))
            print("     NOT given:    " + "; ".join(f"L{g['from']}-{g['to']}({g['chars']}c)" for g in s["window_ranges"] if g["kind"] != "given"))
            for o, sp in s["window_lines_by_output"].items():
                print(f"     out {o}: {', '.join(sp)}")
        print("-- phrases")
        for p in res["phrases"]:
            print(f"  [{p['stage']}] out={p['tool_output_count']} {p['tool_output_ords']} model={p['model_written_count']}"
                  f" {p['model_written_ords']} inPacket={p['in_stage_packet']}({p['stage_packet_count']})"
                  f" otherGiven={p['other_given_count']} packets={p['in_packets']} :: {p['phrase'][:70]}")
            for l in p["packet_lines"]:
                print("        packet lines", l["lines"], "window cov", l["window_cov"])
        print("-- plan window", res["plan_window"])
        for c in res["plan_commands"]:
            print(f"  call {c['call_ord']} -> out {c['output_ord']}: given {c['given_chars']} chars, of which plan-packet "
                  f"lines {c['given_plan_packet_chars']}")
            for k in c["inner_commands"]:
                print(f"      raw {k['raw_chars']:6d} exit {k['exit']}: {k['cmd'][:200]!r}")
        print("-- truncation markers", res["truncation_markers"])
