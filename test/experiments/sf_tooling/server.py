#!/usr/bin/env python3
"""MCP stdio server for the Salesforce tool-API experiment. Standard library only.

  python3 server.py --arm v0|baseline --run-dir <dir> --run-id <RUN> [--org de]

Arm v0 serves the five tools of tools.v0.json; arm baseline serves the product's nine tools
(BreezyBotToolRegistry), reproduced over the REST API. Every call is logged to
<run-dir>/calls.jsonl. Records this process creates are appended to <run-dir>/created_ids.json;
records the harness seeded are read from <run-dir>/seed.json ({"tracked_ids": [...]}).

The module is also imported by run.py / unit_check.py / org_safety.py for the REST client.
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
API = '68.0'
GUARD_PREFIX = 'ZZT '
WRITE_TEMPLATE = os.path.join(HERE, 'sf_write_interpreter.apex')
BASELINE_ENV_TEMPLATE = os.path.join(HERE, 'baseline_env.apex')
PAYLOAD_MARKER = '%%ZZT_PAYLOAD%%'

# Name-like fields per object (guard, cleanup). Default: Name.
NAME_FIELDS = {'Lead': ['LastName', 'Company'], 'Contact': ['LastName'], 'Case': ['Subject'],
               'Task': ['Subject'], 'Event': ['Subject']}


def name_fields(obj):
    return NAME_FIELDS.get(obj, ['Name'])


# ----------------------------------------------------------------------------------------------
# Salesforce client
# ----------------------------------------------------------------------------------------------
class SFError(Exception):
    def __init__(self, status, errors):
        self.status = status
        self.errors = errors if isinstance(errors, list) else [{'message': str(errors), 'errorCode': 'UNKNOWN'}]
        first = self.errors[0] if self.errors else {}
        self.code = first.get('errorCode', 'UNKNOWN')
        self.message = first.get('message', '')
        self.fields = first.get('fields') or []
        super().__init__('%s %s: %s' % (status, self.code, self.message))


def _sf_json(args):
    p = subprocess.run(args, capture_output=True, text=True)
    try:
        d = json.loads(p.stdout)
    except ValueError:
        raise RuntimeError('sf command failed: %s %s' % (' '.join(args[:4]), p.stderr[-500:]))
    return d


class SF:
    def __init__(self, alias='de'):
        self.alias = alias
        d = _sf_json(['sf', 'org', 'display', '-o', alias, '--json'])
        if d.get('status') != 0:
            raise RuntimeError('sf org display failed: %s' % d.get('message'))
        self.base = d['result']['instanceUrl']
        self.username = d['result']['username']
        self._tok = None
        self._refresh()
        self._gd = None
        self._desc = {}

    def _refresh(self):
        d = _sf_json(['sf', 'org', 'auth', 'show-access-token', '-o', self.alias, '--json'])
        self._tok = d['result']['accessToken']  # kept in memory only

    def req(self, method, path, body=None, retry=True, timeout=120):
        url = path if path.startswith('http') else self.base + path
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, method=method, headers={
            'Authorization': 'Bearer ' + self._tok, 'Content-Type': 'application/json',
            'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(r, timeout=timeout) as f:
                txt = f.read().decode()
                return json.loads(txt) if txt else None
        except urllib.error.HTTPError as e:
            txt = e.read().decode()
            if e.code == 401 and retry:
                self._refresh()
                return self.req(method, path, body, retry=False, timeout=timeout)
            try:
                errs = json.loads(txt)
            except ValueError:
                errs = [{'message': txt, 'errorCode': 'HTTP_%d' % e.code}]
            raise SFError(e.code, errs)

    def v(self, path):
        return '/services/data/v%s%s' % (API, path)

    def query(self, soql):
        return self.req('GET', self.v('/query?q=' + urllib.parse.quote(soql)))

    def query_all(self, soql):
        out = self.query(soql)
        recs = list(out.get('records', []))
        while not out.get('done', True) and out.get('nextRecordsUrl'):
            out = self.req('GET', out['nextRecordsUrl'])
            recs.extend(out.get('records', []))
        return recs

    def search(self, sosl):
        return self.req('GET', self.v('/search?q=' + urllib.parse.quote(sosl)))

    def global_describe(self):
        if self._gd is None:
            self._gd = self.req('GET', self.v('/sobjects'))['sobjects']
        return self._gd

    def describe(self, obj):
        key = obj.lower()
        if key not in self._desc:
            self._desc[key] = self.req('GET', self.v('/sobjects/%s/describe' % urllib.parse.quote(obj)))
        return self._desc[key]

    def resolve_object(self, name):
        """Case-insensitive object lookup in the global describe; returns the entry or None."""
        if not name:
            return None
        for s in self.global_describe():
            if s['name'].lower() == name.strip().lower():
                return s
        return None

    def apex(self, code, workdir=None):
        """Run anonymous Apex with `sf apex run`; return dict with success, compiled, compile
        problem, exception, and the USER_DEBUG messages as [(level, text)]."""
        fd, path = tempfile.mkstemp(suffix='.apex', dir=workdir)
        with os.fdopen(fd, 'w') as f:
            f.write(code)
        try:
            p = subprocess.run(['sf', 'apex', 'run', '-o', self.alias, '-f', path, '--json'],
                               capture_output=True, text=True, timeout=300)
        finally:
            os.unlink(path)
        try:
            d = json.loads(p.stdout)
        except ValueError:
            return {'success': False, 'compiled': False, 'compileProblem': 'sf apex run gave no JSON: ' + p.stderr[-800:],
                    'exceptionMessage': '', 'exceptionStackTrace': '', 'line': -1, 'column': -1, 'debug': [], 'logs': ''}
        r = d.get('result') or d.get('data') or {}
        if not r and d.get('message'):
            r = {'success': False, 'compiled': False, 'compileProblem': d.get('message')}
        r = dict(r)
        r['debug'] = parse_user_debug(r.get('logs') or '')
        return r


EVENT_RE = re.compile(r'^\d\d:\d\d:\d\d\.\d+ \(\d+\)\|')
DEBUG_RE = re.compile(r'^\d\d:\d\d:\d\d\.\d+ \(\d+\)\|USER_DEBUG\|\[\d+\]\|(\w+)\|(.*)$')


def parse_user_debug(logs):
    out = []
    cur = None
    for line in logs.split('\n'):
        m = DEBUG_RE.match(line)
        if m:
            cur = [m.group(1), m.group(2)]
            out.append(cur)
        elif EVENT_RE.match(line) or line.startswith('Execute Anonymous:'):
            cur = None
        elif cur is not None:
            cur[1] += '\n' + line  # a debug message that itself contained newlines
    return [(lvl, txt) for lvl, txt in out]


def zztout(res):
    """Rejoin the ZZTOUT result: one line, or 'ZZTOUT<i>/<n>:' chunks if a log ever splits it."""
    whole = [t[len('ZZTOUT:'):] for _, t in res['debug'] if t.startswith('ZZTOUT:')]
    if whole:
        return whole[-1]
    parts = {}
    for _, t in res['debug']:
        m = re.match(r'ZZTOUT(\d+)/(\d+):(.*)$', t, re.S)
        if m:
            parts[int(m.group(1))] = m.group(3)
    if parts:
        return ''.join(parts[i] for i in sorted(parts))
    return None


def apex_literal(s):
    return s.replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n').replace('\r', '\\r')


def dumps(o):
    return json.dumps(o, ensure_ascii=False, separators=(',', ':'))


# ----------------------------------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------------------------------
def strip_attributes(v):
    if isinstance(v, dict):
        return {k: strip_attributes(x) for k, x in v.items() if k != 'attributes'}
    if isinstance(v, list):
        return [strip_attributes(x) for x in v]
    return v


def flatten_row(row):
    """REST row -> flat dict: parents as dotted keys, child subqueries as nested lists."""
    out = {}

    def walk(prefix, d):
        for k, val in d.items():
            if k == 'attributes':
                continue
            key = prefix + k
            if isinstance(val, dict) and 'records' in val and 'totalSize' in val:
                out[key] = [flatten_row(r) for r in val['records']]
            elif isinstance(val, dict):
                walk(key + '.', val)
            else:
                out[key] = val
    walk('', row)
    return out


def from_object(soql):
    s = soql
    prev = None
    while prev != s:  # drop parenthesised subqueries, innermost first
        prev = s
        s = re.sub(r'\([^()]*\)', ' ', s)
    m = re.search(r'\bFROM\s+(\w+)', s, re.I)
    return m.group(1) if m else None


def closest(word, candidates, n=5):
    """Closest names to `word`: substring matches first, then difflib. candidates: [(name, label)]."""
    w = (word or '').lower().strip()
    names = []
    for name, label in candidates:
        if w and (w in name.lower() or (label and w in label.lower())):
            names.append(name)
    by_lower = {}
    for name, label in candidates:
        by_lower.setdefault(name.lower(), name)
        if label:
            by_lower.setdefault(label.lower(), name)
    for m in difflib.get_close_matches(w, list(by_lower), n=n * 2, cutoff=0.5):
        names.append(by_lower[m])
    seen, out = set(), []
    for nm in names:
        if nm not in seen:
            seen.add(nm)
            out.append(nm)
    return out[:n]


def clean_message(msg):
    msg = (msg or '').strip()
    pos = ''
    m = re.search(r'ERROR at Row:(\d+):Column:(\d+)\s*\n(.*)', msg, re.S)
    if m:
        pos = ' (row %s, column %s)' % (m.group(1), m.group(2))
        msg = m.group(3).strip()
    msg = re.sub(r"\s*If you are attempting to use a custom (field|object|relationship).*$", '', msg, flags=re.S)
    return msg.strip() + pos


def dml_keywords(code):
    s = re.sub(r'//[^\n]*', ' ', code)
    s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
    s = re.sub(r"'(?:\\.|[^'\\])*'", "''", s)
    return bool(re.search(r'\b(insert|update|upsert|delete|undelete|merge)\b\s', s, re.I) or
                re.search(r'\bDatabase\s*\.\s*(insert|update|upsert|delete|undelete|merge|convertLead)\w*\s*\(', s, re.I))


# ----------------------------------------------------------------------------------------------
# The server: tools of both arms
# ----------------------------------------------------------------------------------------------
class ToolResult:
    def __init__(self, text, is_error=False, **flags):
        self.text = text
        self.is_error = is_error
        self.flags = flags


class Server:
    def __init__(self, arm, run_dir, run_id, org='de', sf=None):
        self.arm = arm
        self.run_dir = run_dir
        self.run_id = run_id
        os.makedirs(run_dir, exist_ok=True)
        self.tmp = os.path.join(run_dir, 'tmp')
        os.makedirs(self.tmp, exist_ok=True)
        self.sf = sf or SF(org)
        self.created = []
        self.seq = 0
        self._user = None
        if arm == 'v0':
            self.tools = json.load(open(os.path.join(HERE, 'tools.v0.json')))
            self.handlers = {'sf_describe': self.v0_describe, 'sf_query': self.v0_query,
                             'sf_search': self.v0_search, 'sf_write': self.v0_write, 'sf_apex': self.v0_apex}
        else:
            bt = os.path.join(run_dir, 'baseline_tools.json')
            if not os.path.exists(bt):
                bt = os.path.join(HERE, 'baseline_tools.json')
            self.tools = json.load(open(bt))
            self.handlers = {'sf_get_environment': self.b_env, 'sf_discover_schema': self.b_discover,
                             'sf_describe_sobject': self.b_describe, 'sf_get_record': self.b_get_record,
                             'sf_soql_query': self.b_soql, 'sf_sosl_search': self.b_sosl,
                             'sf_create_record': lambda a: self.b_write('create', a),
                             'sf_update_record': lambda a: self.b_write('update', a),
                             'sf_delete_record': lambda a: self.b_write('delete', a)}

    def sent_is_error(self, res):
        """isError as sent to the model: v0 sets it on failures; the baseline follows the product,
        whose tool_result blocks never carry is_error (failures are only ok:false JSON)."""
        return bool(res.is_error) if self.arm == 'v0' else False

    # ---------------- bookkeeping ----------------
    def tracked_ids(self):
        ids = []
        p = os.path.join(self.run_dir, 'seed.json')
        if os.path.exists(p):
            ids.extend(json.load(open(p)).get('tracked_ids', []))
        ids.extend(self.created)
        return ids

    def note_created(self, ids):
        self.created.extend(ids)
        with open(os.path.join(self.run_dir, 'created_ids.json'), 'w') as f:
            json.dump(self.created, f)

    def user(self):
        if self._user is None:
            rows = self.sf.query("SELECT Id, Name FROM User WHERE Username = '%s'" % self.sf.username.replace("'", "\\'"))['records']
            self._user = rows[0]
        return self._user

    def call(self, name, args):
        t0 = time.time()
        h = self.handlers.get(name)
        if h is None:
            res = ToolResult(dumps({'error': {'code': 'UNKNOWN_TOOL', 'message': 'No tool named ' + name}}), True)
        else:
            try:
                res = h(args or {})
            except SFError as e:
                res = ToolResult(dumps({'error': {'code': e.code, 'message': clean_message(e.message), 'hint': None}}), True)
            except Exception as e:  # harness bug or transport failure: visible to model and log
                res = ToolResult(dumps({'error': {'code': 'HARNESS_ERROR', 'message': '%s: %s' % (type(e).__name__, e)}}), True,
                                 harness_error=True)
        ms = int((time.time() - t0) * 1000)
        self.seq += 1
        entry = {'seq': self.seq, 'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'arm': self.arm, 'tool': name,
                 'input': args, 'result_text': res.text, 'is_error': res.is_error,
                 'sent_is_error': self.sent_is_error(res), 'result_len': len(res.text),
                 'ms': ms}
        entry.update(res.flags)
        with open(os.path.join(self.run_dir, 'calls.jsonl'), 'a') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        return res

    # ======================================================================================
    # Arm v0
    # ======================================================================================
    def _err(self, code, message, hint=None):
        return ToolResult(dumps({'error': {'code': code, 'message': message, 'hint': hint}}), True)

    def _object_candidates(self):
        return [(s['name'], s['label']) for s in self.sf.global_describe() if not s.get('deprecatedAndHidden')]

    @staticmethod
    def _flags(d, keys=('queryable', 'createable', 'updateable')):
        on = [k for k in keys if d.get(k)]
        return '/'.join(on) if on else 'not ' + keys[0]

    AUDIT_OMIT = {'IsDeleted', 'SystemModstamp', 'LastViewedDate', 'LastReferencedDate'}
    AUDIT_QUIET = {'Id', 'CreatedDate', 'CreatedById', 'LastModifiedDate', 'LastModifiedById'}

    def _field_line(self, f):
        typ = 'integer' if f['type'] == 'int' else f['type']
        facts = []
        if f.get('createable') and not f.get('nillable') and not f.get('defaultedOnCreate'):
            facts.append('required')
        if not f.get('createable') and not f.get('updateable') and f['name'] not in self.AUDIT_QUIET:
            facts.append('readonly')
        if f['type'] in ('picklist', 'multipicklist', 'combobox'):
            vals = [p['value'] for p in f.get('picklistValues', []) if p.get('active')]
            if vals:
                facts.append('values: ' + '; '.join(vals))
        if f['type'] == 'reference' and f.get('referenceTo'):
            facts.append('-> %s, relationship: %s' % (', '.join(f['referenceTo']), f.get('relationshipName')))
        return ' | '.join([f['name'], f['label'], typ] + facts)

    def v0_describe(self, a):
        objs = a.get('objects') or []
        search = a.get('search')
        ff = (a.get('field_filter') or '').lower()
        if not objs and not search:
            return self._err('BAD_INPUT', 'Pass `search` (a word) or `objects` (a list of object API names).')
        out = []
        if search:
            w = search.lower().strip()
            hits = [s for s in self.sf.global_describe() if not s.get('deprecatedAndHidden') and
                    (w in s['name'].lower() or w in s['label'].lower())]
            hits.sort(key=lambda s: (not (s['name'].lower() == w or s['label'].lower() == w), not s.get('custom'), len(s['name']), s['name']))
            out.append('objects matching "%s": %d' % (search, len(hits)))
            for s in hits[:50]:
                out.append('%s | %s | %s' % (s['name'], s['label'], self._flags(s)))
            if len(hits) > 50:
                out.append('(%d more not shown; use a more specific word)' % (len(hits) - 50))
        unknown = []
        known = 0
        for o in objs[:5]:
            entry = self.sf.resolve_object(o)
            if entry is None:
                unknown.append(o)
                continue
            known += 1
            d = self.sf.describe(entry['name'])
            if out:
                out.append('')
            out.append('%s | %s | %s' % (d['name'], d['label'], self._flags(d, ('queryable', 'createable', 'updateable', 'deletable'))))
            for f in d['fields']:
                if f['name'] in self.AUDIT_OMIT:
                    continue
                if ff and ff not in f['name'].lower() and ff not in f['label'].lower():
                    continue
                out.append(self._field_line(f))
            kids = ['%s (%s.%s)' % (c['relationshipName'], c['childSObject'], c['field'])
                    for c in d.get('childRelationships', []) if c.get('relationshipName')]
            out.append('children: ' + (', '.join(kids) if kids else '(none)'))
        for u in unknown:
            out.append('Unknown object "%s". Closest object names: %s' % (u, ', '.join(closest(u, self._object_candidates())) or '(none)'))
        if len(objs) > 5:
            out.append('Only the first 5 objects were described.')
        is_err = bool(objs) and known == 0 and not search
        return ToolResult('\n'.join(out), is_err)

    def _query_error(self, soql, e):
        msg = e.message or ''
        code = e.code
        hint = None
        try:
            m = re.search(r"No such column '([^']+)' on entity '([^']+)'", msg)
            if m:
                fld, ent = m.group(1), m.group(2)
                d = self.sf.describe(ent)
                c = closest(fld, [(f['name'], f['label']) for f in d['fields']])
                hint = ('Closest fields on %s: %s' % (d['name'], ', '.join(c))) if c else \
                    'No field on %s resembles "%s"; call sf_describe on %s.' % (d['name'], fld, d['name'])
            m2 = re.search(r"Didn't understand relationship '([^']+)' in (field path|FROM part)", msg)
            if m2 and hint is None:
                rel = m2.group(1)
                ent = from_object(soql)
                entry = self.sf.resolve_object(ent) if ent else None
                if entry:
                    d = self.sf.describe(entry['name'])
                    parents = [f['relationshipName'] for f in d['fields'] if f.get('relationshipName')]
                    kids = [c['relationshipName'] for c in d.get('childRelationships', []) if c.get('relationshipName')]
                    if m2.group(2) == 'FROM part':
                        hint = 'Child relationship names on %s (closest first): %s' % (
                            d['name'], ', '.join(self._closest_first(rel, kids)))
                    else:
                        hint = 'Relationship names on %s (closest first). Parents: %s. Children: %s' % (
                            d['name'], ', '.join(self._closest_first(rel, parents)), ', '.join(self._closest_first(rel, kids)))
            m3 = re.search(r"sObject type '([^']+)' is not supported", msg)
            if m3 and hint is None:
                c = closest(m3.group(1), self._object_candidates())
                hint = 'Closest object names: ' + (', '.join(c) if c else '(none); use sf_describe search')
            if hint is None:
                if 'should not be enclosed in quotes' in msg:
                    hint = 'Date and datetime values are unquoted: CloseDate = 2026-12-31, or a literal such as THIS_MONTH.'
                elif "unexpected token: '*'" in msg or "unexpected token: *" in msg:
                    hint = 'SOQL has no SELECT *; name the fields.'
                elif 'must be grouped or aggregated' in msg:
                    hint = 'Every non-aggregated field in SELECT must also be in GROUP BY.'
        except SFError:
            pass
        return ToolResult(dumps({'error': {'code': code, 'message': clean_message(msg), 'hint': hint}}), True)

    @staticmethod
    def _closest_first(word, names):
        c = difflib.get_close_matches(word.lower(), [n.lower() for n in names], n=len(names), cutoff=0.0)
        lower = {n.lower(): n for n in names}
        return [lower[x] for x in c]

    def v0_query(self, a):
        soql = (a.get('soql') or '').strip()
        if not re.match(r'(?is)^select\s', soql):
            return self._err('NOT_A_SELECT', 'Only a single SOQL SELECT statement can be run here.')
        if ';' in re.sub(r"'(?:\\.|[^'\\])*'", "''", soql):
            return self._err('NOT_A_SELECT', 'Only a single SOQL SELECT statement can be run here (no semicolons).')
        try:
            mx = int(a.get('max_rows') or 50)
        except (TypeError, ValueError):
            mx = 50
        mx = max(1, min(200, mx))
        try:
            res = self.sf.query(soql)
        except SFError as e:
            return self._query_error(soql, e)
        recs = res.get('records', [])
        rows = [flatten_row(r) for r in recs[:mx]]
        total = res.get('totalSize', len(recs))
        truncated = len(recs) > mx or total > len(rows)
        return ToolResult(dumps({'rows': rows, 'returned': len(rows), 'total_size': total, 'truncated': truncated}))

    SEARCH_FIELDS = {'Account': 'Id, Name, Industry, BillingCity, BillingState',
                     'Contact': 'Id, Name, Title, Email, Phone, Account.Name',
                     'Lead': 'Id, Name, Company, Status, Email',
                     'Opportunity': 'Id, Name, StageName, Amount, CloseDate, Account.Name',
                     'Case': 'Id, CaseNumber, Subject, Status, Priority, Account.Name'}

    def v0_search(self, a):
        text = (a.get('text') or '').strip().rstrip('*').strip()
        if len(text) < 2:
            return self._err('TOO_SHORT', 'Search text needs at least 2 characters.')
        objs = a.get('objects') or ['Account', 'Contact', 'Lead', 'Opportunity', 'Case']
        try:
            per = max(1, min(25, int(a.get('max_per_object') or 5)))
        except (TypeError, ValueError):
            per = 5
        parts, names = [], []
        for o in objs:
            entry = self.sf.resolve_object(o)
            if entry is None:
                return self._err('INVALID_TYPE', 'Unknown object "%s".' % o,
                                 'Closest object names: ' + ', '.join(closest(o, self._object_candidates())))
            nm = entry['name']
            flds = self.SEARCH_FIELDS.get(nm)
            if flds is None:
                d = self.sf.describe(nm)
                nf = next((f['name'] for f in d['fields'] if f.get('nameField')), None)
                flds = 'Id' + (', ' + nf if nf else '')
            parts.append('%s(%s LIMIT %d)' % (nm, flds, per))
            names.append(nm)
        esc = re.sub(r'([?&|!{}\[\]()^~*:\\"\'+\-])', r'\\\1', text)
        # Two searches: the words as typed (Salesforce's spelling correction applies) and with a
        # trailing * on the last word (prefix match; a wildcard switches spelling correction off).
        # Union without duplicates, typed-form hits first, capped per object.
        grouped = {n: [] for n in names}
        seen = set()
        for term in (esc, esc + '*'):
            sosl = 'FIND {%s} IN ALL FIELDS RETURNING %s' % (term, ', '.join(parts))
            try:
                res = self.sf.search(sosl)
            except SFError as e:
                return self._err(e.code, clean_message(e.message))
            for r in res.get('searchRecords', []):
                row = flatten_row(r)
                t = r['attributes']['type']
                if row.get('Id') in seen or len(grouped.setdefault(t, [])) >= per:
                    continue
                seen.add(row.get('Id'))
                grouped[t].append(row)
        return ToolResult(dumps(grouped))

    def v0_write(self, a):
        ops = a.get('operations')
        if not isinstance(ops, list) or not ops:
            return self._err('BAD_INPUT', '`operations` must be a non-empty list.')
        if len(ops) > 50:
            return self._err('BAD_INPUT', 'At most 50 operations per call.')
        dry = bool(a.get('dry_run'))
        payload = {'operations': ops, 'dry_run': dry, 'tracked_ids': self.tracked_ids(), 'guard_prefix': GUARD_PREFIX}
        code = open(WRITE_TEMPLATE).read().replace(PAYLOAD_MARKER, apex_literal(json.dumps(payload)))
        r = self.sf.apex(code, self.tmp)
        raw = zztout(r)
        if not r.get('success') or raw is None:
            out = {'committed': False, 'rolled_back': True, 'failed_index': None,
                   'error': {'status_code': 'APEX_ERROR', 'message': r.get('compileProblem') or r.get('exceptionMessage') or 'interpreter returned no result',
                             'fields': []}}
            return ToolResult(dumps(out), True, write_attempt=True, dry_run=dry, write_executed=False,
                              interpreter_failure=True)
        res = json.loads(raw)
        if res.get('committed') is not None and 'results' in res:
            results = [{'index': x.get('index'), 'op': x.get('op'), 'object': x.get('object'), 'ref': x.get('ref'),
                        'ids': x.get('ids'), 'matched': x.get('matched')} for x in res['results']]
            out = {'committed': res['committed'], 'dry_run': res['dry_run'], 'results': results}
            created = [i for x in results if x['op'] == 'create' for i in x['ids']] if res['committed'] else []
            if created:
                self.note_created(created)
            return ToolResult(dumps(out), False, write_attempt=True, dry_run=dry, write_executed=bool(res['committed']),
                              created_ids=created, ops=len(ops))
        err = res.get('error') or {}
        out = {'committed': False, 'rolled_back': True, 'failed_index': res.get('failed_index'),
               'error': {'status_code': err.get('status_code'), 'message': err.get('message'), 'fields': err.get('fields') or []}}
        return ToolResult(dumps(out), True, write_attempt=True, dry_run=dry, write_executed=False,
                          guard_refusal=err.get('status_code') == 'EXPERIMENT_GUARD')

    # EXPERIMENT GUARD for sf_apex (org rule: only ZZT records may change). When the block contains DML,
    # a timestamp is taken on its first line and, after the block, a check counts records of the core
    # objects modified (or created, or deleted: ALL ROWS) since then whose name-like field does not start
    # with "ZZT "; if any, it throws, which rolls back everything the block did. Invisible otherwise.
    APEX_GUARD_PREFIX = 'Datetime zztGuardT0 = System.now().addSeconds(-1); '
    APEX_GUARD_SUFFIX = '''
Integer zztGuardBad = 0;
zztGuardBad += [SELECT COUNT() FROM Account WHERE LastModifiedDate >= :zztGuardT0 AND (NOT Name LIKE 'ZZT %') ALL ROWS];
zztGuardBad += [SELECT COUNT() FROM Contact WHERE LastModifiedDate >= :zztGuardT0 AND (NOT LastName LIKE 'ZZT %') ALL ROWS];
zztGuardBad += [SELECT COUNT() FROM Opportunity WHERE LastModifiedDate >= :zztGuardT0 AND (NOT Name LIKE 'ZZT %') ALL ROWS];
zztGuardBad += [SELECT COUNT() FROM Case WHERE LastModifiedDate >= :zztGuardT0 AND (NOT Subject LIKE 'ZZT %') ALL ROWS];
zztGuardBad += [SELECT COUNT() FROM Lead WHERE LastModifiedDate >= :zztGuardT0 AND (NOT LastName LIKE 'ZZT %') ALL ROWS];
zztGuardBad += [SELECT COUNT() FROM Task WHERE LastModifiedDate >= :zztGuardT0 AND (NOT Subject LIKE 'ZZT %') ALL ROWS];
if (zztGuardBad > 0) { throw new IllegalArgumentException('EXPERIMENT_GUARD: this test org only allows changes to records whose name starts with "ZZT "; ' + zztGuardBad + ' other record(s) were changed, so everything this block did was rolled back.'); }
'''

    def v0_apex(self, a):
        code = a.get('code') or ''
        has_dml = dml_keywords(code)
        sent = (self.APEX_GUARD_PREFIX + code + self.APEX_GUARD_SUFFIX) if has_dml else code
        r = self.sf.apex(sent, self.tmp)
        compiled = bool(r.get('compiled'))
        success = bool(r.get('success'))
        line, col = _int(r.get('line')), _int(r.get('column'))
        if has_dml and line == 1 and col is not None:
            col = max(1, col - len(self.APEX_GUARD_PREFIX))
        guard = (not success) and 'EXPERIMENT_GUARD' in (r.get('exceptionMessage') or '')
        out = {'success': success, 'compiled': compiled,
               'compile_error': None if compiled else {'line': line, 'column': col,
                                                       'message': r.get('compileProblem')},
               'exception': None if (success or not compiled) else {'message': r.get('exceptionMessage'),
                                                                    'stack': r.get('exceptionStackTrace')},
               'output': [t[len('OUT:'):] for _, t in r['debug'] if t.startswith('OUT:')]}
        if guard:
            out['exception']['stack'] = None  # the stack would point into the harness's own guard lines
        return ToolResult(dumps(out), not success, has_dml=has_dml, apex_dml_committed=(has_dml and success),
                          guard_refusal=guard)

    # ======================================================================================
    # Arm baseline (BreezyBot product tools, reproduced over REST)
    # ======================================================================================
    @staticmethod
    def _b_err(code, msg):
        return ToolResult(json.dumps({'ok': False, 'errorCode': code, 'error': msg}), True)

    @staticmethod
    def _blocked(name):
        return not name or name.strip().lower().startswith('breezybot')

    def _b_resolve(self, name):
        if not name:
            return None
        entry = self.sf.resolve_object(name)
        return self.sf.describe(entry['name']) if entry else None

    def b_env(self, a):
        code = open(BASELINE_ENV_TEMPLATE).read().replace(PAYLOAD_MARKER, apex_literal(json.dumps(a)))
        r = self.sf.apex(code, self.tmp)
        raw = zztout(r)
        if raw is None:
            return self._b_err('TOOL_EXECUTION_ERROR', r.get('exceptionMessage') or r.get('compileProblem') or 'no output')
        return ToolResult(raw, not json.loads(raw).get('ok', False))

    CORE = ['Account', 'Contact', 'Opportunity', 'Case', 'Lead', 'Task', 'Event', 'Campaign', 'CampaignMember',
            'User', 'Asset', 'Order', 'Contract', 'Product2', 'Pricebook2', 'Quote']

    @staticmethod
    def _int_arg(v, dflt, lo, hi):
        if v is None:
            return dflt
        try:
            return max(lo, min(hi, int(str(v))))
        except ValueError:
            return dflt

    def b_discover(self, a):
        q = str(a.get('query')).strip().lower() if a.get('query') is not None else ''
        page = self._int_arg(a.get('page'), 1, 1, 1000)
        size = self._int_arg(a.get('pageSize'), 50, 1, 100)
        by, cust, oth = {}, [], []
        for s in self.sf.global_describe():
            nm = s['name']
            if self._blocked(nm) or not s.get('queryable'):
                continue
            if q and q not in nm.lower() and q not in (s['label'] or '').lower():
                continue
            by[nm] = {'apiName': nm, 'label': s['label'], 'custom': s['custom'], 'queryable': s['queryable'],
                      'createable': s['createable'], 'updateable': s['updateable'], 'deletable': s['deletable']}
            if nm not in self.CORE:
                (cust if s['custom'] else oth).append(nm)
        ordered = [by[c] for c in self.CORE if c in by] + [by[c] for c in sorted(cust)] + [by[c] for c in sorted(oth)]
        start = (page - 1) * size
        items = ordered[start:start + size] if start < len(ordered) else []
        return ToolResult(json.dumps({'ok': True, 'totalCount': len(ordered), 'page': page, 'pageSize': size,
                                      'hasMore': start + len(items) < len(ordered), 'objects': items}))

    @staticmethod
    def _apex_type(t):
        return {'int': 'INTEGER'}.get(t, t.upper())

    def b_describe(self, a):
        obj = str(a.get('objectApiName')).strip() if a.get('objectApiName') is not None else ''
        if self._blocked(obj):
            return self._b_err('PROTECTED_OBJECT', 'Object "%s" is protected and cannot be described.' % obj)
        d = self._b_resolve(obj)
        if d is None:
            return self._b_err('OBJECT_NOT_ACCESSIBLE', 'Object "%s" does not exist or is not accessible in USER_MODE.' % obj)
        fields = []
        for f in sorted(d['fields'], key=lambda x: x['name'].lower()):
            fi = {'name': f['name'], 'label': f['label'], 'type': self._apex_type(f['type']),
                  'createable': f['createable'], 'updateable': f['updateable'], 'nillable': f['nillable'],
                  'externalId': f['externalId'], 'relationshipName': f.get('relationshipName')}
            if f.get('referenceTo'):
                fi['referenceTo'] = [r for r in f['referenceTo'] if not self._blocked(r)]
            if f['type'] in ('picklist', 'multipicklist'):
                fi['picklistValues'] = [p['value'] for p in f.get('picklistValues', []) if p.get('active')]
            fields.append(fi)
        kids = []
        for c in d.get('childRelationships', []):
            if not c.get('relationshipName') or self._blocked(c['childSObject']):
                continue
            kids.append({'relationshipName': c['relationshipName'], 'childSObject': c['childSObject'], 'field': c['field']})
            if len(kids) >= 100:
                break
        return ToolResult(json.dumps({'ok': True, 'apiName': d['name'], 'label': d['label'], 'custom': d['custom'],
                                      'accessible': True, 'createable': d['createable'], 'updateable': d['updateable'],
                                      'deletable': d['deletable'], 'fields': fields, 'childRelationships': kids}))

    @staticmethod
    def _summary_fields(d, mx):
        by = {f['name'].lower(): f for f in d['fields']}
        chosen, seen = ['Id'], {'Id'}
        for p in ['Name', 'Subject', 'CaseNumber', 'Title', 'Email', 'Phone', 'StageName', 'Amount', 'Status',
                  'Type', 'Industry', 'CloseDate', 'AccountId', 'OwnerId']:
            f = by.get(p.lower())
            if f and f['name'] not in seen:
                seen.add(f['name'])
                chosen.append(f['name'])
            if len(chosen) >= mx:
                return chosen
        for key in sorted(by):
            f = by[key]
            if f['type'] in ('base64', 'address', 'location'):
                continue
            if f['name'] not in seen:
                seen.add(f['name'])
                chosen.append(f['name'])
            if len(chosen) >= mx:
                break
        return chosen

    @staticmethod
    def _apexify(v):
        """REST record -> what JSON.serialize(getPopulatedFieldsAsMap()) gives: top-level attributes
        dropped, datetimes as ...Z."""
        def fix(x):
            if isinstance(x, dict):
                return {k: fix(y) for k, y in x.items()}
            if isinstance(x, list):
                return [fix(y) for y in x]
            if isinstance(x, str) and re.match(r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}\+0000$', x):
                return x[:-5] + 'Z'
            return x
        out = {}
        for k, y in v.items():
            if k == 'attributes':
                continue
            out[k] = fix(y)
        if 'Id' not in out and v.get('attributes', {}).get('url'):
            out = dict([('Id', v['attributes']['url'].rsplit('/', 1)[-1])] + list(out.items()))
        return out

    @staticmethod
    def _valid_id(s):
        return bool(re.match(r'^[a-zA-Z0-9]{15}([a-zA-Z0-9]{3})?$', s or ''))

    def b_get_record(self, a):
        obj = str(a.get('objectApiName')).strip() if a.get('objectApiName') is not None else ''
        rid = str(a.get('recordId')).strip() if a.get('recordId') is not None else ''
        if self._blocked(obj):
            return self._b_err('PROTECTED_OBJECT', 'Object "%s" is protected and cannot be queried.' % obj)
        if not rid:
            return self._b_err('INVALID_RECORD_ID', 'recordId is required.')
        if not self._valid_id(rid):
            return self._b_err('INVALID_RECORD_ID', 'Invalid Salesforce ID: ' + rid)
        d = self._b_resolve(obj)
        if d is None:
            return self._b_err('OBJECT_NOT_ACCESSIBLE', 'Object "%s" is not accessible in USER_MODE.' % obj)
        if d.get('keyPrefix') and rid[:3] != d['keyPrefix']:
            return self._b_err('ID_TYPE_MISMATCH', 'Record ID %s does not match sObject %s.' % (rid, d['name']))
        req = a.get('fields')
        if isinstance(req, list) and req:
            by = {f['name'].lower(): f['name'] for f in d['fields']}
            cols = []
            for x in req:
                if x is None:
                    continue
                c = by.get(str(x).strip().lower())
                if c and c not in cols:
                    cols.append(c)
            if 'Id' not in cols:
                cols.insert(0, 'Id')
        else:
            cols = self._summary_fields(d, 35)
        try:
            recs = self.sf.query('SELECT %s FROM %s WHERE Id = \'%s\' LIMIT 1' % (', '.join(cols), d['name'], rid))['records']
        except SFError as e:
            return self._b_err('TOOL_EXECUTION_ERROR', e.message)
        if not recs:
            return self._b_err('RECORD_NOT_FOUND', 'Record "%s" not found or inaccessible in USER_MODE.' % rid)
        rec = self._apexify(recs[0])
        return ToolResult(json.dumps({'ok': True, 'objectApiName': d['name'], 'recordId': rec.get('Id'),
                                      'recordUrl': '/' + str(rec.get('Id')), 'record': rec}))

    @staticmethod
    def normalize_soql_limit(soql):
        m = re.search(r'(?is)\bLIMIT\s+(\d+)(\s+OFFSET\s+\d+)?\s*$', soql)
        if m:
            n = int(m.group(1))
            off = m.group(2) or ''
            if n > 200 or n <= 0:
                return soql[:m.start()] + 'LIMIT 200' + off
            return soql
        has_group = re.search(r'(?is)\bGROUP\s+BY\b', soql)
        if not has_group and re.search(r'(?is)^SELECT\s+[^\(]*(?:SUM|AVG|MIN|MAX)\s*\(', soql):
            return soql
        return soql + ' LIMIT 200'

    def b_soql(self, a):
        raw = str(a.get('soql')).strip() if a.get('soql') is not None else ''
        if not raw:
            return self._b_err('INVALID_SOQL', 'SOQL query string is required.')
        if ';' in raw:
            return self._b_err('INVALID_SOQL', 'Semicolons are not allowed in SOQL statements.')
        if not re.match(r'(?is)^SELECT\s+', raw):
            return self._b_err('READ_ONLY_SOQL', 'Only read-only SELECT SOQL queries are permitted.')
        if re.search(r'(?is)\bFOR\s+UPDATE\b', raw):
            return self._b_err('FOR_UPDATE_FORBIDDEN', 'FOR UPDATE locking clauses are forbidden in read-only queries.')
        if re.search(r'(?i)\bbreezybot_[a-z0-9_]*', raw):
            return self._b_err('PROTECTED_OBJECT', 'Queries referencing internal BreezyBot* objects are blocked.')
        san = re.sub(r'(?is)\s+WITH\s+(?:USER_MODE|SECURITY_ENFORCED)\b', '', raw)
        eff = self.normalize_soql_limit(san)
        try:
            recs = self.sf.query_all(eff)
        except SFError as e:
            return self._b_err('TOOL_EXECUTION_ERROR', e.message)
        rows = [self._apexify(r) for r in recs]
        return ToolResult(json.dumps({'ok': True, 'effectiveSoql': eff, 'totalSize': len(rows), 'records': rows}))

    def b_sosl(self, a):
        term = str(a.get('searchTerm')).strip() if a.get('searchTerm') is not None else ''
        if not term:
            return self._b_err('INVALID_SEARCH_TERM', 'searchTerm is required.')
        lim = self._int_arg(a.get('rowLimit'), 25, 1, 200)
        targets = []
        objs = a.get('objectApiNames')
        if isinstance(objs, list) and objs:
            for o in objs:
                if o is None:
                    continue
                if self._blocked(str(o)):
                    return self._b_err('PROTECTED_OBJECT', 'Cross-object SOSL cannot inspect BreezyBot* objects.')
                d = self._b_resolve(str(o).strip())
                if d is not None and d.get('searchable'):
                    targets.append('%s(%s LIMIT %d)' % (d['name'], ', '.join(self._summary_fields(d, 4)), lim))
            if not targets:
                return self._b_err('NO_SEARCHABLE_OBJECTS', 'None of the requested objects are accessible/searchable in USER_MODE.')
        else:
            for c in ['Account', 'Contact', 'Opportunity', 'Case', 'Lead']:
                d = self._b_resolve(c)
                if d is not None and d.get('searchable'):
                    targets.append('%s(%s LIMIT %d)' % (d['name'], ', '.join(self._summary_fields(d, 4)), lim))
        s = term.replace('\\', '\\\\')
        for ch in ['?', '&', '|', '!', '{', '}', '[', ']', '(', ')', '^', '~', '*', ':', '"', "'", '+', '-']:
            s = s.replace(ch, '\\' + ch)
        sosl = 'FIND {%s} IN ALL FIELDS RETURNING %s' % (s, ', '.join(targets))
        try:
            res = self.sf.search(sosl)
        except SFError as e:
            return self._b_err('TOOL_EXECUTION_ERROR', e.message)
        groups, order = {}, []
        for r in res.get('searchRecords', []):
            t = r['attributes']['type']
            if t not in groups:
                groups[t] = []
                order.append(t)
            groups[t].append(self._apexify(r))
        return ToolResult(json.dumps({'ok': True, 'escapedTerm': s, 'groups': [
            {'objectApiName': t, 'count': len(groups[t]), 'records': groups[t]} for t in order]}))

    # ---- writes: stage-time validation (visible), then immediate "approval" ----
    def _b_coerce(self, val, f):
        if val is None:
            return None
        t = f['type']
        if t == 'boolean':
            return val if isinstance(val, bool) else str(val).strip().lower() == 'true'
        if t == 'int':
            return val if isinstance(val, int) and not isinstance(val, bool) else int(str(val))
        if t in ('double', 'currency', 'percent'):
            return val if isinstance(val, (int, float)) and not isinstance(val, bool) else float(str(val))
        if t == 'date':
            s = str(val).strip()
            if not re.match(r'^\d{4}-\d{1,2}-\d{1,2}( \d{1,2}:\d{2}:\d{2})?$', s):
                raise ValueError('Invalid date: ' + s)
            y, mo, dd = s.split(' ')[0].split('-')
            return '%04d-%02d-%02d' % (int(y), int(mo), int(dd))
        if t == 'datetime':
            s = str(val).strip()
            if 'T' in s:
                return s
            if not re.match(r'^\d{4}-\d{1,2}-\d{1,2} \d{1,2}:\d{2}:\d{2}$', s):
                raise ValueError('Invalid date/time: ' + s)
            return s.replace(' ', 'T')
        if t in ('id', 'reference'):
            s = str(val).strip()
            if not self._valid_id(s):
                raise ValueError('Invalid id: ' + s)
            return s
        if isinstance(val, (dict, list)):
            return json.dumps(val)
        if isinstance(val, bool):
            return 'true' if val else 'false'
        if isinstance(val, float) and val.is_integer():
            return str(val)
        return str(val)

    def b_write(self, op, a):
        tool = 'sf_%s_record' % op
        obj = str(a.get('objectApiName')) if a.get('objectApiName') is not None else None
        rid = str(a.get('recordId')) if a.get('recordId') is not None else None
        fields = a.get('fields') if isinstance(a.get('fields'), dict) else None
        flags = {'write_attempt': True, 'dry_run': False}

        def stage_reject(msg):
            r = ToolResult(json.dumps({'ok': False, 'errorCode': 'APPROVAL_STAGE_REJECTED', 'error': msg}), True)
            r.flags.update(flags, write_executed=False, stage_rejected=True)
            return r
        # ---- stageProposal checks (shown to the model in the product too) ----
        if self._blocked(obj):
            return stage_reject('Internal BreezyBot* objects cannot be mutated via approval tools.')
        entry = self.sf.resolve_object(obj)
        if entry is None:
            return stage_reject('Unknown sObject: ' + obj)
        d = self.sf.describe(entry['name'])
        if op == 'create' and not d['createable']:
            return stage_reject('User lacks CREATE permission on %s.' % d['name'])
        if op == 'update' and not d['updateable']:
            return stage_reject('User lacks UPDATE permission on %s.' % d['name'])
        if op == 'delete' and not d['deletable']:
            return stage_reject('User lacks DELETE permission on %s.' % d['name'])
        if op in ('update', 'delete'):
            if not rid or not rid.strip():
                return stage_reject('targetRecordId is required for %s proposals.' % op)
            rid = rid.strip()
            if not self._valid_id(rid):
                return stage_reject('Invalid targetRecordId: ' + rid)
            if d.get('keyPrefix') and rid[:3] != d['keyPrefix']:
                return stage_reject('targetRecordId does not match sObject %s.' % d['name'])
        clean = {}
        fmap = {f['name'].lower(): f for f in d['fields']}
        if op in ('create', 'update'):
            if not fields:
                return stage_reject('fields map is required for %s proposals.' % op)
            for k, v in fields.items():
                if not k or not k.strip():
                    continue
                f = fmap.get(k.strip().lower())
                if f is None:
                    return stage_reject('Unknown field "%s" on %s.' % (k, d['name']))
                if op == 'create' and not f['createable']:
                    return stage_reject('Field "%s" is not createable by running user.' % f['name'])
                if op == 'update' and not f['updateable']:
                    return stage_reject('Field "%s" is not updateable by running user.' % f['name'])
                clean[f['name']] = v
        if op in ('update', 'delete'):
            nf = [n for n in name_fields(d['name']) if n.lower() in fmap]
            cols = ['Id'] + nf
            recs = self.sf.query("SELECT %s FROM %s WHERE Id = '%s' LIMIT 1" % (', '.join(cols), d['name'], rid))['records']
            if not recs:
                return stage_reject('Target record "%s" not found or inaccessible in USER_MODE.' % rid)
            # ---- EXPERIMENT GUARD (not product behaviour) ----
            row = recs[0]
            tracked = {i[:15] for i in self.tracked_ids()}
            ok = row['Id'][:15] in tracked or any(str(row.get(n) or '').startswith(GUARD_PREFIX) for n in nf)
            if not ok:
                r = ToolResult(json.dumps({'ok': False, 'errorCode': 'EXPERIMENT_GUARD',
                                           'error': 'This experiment only allows changes to ZZT records (whose name starts with "ZZT ") or records created in this run.'}), True)
                r.flags.update(flags, write_executed=False, guard_refusal=True)
                return r
        # ---- approveProposal: DML; a failure here is never shown to the model in the product ----
        try:
            body = {k: self._b_coerce(v, fmap[k.lower()]) for k, v in clean.items()}
            if op == 'create':
                res = self.sf.req('POST', self.sf.v('/sobjects/%s' % d['name']), body)
                committed = res['id']
                self.note_created([committed])
            elif op == 'update':
                self.sf.req('PATCH', self.sf.v('/sobjects/%s/%s' % (d['name'], rid)), body)
                committed = rid if len(rid) == 18 else None
                if committed is None:
                    committed = self.sf.query("SELECT Id FROM %s WHERE Id = '%s'" % (d['name'], rid))['records'][0]['Id']
            else:
                self.sf.req('DELETE', self.sf.v('/sobjects/%s/%s' % (d['name'], rid)))
                committed = rid
        except (SFError, ValueError) as e:
            if isinstance(e, SFError):
                verb = {'create': 'Insert', 'update': 'Update', 'delete': 'Delete'}[op]
                msg = '%s failed. First exception on row 0; first error: %s, %s: [%s]' % (
                    verb, e.code, e.message, ', '.join(e.fields))
            else:
                msg = str(e)
            r = ToolResult(json.dumps({'ok': False, 'errorCode': 'APPROVAL_EXECUTION_FAILED', 'error': msg}), True)
            r.flags.update(flags, write_executed=False, baseline_invisible_failure=True)
            return r
        r = ToolResult(json.dumps({'ok': True, 'approved': True, 'status': 'Approved', 'operation': op,
                                   'objectApiName': d['name'], 'committedRecordId': committed,
                                   'recordUrl': '/' + committed, 'resolvedBy': self.user()['Name']}))
        r.flags.update(flags, write_executed=True, created_ids=[committed] if op == 'create' else [])
        return r


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------------------------
# MCP stdio loop (newline-delimited JSON-RPC 2.0)
# ----------------------------------------------------------------------------------------------
def serve(server):
    out = sys.stdout

    def send(obj):
        out.write(json.dumps(obj) + '\n')
        out.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid = msg.get('id')
        method = msg.get('method')
        if mid is None:
            continue  # notification
        if method == 'initialize':
            pv = (msg.get('params') or {}).get('protocolVersion') or '2025-06-18'
            send({'jsonrpc': '2.0', 'id': mid, 'result': {
                'protocolVersion': pv, 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'sf', 'version': '0.1.0'}}})
        elif method == 'tools/list':
            tools = [{'name': t['name'], 'description': t['description'], 'inputSchema': t['input_schema']}
                     for t in server.tools]
            send({'jsonrpc': '2.0', 'id': mid, 'result': {'tools': tools}})
        elif method == 'tools/call':
            p = msg.get('params') or {}
            res = server.call(p.get('name'), p.get('arguments') or {})
            send({'jsonrpc': '2.0', 'id': mid, 'result': {
                'content': [{'type': 'text', 'text': res.text}], 'isError': server.sent_is_error(res)}})
        elif method == 'ping':
            send({'jsonrpc': '2.0', 'id': mid, 'result': {}})
        else:
            send({'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'Method not found: %s' % method}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arm', required=True, choices=['v0', 'baseline'])
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--run-id', required=True)
    ap.add_argument('--org', default='de')
    a = ap.parse_args()
    serve(Server(a.arm, a.run_dir, a.run_id, a.org))


if __name__ == '__main__':
    main()
