#!/usr/bin/env python3
"""System-test commands that point outside the delivered work tree (run scratch), and system-test catalogue rows per build."""
import sys, re, json, glob
for label, root in (l.split() for l in open(sys.argv[1])):
    R = glob.glob(root + '/.shiploop-runs/work-*/run')[0]
    for f in glob.glob(R + '/results/*.md'):
        d = json.loads(re.search(r'```shiploop-state\s*(\{.*\})\s*```', open(f).read(), re.S).group(1))
        if d['stage'] == 'system-test-author':
            for c in d['result'].get('system_commands', []):
                if 'scratch' in c.get('command','') or '.shiploop-runs' in c.get('command',''):
                    print(label, 'OUTSIDE-WORK:', c.get('ids'), c['command'][-90:])
            rows = [l for l in d['result'].get('summary','').split('\n') if re.match(r'\|\s*(SYS|ST|T-|RB|TC|E2E)', l)]
            print(label, 'catalogue rows:', [r.split('|')[1].strip() for r in rows])
