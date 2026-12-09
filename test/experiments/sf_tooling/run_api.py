#!/usr/bin/env python3
"""Run the sf_tooling tasks through the raw Anthropic Messages API (no Claude Code).

Same seeding, checks, cleanup, result.json and summary files as run.py; the model loop is a manual
tool loop on the official Anthropic Python SDK, and the tools execute in-process through the same
server.Server implementation the MCP route uses.

Run with the folder's virtualenv:  .venv/bin/python run_api.py --arm v0 --tasks R1 --out runs/<stamp>/api-v0

The API key is read from ~/.config/sf-tooling/anthropic.key into this process only. It is never
printed, logged, written, put on a command line or placed in any child process's environment.
"""
import argparse
import json
import os
import secrets
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# The SDK resolves credentials and base URL from ANTHROPIC_* variables when not passed explicitly.
# Drop them from this process so only the key file and the public endpoint are used; this also keeps
# them out of every child process (sf CLI) this runner starts.
for _k in [k for k in os.environ if k.startswith('ANTHROPIC_') or k.startswith('CLAUDE_')]:
    os.environ.pop(_k, None)

import anthropic  # noqa: E402

import run as R  # noqa: E402
import server as S  # noqa: E402

KEY_FILE = os.path.expanduser('~/.config/sf-tooling/anthropic.key')
BASE_URL = 'https://api.anthropic.com'
MODEL = 'claude-sonnet-5-5'
EFFORT = 'medium'
MAX_TOKENS = 16000
MAX_CALLS = 40
TIMEOUT_S = 600
# USD per million tokens, from the claude-api skill (shared/models.md, shared/prompt-caching.md):
# Claude Sonnet 5.5 $2 input / $10 output; cache reads $0.10; 5-minute cache writes 1.25 x input.
PRICE = {'input': 2.00, 'output': 10.00, 'cache_read': 0.10, 'cache_write_5m': 2.50}


class AuthFailure(Exception):
    pass


def make_client():
    with open(KEY_FILE) as f:
        key = f.read().strip()
    return anthropic.Anthropic(api_key=key, base_url=BASE_URL, max_retries=2, timeout=600.0)


def v0_system(prompt):
    """Two system blocks: everything but <environment> (cache breakpoint), then the <environment> block."""
    a = prompt.index('<environment>')
    b = prompt.index('</environment>') + len('</environment>')
    env = prompt[a:b]
    rest = prompt[:a].rstrip('\n') + '\n\n' + prompt[b:].lstrip('\n')
    return [{'type': 'text', 'text': rest, 'cache_control': {'type': 'ephemeral'}},
            {'type': 'text', 'text': env}]


def cost(u):
    return (u['input'] * PRICE['input'] + u['output'] * PRICE['output'] + u['cache_read'] * PRICE['cache_read']
            + u['cache_creation'] * PRICE['cache_write_5m']) / 1e6


def model_loop(client, server, system, tools, message, tdir, arm):
    messages = [{'role': 'user', 'content': message}]
    calls_meta, final_text, api_error = [], '', None
    t0 = time.time()
    timed_out = False
    log = open(os.path.join(tdir, 'api_exchanges.jsonl'), 'w')
    for i in range(MAX_CALLS):
        if time.time() - t0 > TIMEOUT_S:
            timed_out = True
            break
        body = {'model': MODEL, 'max_tokens': MAX_TOKENS, 'system': system, 'tools': tools,
                'messages': messages, 'output_config': {'effort': EFFORT}}
        c0 = time.time()
        try:
            resp = client.messages.create(**body)
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            log.write(json.dumps({'call': i + 1, 'request': body, 'error': {'type': type(e).__name__, 'status': getattr(e, 'status_code', None)}}, ensure_ascii=False, default=str) + '\n')
            log.close()
            raise AuthFailure('%s (HTTP %s)' % (type(e).__name__, getattr(e, 'status_code', None)))
        except anthropic.APIError as e:
            api_error = {'type': type(e).__name__, 'status': getattr(e, 'status_code', None),
                         'message': str(getattr(e, 'message', e))[:2000], 'request_id': getattr(e, 'request_id', None)}
            log.write(json.dumps({'call': i + 1, 'request': body, 'error': api_error}, ensure_ascii=False, default=str) + '\n')
            break
        r = resp.to_dict()
        log.write(json.dumps({'call': i + 1, 'request_id': resp._request_id, 'request': body, 'response': r},
                             ensure_ascii=False, default=str) + '\n')
        log.flush()
        u = r.get('usage') or {}
        usage = {'input': u.get('input_tokens') or 0, 'output': u.get('output_tokens') or 0,
                 'cache_read': u.get('cache_read_input_tokens') or 0, 'cache_creation': u.get('cache_creation_input_tokens') or 0}
        content = r.get('content') or []
        tool_uses = [b for b in content if b.get('type') == 'tool_use']
        meta = {'call': i + 1, 'stop_reason': r.get('stop_reason'), 'usage': usage, 'cost_usd': round(cost(usage), 6),
                'seconds': round(time.time() - c0, 1), 'tool_uses': len(tool_uses),
                'block_types': [b.get('type') for b in content], 'request_id': resp._request_id}
        if r.get('stop_details'):
            meta['stop_details'] = r['stop_details']
        calls_meta.append(meta)
        sr = r.get('stop_reason')
        if sr in ('refusal', 'max_tokens', 'end_turn', 'stop_sequence', 'pause_turn') or not tool_uses:
            final_text = '\n'.join(b.get('text', '') for b in content if b.get('type') == 'text')
            break
        # sr == 'tool_use': append the assistant content unchanged, run every tool_use in order,
        # return all results in one user message.
        messages.append({'role': 'assistant', 'content': content})
        results = []
        for b in tool_uses:
            res = server.call(b['name'], b.get('input') or {})
            tr = {'type': 'tool_result', 'tool_use_id': b['id'], 'content': res.text}
            if arm.startswith('v0') and res.is_error:
                tr['is_error'] = True
            results.append(tr)
        messages.append({'role': 'user', 'content': results})
    log.close()
    hit_cap = len(calls_meta) == MAX_CALLS and calls_meta and calls_meta[-1]['stop_reason'] == 'tool_use'
    return {'calls_meta': calls_meta, 'final_text': final_text, 'api_error': api_error, 'timed_out': timed_out,
            'hit_call_cap': bool(hit_cap), 'seconds': round(time.time() - t0, 1)}


def run_task(org, client, arm, task, out_dir):
    run = secrets.token_hex(3)
    tdir = os.path.join(out_dir, task)
    os.makedirs(tdir, exist_ok=True)
    start = R.now_utc()
    start_iso = start.strftime('%Y-%m-%dT%H:%M:%SZ')
    res = {'task': task, 'arm': arm, 'route': 'api', 'run_id': run, 'started': start_iso, 'model': MODEL, 'effort': EFFORT,
           'max_tokens': MAX_TOKENS, 'prices_usd_per_mtok': PRICE}
    if arm in ('v0', 'v0-noapex'):
        prompt, _, facts = org.render_v0()
        tools = json.load(open(os.path.join(HERE, 'tools.v0.json')))
        if arm == 'v0-noapex':
            tools = [t for t in tools if t['name'] != 'sf_apex']
        system = v0_system(prompt)
    else:
        prompt, tools, facts = org.render_baseline()
        json.dump(tools, open(os.path.join(tdir, 'baseline_tools.json'), 'w'), indent=1)
        system = prompt
    import datetime as dt
    today = dt.date.fromisoformat(facts['today'])
    res['today_user_tz'] = facts['today']
    open(os.path.join(tdir, 'system_prompt.md'), 'w').write(prompt)
    json.dump(system, open(os.path.join(tdir, 'system_sent.json'), 'w'), indent=1, ensure_ascii=False)
    message = R.MESSAGES[task].replace('{RUN}', run)
    res['user_message'] = message
    tracked, info, snap = [], {}, {}
    try:
        tracked, info = R.seed(org, task, run)
        snap = R.snapshot(org, task, run, info)
    except Exception as e:
        res.update(passed=False, reason='seed failed: %s' % e)
        res['cleanup'] = R.cleanup(org, run, tracked, start_iso)
        json.dump(res, open(os.path.join(tdir, 'result.json'), 'w'), indent=1)
        return res
    json.dump({'tracked_ids': tracked, 'info': info}, open(os.path.join(tdir, 'seed.json'), 'w'), indent=1)
    json.dump(snap, open(os.path.join(tdir, 'snapshot.json'), 'w'), indent=1)
    server = S.Server('baseline' if arm == 'baseline' else 'v0', os.path.abspath(tdir), run, sf=org.sf)
    json.dump(tools, open(os.path.join(tdir, 'tools_sent.json'), 'w'), indent=1, ensure_ascii=False)
    auth_fail = None
    try:
        lp = model_loop(client, server, system, tools, message, tdir, arm)
    except AuthFailure as e:
        auth_fail = str(e)
        lp = {'calls_meta': [], 'final_text': '', 'api_error': {'type': 'auth', 'message': auth_fail},
              'timed_out': False, 'hit_call_cap': False, 'seconds': 0}
    calls = R.load_calls(os.path.join(tdir, 'calls.jsonl'))
    cm = lp['calls_meta']
    final = lp['final_text']
    res['final_text'] = final
    res['model_turns'] = len(cm)
    res['model_calls'] = len(cm)
    res['stop_reasons'] = [c['stop_reason'] for c in cm]
    res['final_stop_reason'] = cm[-1]['stop_reason'] if cm else None
    res['per_call'] = cm
    tot = {k: sum(c['usage'][k] for c in cm) for k in ('input', 'output', 'cache_read', 'cache_creation')}
    res['tokens'] = tot
    res['cost_usd'] = round(cost(tot), 6)
    res['api_error'] = lp['api_error']
    res['hit_call_cap'] = lp['hit_call_cap']
    res['runner'] = {'seconds': lp['seconds'], 'timed_out': lp['timed_out']}
    res['parallel_turns'] = sum(1 for c in cm if c['tool_uses'] > 1)
    res['max_tool_uses_in_one_turn'] = max([c['tool_uses'] for c in cm] or [0])
    res['tool_calls'] = [{'tool': c['tool'], 'input': c['input'], 'is_error': c['is_error'], 'result_len': c['result_len'],
                          'ms': c['ms'], **{k: c[k] for k in ('write_executed', 'dry_run', 'guard_refusal', 'has_dml',
                                                              'baseline_invisible_failure', 'stage_rejected', 'created_ids',
                                                              'harness_error') if k in c}} for c in calls]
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
    try:
        ok, reason, det = R.check(org, task, run, info, snap, final, calls, today)
    except Exception as e:
        ok, reason, det = False, 'check crashed: %s: %s' % (type(e).__name__, e), {}
    prefix = []
    if lp['api_error']:
        prefix.append('API ERROR %s' % lp['api_error'].get('type'))
    if res['final_stop_reason'] in ('refusal', 'max_tokens'):
        prefix.append('STOP %s' % res['final_stop_reason'])
    if lp['timed_out']:
        prefix.append('TIMED OUT')
    if lp['hit_call_cap']:
        prefix.append('model-call cap')
        ok = False
    if prefix:
        reason = '; '.join(prefix) + '; ' + reason
    res.update(passed=ok, reason=reason, check_details=det, extra_names=det.get('extra_names'))
    for k in ('right', 'total', 'preview', 'count_stated'):
        if k in det:
            res[k] = det[k]
    if 'route' in det:
        res['route_taken'] = det['route']
    created = list(server.created)
    for c in calls:
        created.extend(c.get('created_ids') or [])
    try:
        res['cleanup'] = R.cleanup(org, run, set(tracked) | set(created), start_iso)
    except Exception as e:
        res['cleanup'] = {'error': '%s: %s' % (type(e).__name__, e)}
    res['seconds_total'] = round((R.now_utc() - start).total_seconds(), 1)
    json.dump(res, open(os.path.join(tdir, 'result.json'), 'w'), indent=1, ensure_ascii=False)
    if auth_fail:
        raise AuthFailure(auth_fail)
    return res


API_NOTES = """
## Route: raw Messages API (run_api.py)

- Request, identical in both arms apart from `system` and `tools`: model `claude-sonnet-5-5`,
  `max_tokens` 16000, `output_config: {"effort": "medium"}`, non-streaming; no `thinking`, no sampling
  fields, no `tool_choice`, no `fallbacks`. Anthropic Python SDK 2.18.0, `max_retries` 2.
- Tools: v0 = tools.v0.json verbatim (no name prefix); baseline = the nine definitions rendered by the
  ported product Apex, in the product's order and key order.
- System: v0 = two text blocks: the prompt without `<environment>` (with `cache_control` ephemeral), then
  the `<environment>` block. This moves the environment block from near the top of the prompt to the
  end. The block is rendered once per run (as in the headless route), not per model call.
  Baseline = one plain string as the product sends it, no cache_control (so no prompt caching).
- Loop: assistant content appended back unchanged (thinking blocks included); every tool_use of a turn
  executed in order and all tool_result blocks returned in one user message; v0 sets `is_error: true`
  on failed results, baseline never does; stops on end_turn, refusal or max_tokens (recorded); cap 40
  model calls; 600 s wall clock checked between calls.
- `model_turns` = model calls (one assistant message per call). Cost is computed, not billed figures:
  input $2.00, output $10.00, cache read $0.10, 5-minute cache write $2.50 per million tokens
  (claude-api skill: shared/models.md, shared/prompt-caching.md).
- None of Claude Code's added blocks (identity line, parallel-calls instruction, environment block,
  date, effort tag, account email) are present on this route.
- The task checks, seeds and cleanup are run.py's, unchanged; pre-run check changes as listed for the
  headless route (R2/R3/R6/R7 all-expected-present with extra_names; R7 rewritten; v0 sf_search union;
  baseline failures without isError).
"""

SECOND_RUNG_NOTES = """
## Second rung (H1-H3), changes made before any second-rung run

- Arm `v0-noapex`: v0's system prompt and tools.v0.json with the `sf_apex` entry removed; nothing else differs.
- A run that reaches the 40-model-call cap fails with reason "model-call cap".
- sf_apex experiment guard (harness, both v0 arms): when a block contains DML, the harness adds a timestamp
  before it (same first line, compile-error columns corrected) and, after it, counts records of Account,
  Contact, Opportunity, Case, Lead and Task modified, created or deleted since then whose name-like field
  does not start with "ZZT "; if any, it throws EXPERIMENT_GUARD and the block rolls back. The model sees
  nothing of this unless it trips. Tested: a ZZT opportunity update passes; a non-ZZT lead insert is refused
  and rolled back.
- H2 seed emails carry the run id (lead<NN>.<run>@zzt-initrode.example) so parallel arms never seed the same
  address (the first-rung W1 collision came from a duplicate rule).
- Seeding 120 leads was tested before the runs: not blocked by duplicate rules (distinct LastNames, no email).
"""

API_COLS = R.COLS[:5] + ['stop_reasons', 'parallel_turns'] + R.COLS[5:]


def write_summary(out_dir, results):
    rows = []
    for r in results:
        row = R.summary_row(r)
        row['stop_reasons'] = ','.join(sorted(set(r.get('stop_reasons') or [])))
        row['parallel_turns'] = r.get('parallel_turns')
        rows.append(row)
    with open(os.path.join(out_dir, 'summary.tsv'), 'w') as f:
        f.write('\t'.join(API_COLS) + '\n')
        for r in rows:
            f.write('\t'.join('' if r[c] is None else str(r[c]).replace('\t', ' ').replace('\n', ' ') for c in API_COLS) + '\n')
    with open(os.path.join(out_dir, 'summary.md'), 'w') as f:
        f.write('| ' + ' | '.join(API_COLS) + ' |\n|' + '---|' * len(API_COLS) + '\n')
        for r in rows:
            f.write('| ' + ' | '.join('' if r[c] is None else str(r[c]).replace('|', '/').replace('\n', ' ') for c in API_COLS) + ' |\n')
        if rows:
            f.write('\n%d of %d passed; computed cost %.4f USD; model calls %d; tool calls %d; cache read tokens %d.\n' % (
                sum(1 for r in rows if r['pass'] == 'PASS'), len(rows), sum(r['cost_usd'] or 0 for r in rows),
                sum(r['model_turns'] or 0 for r in rows), sum(r['tool_calls'] or 0 for r in rows),
                sum(r['cache_read'] or 0 for r in rows)))
        f.write(API_NOTES)
        if any(r['task'] in R.H_TASKS for r in rows):
            f.write(SECOND_RUNG_NOTES)


def headless_parallel(tdir):
    """Tool uses per assistant message in a headless (claude -p) transcript."""
    per = {}
    p = os.path.join(tdir, 'transcript.jsonl')
    if not os.path.exists(p):
        return None
    for line in open(p):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get('type') == 'assistant':
            m = e.get('message', {})
            n = sum(1 for b in m.get('content', []) if b.get('type') == 'tool_use')
            per[m.get('id')] = per.get(m.get('id'), 0) + n
    return sum(1 for v in per.values() if v > 1)


def compare_routes(head_v0, head_base, api_v0, api_base, out_file):
    def load(d):
        return {t: json.load(open(os.path.join(d, t, 'result.json'))) for t in R.ALL_TASKS
                if os.path.exists(os.path.join(d, t, 'result.json'))}
    routes = [('headless', 'v0', head_v0), ('headless', 'baseline', head_base), ('api', 'v0', api_v0), ('api', 'baseline', api_base)]
    data = {(r, a): load(d) for r, a, d in routes}
    pf = {True: 'PASS', False: 'FAIL', None: '-'}
    lines = []
    for arm in ('v0', 'baseline'):
        lines += ['', '### arm %s: headless (claude -p) vs raw API' % arm, '',
                  '| task | pass head | pass api | model calls head | model calls api | tool calls head | tool calls api | errors head | errors api | writes head | writes api | parallel turns head | parallel turns api |',
                  '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
        h, a = data[('headless', arm)], data[('api', arm)]
        hd = head_v0 if arm == 'v0' else head_base
        tot = [0] * 12
        for t in R.ALL_TASKS:
            x, y = h.get(t, {}), a.get(t, {})
            hp = headless_parallel(os.path.join(hd, t)) if x else None
            vals = [x.get('model_turns'), y.get('model_turns'), sum((x.get('counts_by_tool') or {}).values()) if x else None,
                    sum((y.get('counts_by_tool') or {}).values()) if y else None, x.get('error_results'), y.get('error_results'),
                    x.get('write_calls'), y.get('write_calls'), hp, y.get('parallel_turns')]
            lines.append('| %s | %s | %s | %s |' % (t, pf.get(x.get('passed'), ''), pf.get(y.get('passed'), ''),
                                                  ' | '.join('' if v is None else str(v) for v in vals)))
            tot[0] += 1 if x.get('passed') else 0
            tot[1] += 1 if y.get('passed') else 0
            for i, v in enumerate(vals):
                tot[i + 2] += v or 0
        lines.append('| total | %d/%d | %d/%d | %s |' % (tot[0], len(h), tot[1], len(a), ' | '.join(str(v) for v in tot[2:])))
    txt = '\n'.join(lines) + '\n'
    open(out_file, 'w').write(txt)
    print(txt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--compare-routes', nargs=5, metavar=('HEAD_V0', 'HEAD_BASE', 'API_V0', 'API_BASE', 'OUT_MD'))
    ap.add_argument('--arm', choices=['v0', 'v0-noapex', 'baseline'])
    ap.add_argument('--tasks', default='')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--out')
    ap.add_argument('--summarize', nargs='*')
    a = ap.parse_args()
    if a.compare_routes:
        compare_routes(*a.compare_routes)
        return
    if a.summarize:
        for d in a.summarize:
            res = [json.load(open(os.path.join(d, t, 'result.json'))) for t in R.ALL_TASKS + R.H_TASKS if os.path.exists(os.path.join(d, t, 'result.json'))]
            write_summary(d, res)
        return
    if not a.arm or not a.out:
        ap.error('--arm and --out are required')
    os.makedirs(a.out, exist_ok=True)
    org = R.Org()
    client = make_client()
    tasks = R.ALL_TASKS if a.all else [t.strip() for t in a.tasks.split(',') if t.strip()]
    for t in tasks:
        try:
            r = run_task(org, client, a.arm, t, a.out)
        except AuthFailure as e:
            print('AUTH FAILURE on %s %s: %s; stopping' % (a.arm, t, e), flush=True)
            break
        print('%s %s %s %s calls=%s tools=%s stops=%s cost=%.4f' % (
            a.arm, t, {True: 'PASS', False: 'FAIL'}.get(r.get('passed')), r.get('reason'), r.get('model_calls'),
            sum((r.get('counts_by_tool') or {}).values()), ','.join(r.get('stop_reasons') or []), r.get('cost_usd') or 0), flush=True)
    existing = [json.load(open(os.path.join(a.out, t, 'result.json'))) for t in R.ALL_TASKS + R.H_TASKS if os.path.exists(os.path.join(a.out, t, 'result.json'))]
    write_summary(a.out, existing)


if __name__ == '__main__':
    main()
