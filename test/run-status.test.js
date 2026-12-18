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
	assert.match(render({ ...base, state: 'RUNNING', phases: [{ name: 'x', status: 'running' }] }, { now: NOW }), /not updated for 21m/);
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
