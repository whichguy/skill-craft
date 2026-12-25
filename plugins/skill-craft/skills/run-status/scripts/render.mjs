#!/usr/bin/env node
// Render a long run's status file as a status board in markdown. Read-only, apart from
// one small "last seen" file beside the status file, so each board can say what changed.
//
// Usage: node render.mjs <status.json> [--now <ISO time>] [--no-diff] [--heartbeat]
// --heartbeat prints one line when nothing changed since the last full board (a full board at least every 15 minutes).
// Schema: ../SKILL.md; ../references/example-status.json is a filled-in example.

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const ICON = { done: '✅', running: '🔄', pending: '⏳', blocked: '🚧', failed: '❌', skipped: '⏭️' };
const STATE_BADGE = {
	RUNNING: '🟢 RUNNING', WAITING: '🟡 WAITING ON YOU', BLOCKED: '🔴 BLOCKED',
	DONE: '🏁 DONE', FAILED: '💥 FAILED',
};
const STALE_MINUTES = 10;
export const DEAD_STALE_MINUTES = 60;
export const STOP_CUE = '— refresher stopping.';
const BAR_WIDTH = 24;

export function minutes(ms) {
	if (!Number.isFinite(ms) || ms < 0) return '—';
	if (ms < 60000) return '<1m';
	const m = Math.round(ms / 60000);
	if (m < 60) return `${m}m`;
	return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m`;
}

function at(value) {
	const t = value ? Date.parse(value) : NaN;
	return Number.isFinite(t) ? t : null;
}

function clock(t) {
	return new Date(t).toISOString().slice(11, 16) + 'Z';
}

// Share of the whole run that is finished: done phases count in full, a running phase
// by its own progress (0..1), each phase by its weight (default 1). Skipped phases drop out.
export function completion(phases) {
	let total = 0;
	let got = 0;
	for (const p of phases) {
		if (p.status === 'skipped') continue;
		const w = Number(p.weight) > 0 ? Number(p.weight) : 1;
		total += w;
		if (p.status === 'done') got += w;
		else if (p.status === 'running') got += w * Math.min(1, Math.max(0, Number(p.progress) || 0));
	}
	return total ? got / total : 0;
}

export function bar(fraction, width = BAR_WIDTH) {
	const cells = fraction * width;
	const full = Math.floor(cells);
	const partials = ['', '▏', '▎', '▍', '▌', '▋', '▊', '▉'];
	const part = partials[Math.floor((cells - full) * 8)] || '';
	const used = full + (part ? 1 : 0);
	return '█'.repeat(full) + part + '░'.repeat(Math.max(0, width - used));
}

function trackLine(phases) {
	const parts = [];
	phases.forEach((p, i) => {
		parts.push(ICON[p.status] || '⏳');
		if (i < phases.length - 1) parts.push(p.status === 'done' ? '━━' : '┄┄');
	});
	return parts.join('');
}

export function ago(t, now) {
	return t ? `${minutes(now - t)} ago` : '';
}

// When a phase began and ended, how long it took, and how long ago it last moved:
// ended (done or failed), last progress (running: its own `updated`, else the status file's), or an estimate.
export function phaseTime(p, now, fileUpdated = null) {
	const s = at(p.started);
	const f = at(p.finished);
	const u = at(p.updated) || fileUpdated;
	if (s && f) return `${clock(s)}→${clock(f)} · ${minutes(f - s)} · ended ${ago(f, now)}`;
	if (f) return `ended ${clock(f)} · ${ago(f, now)}`;
	if (s && p.status === 'running') {
		return `since ${clock(s)} · ${minutes(now - s)} so far · last progress ${ago(u && u > s ? u : s, now)}`;
	}
	if (s) return `began ${clock(s)} · ${ago(s, now)}`;
	if (p.estimate_minutes) return `~${p.estimate_minutes}m est.`;
	return '';
}

function mtime(file) {
	try { return fs.statSync(file).mtimeMs; } catch { return null; }
}

// The newest sign of progress: the status file's own time, any phase or running item's
// `updated`, and the modification time of each tailed log or transcript.
function oneLine(value) {
	return String(value ?? '').replace(/\s+/g, ' ').trim();
}

export function lastActivity(status) {
	const marks = [{ t: at(status.updated), from: 'status file' }];
	for (const p of status.phases || []) marks.push({ t: at(p.updated), from: oneLine(p.name) });
	for (const r of status.running || []) marks.push({ t: at(r.updated), from: oneLine(r.what) });
	for (const tl of status.tails || []) if (tl.file) marks.push({ t: mtime(tl.file), from: oneLine(tl.label || path.basename(tl.file)) });
	return marks.filter(m => m.t).sort((a, b) => b.t - a.t)[0] || null;
}

const REAL_PHASE_MS = 60000;

// ETA, in order of trust: the one you set; the pace of phases that really ran (each with its own
// start and finish, at least a minute long), applied to the weight still to do; the estimates of
// every phase still to do. A run whose finished phases carry no real durations (written all at
// once, or backfilled) gets no ETA rather than a made-up one.
export function eta(status, now) {
	const explicit = at(status.eta);
	if (explicit) return { t: explicit, how: 'set' };
	const phases = (status.phases || []).filter(p => p.status !== 'skipped');
	const weight = p => (Number(p.weight) > 0 ? Number(p.weight) : 1);
	const todo = phases.filter(p => p.status !== 'done');
	if (!todo.length) return null;
	const left = todo.reduce((n, p) => n + weight(p) * (p.status === 'running' ? 1 - Math.min(1, Math.max(0, Number(p.progress) || 0)) : 1), 0);
	let ms = 0;
	let w = 0;
	for (const p of phases) {
		const s = at(p.started);
		const f = at(p.finished);
		if (p.status === 'done' && s && f && f - s >= REAL_PHASE_MS) { ms += f - s; w += weight(p); }
	}
	if (w > 0) return { t: now + (ms / w) * left, how: 'pace' };
	if (todo.every(p => Number(p.estimate_minutes) > 0)) {
		const mins = todo.reduce((n, p) => n + p.estimate_minutes * (p.status === 'running' ? 1 - Math.min(1, Math.max(0, Number(p.progress) || 0)) : 1), 0);
		return { t: now + mins * 60000, how: 'estimates' };
	}
	return null;
}

function tailFile(file, lines) {
	if (!fs.existsSync(file)) return [`(no file yet: ${path.basename(file)})`];
	const size = fs.statSync(file).size;
	const fd = fs.openSync(file, 'r');
	const len = Math.min(size, 200_000);
	const buf = Buffer.alloc(len);
	fs.readSync(fd, buf, 0, len, size - len);
	fs.closeSync(fd);
	let rows = buf.toString('utf8').split('\n').filter(l => l.trim());
	if (file.endsWith('.jsonl')) rows = rows.map(summarizeEvent).filter(Boolean);
	return rows.slice(-lines).map(r => (r.length > 160 ? r.slice(0, 159) + '…' : r));
}

// One line per transcript event: what was said or which tool ran. Never whole messages.
function summarizeEvent(line) {
	let rec;
	try { rec = JSON.parse(line); } catch { return null; }
	const msg = rec.message || {};
	let content = msg.content;
	if (typeof content === 'string') content = [{ type: 'text', text: content }];
	const out = [];
	for (const part of content || []) {
		if (part.type === 'text' && part.text?.trim()) out.push(`💬 ${part.text.replace(/\s+/g, ' ')}`);
		else if (part.type === 'tool_use') {
			const i = part.input || {};
			out.push(`🔧 ${part.name}: ${String(i.description || i.command || i.file_path || '').replace(/\s+/g, ' ')}`);
		}
	}
	return out.length ? out.join(' · ') : null;
}

const FULL_EVERY_MS = 15 * 60000;
export const TICK_LABEL = '🖥️ status tick · display only · nothing for the parent to read or do';

// What counts as "the board changed": state, summary, each phase's status and progress (in 5% steps),
// what is running, what waits on the owner, what is next, and the recent lines.
export function signature(status) {
	return JSON.stringify([
		status.state, status.summary,
		(status.phases || []).map(p => [p.name, p.status, Math.round((Number(p.progress) || 0) * 20)]),
		(status.running || []).map(r => r.what), status.waiting_on_owner || [], status.next || [], status.recent || [],
	]);
}

// One line for a tick when nothing changed since the last full board.
export function heartbeat(status, { now = Date.now(), fullAt } = {}) {
	const state = String(status.state || 'RUNNING').toUpperCase();
	const phases = Array.isArray(status.phases) ? status.phases : [];
	const running = phases.find(p => p.status === 'running');
	const activity = lastActivity(status);
	const parts = [
		`${status.icon || '🛰️'} **${status.title || 'Long run'}**`, STATE_BADGE[state] || state,
		`${Math.round(completion(phases) * 100)}%`,
		running ? `🔄 ${running.name}` : null,
		activity ? `👀 last progress ${ago(activity.t, now)}` : null,
		`no change since ${clock(fullAt)}`,
	].filter(Boolean);
	let line = parts.join(' · ');
	if (state === 'RUNNING' && activity && now - activity.t > STALE_MINUTES * 60000) {
		line += `\n\n⚠️ **No progress seen for ${minutes(now - activity.t)}** (newest: ${activity.from}).`;
	}
	return line;
}

function readLast(file) {
	try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return null; }
}

function changesSince(last, status) {
	if (!last) return [];
	const before = new Map((last.phases || []).map(p => [p.name, p.status]));
	const out = [];
	for (const p of status.phases || []) {
		const was = before.get(p.name);
		if (was && was !== p.status) out.push(`${ICON[p.status] || '•'} **${p.name}**: ${was} → ${p.status}`);
	}
	if (last.state && last.state !== status.state) out.push(`🔀 Run: ${last.state} → ${status.state}`);
	return out;
}

// When a refresher should stop automatically without waiting for DONE/FAILED:
// - WAITING with nothing running (after posting the board once)
// - any non-terminal state with no progress (status, phase, running item, tailed log, started, or file mtime) for strictly > 60m
export function autoStopReason(status, { now = Date.now(), fileMtime = null } = {}) {
	const state = String(status?.state || 'RUNNING').toUpperCase();
	if (state === 'DONE' || state === 'FAILED') return null;
	if (state === 'WAITING' && (!Array.isArray(status?.running) || status.running.length === 0)) {
		return { kind: 'waiting_idle' };
	}
	let activity = lastActivity(status || {});
	if (!activity) {
		// Prefer explicit `started` over filesystem mtime so touch/cp cannot mask a dead run.
		const started = at(status?.started);
		if (started) activity = { t: started, from: 'run start' };
		else if (Number.isFinite(fileMtime)) activity = { t: fileMtime, from: 'status file mtime' };
	}
	if (activity && Number.isFinite(activity.t)) {
		const ageMs = now - activity.t;
		if (ageMs > DEAD_STALE_MINUTES * 60000) {
			return { kind: 'dead_stale', ageMs, from: activity.from };
		}
	}
	return null;
}

export function render(status, { now = Date.now(), last = null, fileMtime = null } = {}) {
	const phases = Array.isArray(status.phases) ? status.phases : [];
	const state = String(status.state || 'RUNNING').toUpperCase();
	const fraction = state === 'DONE' ? 1 : completion(phases);
	const pct = Math.round(fraction * 100);
	const started = at(status.started);
	const updated = at(status.updated);
	const ended = state === 'DONE' || state === 'FAILED' ? (at(status.finished) || updated) : null;
	const activity = lastActivity(status);
	const stop = autoStopReason(status, { now, fileMtime });
	const out = [];

	out.push(`## ${oneLine(status.icon || '🛰️')} ${oneLine(status.title || 'Long run')}  ·  ${STATE_BADGE[state] || state}`);
	const stats = [];
	if (started) stats.push(`🚦 began ${clock(started)}`);
	if (ended) stats.push(`🏁 ended ${clock(ended)} (${ago(ended, now)})`);
	if (started) stats.push(`⏱️ ${minutes((ended || now) - started)} ${ended ? 'total' : 'elapsed'}`);
	const e = ended ? null : eta(status, now);
	if (e) stats.push(`🎯 ETA ${clock(e.t)} (~${minutes(e.t - now)}${e.how === 'set' ? '' : `, by ${e.how}`})`);
	if (updated) stats.push(`📝 file updated ${ago(updated, now)}`);
	if (activity && !ended) stats.push(`👀 last progress ${ago(activity.t, now)} (${activity.from})`);
	out.push('```');
	out.push(`${bar(fraction)}  ${String(pct).padStart(3)}%   ${trackLine(phases)}`);
	out.push('```');
	if (stats.length) out.push(stats.join('  ·  '));
	if (status.summary) {
		const summaryLine = oneLine(status.summary);
		if (summaryLine) out.push('', `> ${summaryLine}`);
	}

	if (stop?.kind === 'dead_stale') {
		out.push('', `⚠️ **No progress seen for ${minutes(stop.ageMs)} (newest: ${stop.from}) ${STOP_CUE}** Check the tails below and restart a refresher if work resumes.`);
	} else if (stop?.kind === 'waiting_idle') {
		out.push('', `⏸️ **Waiting on you with nothing running ${STOP_CUE}** Restart once work resumes.`);
	} else if (state === 'RUNNING' && activity && now - activity.t > STALE_MINUTES * 60000) {
		out.push('', `⚠️ **No progress seen for ${minutes(now - activity.t)}** (newest: ${activity.from}). The run may have stalled, or the main session has not written since. Check the tails below.`);
	}

	if (state === 'RUNNING' && phases.length && phases.every(p => p.status === 'done' || p.status === 'skipped')) {
		out.push('', 'ℹ️ Every listed phase is done but the run is still RUNNING: the roadmap is missing the work now under way (see Running now).');
	}

	if (phases.length) {
		out.push('', '### 🗺️ Roadmap', '', '| | Phase | Progress | When | Note |', '|---|---|---|---|---|');
		for (const p of phases) {
			const prog = p.status === 'running' && p.progress != null
				? `\`${bar(Number(p.progress), 10)}\` ${Math.round(Number(p.progress) * 100)}%`
				: p.status;
			const name = p.status === 'running' ? `**${p.name}**` : p.name;
			out.push(`| ${ICON[p.status] || '⏳'} | ${name} | ${prog} | ${phaseTime(p, now, updated)} | ${p.detail || ''} |`);
		}
	}

	const changed = changesSince(last, status);
	const recent = [...changed, ...(status.recent || []).map(r => `✨ ${r}`)];
	if (recent.length) out.push('', '### ✨ Since last status', '', ...recent.map(r => `- ${r}`));

	if ((status.running || []).length) {
		out.push('', '### ⚙️ Running now', '');
		for (const r of status.running) {
			const since = at(r.since);
			const seen = at(r.updated);
			const when = since ? ` — since ${clock(since)}, for ${minutes(now - since)}` : '';
			const moved = seen ? `, last progress ${ago(seen, now)}` : '';
			out.push(`- 🔄 ${r.what}${when}${moved}${r.where ? ` (${r.where})` : ''}`);
		}
	}

	out.push('', '### 🙋 Waiting on you', '');
	const waits = status.waiting_on_owner || [];
	out.push(...(waits.length ? waits.map(w => `- 👉 ${w}`) : ['- Nothing. No action needed.']));

	if ((status.next || []).length) out.push('', '### 🔭 Then', '', ...status.next.map(n => `- ${n}`));

	for (const t of status.tails || []) {
		if (!t.file) continue;
		const m = mtime(t.file);
		const label = `${t.label || path.basename(t.file)}${m ? ` · last written ${ago(m, now)}` : ''}`;
		out.push('', `### 📜 ${label}`, '', '```text', ...tailFile(t.file, t.lines || 6), '```');
	}
	return out.join('\n');
}

function main(argv) {
	const args = argv.slice(2);
	const file = args.find(a => !a.startsWith('--'));
	if (!file) {
		console.error('usage: node render.mjs <status.json> [--now <ISO>] [--no-diff] [--heartbeat]');
		process.exit(2);
	}
	const nowIdx = args.indexOf('--now');
	const now = nowIdx >= 0 ? Date.parse(args[nowIdx + 1]) : Date.now();
	const noDiff = args.includes('--no-diff');
	let status;
	try {
		status = JSON.parse(fs.readFileSync(file, 'utf8'));
	} catch (err) {
		console.log(`## 🛰️ Status unavailable\n\n⚠️ Could not read \`${file}\`: ${err.message}`);
		process.exit(0);
	}
	const lastFile = `${file}.last`;
	const last = noDiff ? null : readLast(lastFile);
	const sig = signature(status);
	const fileMtime = mtime(file);
	const stop = autoStopReason(status, { now, fileMtime });
	const terminal = ['DONE', 'FAILED'].includes(String(status.state || '').toUpperCase());
	const quiet = args.includes('--heartbeat') && !noDiff && !terminal && !stop && last && last.sig === sig && last.fullAt && now - last.fullAt < FULL_EVERY_MS;
	const board = quiet ? heartbeat(status, { now, fullAt: last.fullAt }) : render(status, { now, last, fileMtime });
	// A tick ends with a fixed label: the parent session is told of each turn the refresher ends, and
	// this tells it the turn is display only, so it need not read, reply or act (see references/hosts.md).
	console.log(args.includes('--heartbeat') && !noDiff ? `${board}\n\n${TICK_LABEL}` : board);
	if (!noDiff) {
		const fullAt = quiet ? last.fullAt : now;
		fs.writeFileSync(lastFile, JSON.stringify({ state: status.state, sig, fullAt, phases: (status.phases || []).map(p => ({ name: p.name, status: p.status })) }));
	}
}

// Older Node releases lack import.meta.main. Account for linked installs and URL encoding.
if (import.meta.main ?? (process.argv[1] && fs.existsSync(process.argv[1]) &&
	import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href)) main(process.argv);
