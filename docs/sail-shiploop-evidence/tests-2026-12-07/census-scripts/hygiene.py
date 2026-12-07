#!/usr/bin/env python3
"""Hygiene per build: sleep waits, all setTimeout uses, per-test timeout options, teardown hooks, fixed ports,
helper functions defined in more than one test file (copied), shared helper modules, Math.random in tests."""
import sys, re, subprocess, collections
for label, root in (l.split() for l in open(sys.argv[1])):
    w = root + '/work'
    files = [f for f in subprocess.run(['git','-C',w,'ls-files'],capture_output=True,text=True).stdout.split() if re.match(r'(test|e2e|scripts)/', f)]
    src = {f: open(f'{w}/{f}', encoding='utf8').read() for f in files}
    sleeps = {f: len(re.findall(r'new Promise\(\s*\(?\s*(r|res|resolve)\s*\)?\s*=>\s*setTimeout\(\s*\1\s*,\s*\d+', s)) for f, s in src.items()}
    stall = {f: s.count('setTimeout(') for f, s in src.items()}
    tmo = sum(len(re.findall(r'\{\s*timeout:\s*\d', s)) for s in src.values())
    teardown = sum(len(re.findall(r't\.after\(|\bafter\(|afterEach\(|finally\s*\{', s)) for s in src.values())
    fixed = sorted(set(m for s in src.values() for m in re.findall(r'(?:listen\(|PORT:\s*[\'"]?|port\s*=\s*)(\d{4,5})', s)))
    fnames = collections.defaultdict(set)
    for f, s in src.items():
        for m in re.findall(r'^(?:async\s+)?function\s+(\w+)|^const\s+(\w+)\s*=\s*(?:async\s*)?\(', s, re.M):
            fnames[next(x for x in m if x)].add(f)
    copied = {k: sorted(v) for k, v in fnames.items() if len(v) > 1}
    shared = sorted(set(m for s in src.values() for m in re.findall(r"require\('\.\/(\w[\w./-]*)'\)", s)))
    rnd = sum(s.count('Math.random') for s in src.values())
    print(f'{label}: sleep-waits={sum(sleeps.values())} {dict((k,v) for k,v in sleeps.items() if v)} | setTimeout uses={sum(stall.values())} | per-test timeout opts={tmo} | teardown hooks={teardown} | fixed ports={fixed} | Math.random in tests={rnd} | local helper modules={shared} | copied helpers={copied}')
