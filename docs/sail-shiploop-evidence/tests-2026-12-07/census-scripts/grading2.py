#!/usr/bin/env python3
"""Product-only mutation ratio (exclude test-harness scripts the harness also mutated) and survivors by product function."""
import json, sys, collections, re
sys.path.insert(0, sys.argv[2]); from grading import enclosing
for label, root in (l.split() for l in open(sys.argv[1])):
    r = json.load(open(f'{root}/result.json')); m = (r.get('quality') or {}).get('mutation') or {}
    pf = m.get('per_file') or {}
    prod = {f: d for f, d in pf.items() if not re.match(r'(scripts|e2e|test)/', f)}
    s = sum(d['sites'] for d in prod.values()); k = sum(d['killed'] for d in prod.values()); t = sum(d['timeout'] for d in prod.values())
    g = collections.Counter((x['file'], enclosing(f"{root}/work/{x['file']}", x['line'])) for x in m.get('survivors') or [] if x['file'] in prod)
    print(label, f"product sites={s} killed={k} timeout={t} ratio={k/s if s else None:.3f}" if s else f"{label} no mutation: keys={list((r.get('quality') or {}).keys())} mut={str(m)[:300]}", dict(g))
