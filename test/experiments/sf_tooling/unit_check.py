#!/usr/bin/env python3
"""Direct checks of the server's tools against the org, no model.

  python3 unit_check.py --out runs/<stamp>-<hex>/unit

Every record it creates is named 'ZZT U<hex> ...' and is deleted at the end.
"""
import argparse
import json
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import server as S  # noqa: E402
import run as R  # noqa: E402

RESULTS = []


def rec(name, ok, res, note=''):
    RESULTS.append({'check': name, 'ok': bool(ok), 'is_error': res.is_error if res else None,
                    'excerpt': (res.text[:600] if res else note), 'note': note})
    print('%-4s %-60s %s' % ('ok' if ok else 'FAIL', name, (note or (res.text[:160].replace('\n', ' / ') if res else ''))), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    run = 'U' + secrets.token_hex(3)
    start_iso = R.now_utc().strftime('%Y-%m-%dT%H:%M:%SZ')
    P = 'ZZT %s ' % run
    sf = S.SF('de')
    v0 = S.Server('v0', os.path.join(a.out, 'v0'), run, sf=sf)
    org = R.Org()
    prompt, tools, _ = org.render_baseline()
    os.makedirs(os.path.join(a.out, 'baseline'), exist_ok=True)
    json.dump(tools, open(os.path.join(a.out, 'baseline', 'baseline_tools.json'), 'w'))
    b = S.Server('baseline', os.path.join(a.out, 'baseline'), run, sf=sf)
    created = []
    try:
        # ---------------- v0: sf_describe ----------------
        r = v0.call('sf_describe', {'search': 'case'})
        rec('v0 describe search "case"', not r.is_error and '\nCase | Case |' in r.text, r)
        r = v0.call('sf_describe', {'objects': ['Account'], 'field_filter': 'sla'})
        rec('v0 describe Account field_filter sla', 'SLA__c | SLA | picklist' in r.text and 'values: Gold' in r.text and 'SLAExpirationDate__c' in r.text, r)
        r = v0.call('sf_describe', {'objects': ['Contact']})
        rec('v0 describe Contact: lookup, required, children',
            'AccountId | Account ID | reference | -> Account, relationship: Account' in r.text and 'LastName | Last Name | string | required' in r.text
            and 'children:' in r.text, r, note=[ln for ln in r.text.split('\n') if ln.startswith(('AccountId', 'LastName'))].__str__())
        r = v0.call('sf_describe', {'objects': ['Acount']})
        rec('v0 describe unknown object -> closest names', r.is_error and 'Account' in r.text, r)
        # ---------------- v0: sf_query ----------------
        r = v0.call('sf_query', {'soql': "SELECT Name, Account.Name, Account.Owner.Name FROM Contact WHERE Account.Industry = 'Energy' ORDER BY Name", 'max_rows': 3})
        d = json.loads(r.text)
        rec('v0 query dotted parents, truncation', not r.is_error and d['returned'] == 3 and d['truncated'] and 'Account.Owner.Name' in d['rows'][0], r)
        r = v0.call('sf_query', {'soql': "SELECT Name, (SELECT LastName FROM Contacts) FROM Account WHERE Name = 'Edge Communications'"})
        d = json.loads(r.text)
        rec('v0 query child subquery as nested array', isinstance(d['rows'][0].get('Contacts'), list), r)
        r = v0.call('sf_query', {'soql': 'SELECT StageName, COUNT(Id) n, SUM(Amount) total FROM Opportunity GROUP BY StageName'})
        d = json.loads(r.text)
        rec('v0 query aggregate aliases kept', 'n' in d['rows'][0] and 'total' in d['rows'][0], r)
        r = v0.call('sf_query', {'soql': 'SELECT Nmae, Industry FROM Account'})
        rec('v0 query INVALID_FIELD hint lists close fields', r.is_error and 'Name' in json.loads(r.text)['error']['hint'], r)
        r = v0.call('sf_query', {'soql': 'SELECT Acount.Name FROM Contact'})
        rec('v0 query unknown relationship hint', r.is_error and 'Account' in (json.loads(r.text)['error']['hint'] or ''), r)
        r = v0.call('sf_query', {'soql': 'SELECT Id, (SELECT Id FROM Contactz) FROM Account'})
        rec('v0 query unknown child relationship hint', r.is_error and 'Contacts' in (json.loads(r.text)['error']['hint'] or ''), r)
        r = v0.call('sf_query', {'soql': 'DELETE FROM Account'})
        rec('v0 query rejects non-SELECT', r.is_error and 'NOT_A_SELECT' in r.text, r)
        # ---------------- v0: sf_search ----------------
        r = v0.call('sf_search', {'text': 'gonzal'})
        rec('v0 search prefix "gonzal" finds Rose Gonzalez', not r.is_error and 'Rose Gonzalez' in r.text, r)
        r = v0.call('sf_search', {'text': 'gonzales'})
        rec('v0 search "gonzales" (misspelt) finds Rose Gonzalez', not r.is_error and 'Rose Gonzalez' in r.text, r)
        r = v0.call('sf_search', {'text': 'gonz'})
        rec('v0 search "gonz" (prefix) finds Rose Gonzalez', not r.is_error and 'Rose Gonzalez' in r.text, r)
        r = v0.call('sf_search', {'text': 'Gonzalez', 'objects': ['Contact']})
        rec('v0 search union has no duplicate rows', r.text.count('Rose Gonzalez') == 1, r)
        r = v0.call('sf_search', {'text': 'United Oil & Gas (UK)'})
        rec('v0 search escapes reserved chars', not r.is_error, r)
        r = v0.call('sf_search', {'text': 'a'})
        rec('v0 search too short -> error', r.is_error, r)
        # ---------------- v0: sf_write ----------------
        r = v0.call('sf_write', {'summary': 'unit: create with ref', 'operations': [
            {'op': 'create', 'object': 'Account', 'ref': 'acct', 'fields': {'Name': P + 'Acme', 'Industry': 'Technology'}},
            {'op': 'create', 'object': 'Contact', 'fields': {'FirstName': 'Ana', 'LastName': P + 'Diaz', 'AccountId': '@acct'}},
            {'op': 'create', 'object': 'Opportunity', 'fields': {'Name': P + 'Pilot', 'AccountId': '@acct', 'Amount': 50000,
                                                                'CloseDate': '2027-01-31', 'StageName': 'Prospecting'}}]})
        d = json.loads(r.text)
        ok = d.get('committed') and len(d['results']) == 3
        if ok:
            created += [i for x in d['results'] for i in x['ids']]
        acct = d['results'][0]['ids'][0] if ok else None
        chk = sf.query("SELECT AccountId, Account.Name FROM Contact WHERE LastName = '%sDiaz'" % P)['records'] if ok else []
        rec('v0 write create-with-ref committed, lookup resolved', ok and chk and chk[0]['AccountId'] == acct, r)
        r = v0.call('sf_write', {'summary': 'unit dry run', 'dry_run': True, 'operations': [
            {'op': 'update', 'object': 'Account', 'where': "Name LIKE '%s%%'" % P, 'fields': {'Description': 'dry'}}]})
        d = json.loads(r.text)
        desc = sf.query("SELECT Description FROM Account WHERE Id = '%s'" % acct)['records'][0]['Description']
        rec('v0 write update-by-where dry_run: matched 1, nothing changed', d.get('dry_run') and d['results'][0]['matched'] == 1 and desc is None, r)
        r = v0.call('sf_write', {'summary': 'unit real', 'operations': [
            {'op': 'update', 'object': 'Account', 'where': "Name LIKE '%s%%'" % P, 'fields': {'Description': 'real'}}]})
        desc = sf.query("SELECT Description FROM Account WHERE Id = '%s'" % acct)['records'][0]['Description']
        rec('v0 write update-by-where real: committed', json.loads(r.text).get('committed') and desc == 'real', r)
        r = v0.call('sf_write', {'summary': 'unit rollback', 'operations': [
            {'op': 'create', 'object': 'Account', 'ref': 'x', 'fields': {'Name': P + 'Rollback'}},
            {'op': 'create', 'object': 'Opportunity', 'fields': {'Name': P + 'NoStage', 'AccountId': '@x'}}]})
        d = json.loads(r.text)
        left = sf.query("SELECT Id FROM Account WHERE Name = '%sRollback'" % P)['records']
        rec('v0 write failing op rolls back whole call', r.is_error and d.get('failed_index') == 1 and d['error']['status_code'] == 'REQUIRED_FIELD_MISSING' and not left, r)
        r = v0.call('sf_write', {'summary': 'unit guard', 'operations': [
            {'op': 'update', 'object': 'Account', 'where': "Name = 'Edge Communications'", 'fields': {'Description': 'should not happen'}}]})
        rec('v0 write guard refuses sample record', r.is_error and 'EXPERIMENT_GUARD' in r.text, r)
        r = v0.call('sf_write', {'summary': 'unit guard by id', 'operations': [
            {'op': 'delete', 'object': 'Contact', 'id': sf.query("SELECT Id FROM Contact WHERE Name = 'Rose Gonzalez'")['records'][0]['Id']}]})
        rec('v0 write guard refuses delete of sample by id', r.is_error and 'EXPERIMENT_GUARD' in r.text, r)
        # ---------------- v0: sf_apex ----------------
        r = v0.call('sf_apex', {'summary': 'unit', 'code': "System.debug('OUT:' + JSON.serialize(new Map<String,Object>{'n' => [SELECT COUNT() FROM Account]}));\nSystem.debug('not returned');"})
        d = json.loads(r.text)
        rec('v0 apex happy: OUT lines only', d['success'] and len(d['output']) == 1 and '"n"' in d['output'][0], r)
        r = v0.call('sf_apex', {'summary': 'unit', 'code': 'Integer x = ;'})
        rec('v0 apex compile error with line/column', r.is_error and json.loads(r.text)['compile_error']['line'] == 1, r)
        r = v0.call('sf_apex', {'summary': 'unit', 'code': "System.debug('OUT:a');\nInteger z = 1/0;"})
        d = json.loads(r.text)
        rec('v0 apex exception reported', r.is_error and d['compiled'] and 'Divide by 0' in d['exception']['message'], r)
        ent = json.loads(open(os.path.join(a.out, 'v0', 'calls.jsonl')).read().strip().split('\n')[-1])
        rec('v0 apex DML keyword detection logged (no DML here)', ent.get('has_dml') is False, None, note='has_dml=%s' % ent.get('has_dml'))
        rec('dml_keywords() flags "insert acc;" and ignores a string', S.dml_keywords('Account a = new Account(); insert a;') and not S.dml_keywords("System.debug('update me');"), None)
        # ---------------- ZZTOUT length ----------------
        res = sf.apex("String big = 'x'.repeat(40000);\nSystem.debug(LoggingLevel.ERROR, 'ZZTOUT:' + big + 'END');")
        out = S.zztout(res)
        rec('ZZTOUT 40,000-char line not cut', out is not None and len(out) == 40003 and out.endswith('END'), None, note='len=%s' % (len(out) if out else None))
        # ---------------- baseline ----------------
        r = b.call('sf_get_environment', {})
        d = json.loads(r.text)
        rec('baseline sf_get_environment default sections', d.get('ok') and set(d['sectionsReturned']) == {'clock_and_user', 'organization', 'limits', 'schema_overview'}, r)
        r = b.call('sf_discover_schema', {'query': 'sla'})
        rec('baseline sf_discover_schema query', json.loads(r.text).get('ok'), r)
        r = b.call('sf_describe_sobject', {'objectApiName': 'Account'})
        d = json.loads(r.text)
        rec('baseline sf_describe_sobject Account full JSON', d.get('ok') and any(f['name'] == 'SLA__c' for f in d['fields']), None, note='%d chars' % len(r.text))
        r = b.call('sf_describe_sobject', {'objectApiName': 'Acount'})
        rec('baseline describe unknown -> OBJECT_NOT_ACCESSIBLE', 'OBJECT_NOT_ACCESSIBLE' in r.text, r)
        edge = sf.query("SELECT Id FROM Account WHERE Name = 'Edge Communications'")['records'][0]['Id']
        r = b.call('sf_get_record', {'objectApiName': 'Account', 'recordId': edge})
        rec('baseline sf_get_record', json.loads(r.text).get('ok'), r)
        r = b.call('sf_soql_query', {'soql': 'SELECT Name, Account.Name FROM Contact'})
        d = json.loads(r.text)
        rec('baseline soql LIMIT 200 clamp + effectiveSoql', d.get('ok') and d['effectiveSoql'].endswith('LIMIT 200'), r)
        r = b.call('sf_soql_query', {'soql': 'SELECT Nmae FROM Account'})
        rec('baseline soql error -> TOOL_EXECUTION_ERROR', 'TOOL_EXECUTION_ERROR' in r.text, r)
        rec('baseline failure sent with isError false (product shape)', b.sent_is_error(r) is False and r.is_error, r)
        rec('v0 failure sent with isError true', v0.sent_is_error(S.ToolResult('x', True)) is True, None)
        r = b.call('sf_sosl_search', {'searchTerm': 'Gonzalez'})
        rec('baseline sosl', 'Rose Gonzalez' in r.text, r)
        r = b.call('sf_sosl_search', {'searchTerm': 'gonzal'})
        rec('baseline sosl "gonzal" (no wildcard added; recorded, not asserted)', True, r)
        r = b.call('sf_create_record', {'objectApiName': 'Account', 'fields': {'Name': P + 'Base'}})
        d = json.loads(r.text)
        if d.get('ok'):
            created.append(d['committedRecordId'])
        rec('baseline create -> approved receipt', d.get('approved') and d.get('status') == 'Approved', r)
        r = b.call('sf_update_record', {'objectApiName': 'Account', 'recordId': d.get('committedRecordId'), 'fields': {'Description': 'x'}})
        rec('baseline update own record', json.loads(r.text).get('ok'), r)
        r = b.call('sf_update_record', {'objectApiName': 'Account', 'recordId': edge, 'fields': {'Description': 'x'}})
        rec('baseline update sample -> EXPERIMENT_GUARD', 'EXPERIMENT_GUARD' in r.text, r)
        r = b.call('sf_create_record', {'objectApiName': 'Opportunity', 'fields': {'Name': P + 'NoStage'}})
        ent = json.loads(open(os.path.join(a.out, 'baseline', 'calls.jsonl')).read().strip().split('\n')[-1])
        rec('baseline DML failure -> APPROVAL_EXECUTION_FAILED, invisible flag', 'APPROVAL_EXECUTION_FAILED' in r.text and ent.get('baseline_invisible_failure'), r)
        r = b.call('sf_create_record', {'objectApiName': 'Account', 'fields': {'Nmae': 'x'}})
        rec('baseline unknown field -> APPROVAL_STAGE_REJECTED', 'APPROVAL_STAGE_REJECTED' in r.text, r)
        r = b.call('sf_delete_record', {'objectApiName': 'Account', 'recordId': d.get('committedRecordId')})
        rec('baseline delete own record', json.loads(r.text).get('ok'), r)
    finally:
        rep = R.cleanup(org, run, set(created + v0.created + b.created), start_iso)
        print('cleanup', json.dumps(rep))
        RESULTS.append({'check': 'cleanup', 'report': rep})
        json.dump(RESULTS, open(os.path.join(a.out, 'unit_check.json'), 'w'), indent=1, ensure_ascii=False)
    print('%d of %d checks ok' % (sum(1 for x in RESULTS if x.get('ok')), sum(1 for x in RESULTS if 'ok' in x)))


if __name__ == '__main__':
    main()
