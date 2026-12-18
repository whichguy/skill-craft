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

function phaseTime(p, now) {
	const s = at(p.started);
	const f = at(p.finished);
	if (s && f) return minutes(f - s);
	if (s && p.status === 'running') return `${minutes(now - s)} so far`;
	if (p.estimate_minutes) return `~${p.estimate_minutes}m est.`;
	return '';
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
	const out = [];

	out.push(`## ${status.icon || '🛰️'} ${status.title || 'Long run'}  ·  ${STATE_BADGE[state] || state}`);
	const stats = [];
	if (started) stats.push(`⏱️ ${minutes((state === 'DONE' && updated ? updated : now) - started)} elapsed`);
	const e = state === 'DONE' ? null : eta(status, fraction, now);
	if (e) stats.push(`🎯 ETA ${clock(e.t)} (~${minutes(e.t - now)}${e.how === 'pace' ? ', by pace' : ''})`);
	if (updated) stats.push(`📝 updated ${minutes(now - updated)} ago`);
	out.push('```');
	out.push(`${bar(fraction)}  ${String(pct).padStart(3)}%   ${trackLine(phases)}`);
	out.push('```');
	if (stats.length) out.push(stats.join('  ·  '));
	if (status.summary) out.push('', `> ${status.summary}`);

	if (state === 'RUNNING' && updated && now - updated > STALE_MINUTES * 60000) {
		out.push('', `⚠️ **Status file not updated for ${minutes(now - updated)}.** The run may have stalled, or the main session has not written since. Check the tails below.`);
	}

	if (phases.length) {
		out.push('', '### 🗺️ Roadmap', '', '| | Phase | Progress | Time | Note |', '|---|---|---|---|---|');
		for (const p of phases) {
			const prog = p.status === 'running' && p.progress != null
				? `\`${bar(Number(p.progress), 10)}\` ${Math.round(Number(p.progress) * 100)}%`
				: p.status;
			const name = p.status === 'running' ? `**${p.name}**` : p.name;
			out.push(`| ${ICON[p.status] || '⏳'} | ${name} | ${prog} | ${phaseTime(p, now)} | ${p.detail || ''} |`);
		}
	}

	const changed = changesSince(last, status);
	const recent = [...changed, ...(status.recent || []).map(r => `✨ ${r}`)];
	if (recent.length) out.push('', '### ✨ Since last status', '', ...recent.map(r => `- ${r}`));

	if ((status.running || []).length) {
		out.push('', '### ⚙️ Running now', '');
		for (const r of status.running) {
			const since = at(r.since);
			out.push(`- 🔄 ${r.what}${since ? ` — for ${minutes(now - since)}` : ''}${r.where ? ` (${r.where})` : ''}`);
		}
	}

	out.push('', '### 🙋 Waiting on you', '');
	const waits = status.waiting_on_owner || [];
	out.push(...(waits.length ? waits.map(w => `- 👉 ${w}`) : ['- Nothing. No action needed.']));

	if ((status.next || []).length) out.push('', '### 🔭 Then', '', ...status.next.map(n => `- ${n}`));

	for (const t of status.tails || []) {
		if (!t.file) continue;
		out.push('', `### 📜 ${t.label || path.basename(t.file)}`, '', '```text', ...tailFile(t.file, t.lines || 6), '```');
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
