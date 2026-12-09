#!/usr/bin/env python3
"""Org safety for the experiment (rules 3 and 4).

  python3 org_safety.py backup                 export every row and every createable field of
                                               Account, Contact, Opportunity, Case, Lead to backup/<object>.json
  python3 org_safety.py compare                counts + sha256 of (Id, LastModifiedDate) of non-ZZT rows vs backup
  python3 org_safety.py leftovers [--since ISO] ZZT rows left in Account, Contact, Opportunity, Case, Lead, Task;
                                               with --since also any row created since then (any name)
Never restores or deletes anything.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import server as S  # noqa: E402

OBJECTS = ['Account', 'Contact', 'Opportunity', 'Case', 'Lead']
NAMEF = {'Account': ['Name'], 'Contact': ['LastName'], 'Opportunity': ['Name'], 'Case': ['Subject'],
         'Lead': ['LastName', 'Company'], 'Task': ['Subject']}
BACKUP = os.path.join(HERE, 'backup')


def is_zzt(obj, row):
    return any(str(row.get(f) or '').startswith('ZZT ') for f in NAMEF[obj])


def fingerprint(obj, rows):
    keep = sorted((r['Id'], r['LastModifiedDate']) for r in rows if not is_zzt(obj, r))
    h = hashlib.sha256('\n'.join('%s|%s' % k for k in keep).encode()).hexdigest()
    return len(keep), h, dict(keep)


def backup(sf):
    os.makedirs(BACKUP, exist_ok=True)
    out = {}
    for obj in OBJECTS:
        d = sf.describe(obj)
        fields = [f['name'] for f in d['fields'] if f['createable']]
        cols = ['Id', 'LastModifiedDate', 'CreatedDate'] + [f for f in fields if f not in ('Id', 'LastModifiedDate', 'CreatedDate')]
        rows = [S.strip_attributes(r) for r in sf.query_all('SELECT %s FROM %s' % (', '.join(cols), obj))]
        n, h, _ = fingerprint(obj, rows)
        json.dump({'object': obj, 'createable_fields': fields, 'rows': rows, 'count_all': len(rows),
                   'count_non_zzt': n, 'sha256_id_lastmodified_non_zzt': h},
                  open(os.path.join(BACKUP, obj + '.json'), 'w'), indent=1, ensure_ascii=False)
        out[obj] = {'rows': len(rows), 'non_zzt': n, 'sha256': h}
    print(json.dumps(out, indent=1))


def compare(sf):
    report = {}
    for obj in OBJECTS:
        b = json.load(open(os.path.join(BACKUP, obj + '.json')))
        before = {r['Id']: r['LastModifiedDate'] for r in b['rows'] if not is_zzt(obj, r)}
        rows = sf.query_all('SELECT Id, LastModifiedDate, %s FROM %s' % (', '.join(NAMEF[obj]), obj))
        n, h, now = fingerprint(obj, rows)
        report[obj] = {'count_before': len(before), 'count_after': n, 'hash_equal': h == b['sha256_id_lastmodified_non_zzt'],
                       'missing': sorted(set(before) - set(now)), 'new_non_zzt': sorted(set(now) - set(before)),
                       'modified': sorted(i for i in before if i in now and now[i] != before[i])}
    print(json.dumps(report, indent=1))
    return report


def leftovers(sf, since=None):
    rep = {}
    for obj, fs in NAMEF.items():
        cond = ' OR '.join("%s LIKE 'ZZT %%'" % f for f in fs)
        rep[obj] = {'zzt_rows': [S.strip_attributes(r) for r in sf.query_all('SELECT Id, %s FROM %s WHERE %s' % (', '.join(fs), obj, cond))]}
        if since:
            rep[obj]['created_since'] = [S.strip_attributes(r) for r in sf.query_all(
                'SELECT Id, CreatedDate, %s FROM %s WHERE CreatedDate >= %s' % (', '.join(fs), obj, since))]
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['backup', 'compare', 'leftovers'])
    ap.add_argument('--since')
    a = ap.parse_args()
    sf = S.SF('de')
    {'backup': lambda: backup(sf), 'compare': lambda: compare(sf), 'leftovers': lambda: leftovers(sf, a.since)}[a.cmd]()


if __name__ == '__main__':
    main()
