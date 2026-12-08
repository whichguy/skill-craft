#!/usr/bin/env python3
"""Harness grading per build: mutation totals, per-file, survivors mapped to enclosing function, and result.json checks."""
import json, re, sys, collections
FN = re.compile(r'^\s*(?:async\s+)?function\s+(\w+)|^\s*(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:function|\(|\w+\s*=>)|^\s{0,4}(\w+)\s*\([^)]*\)\s*\{|^\s*(\w+)\s*:\s*(?:async\s*)?(?:function|\()')
def enclosing(path, line):
    try: L = open(path, encoding='utf8').read().split('\n')
    except Exception: return '?'
    for i in range(min(line-1, len(L)-1), -1, -1):
        m = FN.match(L[i])
        if m and not re.match(r'\s*(if|for|while|switch|catch|return)\b', L[i]):
            return next(g for g in m.groups() if g)
    return '(top)'
def main():
  for label, root in (l.split() for l in open(sys.argv[1])):
    r = json.load(open(f'{root}/result.json')); q = r.get('quality') or {}; m = q.get('mutation') or {}
    print(f'===== {label}  shiploop={r.get("versions",{}).get("shiploop_version")} host={r.get("host")} model={r.get("model")} pass={r.get("pass")}')
    print(f"  mutation: sites={m.get('sites')} killed={m.get('killed')} timeout={m.get('timeout')} port_refused={m.get('port_refused')} survived={m.get('survived')} invalid={m.get('invalid')} not_run={m.get('not_run')} ratio={m.get('ratio')} baseline_tests={m.get('baseline',{}).get('tests')} cmd={m.get('command')}")
    for f, d in (m.get('per_file') or {}).items():
        print(f"    {f}: sites={d['sites']} killed={d['killed']} timeout={d['timeout']} survived={d['survived']} loaded={d['loaded_by_tests']}")
    for u in m.get('uncovered') or []: print('    uncovered:', u)
    g = collections.Counter(); ex = []
    for s in m.get('survivors') or []:
        fn = enclosing(f"{root}/work/{s['file']}", s['line']); g[(s['file'], fn)] += 1
        src = open(f"{root}/work/{s['file']}", encoding='utf8').read().split('\n')[s['line']-1].strip()[:90]
        ex.append(f"{s['file']}:{s['line']} {fn} {s['op']} '{s['from']}'->'{s['to']}' | {src}")
    print('    survivors by file/function:', dict(g))
    for e in ex: print('      ', e)
    ch = r.get('checks') or []
    print(f"  checks: {sum(1 for c in ch if c.get('pass'))}/{len(ch)} passed; held_out_seen={q.get('held_out_seen')} ({(q.get('unmeasured') or {}).get('held_out_seen','')[:70]})")
    for c in ch: print(f"    {'PASS' if c.get('pass') else 'FAIL'} {c.get('command','')[:230]}")

if __name__ == '__main__':
    main()
