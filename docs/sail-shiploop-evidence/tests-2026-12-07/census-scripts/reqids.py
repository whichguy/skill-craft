#!/usr/bin/env python3
"""Per build: cases whose name has a case id (TC/T/ST/SYS...), and cases whose name or body comment cites R-n/NFR-n; plus file-header citations."""
import sys, re, subprocess
sys.path.insert(0, sys.argv[2]); from segment_lib import cases_with_text
CID = re.compile(r'\b(TC|T|ST|SYS|TC_GAME|TC_SRV|SYS-API|SYS-UI|RB|RBC)[-_]\d+\b')
RID = re.compile(r'\b(?:R|NFR)-\d+\b')
for label, root in (l.split() for l in open(sys.argv[1])):
    w = root + '/work'
    files = [f for f in subprocess.run(['git','-C',w,'ls-files'],capture_output=True,text=True).stdout.split() if re.match(r'(test|e2e|scripts)/', f)]
    n = cid = rid_name = rid_body = 0; heads = []
    for f in files:
        src = open(f'{w}/{f}', encoding='utf8').read()
        h = RID.findall('\n'.join(src.split('\n')[:5]))
        if h: heads.append(f'{f}:{sorted(set(h))}')
        for c in cases_with_text(f'{w}/{f}'):
            n += 1; cid += bool(CID.search(c['name'])); rid_name += bool(RID.search(c['name']))
            rid_body += bool(RID.search(c['text']))
    print(f'{label}: cases(incl. parents)={n} case-id-in-name={cid} R/NFR-in-name={rid_name} R/NFR-anywhere-in-case={rid_body} file-header R ids={heads}')
