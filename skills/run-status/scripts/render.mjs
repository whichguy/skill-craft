#!/usr/bin/env node
// Render a long run's status file as a status board in markdown. Read-only, apart from
// one small "last seen" file beside the status file, so each board can say what changed.
//
// Usage: node render.mjs <status.json> [--now <ISO time>] [--no-diff]
// Schema: ../SKILL.md; ../references/example-status.json is a filled-in example.

import fs from 'node:fs';
import path from 'node:path';

const ICON = { done: '✅', running: '🔄', pending: '⏳', blocked: '🚧', failed: '❌', skipped: '⏭️' };
const STATE_BADGE = {
	RUNNING: '🟢 RUNNING', WAITING: '🟡 WAITING ON YOU', BLOCKED: '🔴 BLOCKED',
	DONE: '🏁 DONE', FAILED: '💥 FAILED',
};
const STALE_MINUTES = 10;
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
export function lastActivity(status) {
	const marks = [{ t: at(status.updated), from: 'status file' }];
	for (const p of status.phases || []) marks.push({ t: at(p.updated), from: p.name });
	for (const r of status.running || []) marks.push({ t: at(r.updated), from: r.what });
	for (const tl of status.tails || []) if (tl.file) marks.push({ t: mtime(tl.file), from: tl.label || path.basename(tl.file) });
	return marks.filter(m => m.t).sort((a, b) => b.t - a.t)[0] || null;
}

function eta(status, fraction, now) {
	const explicit = at(status.eta);
	if (explicit) return { t: explicit, how: 'set' };
	const started = at(status.started);
	if (!started || fraction <= 0.05 || fraction >= 1) return null;
	const elapsed = now - started;
	return { t: now + elapsed * (1 - fraction) / fraction, how: 'pace' };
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

export function render(status, { now = Date.now(), last = null } = {}) {
	const phases = Array.isArray(status.phases) ? status.phases : [];
	const state = String(status.state || 'RUNNING').toUpperCase();
	const fraction = state === 'DONE' ? 1 : completion(phases);
	const pct = Math.round(fraction * 100);
	const started = at(status.started);
	const updated = at(status.updated);
	const ended = state === 'DONE' || state === 'FAILED' ? (at(status.finished) || updated) : null;
	const activity = lastActivity(status);
	const out = [];

	out.push(`## ${status.icon || '🛰️'} ${status.title || 'Long run'}  ·  ${STATE_BADGE[state] || state}`);
	const stats = [];
	if (started) stats.push(`🚦 began ${clock(started)}`);
	if (ended) stats.push(`🏁 ended ${clock(ended)} (${ago(ended, now)})`);
	if (started) stats.push(`⏱️ ${minutes((ended || now) - started)} ${ended ? 'total' : 'elapsed'}`);
	const e = ended ? null : eta(status, fraction, now);
	if (e) stats.push(`🎯 ETA ${clock(e.t)} (~${minutes(e.t - now)}${e.how === 'pace' ? ', by pace' : ''})`);
	if (updated) stats.push(`📝 file updated ${ago(updated, now)}`);
	if (activity && !ended) stats.push(`👀 last progress ${ago(activity.t, now)} (${activity.from})`);
	out.push('```');
	out.push(`${bar(fraction)}  ${String(pct).padStart(3)}%   ${trackLine(phases)}`);
	out.push('```');
	if (stats.length) out.push(stats.join('  ·  '));
	if (status.summary) out.push('', `> ${status.summary}`);

	if (state === 'RUNNING' && activity && now - activity.t > STALE_MINUTES * 60000) {
		out.push('', `⚠️ **No progress seen for ${minutes(now - activity.t)}** (newest: ${activity.from}). The run may have stalled, or the main session has not written since. Check the tails below.`);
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
		console.error('usage: node render.mjs <status.json> [--now <ISO>] [--no-diff]');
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
	console.log(render(status, { now, last }));
	if (!noDiff) {
		fs.writeFileSync(lastFile, JSON.stringify({ state: status.state, phases: (status.phases || []).map(p => ({ name: p.name, status: p.status })) }));
	}
}

if (import.meta.url === `file://${process.argv[1]}`) main(process.argv);
