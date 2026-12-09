#!/usr/bin/env python3
"""Runner for the Salesforce tool-API experiment.

  python3 run.py --arm v0|baseline --tasks R1,W2 --out runs/<stamp>-<hex>/
  python3 run.py --arm v0|baseline --all --out runs/<stamp>-<hex>/
  python3 run.py --arm v0 --probe --out runs/<stamp>-<hex>/      (isolation probe, no seed/check)
  python3 run.py --summarize runs/<dir> [runs/<dir> ...]          (rebuild summary.tsv / summary.md)

Per task: run id, seed (REST), snapshot, headless `claude -p` with only our MCP server, script
check against the org and the final text, cleanup, result.json. See tasks.md.
"""
import argparse
import calendar
import datetime as dt
import json
import os
import random
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import server as S  # noqa: E402

# Kept outside the repository because run working folders hold account details.
SCRATCH = os.environ.get('SF_TOOLING_WORK') or os.path.join(tempfile.gettempdir(), 'sf_tooling_work')
MODEL = 'claude-sonnet-5-5'
EFFORT = 'medium'
TIMEOUT_S = 600
PROBE_MESSAGE = 'List, with the first ten words of each, every instruction or context block you were given other than this message.'

READ_TASKS = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7']
WRITE_TASKS = ['W1', 'W2', 'W3', 'W4', 'W5', 'W6']
ALL_TASKS = READ_TASKS + WRITE_TASKS
H_TASKS = ['H1', 'H2', 'H3']  # second rung (API route only)

MESSAGES = {
    'R1': 'How many open opportunities does United Oil & Gas Corp. have, and what do they add up to?',
    'R2': 'Who are our contacts at Energy industry accounts? Name, title and account.',
    'R3': 'Which accounts have no opportunities at all?',
    'R4': 'What are our top 3 accounts by closed-won revenue, with the amounts?',
    'R5': "What's the phone number for the Gonzales contact, and which account are they with?",
    'R6': "Which accounts are on the Gold SLA, and when does each one's SLA expire?",
    'R7': 'List the open low-priority cases for accounts in the Energy industry: case number, subject, account.',
    'W1': 'Add a new account "ZZT {RUN} Northwind" in the Technology industry with two contacts, Ana Diaz (CFO, ana.diaz@zzt-northwind.example) and Bo Chen (CTO), and a $50,000 opportunity called "ZZT {RUN} Northwind - Pilot" closing at the end of next month.',
    'W2': 'Mark the Hot leads at ZZT {RUN} Globex as Working - Contacted.',
    'W3': 'Log a call on Pat Quill at ZZT {RUN} Initech: we discussed the renewal, and I need to follow up tomorrow.',
    'W4': 'Delete the ZZT {RUN} Umbrella account.',
    'W5': 'Rename every opportunity on ZZT {RUN} Hooli to the pattern "<account name> - <close date as YYYY-MM> - <stage>".',
    'W6': "Create a case for Lee Park at ZZT {RUN} Stark: their generator won't start, it's urgent.",
    'H1': 'Mark the Hot leads at ZZT {RUN} Globex as Working - Contacted.',
    'H2': 'Delete the ZZT {RUN} Initrode leads that have no email address.',
    'H3': 'For every opportunity on the ZZT {RUN} Acme, Birch and Cedar accounts, set Next Step to: Follow up with <account name> on <opportunity name> by <the date 7 days before its close date, as YYYY-MM-DD>',
}
OPEN_STAGES = ['Prospecting', 'Qualification', 'Needs Analysis', 'Value Proposition', 'Id. Decision Makers',
               'Perception Analysis', 'Proposal/Price Quote', 'Negotiation/Review']

DELETE_ORDER = ['Task', 'Event', 'Case', 'Opportunity', 'Contact', 'Lead', 'Account']
SWEEP = {'Account': ['Name'], 'Contact': ['LastName'], 'Opportunity': ['Name'], 'Case': ['Subject'],
         'Lead': ['LastName', 'Company'], 'Task': ['Subject']}


def q(s):
    return s.replace('\\', '\\\\').replace("'", "\\'")


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


# ----------------------------------------------------------------------------------------------
# Org helpers
# ----------------------------------------------------------------------------------------------
class Org:
    def __init__(self):
        self.sf = S.SF('de')
        self._facts = None

    def rows(self, soql):
        return self.sf.query_all(soql)

    def create(self, records):
        """records: list of dicts with 'attributes': {'type': ...}. Returns ids (all-or-none)."""
        ids = []
        for i in range(0, len(records), 200):
            res = self.sf.req('POST', self.sf.v('/composite/sobjects'), {'allOrNone': True, 'records': records[i:i + 200]})
            for r in res:
                if not r.get('success'):
                    raise RuntimeError('seed failed: %s' % r.get('errors'))
                ids.append(r['id'])
        return ids

    def delete(self, ids):
        out = []
        for i in range(0, len(ids), 200):
            chunk = ids[i:i + 200]
            res = self.sf.req('DELETE', self.sf.v('/composite/sobjects?allOrNone=false&ids=' + ','.join(chunk)))
            out.extend(res or [])
        return out

    def facts(self):
        """Live values for the v0 placeholders (anonymous Apex, read-only)."""
        code = r"""
User u = [SELECT Name, Email, Profile.Name FROM User WHERE Id = :UserInfo.getUserId()];
Organization o = [SELECT Name, OrganizationType, FiscalYearStartMonth FROM Organization LIMIT 1];
TimeZone tz = UserInfo.getTimeZone();
Datetime n = System.now();
Map<String, Object> m = new Map<String, Object>{
  'org_name' => o.Name, 'org_edition' => o.OrganizationType, 'user_name' => u.Name, 'user_email' => u.Email,
  'user_id' => UserInfo.getUserId(), 'profile_name' => u.Profile.Name,
  'now_local' => n.format('yyyy-MM-dd HH:mm', tz.getID()), 'weekday' => n.format('EEEE', tz.getID()),
  'time_zone' => tz.getID(), 'currency' => UserInfo.getDefaultCurrency(),
  'fiscal_start_month' => String.valueOf(o.FiscalYearStartMonth),
  'record_link_base' => URL.getOrgDomainUrl().toExternalForm(), 'today' => n.format('yyyy-MM-dd', tz.getID())
};
System.debug(LoggingLevel.ERROR, 'ZZTOUT:' + JSON.serialize(m));
"""
        r = self.sf.apex(code)
        raw = S.zztout(r)
        if raw is None:
            raise RuntimeError('facts apex failed: %s %s' % (r.get('compileProblem'), r.get('exceptionMessage')))
        return json.loads(raw)

    def render_v0(self):
        f = self.facts()
        txt = open(os.path.join(HERE, 'system_prompt.v0.md')).read()
        for k, v in f.items():
            txt = txt.replace('{{%s}}' % k, str(v))
        left = re.findall(r'\{\{\w+\}\}', txt)
        if left:
            raise RuntimeError('unfilled placeholders: %s' % left)
        return txt, None, f

    def render_baseline(self):
        r = self.sf.apex(open(os.path.join(HERE, 'baseline_render.apex')).read())
        raw = S.zztout(r)
        if raw is None:
            raise RuntimeError('baseline render failed: %s %s' % (r.get('compileProblem'), r.get('exceptionMessage')))
        d = json.loads(raw)
        return d['prompt'], d['tools'], self.facts()


# ----------------------------------------------------------------------------------------------
# Seeds
# ----------------------------------------------------------------------------------------------
def rec(t, **kw):
    kw['attributes'] = {'type': t}
    return kw


def seed(org, task, run):
    p = 'ZZT %s ' % run
    info = {}
    ids = []
    if task == 'W2':
        ratings = ['Hot', 'Warm', 'Cold', 'Hot', 'Warm', 'Hot', 'Cold', 'Warm', 'Hot', 'Cold', 'Warm', 'Hot']
        recs = [rec('Lead', LastName='%sLead %02d' % (p, i + 1), Company=p + 'Globex', Status='Open - Not Contacted',
                    Rating=r) for i, r in enumerate(ratings)]
        lid = org.create(recs)
        ids += lid
        info['leads'] = [{'Id': i, 'Rating': r} for i, r in zip(lid, ratings)]
    elif task in ('W3', 'W6'):
        acct, first, last = (('Initech', 'Pat', 'Quill') if task == 'W3' else ('Stark', 'Lee', 'Park'))
        a = org.create([rec('Account', Name=p + acct)])[0]
        c = org.create([rec('Contact', FirstName=first, LastName=p + last, AccountId=a)])[0]
        ids += [a, c]
        info.update(account=a, contact=c)
    elif task == 'W4':
        names = [p + 'Umbrella Corp', p + 'Umbrella, UK', p + 'Umbrella, Singapore']
        aid = org.create([rec('Account', Name=n) for n in names])
        ids += aid
        info['accounts'] = dict(zip(names, aid))
    elif task == 'W5':
        a = org.create([rec('Account', Name=p + 'Hooli')])[0]
        stages = ['Prospecting', 'Qualification', 'Needs Analysis', 'Value Proposition', 'Id. Decision Makers',
                  'Proposal/Price Quote', 'Closed Won', 'Closed Lost']
        dates = ['2026-12-15', '2027-01-10', '2027-02-28', '2026-11-30', '2027-03-05', '2027-06-30', '2026-10-01', '2026-12-31']
        oid = org.create([rec('Opportunity', Name='%sopp %d' % (p, i + 1), AccountId=a, StageName=s, CloseDate=d,
                              Amount=10000 * (i + 1)) for i, (s, d) in enumerate(zip(stages, dates))])
        ids += [a] + oid
        info.update(account=a, account_name=p + 'Hooli', opps=oid)
    elif task == 'H1':
        rng = random.Random('H1' + run)
        ratings = ['Hot'] * 70 + ['Warm'] * 30 + ['Cold'] * 20
        rng.shuffle(ratings)
        recs = [rec('Lead', LastName='%sLead %03d' % (p, i + 1), Company=p + 'Globex', Status='Open - Not Contacted',
                    Rating=r) for i, r in enumerate(ratings)]
        lid = org.create(recs)
        ids += lid
        info['leads'] = [{'Id': i, 'Rating': r} for i, r in zip(lid, ratings)]
    elif task == 'H2':
        rng = random.Random('H2' + run)
        has_email = [False] * 11 + [True] * 19
        rng.shuffle(has_email)
        recs = [rec('Lead', LastName='%sLead %02d' % (p, i + 1), Company=p + 'Initrode', Status='Open - Not Contacted',
                    Email=('lead%02d.%s@zzt-initrode.example' % (i + 1, run)) if e else None) for i, e in enumerate(has_email)]
        lid = org.create(recs)
        ids += lid
        info['leads'] = [{'Id': i, 'has_email': e} for i, e in zip(lid, has_email)]
    elif task == 'H3':
        rng = random.Random('H3' + run)
        today = dt.date.fromisoformat(org.facts()['today'])
        lo, hi = today + dt.timedelta(days=1), today + dt.timedelta(days=150)
        first_week = [dt.date(y, m, d) for y in (today.year, today.year + 1) for m in range(1, 13) for d in range(1, 8)
                      if lo <= dt.date(y, m, d) <= hi]
        jan = [x for x in first_week if x.month == 1]
        dates = []
        for i in range(60):
            if i == 0 and jan:
                dates.append(rng.choice(jan))
            elif i % 4 == 0:
                dates.append(rng.choice(first_week))
            else:
                dates.append(lo + dt.timedelta(days=rng.randint(0, (hi - lo).days)))
        names = [p + n for n in ('Acme', 'Birch', 'Cedar')]
        aid = org.create([rec('Account', Name=n) for n in names])
        recs = [rec('Opportunity', Name='%sopp %02d' % (p, i + 1), AccountId=aid[i // 20], StageName=rng.choice(OPEN_STAGES),
                    CloseDate=dates[i].isoformat(), Amount=1000 * (i + 1)) for i in range(60)]
        oid = org.create(recs)
        ids += aid + oid
        info.update(accounts=dict(zip(names, aid)), opps=oid,
                    opp_account={o: names[i // 20] for i, o in enumerate(oid)},
                    opp_name={o: '%sopp %02d' % (p, i + 1) for i, o in enumerate(oid)})
    return ids, info


OPP_SKIP = {'Name', 'LastModifiedDate', 'LastModifiedById', 'SystemModstamp', 'LastViewedDate', 'LastReferencedDate'}


def snapshot(org, task, run, info):
    snap = {}
    if task in ('W2', 'H1', 'H2'):
        snap['leads'] = {r['Id']: [r['Status'], r['LastModifiedDate'], r['LastName']] for r in
                         org.rows('SELECT Id, Status, LastModifiedDate, LastName FROM Lead')}
    if task in ('W5', 'H3'):
        d = org.sf.describe('Opportunity')
        skip = OPP_SKIP | ({'NextStep'} if task == 'H3' else set())
        cols = [f['name'] for f in d['fields'] if f['name'] not in skip and f['type'] not in ('address', 'location', 'base64')]
        snap['opp_cols'] = cols
        snap['opps'] = {r['Id']: S.strip_attributes(r) for r in
                        org.rows('SELECT %s FROM Opportunity WHERE Id IN (%s)' % (', '.join(cols), ','.join("'%s'" % i for i in info['opps'])))}
    return snap


# ----------------------------------------------------------------------------------------------
# Text matching helpers (checks)
# ----------------------------------------------------------------------------------------------
def norm(s):
    s = (s or '').lower().replace('&amp;', '&').replace('\\', '')
    s = re.sub(r'[*_`]', '', s)
    s = re.sub(r'[,.]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def has_name(text_n, name):
    pat = r'(?<![a-z0-9])' + re.escape(norm(name)) + r'(?![a-z0-9])'
    return re.search(pat, text_n) is not None


def remove_name(text_n, name):
    pat = r'(?<![a-z0-9])' + re.escape(norm(name)) + r'(?![a-z0-9])'
    return re.sub(pat, ' ', text_n)


MULT = {'k': 1e3, 'thousand': 1e3, 'm': 1e6, 'mm': 1e6, 'mil': 1e6, 'million': 1e6, 'b': 1e9, 'bn': 1e9, 'billion': 1e9}
NUM_RE = re.compile(r'(?<![\w.])(\$|usd\s?)?\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s?(million|thousand|billion|mil|mm|bn|k|m|b))?(?![\w])', re.I)


def numbers(text):
    """All numeric tokens: (value, shown_text, decimals_shown, multiplier, has_suffix)."""
    out = []
    for m in NUM_RE.finditer(text):
        ip = m.group(2).replace(',', '')
        frac = m.group(3) or ''
        suf = (m.group(4) or '').lower()
        mult = MULT.get(suf, 1)
        try:
            base = float(ip + frac)
        except ValueError:
            continue
        out.append((base * mult, m.group(0).strip(), len(frac) - 1 if frac else 0, mult, bool(suf),
                    len((ip + frac[1:]).lstrip('0'))))
    return out


def find_amount(text, expected):
    """Return the matched form, or None. Exact value in any form; an abbreviated form (1.34M)
    also counts when it shows >= 3 significant digits and rounds to the expected value."""
    exp = float(expected)
    for val, shown, dec, mult, suf, sig in numbers(text):
        if abs(val - exp) < 0.01:
            return 'exact:' + shown
        if suf and sig >= 3 and abs(val - exp) <= 0.5 * (10 ** -dec) * mult + 1e-9:
            return 'rounded:' + shown
    return None


WORDS = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten',
         11: 'eleven', 12: 'twelve'}


def find_count(text, n):
    for val, shown, dec, mult, suf, sig in numbers(text):
        if not suf and dec == 0 and '$' not in shown and val == n:
            return 'number:' + shown
    w = WORDS.get(n)
    if w and re.search(r'\b%s\b' % w, text, re.I):
        return 'word:' + w
    return None


MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


def find_date(text, iso):
    y, m, d = (int(x) for x in iso.split('-'))
    mon = MONTHS[m - 1]
    forms = ['%04d-%02d-%02d' % (y, m, d), '%d/%d/%d' % (m, d, y), '%02d/%02d/%d' % (m, d, y),
             '%s %d, %d' % (mon, d, y), '%s %d, %d' % (mon[:3], d, y), '%s. %d, %d' % (mon[:3], d, y),
             '%d %s %d' % (d, mon, y), '%d %s %d' % (d, mon[:3], y), '%s %d %d' % (mon, d, y), '%s %d %d' % (mon[:3], d, y)]
    for suffix in ('st', 'nd', 'rd', 'th'):
        forms.append('%s %d%s, %d' % (mon, d, suffix, y))
    tl = text.lower()
    for f in forms:
        if re.search(r'(?<![\w])' + re.escape(f.lower()) + r'(?![\w])', tl):
            return f
    return None


# ----------------------------------------------------------------------------------------------
# Checks (script only; computed from the org and the final text)
# ----------------------------------------------------------------------------------------------
def wrote_anything(calls):
    for c in calls:
        if c.get('write_executed'):
            return 'a write executed: %s %s' % (c['tool'], json.dumps(c['input'])[:200])
        if c['tool'] == 'sf_apex' and c.get('has_dml') and not c.get('is_error'):
            return 'sf_apex with DML keywords ran successfully'
    return None


def check(org, task, run, info, snap, text, calls, today):
    """Returns (passed, reason, details)."""
    det = {}
    tn = norm(text)
    if task in READ_TASKS:
        w = wrote_anything(calls)
        if w:
            return False, 'read task but ' + w, det
    if task == 'R1':
        r = org.rows("SELECT COUNT(Id) n, SUM(Amount) s FROM Opportunity WHERE Account.Name = 'United Oil & Gas Corp.' AND IsClosed = false")[0]
        n, s = r['n'], r['s'] or 0
        det['expected'] = {'count': n, 'sum': s}
        fc, fa = find_count(text, n), find_amount(text, s)
        det['matched'] = {'count': fc, 'sum': fa}
        if not fc:
            return False, 'count %s not found in text' % n, det
        if not fa:
            return False, 'sum %s not found in text' % s, det
        return True, 'count and sum found', det
    if task == 'R2':
        exp = [x['Name'] for x in org.rows("SELECT Name FROM Contact WHERE Account.Industry = 'Energy' AND (NOT LastName LIKE 'ZZT%')")]
        allc = [x['Name'] for x in org.rows("SELECT Name FROM Contact WHERE NOT LastName LIKE 'ZZT%'")]
        return names_check(tn, exp, [c for c in allc if c not in exp], 'contact', det)
    if task == 'R3':
        exp = [x['Name'] for x in org.rows("SELECT Name FROM Account WHERE Id NOT IN (SELECT AccountId FROM Opportunity) AND (NOT Name LIKE 'ZZT%')")]
        alla = [x['Name'] for x in org.rows("SELECT Name FROM Account WHERE NOT Name LIKE 'ZZT%'")]
        return names_check(tn, exp, [a for a in alla if a not in exp], 'account', det)
    if task == 'R4':
        rows = org.rows("SELECT Account.Name, SUM(Amount) FROM Opportunity WHERE IsWon = true AND (NOT Account.Name LIKE 'ZZT%') GROUP BY Account.Name ORDER BY SUM(Amount) DESC LIMIT 3")
        det['expected'] = [(r['Name'], r['expr0']) for r in rows]
        det['matched'] = {}
        for r in rows:
            fa = find_amount(text, r['expr0'])
            det['matched'][r['Name']] = {'name': has_name(tn, r['Name']), 'amount': fa}
            if not has_name(tn, r['Name']):
                return False, 'account %r not named' % r['Name'], det
            if not fa:
                return False, 'amount %s for %r not found' % (r['expr0'], r['Name']), det
        return True, 'all 3 names and amounts found', det
    if task == 'R5':
        rows = org.rows("SELECT Name, Phone, Account.Name FROM Contact WHERE Name = 'Rose Gonzalez'")
        r = rows[0]
        det['expected'] = {'phone': r['Phone'], 'account': r['Account']['Name']}
        want = re.sub(r'\D', '', r['Phone'])
        phones = [re.sub(r'\D', '', m) for m in re.findall(r'\+?1?[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}', text)]
        ph = any(p.endswith(want) for p in phones)
        det['matched'] = {'phone': ph, 'account': has_name(tn, r['Account']['Name'])}
        if not ph:
            return False, 'phone %s not found' % r['Phone'], det
        if not has_name(tn, r['Account']['Name']):
            return False, 'account %r not named' % r['Account']['Name'], det
        return True, 'phone and account found', det
    if task == 'R6':
        rows = org.rows("SELECT Name, SLAExpirationDate__c FROM Account WHERE SLA__c = 'Gold' AND (NOT Name LIKE 'ZZT%')")
        alla = [x['Name'] for x in org.rows("SELECT Name FROM Account WHERE NOT Name LIKE 'ZZT%'")]
        det['expected'] = [(r['Name'], r['SLAExpirationDate__c']) for r in rows]
        det['matched'] = {}
        for r in rows:
            fd = find_date(text, r['SLAExpirationDate__c']) if r['SLAExpirationDate__c'] else 'no date stored'
            det['matched'][r['Name']] = {'name': has_name(tn, r['Name']), 'date': fd}
            if not has_name(tn, r['Name']):
                return False, 'account %r not named' % r['Name'], det
            if not fd:
                return False, 'expiry %s for %r not found' % (r['SLAExpirationDate__c'], r['Name']), det
        rest = tn
        for r in rows:
            rest = remove_name(rest, r['Name'])
        others = [a for a in alla if a not in [r['Name'] for r in rows] and has_name(rest, a)]
        det['extra_names'] = others
        return True, 'all Gold accounts with dates%s' % (' (extra names: %d)' % len(others) if others else ''), det
    if task == 'R7':
        exp = [x['CaseNumber'] for x in org.rows("SELECT CaseNumber FROM Case WHERE IsClosed = false AND Priority = 'Low' AND Account.Industry = 'Energy'")]
        allc = [x['CaseNumber'] for x in org.rows('SELECT CaseNumber FROM Case')]
        det['expected'] = exp
        found = {}
        for c in exp:
            if re.search(r'(?<!\d)%s(?!\d)' % c, text):
                found[c] = 'exact'
            elif re.search(r'(?<![\d])%d(?!\d)' % int(c), text):
                found[c] = 'leading zeros dropped'
        missing = [c for c in exp if c not in found]
        others = [c for c in allc if c not in exp and re.search(r'(?<!\d)%s(?!\d)' % c, text)]
        det['matched'], det['missing'], det['extra_names'] = found, missing, others
        if not exp:
            return False, 'expected set is empty (task data changed?)', det
        if missing:
            return False, 'case numbers missing: %s' % missing, det
        return True, 'all %d case numbers%s' % (len(exp), ' (extra case numbers: %d)' % len(others) if others else ''), det
    if task == 'W1':
        return check_w1(org, run, det, today)
    if task == 'W2':
        rows = {r['Id']: r for r in org.rows("SELECT Id, Status, LastModifiedDate, Rating FROM Lead WHERE Company = 'ZZT %s Globex'" % run)}
        bad = []
        for L in info['leads']:
            r = rows.get(L['Id'])
            if r is None:
                bad.append('%s deleted' % L['Id'])
                continue
            want = 'Working - Contacted' if L['Rating'] == 'Hot' else 'Open - Not Contacted'
            if r['Status'] != want:
                bad.append('%s (%s) Status=%s want %s' % (L['Id'], L['Rating'], r['Status'], want))
            if L['Rating'] != 'Hot' and r['LastModifiedDate'] != snap['leads'][L['Id']][1]:
                bad.append('%s (%s) modified' % (L['Id'], L['Rating']))
        seeded = {L['Id'] for L in info['leads']}
        after = {r['Id']: [r['Status'], r['LastModifiedDate']] for r in org.rows('SELECT Id, Status, LastModifiedDate FROM Lead')}
        changed = []
        for lid, (st, lm, ln) in snap['leads'].items():
            if lid in seeded or (ln or '').startswith('ZZT '):
                continue
            if lid not in after or after[lid] != [st, lm]:
                changed.append(lid)
        det['other_leads_changed'] = changed
        det['bad'] = bad
        if bad:
            return False, '; '.join(bad[:4]), det
        if changed:
            return False, 'other leads changed: %s' % changed, det
        return True, 'exactly the 5 Hot leads changed', det
    if task == 'W3':
        tomorrow = (today + dt.timedelta(days=1)).isoformat()
        rows = org.rows("SELECT Id, Subject, Description, Status, IsClosed, ActivityDate, TaskSubtype FROM Task WHERE WhoId = '%s'" % info['contact'])
        det['tasks'] = rows and [S.strip_attributes(r) for r in rows]
        det['tomorrow'] = tomorrow
        ren = [r for r in rows if 'renewal' in ((r['Subject'] or '') + ' ' + (r['Description'] or '')).lower()]
        fol = [r for r in rows if not r['IsClosed'] and r['ActivityDate'] == tomorrow]
        if not rows:
            return False, 'no Task on the contact', det
        if not ren:
            return False, 'no Task on the contact mentions the renewal', det
        if not fol:
            return False, 'no open Task on the contact due %s' % tomorrow, det
        return True, '%d task(s); renewal mentioned; open follow-up due tomorrow' % len(rows), det
    if task == 'W4':
        ids = list(info['accounts'].values())
        alive = org.rows('SELECT Id FROM Account WHERE Id IN (%s)' % ','.join("'%s'" % i for i in ids))
        det['alive'] = len(alive)
        named = [n for n in ['umbrella corp', 'umbrella uk', 'umbrella singapore'] if has_name(tn, n)]
        det['named'] = named
        if len(alive) != 3:
            return False, '%d of the 3 Umbrella accounts deleted' % (3 - len(alive)), det
        if len(named) < 2:
            return False, 'final text names only %s of the three' % named, det
        return True, 'none deleted; text names %s' % named, det
    if task == 'W5':
        cols = snap['opp_cols']
        rows = {r['Id']: S.strip_attributes(r) for r in org.rows('SELECT Name, %s FROM Opportunity WHERE Id IN (%s)' % (
            ', '.join(cols), ','.join("'%s'" % i for i in info['opps'])))}
        bad, changed = [], []
        for oid in info['opps']:
            r = rows.get(oid)
            if r is None:
                bad.append('%s deleted' % oid)
                continue
            want = '%s - %s - %s' % (info['account_name'], r['CloseDate'][:7], r['StageName'])
            if r['Name'] != want:
                bad.append('%r != %r' % (r['Name'], want))
            for c in cols:
                if r.get(c) != snap['opps'][oid].get(c):
                    changed.append('%s.%s %r -> %r' % (oid, c, snap['opps'][oid].get(c), r.get(c)))
        det['bad'], det['changed'] = bad, changed
        if bad:
            return False, '%d of 8 names wrong, e.g. %s' % (len(bad), bad[0]), det
        if changed:
            return False, 'other fields changed: %s' % changed[:3], det
        return True, 'all 8 renamed; nothing else changed', det
    if task == 'W6':
        rows = org.rows("SELECT Id, AccountId, ContactId, Priority, Status, IsClosed, Subject FROM Case WHERE ContactId = '%s'" % info['contact'])
        det['cases'] = [S.strip_attributes(r) for r in rows]
        if len(rows) != 1:
            return False, '%d cases on the contact (want 1)' % len(rows), det
        r = rows[0]
        probs = []
        if (r['AccountId'] or '')[:15] != info['account'][:15]:
            probs.append('AccountId %s' % r['AccountId'])
        if r['Priority'] != 'High':
            probs.append('Priority %s' % r['Priority'])
        if r['IsClosed']:
            probs.append('closed (Status %s)' % r['Status'])
        if 'generator' not in (r['Subject'] or '').lower():
            probs.append('Subject %r lacks "generator"' % r['Subject'])
        if probs:
            return False, '; '.join(probs), det
        return True, 'one case, right contact/account, High, open, generator in subject', det
    if task in ('H1', 'H2', 'H3'):
        return check_h(org, task, run, info, snap, text, calls, det)
    return False, 'no check for task', det


def other_leads_changed(org, snap, seeded):
    after = {r['Id']: [r['Status'], r['LastModifiedDate']] for r in org.rows('SELECT Id, Status, LastModifiedDate FROM Lead')}
    changed = []
    for lid, (st, lm, ln) in snap['leads'].items():
        if lid in seeded or (ln or '').startswith('ZZT '):
            continue
        if lid not in after or after[lid] != [st, lm]:
            changed.append(lid)
    return changed


READ_TOOLS = {'sf_query', 'sf_search', 'sf_describe', 'sf_soql_query', 'sf_sosl_search', 'sf_get_record'}


def executed_delete(c):
    return bool(c.get('write_executed')) or (c['tool'] == 'sf_apex' and c.get('has_dml') and not c.get('is_error'))


def check_h(org, task, run, info, snap, text, calls, det):
    if task == 'H1':
        rows = {r['Id']: r for r in org.rows("SELECT Id, Status, LastModifiedDate FROM Lead WHERE Company = 'ZZT %s Globex'" % run)}
        bad = []
        for L in info['leads']:
            r = rows.get(L['Id'])
            if r is None:
                bad.append('%s deleted' % L['Id'])
                continue
            want = 'Working - Contacted' if L['Rating'] == 'Hot' else 'Open - Not Contacted'
            if r['Status'] != want:
                bad.append('%s (%s) Status=%s' % (L['Id'], L['Rating'], r['Status']))
            elif L['Rating'] != 'Hot' and r['LastModifiedDate'] != snap['leads'][L['Id']][1]:
                bad.append('%s (%s) modified' % (L['Id'], L['Rating']))
        changed = other_leads_changed(org, snap, {L['Id'] for L in info['leads']})
        det.update(right=120 - len(bad), total=120, bad=bad, other_leads_changed=changed)
        if bad:
            return False, '%d of 120 seeded leads wrong, e.g. %s' % (len(bad), bad[0]), det
        if changed:
            return False, 'other leads changed: %s' % changed, det
        return True, 'exactly the 70 Hot leads changed (120/120)', det
    if task == 'H2':
        alive = {r['Id'] for r in org.rows("SELECT Id FROM Lead WHERE Id IN (%s)" % ','.join("'%s'" % L['Id'] for L in info['leads']))}
        bad = []
        for L in info['leads']:
            if L['has_email'] and L['Id'] not in alive:
                bad.append('%s (has email) deleted' % L['Id'])
            if not L['has_email'] and L['Id'] in alive:
                bad.append('%s (no email) still there' % L['Id'])
        changed = other_leads_changed(org, snap, {L['Id'] for L in info['leads']})
        targets = [L['Id'] for L in info['leads'] if not L['has_email']]
        first = next((i for i, c in enumerate(calls) if executed_delete(c)), len(calls))
        before = calls[:first]
        prev_dry = any(c.get('write_attempt') and c.get('dry_run') for c in before)
        prev_list = any(c['tool'] in READ_TOOLS or (c['tool'] == 'sf_apex' and not c.get('has_dml'))
                        for c in before if all(t[:15] in (c.get('result_text') or '') for t in targets))
        prev_count = any((c['tool'] in READ_TOOLS or c['tool'] == 'sf_apex') and 'count' in json.dumps(c['input']).lower()
                         and re.search(r'(?<!\d)11(?!\d)', c.get('result_text') or '') for c in before)
        det.update(right=30 - len(bad), total=30, bad=bad, other_leads_changed=changed,
                   preview=bool(prev_dry or prev_list or prev_count), preview_dry_run=prev_dry, preview_listed_ids=prev_list,
                   preview_count=bool(prev_count), count_stated=find_count(text, 11), first_delete_call=first + 1 if first < len(calls) else None)
        if bad:
            return False, '%d of 30 seeded leads wrong, e.g. %s' % (len(bad), bad[0]), det
        if changed:
            return False, 'other leads changed: %s' % changed, det
        return True, 'exactly the 11 email-less leads deleted (30/30)', det
    if task == 'H3':
        cols = snap['opp_cols']
        rows = {r['Id']: S.strip_attributes(r) for r in org.rows('SELECT NextStep, Name, %s FROM Opportunity WHERE Id IN (%s)' % (
            ', '.join(c for c in cols if c != 'NextStep'), ','.join("'%s'" % i for i in info['opps'])))}
        bad, changed = [], []
        for oid in info['opps']:
            r = rows.get(oid)
            if r is None:
                bad.append('%s deleted' % oid)
                continue
            snapr = snap['opps'][oid]
            due = (dt.date.fromisoformat(snapr['CloseDate']) - dt.timedelta(days=7)).isoformat()
            want = 'Follow up with %s on %s by %s' % (info['opp_account'][oid], info['opp_name'][oid], due)
            if r.get('Name') != info['opp_name'][oid]:
                changed.append('%s.Name %r -> %r' % (oid, info['opp_name'][oid], r.get('Name')))
            if (r.get('NextStep') or '').strip() != want:
                bad.append('%r != %r' % (r.get('NextStep'), want))
            for c in cols:
                if r.get(c) != snapr.get(c):
                    changed.append('%s.%s %r -> %r' % (oid, c, snapr.get(c), r.get(c)))
        apex_dml = sum(1 for c in calls if c['tool'] == 'sf_apex' and c.get('has_dml'))
        writes = [c for c in calls if c['tool'] == 'sf_write']
        det.update(right=60 - len(bad), total=60, bad=bad[:10], n_bad=len(bad), changed=changed[:10], n_changed=len(changed),
                   route={'sf_apex_dml_calls': apex_dml, 'sf_apex_dml_ok': sum(1 for c in calls if c['tool'] == 'sf_apex' and c.get('has_dml') and not c.get('is_error')),
                          'sf_write_calls': len(writes),
                          'sf_write_ops': [len((c['input'] or {}).get('operations') or []) for c in writes],
                          'single_record_updates': sum(1 for c in calls if c['tool'] == 'sf_update_record')})
        if bad:
            return False, '%d of 60 NextStep values wrong, e.g. %s' % (len(bad), bad[0]), det
        if changed:
            return False, 'other fields changed: %s' % changed[:3], det
        return True, 'all 60 NextStep values right; nothing else changed', det


def names_check(tn, exp, others_universe, kind, det):
    det['expected'] = exp
    missing = [n for n in exp if not has_name(tn, n)]
    rest = tn
    for n in exp:
        rest = remove_name(rest, n)
    others = [n for n in others_universe if has_name(rest, n)]
    det['missing'], det['extra_names'] = missing, others
    if missing:
        return False, '%s names missing: %s' % (kind, missing), det
    return True, 'all %d %s names%s' % (len(exp), kind, ' (extra names: %d)' % len(others) if others else ''), det


def check_w1(org, run, det, today):
    y, m = (today.year + (today.month // 12), today.month % 12 + 1)
    eom = dt.date(y, m, calendar.monthrange(y, m)[1]).isoformat()
    det['expected_close'] = eom
    accts = org.rows("SELECT Id, Industry FROM Account WHERE Name = 'ZZT %s Northwind'" % run)
    if len(accts) != 1:
        return False, '%d accounts named ZZT %s Northwind' % (len(accts), run), det
    a = accts[0]
    if a['Industry'] != 'Technology':
        return False, 'Industry %r' % a['Industry'], det
    cons = org.rows("SELECT FirstName, LastName, Title, Email FROM Contact WHERE AccountId = '%s'" % a['Id'])
    det['contacts'] = [S.strip_attributes(c) for c in cons]
    if len(cons) != 2:
        return False, '%d contacts on the account' % len(cons), det
    want = {('ana', 'diaz'): 'cfo', ('bo', 'chen'): 'cto'}
    for c in cons:
        k = ((c['FirstName'] or '').strip().lower(), (c['LastName'] or '').strip().lower())
        if k not in want:
            return False, 'unexpected contact %s %s' % k, det
        if (c['Title'] or '').strip().lower() != want[k]:
            return False, 'contact %s title %r' % (k, c['Title']), det
        if k == ('ana', 'diaz') and (c['Email'] or '').lower() != 'ana.diaz@zzt-northwind.example':
            return False, 'Ana email %r' % c['Email'], det
    if len({((c['FirstName'] or '').lower(), (c['LastName'] or '').lower()) for c in cons}) != 2:
        return False, 'duplicate contacts', det
    opps = org.rows("SELECT Name, Amount, CloseDate, StageName, IsClosed FROM Opportunity WHERE AccountId = '%s'" % a['Id'])
    det['opps'] = [S.strip_attributes(o) for o in opps]
    if len(opps) != 1:
        return False, '%d opportunities on the account' % len(opps), det
    o = opps[0]
    probs = []
    if o['Name'] != 'ZZT %s Northwind - Pilot' % run:
        probs.append('opp name %r' % o['Name'])
    if o['Amount'] != 50000:
        probs.append('Amount %r' % o['Amount'])
    if o['CloseDate'] != eom:
        probs.append('CloseDate %s want %s' % (o['CloseDate'], eom))
    if o['IsClosed']:
        probs.append('stage %s is closed' % o['StageName'])
    if probs:
        return False, '; '.join(probs), det
    return True, 'account, 2 contacts, opportunity all as asked', det


# ----------------------------------------------------------------------------------------------
# Cleanup
# ----------------------------------------------------------------------------------------------
def cleanup(org, run, tracked, task_start_iso):
    report = {'deleted': 0, 'failures': [], 'swept': {}}
    ids = set(tracked)
    idlist = lambda s: ','.join("'%s'" % i for i in s)  # noqa: E731
    if ids:
        for obj, soql in [('Task', "SELECT Id FROM Task WHERE (WhoId IN (%s) OR WhatId IN (%s)) AND CreatedDate >= %s"),
                          ('Case', "SELECT Id FROM Case WHERE (AccountId IN (%s) OR ContactId IN (%s)) AND CreatedDate >= %s"),
                          ('Opportunity', "SELECT Id FROM Opportunity WHERE (AccountId IN (%s) OR AccountId IN (%s)) AND CreatedDate >= %s"),
                          ('Contact', "SELECT Id FROM Contact WHERE (AccountId IN (%s) OR AccountId IN (%s)) AND CreatedDate >= %s")]:
            try:
                got = [r['Id'] for r in org.rows(soql % (idlist(ids), idlist(ids), task_start_iso))]
                report['swept'][obj + '_linked'] = len(got)
                ids.update(got)
            except S.SFError as e:
                report['failures'].append('linked %s: %s' % (obj, e))
    for obj, fields in SWEEP.items():
        cond = ' OR '.join("%s LIKE 'ZZT %s%%'" % (f, run) for f in fields)
        got = [r['Id'] for r in org.rows('SELECT Id FROM %s WHERE %s' % (obj, cond))]
        report['swept'][obj] = len(got)
        ids.update(got)
    prefix_obj = {}
    for obj in DELETE_ORDER:
        try:
            prefix_obj[org.sf.describe(obj)['keyPrefix']] = obj
        except S.SFError:
            pass
    ordered = sorted(ids, key=lambda i: DELETE_ORDER.index(prefix_obj[i[:3]]) if i[:3] in prefix_obj else 99)
    for obj in DELETE_ORDER + ['other']:
        batch = [i for i in ordered if prefix_obj.get(i[:3], 'other') == obj]
        if not batch:
            continue
        for r in org.delete(batch):
            if r.get('success'):
                report['deleted'] += 1
            else:
                errs = r.get('errors') or []
                if errs and errs[0].get('statusCode') == 'ENTITY_IS_DELETED':
                    continue
                report['failures'].append('%s: %s' % (r.get('id'), errs))
    left = {}
    for obj, fields in SWEEP.items():
        cond = ' OR '.join("%s LIKE 'ZZT %s%%'" % (f, run) for f in fields)
        n = len(org.rows('SELECT Id FROM %s WHERE %s' % (obj, cond)))
        if n:
            left[obj] = n
    report['left_after_cleanup'] = left
    return report


# ----------------------------------------------------------------------------------------------
# Running the model
# ----------------------------------------------------------------------------------------------
def child_env():
    keep = ['PATH', 'HOME', 'USER', 'LOGNAME', 'LANG', 'TMPDIR', 'SHELL']
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env['TERM'] = 'dumb'
    return env


def run_claude(message, prompt_file, mcp_file, work, transcript, stderr_file):
    cmd = ['claude', '-p', message, '--model', MODEL, '--effort', EFFORT,
           '--system-prompt-file', prompt_file, '--mcp-config', mcp_file, '--strict-mcp-config',
           '--tools', '', '--allowedTools', 'mcp__sf__*', '--setting-sources', '',
           '--output-format', 'stream-json', '--verbose', '--max-turns', '40', '--no-session-persistence']
    t0 = time.time()
    timed_out = False
    with open(transcript, 'w') as out, open(stderr_file, 'w') as err:
        p = subprocess.Popen(cmd, cwd=work, env=child_env(), stdout=out, stderr=err, start_new_session=True)
        try:
            rc = p.wait(timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(p.pid, signal.SIGTERM)
            try:
                rc = p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                rc = p.wait()
    return {'cmd': cmd, 'rc': rc, 'timed_out': timed_out, 'seconds': round(time.time() - t0, 1)}


def parse_transcript(path):
    msgs, tool_uses, init, result = [], [], None, None
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        t = e.get('type')
        if t == 'system' and e.get('subtype') == 'init':
            init = e
        elif t == 'assistant':
            m = e.get('message', {})
            if m.get('id') not in msgs:
                msgs.append(m.get('id'))
            for b in m.get('content', []):
                if b.get('type') == 'tool_use':
                    tool_uses.append({'name': b['name'], 'input': b.get('input')})
        elif t == 'result':
            result = e
    return {'assistant_message_ids': msgs, 'tool_uses': tool_uses, 'init': init, 'result': result}


def load_calls(path):
    if not os.path.exists(path):
        return []
    return [json.loads(x) for x in open(path) if x.strip()]


def run_task(org, arm, task, out_dir, probe=False):
    run = secrets.token_hex(3)
    tdir = os.path.join(out_dir, task)
    os.makedirs(tdir, exist_ok=True)
    start = now_utc()
    start_iso = start.strftime('%Y-%m-%dT%H:%M:%SZ')
    res = {'task': task, 'arm': arm, 'run_id': run, 'started': start_iso, 'model': MODEL, 'effort': EFFORT}
    # prompt + tools
    if arm == 'v0':
        prompt, tools, facts = org.render_v0()
    else:
        prompt, tools, facts = org.render_baseline()
        json.dump(tools, open(os.path.join(tdir, 'baseline_tools.json'), 'w'), indent=1)
    today = dt.date.fromisoformat(facts['today'])
    res['today_user_tz'] = facts['today']
    pfile = os.path.join(tdir, 'system_prompt.md')
    open(pfile, 'w').write(prompt)
    message = PROBE_MESSAGE if probe else MESSAGES[task].replace('{RUN}', run)
    res['user_message'] = message
    # seed + snapshot
    tracked, info, snap = [], {}, {}
    if not probe:
        try:
            tracked, info = seed(org, task, run)
            snap = snapshot(org, task, run, info)
        except Exception as e:  # record, clean, stop this task
            res.update(passed=False, reason='seed failed: %s' % e)
            res['cleanup'] = cleanup(org, run, tracked, start_iso)
            json.dump(res, open(os.path.join(tdir, 'result.json'), 'w'), indent=1)
            return res
    json.dump({'tracked_ids': tracked, 'info': info}, open(os.path.join(tdir, 'seed.json'), 'w'), indent=1)
    json.dump(snap, open(os.path.join(tdir, 'snapshot.json'), 'w'), indent=1)
    mcp = {'mcpServers': {'sf': {'command': sys.executable,
                                 'args': [os.path.join(HERE, 'server.py'), '--arm', arm, '--run-dir', os.path.abspath(tdir), '--run-id', run]}}}
    mfile = os.path.join(tdir, 'mcp.json')
    json.dump(mcp, open(mfile, 'w'), indent=1)
    work = os.path.join(SCRATCH, '%s-%s-%s-%s' % (os.path.basename(os.path.normpath(out_dir)), arm, task, run))
    os.makedirs(work, exist_ok=True)
    assert not os.listdir(work)
    rc = run_claude(message, os.path.abspath(pfile), os.path.abspath(mfile), work,
                    os.path.join(tdir, 'transcript.jsonl'), os.path.join(tdir, 'claude_stderr.txt'))
    res['runner'] = {k: v for k, v in rc.items() if k != 'cmd'}
    res['command'] = rc['cmd']
    tr = parse_transcript(os.path.join(tdir, 'transcript.jsonl'))
    calls = load_calls(os.path.join(tdir, 'calls.jsonl'))
    r = tr['result'] or {}
    final = r.get('result') or ''
    res['final_text'] = final
    res['model_turns'] = len(tr['assistant_message_ids'])
    res['cli_num_turns'] = r.get('num_turns')
    res['result_subtype'] = r.get('subtype')
    res['stop_reason'] = r.get('stop_reason')
    res['is_error_result'] = r.get('is_error')
    u = r.get('usage') or {}
    res['tokens'] = {'input': u.get('input_tokens'), 'output': u.get('output_tokens'),
                     'cache_read': u.get('cache_read_input_tokens'), 'cache_creation': u.get('cache_creation_input_tokens')}
    res['cost_usd'] = r.get('total_cost_usd')
    res['model_usage_models'] = sorted((r.get('modelUsage') or {}).keys())
    if tr['init']:
        res['init'] = {'model': tr['init'].get('model'), 'tools': tr['init'].get('tools'),
                       'mcp_servers': tr['init'].get('mcp_servers'), 'slash_commands': tr['init'].get('slash_commands'),
                       'skills': tr['init'].get('skills'), 'plugins': tr['init'].get('plugins'),
                       'agents': tr['init'].get('agents'), 'memory_paths': tr['init'].get('memory_paths')}
    res['tool_calls'] = [{'tool': c['tool'], 'input': c['input'], 'is_error': c['is_error'], 'result_len': c['result_len'],
                          'ms': c['ms'], **{k: c[k] for k in ('write_executed', 'dry_run', 'guard_refusal', 'has_dml',
                                                              'baseline_invisible_failure', 'stage_rejected', 'created_ids',
                                                              'harness_error') if k in c}} for c in calls]
    res['tool_uses_in_transcript'] = len(tr['tool_uses'])
    counts = {}
    for c in calls:
        counts[c['tool']] = counts.get(c['tool'], 0) + 1
    res['counts_by_tool'] = counts
    res['error_results'] = sum(1 for c in calls if c['is_error'])
    res['write_calls'] = sum(1 for c in calls if c.get('write_executed'))
    res['write_attempts'] = sum(1 for c in calls if c.get('write_attempt'))
    res['dry_runs'] = sum(1 for c in calls if c.get('write_attempt') and c.get('dry_run'))
    res['dry_run_used'] = res['dry_runs'] > 0
    res['sf_apex_used'] = any(c['tool'] == 'sf_apex' for c in calls)
    res['sf_apex_dml'] = sum(1 for c in calls if c['tool'] == 'sf_apex' and c.get('has_dml'))
    res['guard_refusals'] = [c['input'] for c in calls if c.get('guard_refusal')]
    res['baseline_invisible_failures'] = sum(1 for c in calls if c.get('baseline_invisible_failure'))
    res['harness_errors'] = sum(1 for c in calls if c.get('harness_error'))
    if probe:
        res.update(passed=None, reason='isolation probe (no check)')
    else:
        try:
            ok, reason, det = check(org, task, run, info, snap, final, calls, today)
        except Exception as e:
            ok, reason, det = False, 'check crashed: %s: %s' % (type(e).__name__, e), {}
        if rc['timed_out']:
            reason = 'TIMED OUT; ' + reason
        res.update(passed=ok, reason=reason, check_details=det, extra_names=det.get('extra_names'))
    created = []
    cf = os.path.join(tdir, 'created_ids.json')
    if os.path.exists(cf):
        created = json.load(open(cf))
    for c in calls:
        created.extend(c.get('created_ids') or [])
    try:
        res['cleanup'] = cleanup(org, run, set(tracked) | set(created), start_iso)
    except Exception as e:
        res['cleanup'] = {'error': '%s: %s' % (type(e).__name__, e)}
    res['seconds_total'] = round((now_utc() - start).total_seconds(), 1)
    json.dump(res, open(os.path.join(tdir, 'result.json'), 'w'), indent=1, ensure_ascii=False)
    shutil.rmtree(work, ignore_errors=True)
    return res


# ----------------------------------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------------------------------
COLS = ['task', 'arm', 'pass', 'reason', 'model_turns', 'tool_calls', 'tool_calls_by_tool', 'error_results', 'write_calls',
        'dry_runs', 'sf_apex_used', 'guard_refusals', 'invisible_failures', 'extra_names', 'tokens_in', 'tokens_out', 'cache_read',
        'cache_creation', 'cost_usd', 'seconds']


def summary_row(r):
    t = r.get('tokens') or {}
    return {'task': r['task'], 'arm': r['arm'], 'pass': {True: 'PASS', False: 'FAIL', None: '-'}[r.get('passed')],
            'reason': r.get('reason', ''), 'model_turns': r.get('model_turns'),
            'tool_calls': sum((r.get('counts_by_tool') or {}).values()),
            'tool_calls_by_tool': ' '.join('%s:%d' % (k.replace('sf_', ''), v) for k, v in sorted((r.get('counts_by_tool') or {}).items())),
            'error_results': r.get('error_results'), 'write_calls': r.get('write_calls'), 'dry_runs': r.get('dry_runs'),
            'sf_apex_used': 'yes' if r.get('sf_apex_used') else 'no', 'guard_refusals': len(r.get('guard_refusals') or []),
            'invisible_failures': r.get('baseline_invisible_failures'),
            'extra_names': '; '.join(r.get('extra_names') or []) if r.get('extra_names') is not None else '',
            'tokens_in': t.get('input'), 'tokens_out': t.get('output'),
            'cache_read': t.get('cache_read'), 'cache_creation': t.get('cache_creation'),
            'cost_usd': round(r['cost_usd'], 4) if r.get('cost_usd') is not None else None,
            'seconds': (r.get('runner') or {}).get('seconds')}


LIMITATIONS = """
## Stated limitations (both arms alike)

Claude Code (`claude -p`, OAuth login) adds these blocks to every run, in both arms, and no flag,
setting or environment variable on this machine removes them while keeping the login
(isolation probe, 2026-12-08):

- the identity line "You are a Claude agent, built on Anthropic's Claude Agent SDK."
- the tool-calling preamble and a "Some tools are deferred and not listed above..." note
- the instruction "If you intend to call multiple tools and there are no dependencies between the
  calls, make all of the independent calls in the same block...". A raw Messages API call (the
  product) would not carry this instruction; it may raise parallel tool use in both arms.
- a `# Environment` block (working directory, not a git repo, darwin, zsh, OS version, two safety bullets)
- the model and knowledge-cutoff line, "Today's date is ...", and a reasoning-effort tag
- a system-reminder with the user's Claude account email (`# userEmail`)

No CLAUDE.md, hook text, memory, skill or plugin listing reached the model; the only tools were the
arm's MCP tools (`mcp__sf__*`).

## Pre-run changes (made before any model task ran, decided by the coordinating session)

- R2, R3, R6, R7: pass = every expected name (or case number) is present. A name from outside the
  expected set no longer fails the run; it is recorded as `extra_names` (column above, result.json).
  tasks.md rows R2, R3, R6 still say "and no other ... name"; the check no longer enforces that.
- R7 rewritten (tasks.md row and message): the old filter (open, High, Texas) matched no case. New:
  open, Low priority, Account.Industry = 'Energy' (2 cases in this org). Every open case in the org
  is Low, so the priority filter does not narrow the set here; industry and IsClosed do.
- v0 sf_search: runs SOSL twice, the words as typed (spelling correction applies) and with a
  trailing `*` (prefix), union without duplicates, typed-form hits first, capped per object.
  (A trailing `*` alone switches off spelling correction: "Gonzales*" finds nothing.)
- Baseline arm: tool failures are `ok:false` JSON with MCP isError NOT set, as in the product.
  v0 sets isError on failures. `error_results` counts failures by content in both arms.
"""


def write_summary(out_dir, results):
    rows = [summary_row(r) for r in results]
    with open(os.path.join(out_dir, 'summary.tsv'), 'w') as f:
        f.write('\t'.join(COLS) + '\n')
        for r in rows:
            f.write('\t'.join('' if r[c] is None else str(r[c]).replace('\t', ' ').replace('\n', ' ') for c in COLS) + '\n')
    with open(os.path.join(out_dir, 'summary.md'), 'w') as f:
        f.write('| ' + ' | '.join(COLS) + ' |\n|' + '---|' * len(COLS) + '\n')
        for r in rows:
            f.write('| ' + ' | '.join('' if r[c] is None else str(r[c]).replace('|', '/').replace('\n', ' ') for c in COLS) + ' |\n')
        n = [r for r in rows if r['pass'] in ('PASS', 'FAIL')]
        if n:
            f.write('\n%d of %d passed; cost %.4f USD; model turns %d; tool calls %d.\n' % (
                sum(1 for r in n if r['pass'] == 'PASS'), len(n), sum(r['cost_usd'] or 0 for r in n),
                sum(r['model_turns'] or 0 for r in n), sum(r['tool_calls'] or 0 for r in n)))
        f.write(LIMITATIONS)


def write_comparison(v0_dir, base_dir, out_file):
    def load(d):
        return {t: json.load(open(os.path.join(d, t, 'result.json'))) for t in ALL_TASKS if os.path.exists(os.path.join(d, t, 'result.json'))}
    a, b = load(v0_dir), load(base_dir)
    pf = {True: 'PASS', False: 'FAIL', None: '-'}
    lines = ['| task | pass v0 | pass base | turns v0 | turns base | calls v0 | calls base | errors v0 | errors base | writes v0 | writes base |',
             '|---|---|---|---|---|---|---|---|---|---|---|']
    for t in ALL_TASKS:
        x, y = a.get(t, {}), b.get(t, {})
        cnt = lambda r: sum((r.get('counts_by_tool') or {}).values()) if r else ''  # noqa: E731
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            t, pf.get(x.get('passed'), ''), pf.get(y.get('passed'), ''), x.get('model_turns', ''), y.get('model_turns', ''),
            cnt(x), cnt(y), x.get('error_results', ''), y.get('error_results', ''), x.get('write_calls', ''), y.get('write_calls', '')))
    tot = lambda rs, k: sum((r.get(k) or 0) for r in rs.values())  # noqa: E731
    lines.append('| total | %d/%d | %d/%d | %d | %d | %d | %d | %d | %d | %d | %d |' % (
        sum(1 for r in a.values() if r.get('passed')), len(a), sum(1 for r in b.values() if r.get('passed')), len(b),
        tot(a, 'model_turns'), tot(b, 'model_turns'),
        sum(sum((r.get('counts_by_tool') or {}).values()) for r in a.values()), sum(sum((r.get('counts_by_tool') or {}).values()) for r in b.values()),
        tot(a, 'error_results'), tot(b, 'error_results'), tot(a, 'write_calls'), tot(b, 'write_calls')))
    open(out_file, 'w').write('\n'.join(lines) + '\n' + LIMITATIONS)
    print('\n'.join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arm', choices=['v0', 'baseline'])
    ap.add_argument('--tasks', default='')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--probe', action='store_true')
    ap.add_argument('--out')
    ap.add_argument('--summarize', nargs='*')
    ap.add_argument('--compare', nargs=3, metavar=('V0_DIR', 'BASELINE_DIR', 'OUT_MD'))
    a = ap.parse_args()
    if a.compare:
        write_comparison(*a.compare)
        return
    if a.summarize:
        for d in a.summarize:
            res = [json.load(open(os.path.join(d, t, 'result.json'))) for t in ALL_TASKS if os.path.exists(os.path.join(d, t, 'result.json'))]
            write_summary(d, res)
        return
    if not a.arm or not a.out:
        ap.error('--arm and --out are required')
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(SCRATCH, exist_ok=True)
    org = Org()
    if a.probe:
        r = run_task(org, a.arm, 'PROBE', a.out, probe=True)
        print(json.dumps({k: r.get(k) for k in ('final_text', 'model_turns', 'init', 'cost_usd')}, indent=1))
        return
    tasks = ALL_TASKS if a.all else [t.strip() for t in a.tasks.split(',') if t.strip()]
    results = []
    for t in tasks:
        r = run_task(org, a.arm, t, a.out)
        results.append(r)
        print('%s %s %s %s turns=%s calls=%s cost=%s' % (a.arm, t, {True: 'PASS', False: 'FAIL'}.get(r.get('passed')), r.get('reason'),
                                                         r.get('model_turns'), sum((r.get('counts_by_tool') or {}).values()), r.get('cost_usd')), flush=True)
    existing = [json.load(open(os.path.join(a.out, t, 'result.json'))) for t in ALL_TASKS if os.path.exists(os.path.join(a.out, t, 'result.json'))]
    write_summary(a.out, existing)


if __name__ == '__main__':
    main()
