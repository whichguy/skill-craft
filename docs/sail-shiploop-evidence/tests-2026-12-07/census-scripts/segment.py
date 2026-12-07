#!/usr/bin/env python3
"""Split each test file into test()/it()/t.test() cases; per case report line, name, assert count,
and keyword evidence used for level/double classification (verified by reading afterwards)."""
import re, subprocess, sys, json
START = re.compile(r'^(\s*)(?:await\s+)?(?:(t)\.test|test|it)(?:\.(skip|only|todo))?\(\s*([\'"`])(.*?)\4')
KW = {
 'spawn': r'\bspawn\(|execFile', 'listen': r'\.listen\(|startServer\(|start[A-Z]\w*Server|withServer|startTestServer|listenServer|startApp|bootServer',
 'fetch': r'\bfetch\(|http\.request|request\(', 'chrome': r'chrome|CDP|Runtime\.evaluate',
 'vm': r'\bvm\.|runInContext|runInNewContext|new Function|createContext', 'html_text': r'assert\.(match|ok)\(\s*html|html\.includes|\.includes\(\'<|assert\.match\(\s*(body|text|page|source|css)',
 'readsrc': r'readFileSync', 'rng': r'rng|seed|Seeded|layout:|makeFixture|fixed[A-Z]\w*Fleet|buildFixedShips|placements',
 'fake': r'fake|stub|mock|spy|Fake|Stub|Mock|throw new Error\(\'boom|injected', 'sleep': r'setTimeout',
}
def cases(path):
    lines = open(path, encoding='utf8').read().split('\n')
    starts = [(i, m) for i, l in enumerate(lines) if (m := START.match(l))]
    out = []
    for k, (i, m) in enumerate(starts):
        end = starts[k+1][0] if k+1 < len(starts) else len(lines)
        seg = '\n'.join(lines[i:end])
        a = len(re.findall(r'\bassert\.\w+\(|\bassert\(|\bt\.assert', seg))
        kws = [n for n, p in KW.items() if re.search(p, seg)]
        ids = sorted(set(re.findall(r'\b(?:R|NFR|TC|ST|SYS|T|TC_GAME|TC_SRV|SYS-API|SYS-UI|RB|RBC)[-_]\d+\b', m.group(5))))
        out.append(dict(line=i+1, sub=bool(m.group(2)), name=m.group(5)[:110], asserts=a, kw=kws, ids=ids))
    return out
for label, root in (l.split() for l in open(sys.argv[1])):
    w = root + '/work'
    files = subprocess.run(['git','-C',w,'ls-files'],capture_output=True,text=True).stdout.split()
    files = [f for f in files if re.match(r'(test|e2e|scripts)/', f)]
    print(f'===== {label}')
    for f in files:
        cs = cases(f'{w}/{f}')
        top = sum(1 for c in cs if not c['sub']); sub = sum(1 for c in cs if c['sub'])
        print(f'--- {f}: top={top} sub={sub} asserts={sum(c["asserts"] for c in cs)}')
        for c in cs:
            print(f"  L{c['line']:<4} {'  sub' if c['sub'] else 'test '} a={c['asserts']:<3} [{','.join(c['kw'])}] {c['name']}")
