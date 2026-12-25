// Hermetic checks for skills/run-status/scripts/render.mjs.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { pathToFileURL } = require('node:url');

const skillDir = path.join(__dirname, '..', 'skills', 'run-status');
const renderer = path.join(skillDir, 'scripts', 'render.mjs');
const NOW = Date.parse('2026-12-18T17:21:00Z');
const load = () => import(pathToFileURL(renderer).href);

test('completion weighs phases and counts a running phase by its progress', async () => {
	const { completion } = await load();
	assert.equal(completion([
		{ name: 'a', status: 'done', weight: 1 },
		{ name: 'b', status: 'running', weight: 2, progress: 0.5 },
		{ name: 'c', status: 'pending', weight: 1 },
		{ name: 'd', status: 'skipped', weight: 5 },
	]), 0.5);
	assert.equal(completion([]), 0);
});

test('bar keeps its width and minutes reads plainly', async () => {
	const { bar, minutes } = await load();
	for (const f of [0, 0.13, 0.5, 0.999, 1]) assert.equal([...bar(f, 20)].length, 20);
	assert.equal(minutes(30_000), '<1m');
	assert.equal(minutes(125 * 60000), '2h 05m');
});

test('the example renders every section and says plainly when nothing waits on the user', async () => {
	const { render } = await load();
	const status = JSON.parse(fs.readFileSync(path.join(skillDir, 'references', 'example-status.json'), 'utf8'));
	const board = render(status, { now: NOW });
	for (const part of ['🟢 RUNNING', '47%', '🗺️ Roadmap', '**Deploy the app**', '🙋 Waiting on you', 'Nothing. No action needed.', 'ETA']) {
		assert.ok(board.includes(part), `missing ${part}`);
	}
	assert.ok(!board.includes('⚠️'), 'a fresh file must not warn');
});

test('a stale RUNNING file warns, and DONE shows 100% with no ETA', async () => {
	const { render } = await load();
	const base = { title: 't', started: '2026-12-18T16:00:00Z', updated: '2026-12-18T17:00:00Z' };
	assert.match(render({ ...base, state: 'RUNNING', phases: [{ name: 'x', status: 'running' }] }, { now: NOW }), /No progress seen for 21m/);
	const done = render({ ...base, state: 'DONE', phases: [{ name: 'x', status: 'done' }] }, { now: NOW });
	assert.match(done, /100%/);
	assert.ok(!done.includes('ETA'));
});

test('the CLI diffs against the last board and summarizes transcripts without whole messages', () => {
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-status-'));
	try {
		const transcript = path.join(dir, 'agent.jsonl');
		fs.writeFileSync(transcript, JSON.stringify({ message: { role: 'assistant', content: [{ type: 'tool_use', name: 'Bash', input: { description: 'Run the tests' } }] } }) + '\n');
		const file = path.join(dir, 'status.json');
		const write = s => fs.writeFileSync(file, JSON.stringify({ title: 't', state: 'RUNNING', phases: [{ name: 'Build', status: s }], tails: [{ file: transcript }] }));
		const run = () => execFileSync(process.execPath, [renderer, file], { encoding: 'utf8' });
		write('running');
		assert.ok(!run().includes('Since last status'));
		write('done');
		const second = run();
		assert.match(second, /\*\*Build\*\*: running → done/);
		assert.match(second, /🔧 Bash: Run the tests/);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('an unreadable status file renders a notice and exits 0', () => {
	const out = execFileSync(process.execPath, [renderer, path.join(os.tmpdir(), 'run-status-missing.json'), '--no-diff'], { encoding: 'utf8' });
	assert.match(out, /Status unavailable/);
});

test('each phase says when it began and ended and how long ago it last moved', async () => {
	const { phaseTime } = await load();
	const fileUpdated = Date.parse('2026-12-18T17:19:00Z');
	assert.equal(
		phaseTime({ status: 'done', started: '2026-12-18T17:00:00Z', finished: '2026-12-18T17:09:00Z' }, NOW),
		'17:00Z→17:09Z · 9m · ended 12m ago',
	);
	assert.equal(
		phaseTime({ status: 'running', started: '2026-12-18T17:09:00Z', updated: '2026-12-18T17:20:00Z' }, NOW, fileUpdated),
		'since 17:09Z · 12m so far · last progress 1m ago',
	);
	// A running phase with no `updated` of its own falls back to the status file's time.
	assert.match(phaseTime({ status: 'running', started: '2026-12-18T17:09:00Z' }, NOW, fileUpdated), /last progress 2m ago/);
	assert.equal(phaseTime({ status: 'pending', estimate_minutes: 12 }, NOW), '~12m est.');
});

test('the header shows began, ended and last progress, and a moving log keeps a run from looking stalled', async () => {
	const { render } = await load();
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-status-'));
	try {
		const log = path.join(dir, 'deploy.log');
		fs.writeFileSync(log, 'step 3 of 9\n');
		const t = new Date(NOW - 60000);
		fs.utimesSync(log, t, t);
		const base = { title: 't', started: '2026-12-18T16:00:00Z', updated: '2026-12-18T17:00:00Z', phases: [{ name: 'x', status: 'running' }] };
		const moving = render({ ...base, state: 'RUNNING', tails: [{ label: 'deploy', file: log }] }, { now: NOW });
		assert.match(moving, /🚦 began 16:00Z/);
		assert.match(moving, /👀 last progress 1m ago \(deploy\)/);
		assert.match(moving, /deploy · last written 1m ago/);
		assert.ok(!moving.includes('⚠️'), 'a log written a minute ago is progress');
		const done = render({ ...base, state: 'DONE', finished: '2026-12-18T17:05:00Z', phases: [{ name: 'x', status: 'done' }] }, { now: NOW });
		assert.match(done, /🏁 ended 17:05Z \(16m ago\)/);
		assert.match(done, /⏱️ 1h 05m total/);
		assert.ok(!done.includes('last progress'));
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('ETA comes from phases that really ran, else from estimates, else it is left out', async () => {
	const { eta } = await load();
	const real = { phases: [
		{ name: 'a', status: 'done', started: '2026-12-18T17:00:00Z', finished: '2026-12-18T17:10:00Z' },
		{ name: 'b', status: 'running', started: '2026-12-18T17:10:00Z', progress: 0.5 },
		{ name: 'c', status: 'pending' },
	] };
	// 10 minutes per unit of weight, 1.5 units left
	assert.equal(eta(real, NOW).t - NOW, 15 * 60000);
	assert.equal(eta(real, NOW).how, 'pace');
	// Phases written all at once carry no real duration: no pace, so no made-up ETA.
	const backfilled = { phases: [
		{ name: 'a', status: 'done', started: '2026-12-18T17:19:00Z', finished: '2026-12-18T17:19:10Z' },
		{ name: 'b', status: 'running' }, { name: 'c', status: 'pending' },
	] };
	assert.equal(eta(backfilled, NOW), null);
	const estimated = { phases: [{ name: 'a', status: 'done' }, { name: 'b', status: 'pending', estimate_minutes: 8 }, { name: 'c', status: 'pending', estimate_minutes: 2 }] };
	assert.deepEqual(eta(estimated, NOW), { t: NOW + 10 * 60000, how: 'estimates' });
	assert.equal(eta({ eta: '2026-12-18T18:00:00Z', phases: [] }, NOW).how, 'set');
});

test('a RUNNING run whose listed phases are all done says the roadmap is missing the live work', async () => {
	const { render } = await load();
	const board = render({ title: 't', state: 'RUNNING', phases: [{ name: 'x', status: 'done' }] }, { now: NOW });
	assert.match(board, /Every listed phase is done but the run is still RUNNING/);
	assert.ok(!render({ title: 't', state: 'DONE', phases: [{ name: 'x', status: 'done' }] }, { now: NOW }).includes('Every listed phase'));
});

test('--heartbeat prints one line while nothing changed, and a full board on change, after 15 minutes, and when done', () => {
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-status-'));
	try {
		const file = path.join(dir, 'status.json');
		const base = { title: 'Deploy', started: '2026-12-18T17:00:00Z', updated: '2026-12-18T17:20:00Z', state: 'RUNNING', phases: [{ name: 'Build', status: 'running', progress: 0.4 }] };
		const write = o => fs.writeFileSync(file, JSON.stringify({ ...base, ...o }));
		const run = (now, ...extra) => execFileSync(process.execPath, [renderer, file, '--heartbeat', '--now', now, ...extra], { encoding: 'utf8' });
		write({});
		assert.match(run('2026-12-18T17:21:00Z'), /### 🗺️ Roadmap/, 'the first tick is a full board');
		const quiet = run('2026-12-18T17:24:00Z');
		assert.ok(!quiet.includes('Roadmap'), 'nothing changed: one line');
		assert.match(quiet, /Deploy.*RUNNING.*40%.*🔄 Build.*no change since 17:21Z/);
		assert.match(quiet, /🖥️ status tick · display only/);
		assert.equal(quiet.trim().split('\n').filter(l => l && !l.startsWith('🖥️')).length, 1);
		write({ phases: [{ name: 'Build', status: 'running', progress: 0.8 }] });
		assert.match(run('2026-12-18T17:27:00Z'), /Roadmap/, 'progress moved: full board');
		assert.ok(!run('2026-12-18T17:30:00Z').includes('Roadmap'));
		assert.match(run('2026-12-18T17:43:00Z'), /Roadmap/, 'a full board at least every 15 minutes');
		write({ state: 'DONE', phases: [{ name: 'Build', status: 'done' }] });
		assert.match(run('2026-12-18T17:46:00Z'), /DONE/);
		assert.match(run('2026-12-18T17:49:00Z'), /Roadmap/, 'a finished run is always a full board');
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('only a --heartbeat tick carries the display-only label', () => {
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-status-'));
	try {
		const file = path.join(dir, 'status.json');
		fs.writeFileSync(file, JSON.stringify({ title: 't', state: 'RUNNING', phases: [{ name: 'x', status: 'running' }] }));
		const run = (...extra) => execFileSync(process.execPath, [renderer, file, ...extra], { encoding: 'utf8' });
		assert.ok(!run().includes('status tick'), 'a direct "status?" board has no label');
		assert.ok(run('--heartbeat').trim().endsWith('nothing for the parent to read or do'));
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('a replacement renderer uses the same status and heartbeat history after an upgrade', () => {
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'board-'));
	try {
		const old = path.join(dir, 'old.mjs');
		const linked = path.join(dir, 'enabled');
		fs.mkdirSync(path.join(dir, 'new install'));
		fs.symlinkSync(path.join(dir, 'new install'), linked, 'dir');
		const current = path.join(linked, 'current renderer.mjs');
		const file = path.join(dir, 'same run.json');
		const status = { title: 'Upgrade', state: 'RUNNING', phases: [{ name: 'Build', status: 'running' }] };
		const tick = r => execFileSync(process.execPath, [r, file, '--heartbeat'], { encoding: 'utf8', stdio: 'pipe' });
		fs.copyFileSync(renderer, old);
		fs.writeFileSync(file, JSON.stringify(status));
		assert.match(tick(old), /Roadmap/);
		const history = fs.readFileSync(file + '.last', 'utf8');
		fs.renameSync(old, current);
		assert.throws(() => tick(old), error => error.stdout === '' && error.stderr.includes('MODULE_NOT_FOUND'));
		assert.equal(fs.readFileSync(file + '.last', 'utf8'), history);
		// Fixture supplies the approved replacement. Host discovery remains a separate check.
		assert.match(tick(current), /no change since/);
		assert.equal(fs.readFileSync(file, 'utf8'), JSON.stringify(status));
		fs.writeFileSync(file, JSON.stringify({ ...status, state: 'DONE' }));
		assert.match(tick(current), /DONE/);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('display instructions stop on uncertainty and the terminal loop fails visibly', () => {
	const guide = fs.readFileSync(path.join(skillDir, 'references', 'hosts.md'), 'utf8');
	assert.doesNotMatch(guide, /sort -V|plugins\/cache/);
	for (const rule of ['same running refresher', 'one trusted install', 'Retry that tick once',
		'ambiguous ownership or binding', 'failed retry', 'Do not start a second refresher']) {
		assert.ok(guide.includes(rule), rule);
	}
	const loop = guide.split('```sh\n')[1].split('```')[0];
	const run = body => require('node:child_process').spawnSync('bash', ['-c',
		`node() { ${body}; }\nsleep() { exit 42; }\n${loop}`], { encoding: 'utf8', timeout: 2000 });
	for (const body of ['return 1', 'return 0', 'echo "## 🛰️ Status unavailable"', 'echo partial', 'echo "## 🧪 Test  ·  🟢 RUNNING"']) {
		const result = run(body);
		assert.notEqual(result.status, 42);
		assert.match(result.stderr, /Renderer failed|Board unavailable/);
	}
	assert.equal(run('echo "## 🧪 Test  ·  🟢 RUNNING"; echo "### 🙋 Waiting on you"; echo; echo "- Nothing"').status, 42);
	assert.equal(run('echo "## 🧪 Test  ·  🏁 DONE"; echo "### 🙋 Waiting on you"; echo; echo "- Nothing"').status, 0);
});

test('status.mjs updates atomically with private modes, validates flags, replaces recent, and forwards --now', () => {
	const statusCli = path.join(skillDir, 'scripts', 'status.mjs');
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-status-cli-'));
	const file = path.join(dir, 'sub', 'status.json');
	const run = (...args) => execFileSync(process.execPath, [statusCli, ...args], { encoding: 'utf8', stdio: 'pipe' });
	try {
		run('init', file, '--title', 'Deploy v2', '--phases', 'Step 1: Lock:1,Build:3,Verify:2', '--summary', 'Starting');
		if (process.platform !== 'win32') {
			assert.equal(fs.statSync(path.dirname(file)).mode & 0o777, 0o700);
			assert.equal(fs.statSync(file).mode & 0o777, 0o600);
		}
		let data = JSON.parse(fs.readFileSync(file, 'utf8'));
		assert.deepEqual(data.phases.map(p => [p.name, p.weight]), [['Step 1: Lock', 1], ['Build', 3], ['Verify', 2]]);
		assert.equal(data.state, 'RUNNING');

		run('phase', file, 'Step 1: Lock', '--status', 'done', '--recent', 'Lock acquired');
		run('phase', file, 'Build', '--status', 'running', '--progress', '0.5', '--detail', '5/10', '--recent', 'Halfway');
		data = JSON.parse(fs.readFileSync(file, 'utf8'));
		assert.deepEqual(data.recent, ['Halfway'], '--recent must replace, not append');

		run('tick', file, '--append-recent', 'Note 2', '--waiting', 'Approve push');
		data = JSON.parse(fs.readFileSync(file, 'utf8'));
		assert.equal(data.state, 'WAITING');
		assert.deepEqual(data.recent, ['Halfway', 'Note 2']);

		const futureIso = new Date(Date.now() + 20 * 60000).toISOString().replace(/\.\d{3}Z$/, 'Z');
		const rendered = run('render', file, '--now', futureIso, '--heartbeat');
		assert.match(rendered, /Deploy v2/);
		assert.match(rendered, /Approve push/);
		assert.match(rendered, /20m ago/);
		assert.match(rendered, /status tick · display only/);

		assert.throws(() => run('phase', file, 'Build', '--progress', 'abc'));
		assert.throws(() => run('phase', file, 'Build', '--progress', '1.5'));
		assert.throws(() => run('phase', file, 'Build', '--progres', '0.5'));
		assert.throws(() => run('tick', file, '--state', 'BOGUS'));
		assert.throws(() => run('done', file, '--state', 'RUNNING'));

		// --help exits 0 and prints usage; flag-shaped file path exits 2 without creating a stray file.
		const helpOut = run('--help');
		assert.match(helpOut, /Usage: node status\.mjs/);
		const runInDir = (...args) => execFileSync(process.execPath, [statusCli, ...args], { cwd: dir, encoding: 'utf8', stdio: 'pipe' });
		assert.throws(() => runInDir('init', '--help'));
		assert.throws(() => runInDir('init', '--clear-tails'));
		assert.throws(() => runInDir('init', 'never.json', '--title', '--help'));
		assert.equal(fs.existsSync(path.join(dir, '--help')), false);
		assert.equal(fs.existsSync(path.join(dir, '--clear-tails')), false);

		// init rejects invalid --eta / --tail without writing the file, and accepts valid ones.
		const badInitFile = path.join(dir, 'bad-init.json');
		assert.throws(() => run('init', badInitFile, '--eta', '2026-02-31T18:00:00Z'));
		assert.throws(() => run('init', badInitFile, '--tail', 'rel/path.log'));
		assert.equal(fs.existsSync(badInitFile), false);

		// Values starting with -- are allowed; --eta validates strict ISO-8601 + calendar bounds; --estimate validates > 0.
		run('phase', file, 'Build', '--detail', '--dry-run failed', '--estimate', '12');
		data = JSON.parse(fs.readFileSync(file, 'utf8'));
		assert.equal(data.phases.find(p => p.name === 'Build').detail, '--dry-run failed');
		assert.equal(data.phases.find(p => p.name === 'Build').estimate_minutes, 12);
		assert.throws(() => run('phase', file, 'Build', '--estimate', '0'));
		assert.throws(() => run('phase', file, 'Build', '--estimate', '-5'));

		assert.throws(() => run('tick', file, '--eta', '12'));
		assert.throws(() => run('tick', file, '--eta', 'phase 2'));
		assert.throws(() => run('tick', file, '--eta', '2026-02-29T12:00:00Z'));
		assert.throws(() => run('tick', file, '--eta', '2026-12-25T24:00:00Z'));
		run('tick', file, '--eta', '2026-12-25T18:00:00Z');
		assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).eta, '2026-12-25T18:00:00Z');
		const renderedEta = run('render', file, '--now', '2026-12-25T17:00:00Z', '--no-diff');
		assert.match(renderedEta, /ETA 18:00Z/);
		run('tick', file, '--clear-eta');
		assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).eta, null);

		// --tail parsing: bare /abs/path, label with colon, ISO timestamp colon, optional :<lines>, invalid specs rejected.
		assert.throws(() => run('tick', file, '--tail', 'Deploy:/tmp/deploy.log:0'));
		assert.throws(() => run('tick', file, '--tail', 'Deploy:/tmp/deploy.log:-5'));
		assert.throws(() => run('tick', file, '--tail', '/tmp/deploy.log:999999999999999999999'));
		assert.throws(() => run('tick', file, '--tail', ':/tmp/deploy.log'));
		assert.throws(() => run('tick', file, '--tail', 'missing-slash.log'));
		run('tick', file,
			'--tail', '/tmp/raw.log',
			'--tail', 'Step 1: Deploy:/tmp/deploy.log:10',
			'--tail', '/tmp/deploy-2026-12-25T16:00:00Z.log',
		);
		assert.deepEqual(JSON.parse(fs.readFileSync(file, 'utf8')).tails, [
			{ file: '/tmp/raw.log' },
			{ file: '/tmp/deploy.log', label: 'Step 1: Deploy', lines: 10 },
			{ file: '/tmp/deploy-2026-12-25T16:00:00Z.log' },
		]);
		const renderedTail = run('render', file, '--now', '2026-12-25T17:00:00Z', '--no-diff');
		assert.match(renderedTail, /Step 1: Deploy/);
		run('tick', file, '--clear-tails');
		assert.deepEqual(JSON.parse(fs.readFileSync(file, 'utf8')).tails, []);

		// done leaves pending phases pending with a stderr warning unless --complete-pending is passed.
		const doneRes = require('node:child_process').spawnSync(
			process.execPath,
			[statusCli, 'done', file, '--summary', 'Shipped', '--recent', 'All green'],
			{ encoding: 'utf8' },
		);
		assert.equal(doneRes.status, 0);
		assert.match(doneRes.stderr, /warning: 1 pending phase\(s\) left unstarted/);
		data = JSON.parse(fs.readFileSync(file, 'utf8'));
		assert.equal(data.state, 'DONE');
		assert.deepEqual(data.recent, ['All green']);
		assert.equal(data.phases.find(p => p.name === 'Build').status, 'done');
		assert.equal(data.phases.find(p => p.name === 'Verify').status, 'pending');

		// done --state FAILED warns that --complete-pending is ignored.
		const failRes = require('node:child_process').spawnSync(
			process.execPath,
			[statusCli, 'done', file, '--state', 'FAILED', '--complete-pending'],
			{ encoding: 'utf8' },
		);
		assert.equal(failRes.status, 0);
		assert.match(failRes.stderr, /--complete-pending ignored/);
		assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).phases.find(p => p.name === 'Verify').status, 'pending');

		// done --complete-pending directly from RUNNING closes both running and pending phases.
		const runFile = path.join(dir, 'run-direct.json');
		run('init', runFile, '--title', 'Direct', '--phases', 'A:1,B:1');
		run('phase', runFile, 'A', '--status', 'running');
		run('done', runFile, '--complete-pending');
		assert.deepEqual(JSON.parse(fs.readFileSync(runFile, 'utf8')).phases.map(p => p.status), ['done', 'done']);

		run('clean', file);
		assert.equal(fs.existsSync(file), false);
		assert.equal(fs.existsSync(file + '.last'), false);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('auto-stop fires on WAITING with empty running[] and >60m dead-stale, respects active logs/running[]/skew, and forces full board', async () => {
	const { autoStopReason, render, DEAD_STALE_MINUTES, STOP_CUE } = await load();
	assert.equal(DEAD_STALE_MINUTES, 60);
	const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-status-stop-'));
	try {
		const t0 = Date.parse('2026-12-25T12:00:00Z');
		const ts = minOffset => new Date(t0 - minOffset * 60000).toISOString();

		// WAITING + empty or missing running[] -> waiting_idle; WAITING + non-empty running[] -> null.
		assert.deepEqual(autoStopReason({ state: 'WAITING', updated: ts(1), running: [] }, { now: t0 }), { kind: 'waiting_idle' });
		assert.deepEqual(autoStopReason({ state: 'WAITING', updated: ts(1) }, { now: t0 }), { kind: 'waiting_idle' });
		assert.equal(autoStopReason({ state: 'WAITING', updated: ts(1), running: [{ what: 'job' }] }, { now: t0 }), null);

		// DONE / FAILED are already terminal -> autoStopReason returns null.
		assert.equal(autoStopReason({ state: 'DONE', updated: ts(120) }, { now: t0 }), null);
		assert.equal(autoStopReason({ state: 'FAILED', updated: ts(120) }, { now: t0 }), null);

		// Exact 60m does NOT auto-stop; 61m DOES across RUNNING, BLOCKED, and WAITING with running[].
		for (const extra of [{ state: 'RUNNING' }, { state: 'BLOCKED' }, { state: 'WAITING', running: [{ what: 'job' }] }]) {
			assert.equal(autoStopReason({ ...extra, updated: ts(60) }, { now: t0 }), null, `${extra.state} at 60m`);
			const stop = autoStopReason({ ...extra, updated: ts(61) }, { now: t0 });
			assert.equal(stop?.kind, 'dead_stale', `${extra.state} at 61m`);
			assert.equal(stop.ageMs, 61 * 60000);
		}
		const running61 = render({ title: 't', state: 'RUNNING', updated: ts(61), phases: [{ name: 'x', status: 'running' }] }, { now: t0 });
		assert.ok(running61.includes(STOP_CUE));
		assert.equal((running61.match(/⚠️/g) || []).length, 1, 'must not duplicate 10m stale warning on dead_stale');

		// Active tailed log keeps a 90m-old status file alive.
		const log = path.join(dir, 'live.log');
		fs.writeFileSync(log, 'working\n');
		const logTime = new Date(t0 - 2 * 60000);
		fs.utimesSync(log, logTime, logTime);
		assert.equal(autoStopReason({ state: 'RUNNING', updated: ts(90), tails: [{ label: 'live', file: log }] }, { now: t0 }), null);

		// Future timestamp (clock skew) never triggers stale or dead-stale.
		assert.equal(autoStopReason({ state: 'RUNNING', updated: ts(-30) }, { now: t0 }), null);

		// Forced full board inside --heartbeat quiet window (same sig, <15m apart, monotonic --now).
		const file = path.join(dir, 'status.json');
		const run = (...extra) => execFileSync(process.execPath, [renderer, file, '--heartbeat', ...extra], { encoding: 'utf8' });
		fs.writeFileSync(file, JSON.stringify({ title: 'Job', state: 'WAITING', updated: ts(1), running: [{ what: 'bg' }], phases: [{ name: 'p', status: 'running' }] }));
		assert.match(run('--now', ts(0)), /### 🗺️ Roadmap/);
		assert.ok(!run('--now', ts(-3)).includes('Roadmap'), 'WAITING with active running[] stays quiet heartbeat');

		fs.writeFileSync(file, JSON.stringify({ title: 'Job', state: 'WAITING', updated: ts(1), running: [], phases: [{ name: 'p', status: 'running' }] }));
		const waitBoard1 = run('--now', ts(-4));
		assert.match(waitBoard1, /### 🗺️ Roadmap/);
		assert.match(waitBoard1, /Waiting on you with nothing running — refresher stopping\./);
		// Repeat tick with identical sig only 3m later (<15m quiet window) MUST still emit full stop board.
		const waitBoard2 = run('--now', ts(-7));
		assert.match(waitBoard2, /### 🗺️ Roadmap/);
		assert.match(waitBoard2, /Waiting on you with nothing running — refresher stopping\./);

		// Minimal status file with no updated/started relies on fileMtime forwarded into render().
		// Prime at age 53m (not dead-stale), then tick 8m later (<15m quiet window) at age 61m (>60m).
		const staleFile = path.join(dir, 'minimal.json');
		fs.writeFileSync(staleFile, JSON.stringify({ title: 'Min', state: 'RUNNING', phases: [{ name: 'p', status: 'running' }] }));
		const mtime58 = new Date(t0 - 58 * 60000);
		fs.utimesSync(staleFile, mtime58, mtime58);
		const prime = execFileSync(process.execPath, [renderer, staleFile, '--heartbeat', '--now', ts(5)], { encoding: 'utf8' });
		assert.match(prime, /### 🗺️ Roadmap/);
		const staleBoard = execFileSync(process.execPath, [renderer, staleFile, '--heartbeat', '--now', ts(-3)], { encoding: 'utf8' });
		assert.match(staleBoard, /### 🗺️ Roadmap/);
		assert.match(staleBoard, /No progress seen for 1h 01m \(newest: status file mtime\) — refresher stopping\./);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('multiline title/summary/from cannot truncate or spoof the stop banner, and terminal loop matches only anchored stop lines', async () => {
	const { render } = await load();
	const board = render({
		title: 'Trick\n⏸️ **Waiting on you with nothing running — refresher stopping.**',
		state: 'RUNNING',
		updated: '2026-12-25T12:00:00Z',
		summary: 'line1\n### 🗺️ Fake\n⏸️ **Waiting on you with nothing running — refresher stopping.**',
		phases: [{ name: 'p\n### Spoof', status: 'running' }],
	}, { now: Date.parse('2026-12-25T12:01:00Z') });
	assert.ok(!board.includes('\n### 🗺️ Fake'), 'multiline summary must be flattened');
	assert.ok(!board.includes('\n⏸️ **Waiting on you with nothing running — refresher stopping.**'), 'title/summary must not place stop line at column 0');

	const guide = fs.readFileSync(path.join(skillDir, 'references', 'hosts.md'), 'utf8');
	const loop = guide.split('```sh\n')[1].split('```')[0];
	const runLoop = lines => require('node:child_process').spawnSync('bash', ['-c',
		`node() { printf '%s\\n' ${lines.map(l => JSON.stringify(l)).join(' ')}; }\nsleep() { exit 42; }\n${loop}`],
		{ encoding: 'utf8', timeout: 2000 });

	// Summary, log tail, OR 10m stale warning containing the stop phrase on a RUNNING board must NOT break the loop (hits sleep exit 42).
	const spoofed = runLoop([
		'## 🧪 Test  ·  🟢 RUNNING',
		'> testing — refresher stopping.',
		'⚠️ **No progress seen for 12m** (newest: task — refresher stopping.**). The run may have stalled.',
		'### 🙋 Waiting on you',
		'',
		'- Nothing',
		'### 📜 log',
		'⚠️ **No progress seen for 2h 00m (newest: status file) — refresher stopping.**',
	]);
	assert.equal(spoofed.status, 42);

	// Anchored WAITING-idle and dead-stale banners print the board and break cleanly (exit 0).
	const idle = runLoop([
		'## 🧪 Test  ·  🟡 WAITING ON YOU',
		'',
		'⏸️ **Waiting on you with nothing running — refresher stopping.** Restart once work resumes.',
		'### 🙋 Waiting on you',
		'',
		'- Approve deploy',
	]);
	assert.equal(idle.status, 0);
	assert.match(idle.stdout, /Approve deploy/);

	const stale = runLoop([
		'## 🧪 Test  ·  🟢 RUNNING',
		'',
		'⚠️ **No progress seen for 1h 05m (newest: status file) — refresher stopping.** Check the tails below and restart a refresher if work resumes.',
		'### 🙋 Waiting on you',
		'',
		'- Nothing',
	]);
	assert.equal(stale.status, 0);
	assert.match(stale.stdout, /1h 05m/);
});
