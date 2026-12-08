#!/usr/bin/env python3
"""Per build: planned test cases with a 'mock' field, planned cases whose red reason is only 'module/file missing',
and level implied by oracle wording (unit/component/vm/http/chrome/spawn)."""
import sys, re, json, glob, collections
def load(f):
    t = open(f).read(); return json.loads(re.search(r'```shiploop-state\s*(\{.*\})\s*```', t, re.S).group(1))
for label, root in (l.split() for l in open(sys.argv[1])):
    R = glob.glob(root + '/.shiploop-runs/work-*/run')[0]
    tcs = []
    for f in glob.glob(R + '/results/*.md'):
        d = load(f)
        if d['stage'] == 'test-spec': tcs += d['result'].get('test_cases', [])
    mock = [t['id'] for t in tcs if t.get('mock')]
    missing_red = sum(1 for t in tcs if re.search(r'MODULE_NOT_FOUND|does not exist|not exist|missing|ENOENT|Cannot find', t.get('red',''), re.I))
    imp = collections.Counter()
    for t in tcs:
        o = (t.get('oracle','') + ' ' + t.get('green','')).lower()
        lvl = 'B' if re.search(r'chrome|cdp|browser', o) else 'S' if re.search(r'spawn|child process|subprocess|node server\.js', o) else 'V' if re.search(r'node:vm|vm sandbox|stub dom|mock dom', o) else 'C' if re.search(r'http|fetch|127\.0\.0\.1|ephemeral|get /|post /', o) else 'U'
        imp[lvl] += 1
    print(f'{label}: planned={len(tcs)} with_mock_field={len(mock)} {mock} red_only_missing_module={missing_red} implied_levels={dict(imp)}')
