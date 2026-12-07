#!/usr/bin/env python3
"""Tally classes.txt per build: leaf cases, primary level, polarity, doubles; also which cases run under bare node --test."""
import sys, collections, re
rows = [l.rstrip('\n').split('|') for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')]
by = collections.defaultdict(list)
for b, loc, lv, pol, dbl in rows: by[b].append((loc, lv, pol, dbl))
def default_run(loc):  # bare `node --test` discovers files under test/ (and *.test.js anywhere)
    f = loc.split(':')[0]; return f.startswith('test/') or re.search(r'\.test\.[cm]?js$', f) is not None
print('build cases | U C S B T V U* | primary-level counts | H E Bd M | with double | in default run')
for b in sorted(by, key=lambda x: (x[0], x[2], x[3])):
    rs = by[b]; prim = collections.Counter(r[1].split('+')[0] for r in rs); anyl = collections.Counter(l for r in rs for l in set(r[1].split('+')))
    pol = collections.Counter(r[2] for r in rs); d = sum(1 for r in rs if r[3] != '-' and not r[3].startswith('- ')); dr = sum(1 for r in rs if default_run(r[0]))
    print(f"{b}: {len(rs)} | primary " + ' '.join(f'{k}={prim.get(k,0)}' for k in ['U','C','S','B','T','V','U*']) + ' | touching ' + ' '.join(f'{k}={anyl.get(k,0)}' for k in ['T','V']) + f" | H={pol['H']} E={pol['E']} Bd={pol['Bd']} M={pol['M']} | dbl={d} | default-run={dr}/{len(rs)} browser-in-default={'yes' if any(r[1].startswith('B') and default_run(r[0]) for r in rs) else 'no'}")
