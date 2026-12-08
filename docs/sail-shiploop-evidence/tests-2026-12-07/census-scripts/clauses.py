#!/usr/bin/env python3
"""For each build and clause, the cases whose code mentions the clause, with the case level from classes.txt.
A mention is not proof of exercise; B/S hits for UI clauses are printed with the matching line for manual reading."""
import sys, re, subprocess, collections
sys.path.insert(0, sys.argv[3]); from segment_lib import cases_with_text
cls = {}
for l in open(sys.argv[2]):
    if l.strip() and not l.startswith('#'):
        b, loc, lv, pol, dbl = l.rstrip('\n').split('|'); cls[(b, loc)] = lv
CL = {
 'contrast': r'contrast|WCAG|luminance',
 'reduced-motion': r'reduced-motion|reducedMotion',
 'dark-theme': r'prefers-color-scheme|data-theme|dark',
 'focus-visible': r'focus-visible|:focus',
 'keyboard-nav': r'Arrow(Right|Left|Up|Down)|keydown|Tab\b',
 'overflow-375/1280': r'375|1280|scrollWidth|overflow',
 'loading-state': r'[Ll]oading',
 'aria-live': r'aria-live',
 'ui-error-banner': r'error-banner|errorBanner|role="alert"|status-banner.*error|banner.*(fail|error)|\.error\b.*textContent|network',
 'ui-inflight-lock': r'isPending|in-flight|inFlight|in flight|concurrent click|pending',
 'ui-new-game': r'[Nn]ew[ -]?[Gg]ame|Play Again|new-game',
 'repeat-shot/duplicate': r'duplicate|repeat|alreadyFired|ALREADY_FIRED|already',
 'game-over-handling': r'gameOver|GAME_OVER|winner',
 'post-gameover-refusal': r'409|GAME_OVER|after gameOver|post-gameOver|postWin|subsequent|after.*winner|winner lock|locks further',
 'body-size-413': r'413|16384|16 \* 1024|64 \* 1024|MAX_BODY',
 'unknown-route-404': r'unknown|/nope|not-found|/api/unknown|/does-not-exist|unknown-route',
 'malformed-json': r'malformed|not json|\{bad|invalid JSON|\'\{\'|"\{"|\{not|JSON\.parse',
 'wrong-method-405': r'405',
 'concurrent-games': r'isolat|independent|concurrent|distinct|two games|second game|games\.',
 'store-eviction': r'evict|maxGames|MAX_GAMES|capacity',
 'invalid-PORT': r'65536|Invalid PORT|RangeError|PORT=invalid|badPort|-1',
 'no-coordinate-leak': r'leak|cells.*undefined|not.*ship coord|no ship|coordinates|hasOwnProperty\(.cells|JSON\.stringify\(.*\)\.includes',
 'mandatory-jump': r'mandatory|must jump|forced',
 'multi-jump': r'multi|chain|mustContinue',
 'king': r'king',
}
for label, root in (l.split() for l in open(sys.argv[1])):
    w = root + '/work'
    files = [f for f in subprocess.run(['git','-C',w,'ls-files'],capture_output=True,text=True).stdout.split() if re.match(r'(test|e2e|scripts)/', f)]
    hits = collections.defaultdict(list)
    for f in files:
        cs = cases_with_text(f'{w}/{f}')
        if not cs: cs = [dict(line=0, sub=False, name='(plain script)', text=open(f'{w}/{f}', encoding='utf8').read())]
        for c in cs:
            loc = f"{f}:{c['line']}"; lv = cls.get((label, loc))
            if lv is None: continue  # parent of subtests
            for k, p in CL.items():
                if re.search(p, c['text']): hits[k].append(lv)
    order = 'BSCVUT'
    print('=====', label)
    for k in CL:
        lv = hits.get(k, [])
        best = next((x for x in order if any(x in v.split('+') or v.startswith(x) for v in lv)), '-')
        print(f'  {k:24} strongest-mention={best} levels={sorted(lv)}')
