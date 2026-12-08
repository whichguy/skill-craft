#!/usr/bin/env python3
"""Per case: lines that show a test double (injected rng/layout/store, fake DOM, stubbed fetch, monkeypatch, t.mock),
plus error/boundary assertion counts, to support manual classification."""
import sys, re, subprocess
sys.path.insert(0, sys.argv[2]); from segment_lib import cases_with_text
DBL = re.compile(r'makeSeededRng\(|Seeded|rng:\s*|rng\s*=|\(\)\s*=>\s*0\b|placeFleet\(\s*\(\)|layout:|createGame\(\{|buildFixed|makeFixture|makeFixed|placements|fetchMock|fetchStub|fetch:\s|createUiHarness|makeEl|getElementById:|matchMedia|prototype\.listen\s*=|t\.mock|mock\.method|htmlPath|store:\s*\{|throw new Error|createBoard\(|emptyBoard|setPiece|place\(|boardWith|withPieces|customBoard|board\[\d\]\[\d\]\s*=|state\.board|createGameFromBoard|fromBoard|loadGame|setBoard|createGame\(\s*\{|options\.board|initialBoard', re.I)
ERR = re.compile(r'assert\.(throws|rejects)|status,\s*4\d\d|status,\s*5\d\d|\b4\d\d\b|ok,\s*false|ok === false|error|invalid|reject|refus', re.I)
BND = re.compile(r'boundary|16384|16 ?\*\s*1024|64 ?\*\s*1024|maxGames|evict|65535|65536|corner|\(9,\s*9\)|\[9,\s*9\]|limit|>16|413', re.I)
for label, root in (l.split() for l in open(sys.argv[1])):
    w = root + '/work'
    files = [f for f in subprocess.run(['git','-C',w,'ls-files'],capture_output=True,text=True).stdout.split() if re.match(r'(test|e2e|scripts)/', f)]
    print('=====', label)
    for f in files:
        for c in cases_with_text(f'{w}/{f}'):
            d = sorted(set(m.group(0).strip()[:24] for m in DBL.finditer(c['text'])))
            e = len(ERR.findall(c['text'])); b = len(BND.findall(c['text']))
            print(f"  {f}:{c['line']} {'sub ' if c['sub'] else ''}{c['name'][:60]} | err={e} bnd={b} | dbl={d[:8]}")
