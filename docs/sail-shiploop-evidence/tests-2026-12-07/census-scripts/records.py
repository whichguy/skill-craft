#!/usr/bin/env python3
"""ShipLoop run records per build: strategy layers, test-spec planned cases (ids, stated level, requirement),
presence of each planned id in the delivered test code, system-test catalogue, red-on-base and ShipLoop's own mutation samples."""
import sys, re, json, glob, subprocess, collections
def load(f):
    t = open(f).read(); m = re.search(r'```shiploop-state\s*(\{.*\})\s*```', t, re.S); return json.loads(m.group(1))
LV = re.compile(r'`(unit|component|integration|system|e2e|browser|contract|http|ui|smoke|acceptance)`|\((unit|component|integration|system|e2e)[,)]', re.I)
for label, root in (l.split() for l in open(sys.argv[1])):
    R = glob.glob(root + '/.shiploop-runs/work-*/run')[0]; W = root + '/work'
    files = [f for f in subprocess.run(['git','-C',W,'ls-files'],capture_output=True,text=True).stdout.split() if re.match(r'(test|e2e|scripts)/', f)]
    code = '\n'.join(open(f'{W}/{f}', encoding='utf8').read() for f in files)
    res = {}
    for f in glob.glob(R + '/results/*.md'):
        d = load(f); res.setdefault(d['stage'], []).append((f.split('/')[-1][:-3], d['result']))
    print(f'===== {label}')
    for a, r in res.get('test-strategy', []):
        print('  strategy layers:', [(x.get('layer'), x.get('code'), x.get('status')) for x in r.get('test_layers', [])])
    planned = []
    for a, r in sorted(res.get('test-spec', []), key=lambda x: x[0]):
        tcs = r.get('test_cases', [])
        lv = collections.Counter()
        for tc in tcs:
            m = LV.search(tc.get('oracle','') + ' ' + tc.get('green',''))
            lv[(m.group(1) or m.group(2)).lower() if m else 'unstated'] += 1
            planned.append(tc['id'])
        ids = [tc['id'] for tc in tcs]
        print(f'  test-spec {a[:12]}: {len(tcs)} cases {ids} levels={dict(lv)} reqs={sorted(set(str(tc.get("requirement")) for tc in tcs))} assumptions={[x.get("id")+":"+x.get("due_stage","")+":"+x.get("disposition","") for x in r.get("assumptions",[])]}')
    present = [i for i in planned if re.search(r'(?<![\w-])' + re.escape(i) + r'(?![\w])', code)]
    print(f'  planned ids found in test code: {len(present)}/{len(planned)}; missing={[i for i in planned if i not in present]}')
    for a, r in res.get('system-test-author', []):
        cat = [l.strip()[:200] for l in r.get('summary','').split('\n') if re.match(r'\s*-\s*(SYS|ST|T-|RB|E2E)', l.strip())]
        print('  system-test-author commands:', [(c.get('command','')[:90], c.get('ids'), c.get('suite'), c.get('host_dependent')) for c in r.get('system_commands', [])])
        for c in cat: print('    catalogue:', c)
    for a, r in res.get('system-test', []):
        print('  system-test headline:', r.get('headline','')[:300])
    for a, r in sorted(res.get('test', []), key=lambda x: x[0]):
        red = glob.glob(f'{R}/tests/{a}-red-check.md'); mut = glob.glob(f'{R}/tests/{a}-mutation-check.md')
        rs = ''
        if red:
            d = load(red[0]); rs = '; '.join(f"{x['status']} exit={x['exit']} ids={collections.Counter(x.get('id_outcomes',{}).values())} loadfail={x.get('load_failure_names')}" for x in d.get('runs', []))
        ms = ''
        if mut:
            d = load(mut[0]); ms = f"candidates={d.get('candidates')} sample={d.get('sample_size')} killed={d.get('killed')} survived={d.get('survived')} not_run={d.get('not_run')} files={d.get('product_files')} disp={d.get('disposition')} statuses={dict(collections.Counter(m['status'] for m in d.get('mutants',[])))}"
        disp = [(m.get('mutant'), m.get('disposition')) for m in r.get('mutant_dispositions', [])]
        print(f'  test {a[:12]}: {r.get("headline","")[:140]}\n     red: {rs[:400]}\n     mutation: {ms}\n     dispositions: {disp}')
