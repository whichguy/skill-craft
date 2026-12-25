#!/usr/bin/env node
// Atomic CLI state updater for `run-status` status.json files (schema-compatible with sibling render.mjs).
// Newly created parent directories use mode 0700; written status files always use mode 0600 via O_EXCL temp + rename.
//
// Commands:
//   node status.mjs init   <file> [--title "..."] [--icon "🛰️"] [--phases "A:1,B:2,C:1"] [--summary "..."] [--eta <ISO>] [--tail <spec> ...]
//   node status.mjs phase  <file> "<name>" [--status done|running|pending|blocked|failed|skipped] [--progress 0..1] [--estimate <min>] [--detail "..."] [--summary "..."] [--recent "..."] [--append-recent "..."] [--clear-recent]
//   node status.mjs tick   <file> [--summary "..."] [--state RUNNING|WAITING|BLOCKED|DONE|FAILED] [--eta <ISO>] [--clear-eta] [--tail <spec> ...] [--clear-tails] [--recent "..."] [--append-recent "..."] [--clear-recent] [--running "..."] [--clear-running] [--waiting "..."] [--clear-waiting]
//   node status.mjs done   <file> [--state DONE|FAILED] [--summary "..."] [--complete-pending] [--recent "..."] [--append-recent "..."] [--clear-recent] [--waiting "..."] [--clear-waiting]
//   node status.mjs clean  <file>
//   node status.mjs render <file> [--heartbeat] [--no-diff] [--now <ISO>]

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const SIBLING_RENDER = path.join(SCRIPT_DIR, 'render.mjs');
const VALID_STATES = new Set(['RUNNING', 'WAITING', 'BLOCKED', 'DONE', 'FAILED']);
const VALID_PHASE_STATUSES = new Set(['done', 'running', 'pending', 'blocked', 'failed', 'skipped']);
const ISO_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/;

const HELP_TEXT = `Usage: node status.mjs <command> <status.json> [flags]

Commands:
  init   <file> [--title "..."] [--icon "🛰️"] [--phases "A:1,B:2"] [--summary "..."] [--eta <ISO>] [--tail <spec> ...]
  phase  <file> "<name>" [--status done|running|pending|blocked|failed|skipped] [--progress 0..1] [--estimate <min>] [--detail "..."] [--summary "..."] [--recent "..."] [--append-recent "..."] [--clear-recent]
  tick   <file> [--summary "..."] [--state RUNNING|WAITING|BLOCKED|DONE|FAILED] [--eta <ISO>] [--clear-eta] [--tail <spec> ...] [--clear-tails] [--recent "..."] [--append-recent "..."] [--clear-recent] [--running "..."] [--clear-running] [--waiting "..."] [--clear-waiting]
  done   <file> [--state DONE|FAILED] [--summary "..."] [--complete-pending] [--recent "..."] [--append-recent "..."] [--clear-recent] [--waiting "..."] [--clear-waiting]
  render <file> [--heartbeat] [--no-diff] [--now <ISO>]
  clean  <file>

Notes:
  - <spec> for --tail: /abs/path, label:/abs/path, or either followed by :<positive-int lines>.
  - On tick, --tail / --recent / --running / --waiting replace their arrays (matching SKILL.md).
  - done auto-closes only running phases unless --complete-pending is passed.
`;

function parseFlags(args, valueFlags, boolFlags) {
	const values = {};
	const bools = new Set();
	for (let i = 0; i < args.length; i++) {
		const a = args[i];
		if (boolFlags.has(a)) {
			bools.add(a);
		} else if (valueFlags.has(a)) {
			if (i + 1 >= args.length) {
				console.error(`missing value for ${a}`);
				process.exit(2);
			}
			const next = args[i + 1];
			if (next === '--help' || next === '-h' || valueFlags.has(next) || boolFlags.has(next)) {
				console.error(`missing value for ${a}`);
				process.exit(2);
			}
			(values[a] = values[a] || []).push(next);
			i++;
		} else {
			console.error(`unknown flag: ${a}`);
			process.exit(2);
		}
	}
	return { values, bools };
}

function lastVal(values, name, fallback = undefined) {
	const arr = values[name];
	return arr && arr.length ? arr[arr.length - 1] : fallback;
}

function nowIso() {
	return new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
}

function validateEta(raw) {
	const m = ISO_RE.exec(raw);
	if (!m || !Number.isFinite(Date.parse(raw))) {
		console.error(`invalid --eta (expected ISO-8601 timestamp, e.g. 2026-12-25T18:00:00Z): ${raw}`);
		process.exit(2);
	}
	const [, ys, mos, ds, hs, mins, ss] = m;
	const y = Number(ys);
	const mo = Number(mos);
	const day = Number(ds);
	const h = Number(hs);
	const min = Number(mins);
	const sec = ss !== undefined ? Number(ss) : 0;
	if (h > 23 || min > 59 || sec > 59) {
		console.error(`invalid --eta time component: ${raw}`);
		process.exit(2);
	}
	const cal = new Date(Date.UTC(y, mo - 1, day));
	if (cal.getUTCFullYear() !== y || cal.getUTCMonth() !== mo - 1 || cal.getUTCDate() !== day) {
		console.error(`invalid --eta calendar date: ${raw}`);
		process.exit(2);
	}
	return raw;
}

function parseTailSpec(spec) {
	let rest = spec;
	let lines;
	const lineMatch = rest.match(/:(-?\d+)$/);
	if (lineMatch) {
		const n = Number(lineMatch[1]);
		if (!Number.isSafeInteger(n) || n < 1) {
			console.error(`invalid --tail line count (expected positive integer): ${spec}`);
			process.exit(2);
		}
		lines = n;
		rest = rest.slice(0, lineMatch.index);
	}
	let label;
	let file;
	if (rest.startsWith('/')) {
		file = rest;
	} else {
		const idx = rest.indexOf(':/');
		if (idx <= 0) {
			console.error(`invalid --tail (expected /abs/path or label:/abs/path, optional :<lines>): ${spec}`);
			process.exit(2);
		}
		label = rest.slice(0, idx).trim();
		if (!label) {
			console.error(`invalid --tail (empty label before :/): ${spec}`);
			process.exit(2);
		}
		file = rest.slice(idx + 1);
	}
	if (!path.isAbsolute(file)) {
		console.error(`invalid --tail path (must be absolute): ${spec}`);
		process.exit(2);
	}
	const entry = { file };
	if (label) entry.label = label;
	if (lines !== undefined) entry.lines = lines;
	return entry;
}

function writeAtomic(file, obj) {
	const abs = path.resolve(file);
	fs.mkdirSync(path.dirname(abs), { recursive: true, mode: 0o700 });
	const tmp = `${abs}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
	try {
		fs.writeFileSync(tmp, JSON.stringify(obj, null, 2) + '\n', { encoding: 'utf8', mode: 0o600, flag: 'wx' });
		fs.chmodSync(tmp, 0o600);
		fs.renameSync(tmp, abs);
	} catch (err) {
		try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch { /* ignore cleanup error */ }
		throw err;
	}
}

function readJson(file) {
	return JSON.parse(fs.readFileSync(file, 'utf8'));
}

function parsePhaseSpec(spec) {
	const trimmed = spec.trim();
	const m = trimmed.match(/^(.*):(\d+(?:\.\d+)?)$/);
	if (m && m[1].trim()) {
		const w = Number(m[2]);
		const p = { name: m[1].trim(), status: 'pending' };
		if (Number.isFinite(w) && w > 0) p.weight = w;
		return p;
	}
	return { name: trimmed, status: 'pending' };
}

function applyRecent(obj, values, bools) {
	if (bools.has('--clear-recent')) obj.recent = [];
	const replaceRecent = values['--recent'] || [];
	const appendRecent = values['--append-recent'] || [];
	if (replaceRecent.length) obj.recent = replaceRecent.slice(-6);
	if (appendRecent.length) obj.recent = [...(obj.recent || []), ...appendRecent].slice(-6);
}

const [, , cmd, file, ...rest] = process.argv;
if (cmd === '-h' || cmd === '--help' || cmd === 'help') {
	process.stdout.write(HELP_TEXT);
	process.exit(0);
}
if (!cmd || !file) {
	console.error('usage: node status.mjs <init|phase|tick|done|clean|render> <status.json> [flags]');
	process.exit(2);
}
if (file.startsWith('-')) {
	console.error(`invalid status file path (looks like a flag): ${file}`);
	process.exit(2);
}

if (cmd === 'init') {
	const { values } = parseFlags(rest, new Set(['--title', '--icon', '--phases', '--summary', '--eta', '--tail']), new Set());
	const ts = nowIso();
	const phasesRaw = lastVal(values, '--phases', '');
	const phases = phasesRaw
		? phasesRaw.split(',').map(s => s.trim()).filter(Boolean).map(parsePhaseSpec)
		: [];
	const etaRaw = lastVal(values, '--eta');
	const tails = (values['--tail'] || []).map(parseTailSpec);
	const obj = {
		title: lastVal(values, '--title', 'Long run'),
		icon: lastVal(values, '--icon', '🛰️'),
		state: 'RUNNING',
		started: ts,
		updated: ts,
		eta: etaRaw !== undefined ? validateEta(etaRaw) : null,
		summary: lastVal(values, '--summary', ''),
		phases,
		recent: [],
		running: [],
		waiting_on_owner: [],
		next: [],
		tails,
	};
	writeAtomic(file, obj);
	console.log(`Initialized ${file} (${phases.length} phases)`);
} else if (cmd === 'phase') {
	const name = rest[0];
	if (!name || name.startsWith('--')) {
		console.error('phase requires "<name>"');
		process.exit(2);
	}
	const { values, bools } = parseFlags(
		rest.slice(1),
		new Set(['--status', '--progress', '--estimate', '--detail', '--summary', '--recent', '--append-recent']),
		new Set(['--clear-recent']),
	);
	const status = lastVal(values, '--status');
	const progressRaw = lastVal(values, '--progress');
	const estimateRaw = lastVal(values, '--estimate');
	const detail = lastVal(values, '--detail');
	const summary = lastVal(values, '--summary');
	const obj = readJson(file);
	const ts = nowIso();
	let p = (obj.phases || []).find(x => x.name === name);
	if (!p) {
		p = { name, status: 'pending' };
		obj.phases = obj.phases || [];
		obj.phases.push(p);
	}
	if (status !== undefined) {
		if (!VALID_PHASE_STATUSES.has(status)) {
			console.error(`invalid phase status: ${status}`);
			process.exit(2);
		}
		p.status = status;
		if (status === 'running') {
			if (!p.started) p.started = ts;
			delete p.finished;
			if (progressRaw === undefined && p.progress === 1) delete p.progress;
		} else if (status === 'pending') {
			delete p.finished;
			if (progressRaw === undefined) delete p.progress;
		} else if (status === 'done' || status === 'failed') {
			if (!p.finished) p.finished = ts;
			if (status === 'done') p.progress = 1;
		}
	}
	if (progressRaw !== undefined) {
		const num = Number(progressRaw);
		if (!Number.isFinite(num) || num < 0 || num > 1) {
			console.error(`invalid --progress (expected 0..1): ${progressRaw}`);
			process.exit(2);
		}
		p.progress = num;
	}
	if (estimateRaw !== undefined) {
		const est = Number(estimateRaw);
		if (!Number.isFinite(est) || est <= 0) {
			console.error(`invalid --estimate (expected > 0 minutes): ${estimateRaw}`);
			process.exit(2);
		}
		p.estimate_minutes = est;
	}
	if (detail !== undefined) p.detail = detail;
	p.updated = ts;
	if (summary !== undefined) obj.summary = summary;
	applyRecent(obj, values, bools);
	obj.updated = ts;
	writeAtomic(file, obj);
	console.log(`Updated phase "${name}" -> ${p.status}${p.progress !== undefined ? ` (${Math.round(p.progress * 100)}%)` : ''}`);
} else if (cmd === 'tick') {
	const { values, bools } = parseFlags(
		rest,
		new Set(['--summary', '--state', '--eta', '--tail', '--recent', '--append-recent', '--running', '--waiting']),
		new Set(['--clear-eta', '--clear-tails', '--clear-recent', '--clear-running', '--clear-waiting']),
	);
	const obj = readJson(file);
	const ts = nowIso();
	const summary = lastVal(values, '--summary');
	const running = values['--running'] || [];
	const waiting = values['--waiting'] || [];
	const stateRaw = lastVal(values, '--state');
	const etaRaw = lastVal(values, '--eta');
	const tailsRaw = values['--tail'] || [];
	if (summary !== undefined) obj.summary = summary;
	if (bools.has('--clear-eta')) obj.eta = null;
	if (etaRaw !== undefined) obj.eta = validateEta(etaRaw);
	if (bools.has('--clear-tails')) obj.tails = [];
	if (tailsRaw.length) obj.tails = tailsRaw.map(parseTailSpec);
	if (stateRaw !== undefined) {
		const up = stateRaw.toUpperCase();
		if (!VALID_STATES.has(up)) {
			console.error(`invalid --state: ${stateRaw}`);
			process.exit(2);
		}
		obj.state = up;
		if (up === 'DONE' || up === 'FAILED') {
			obj.finished = ts;
			obj.running = [];
		}
	}
	if (bools.has('--clear-running')) obj.running = [];
	if (running.length) obj.running = running.map(w => ({ what: w, since: ts, updated: ts }));
	if (bools.has('--clear-waiting')) obj.waiting_on_owner = [];
	if (waiting.length) {
		obj.waiting_on_owner = waiting;
		if (stateRaw === undefined) obj.state = 'WAITING';
	} else if (bools.has('--clear-waiting') && obj.state === 'WAITING' && stateRaw === undefined) {
		obj.state = 'RUNNING';
	}
	applyRecent(obj, values, bools);
	obj.updated = ts;
	writeAtomic(file, obj);
	console.log(`Ticked ${file} (state=${obj.state})`);
} else if (cmd === 'done') {
	const { values, bools } = parseFlags(
		rest,
		new Set(['--state', '--summary', '--recent', '--append-recent', '--waiting']),
		new Set(['--complete-pending', '--clear-recent', '--clear-waiting']),
	);
	const obj = readJson(file);
	const ts = nowIso();
	const state = (lastVal(values, '--state', 'DONE') || 'DONE').toUpperCase();
	if (state !== 'DONE' && state !== 'FAILED') {
		console.error(`invalid done --state (expected DONE or FAILED): ${state}`);
		process.exit(2);
	}
	const summary = lastVal(values, '--summary');
	obj.state = state;
	obj.finished = ts;
	obj.updated = ts;
	obj.running = [];
	if (summary !== undefined) obj.summary = summary;
	if (bools.has('--clear-waiting')) obj.waiting_on_owner = [];
	if ((values['--waiting'] || []).length) obj.waiting_on_owner = values['--waiting'];
	applyRecent(obj, values, bools);
	if (bools.has('--complete-pending') && state !== 'DONE') {
		console.error('warning: --complete-pending ignored when --state is not DONE');
	}
	if (state === 'DONE') {
		const completePending = bools.has('--complete-pending');
		const remainingPending = [];
		for (const p of obj.phases || []) {
			if (p.status === 'running' || (completePending && p.status === 'pending')) {
				p.status = 'done';
				p.finished = ts;
				p.progress = 1;
				p.updated = ts;
			} else if (p.status === 'pending') {
				remainingPending.push(p.name);
			}
		}
		if (remainingPending.length) {
			console.error(`warning: ${remainingPending.length} pending phase(s) left unstarted on DONE: ${remainingPending.join(', ')} (pass --complete-pending to mark them done)`);
		}
	}
	writeAtomic(file, obj);
	console.log(`Marked ${file} ${state}`);
} else if (cmd === 'clean') {
	if (rest.length) {
		console.error(`unknown flag: ${rest[0]}`);
		process.exit(2);
	}
	for (const f of [file, `${file}.last`]) {
		try {
			fs.unlinkSync(f);
		} catch (err) {
			if (err && err.code !== 'ENOENT') throw err;
		}
	}
	console.log(`Cleaned ${file}`);
} else if (cmd === 'render') {
	const { values, bools } = parseFlags(rest, new Set(['--now']), new Set(['--heartbeat', '--no-diff']));
	const pass = [];
	if (bools.has('--heartbeat')) pass.push('--heartbeat');
	if (bools.has('--no-diff')) pass.push('--no-diff');
	const nowVal = lastVal(values, '--now');
	if (nowVal !== undefined) pass.push('--now', nowVal);
	const out = execFileSync(process.execPath, [SIBLING_RENDER, file, ...pass], { encoding: 'utf8' });
	process.stdout.write(out);
} else {
	console.error(`unknown command: ${cmd}`);
	process.exit(2);
}
