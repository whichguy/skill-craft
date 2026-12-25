#!/usr/bin/env node
// Fail-closed, read-only inventory of git worktrees and local branches vs origin/main.
// Safe to run from any directory inside a git repository; strips inherited git-context
// env vars and sets GIT_OPTIONAL_LOCKS=0.
// Usage: node worktree-inventory.mjs [--cwd <dir>] [--base <ref>] [--json]

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

function parseArgs(argv) {
	let cwd = process.cwd();
	let baseArg = '';
	let asJson = false;
	for (let i = 0; i < argv.length; i++) {
		const a = argv[i];
		if (a === '--json') {
			asJson = true;
		} else if (a === '--cwd' || a === '--base') {
			const val = argv[i + 1];
			if (!val || val.startsWith('-')) {
				console.error(`Missing or invalid value for ${a}`);
				process.exit(2);
			}
			if (a === '--cwd') cwd = val;
			else baseArg = val;
			i++;
		} else {
			console.error(`Unknown argument: ${a}`);
			process.exit(2);
		}
	}
	return { cwd, baseArg, asJson };
}

function real(p) {
	try { return fs.realpathSync(p); } catch { return path.resolve(p); }
}

const args = parseArgs(process.argv.slice(2));
const cwd = real(args.cwd);
const baseArg = args.baseArg;
const asJson = args.asJson;

const gitEnv = { ...process.env };
delete gitEnv.GIT_DIR;
delete gitEnv.GIT_WORK_TREE;
delete gitEnv.GIT_COMMON_DIR;
delete gitEnv.GIT_INDEX_FILE;
gitEnv.GIT_OPTIONAL_LOCKS = '0';

function git(dir, gitArgs, timeout = 5000) {
	try {
		return execFileSync('git', ['-C', dir, ...gitArgs], {
			env: gitEnv,
			encoding: 'utf8',
			stdio: ['ignore', 'pipe', 'ignore'],
			timeout,
		});
	} catch {
		return null;
	}
}

function parseAheadBehind(raw) {
	if (!raw) return null;
	const parts = raw.trim().split(/\s+/);
	if (parts.length !== 2) return null;
	const behind = Number(parts[0]);
	const ahead = Number(parts[1]);
	if (!Number.isInteger(behind) || !Number.isInteger(ahead) || behind < 0 || ahead < 0) return null;
	return { behind, ahead };
}

const commonDirRaw = git(cwd, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
const commonDir = commonDirRaw ? commonDirRaw.trim() : null;
if (!commonDir) {
	console.error(`Not a git repository: ${cwd}`);
	process.exit(1);
}
const mainRepo = real(path.dirname(commonDir));

let effectiveBase = null;
let baseSha = null;
let localOnlyBase = false;
if (baseArg) {
	const resolved = git(mainRepo, ['rev-parse', '--verify', '--end-of-options', `${baseArg}^{commit}`]);
	if (!resolved || !resolved.trim()) {
		console.error(`Base ref does not resolve to a commit: ${baseArg}`);
		process.exit(1);
	}
	effectiveBase = baseArg;
	baseSha = resolved.trim();
	localOnlyBase = !baseArg.startsWith('origin/');
} else {
	for (const candidate of ['origin/main', 'origin/master', 'main', 'master']) {
		const resolved = git(mainRepo, ['rev-parse', '--verify', '--end-of-options', `${candidate}^{commit}`]);
		if (resolved && resolved.trim()) {
			effectiveBase = candidate;
			baseSha = resolved.trim();
			localOnlyBase = !candidate.startsWith('origin/');
			break;
		}
	}
}

const wtRaw = git(mainRepo, ['worktree', 'list', '--porcelain', '-z']);
if (wtRaw === null) {
	console.error(`Failed to list worktrees in ${mainRepo}`);
	process.exit(1);
}

const worktrees = [];
let cur = null;
for (const entry of wtRaw.split('\0')) {
	if (!entry) {
		if (cur) {
			worktrees.push(cur);
			cur = null;
		}
		continue;
	}
	if (entry.startsWith('worktree ')) {
		if (cur) worktrees.push(cur);
		cur = { path: entry.slice(9), branch: null, head: '', locked: false };
	} else if (cur && entry.startsWith('HEAD ')) {
		cur.head = entry.slice(5).slice(0, 8);
	} else if (cur && entry.startsWith('branch ')) {
		cur.branch = entry.slice(7).replace(/^refs\/heads\//, '');
	} else if (cur && entry.startsWith('locked')) {
		cur.locked = true;
	}
}
if (cur) worktrees.push(cur);

const wtByBranch = new Map();
for (const w of worktrees) {
	const wReal = real(w.path);
	const exists = fs.existsSync(wReal);
	const isMain = wReal === mainRepo;
	const isCwd = cwd === wReal || cwd.startsWith(wReal + path.sep);

	let dirtyCount = null;
	let counts = null;
	if (exists) {
		const statusRaw = git(wReal, ['status', '--porcelain', '--untracked-files=normal']);
		if (statusRaw !== null) {
			const trimmed = statusRaw.trim();
			dirtyCount = trimmed ? trimmed.split('\n').filter(Boolean).length : 0;
		}
		if (baseSha) {
			counts = parseAheadBehind(git(wReal, ['rev-list', '--left-right', '--count', `${baseSha}...HEAD`]));
		}
	}

	w.exists = exists;
	w.dirty_count = dirtyCount;
	w.ahead = counts ? counts.ahead : null;
	w.behind = counts ? counts.behind : null;
	w.is_main = isMain;
	w.is_cwd = isCwd;

	if (isMain) w.classification = 'main';
	else if (!exists) w.classification = 'missing_dir';
	else if (w.locked) w.classification = 'locked';
	else if (dirtyCount === null) w.classification = 'probe_failed';
	else if (dirtyCount > 0) w.classification = 'dirty';
	else if (!baseSha) w.classification = 'unknown_base';
	else if (counts === null) w.classification = 'probe_failed';
	else if (counts.ahead > 0) w.classification = 'unmerged_keep';
	else if (isCwd) w.classification = 'active_cwd';
	else if (w.branch === null) w.classification = 'detached_check';
	else w.classification = 'landed_droppable';

	if (w.branch) wtByBranch.set(w.branch, w);
}

const brRaw = git(mainRepo, ['for-each-ref', '--format=%(refname:short)\t%(objectname:short)\t%(committerdate:short)', 'refs/heads']);
if (brRaw === null) {
	console.error(`Failed to list branches in ${mainRepo}`);
	process.exit(1);
}
const branches = [];
for (const ln of brRaw.split('\n').filter(Boolean)) {
	const [name, sha, date] = ln.split('\t');
	if (wtByBranch.has(name)) continue;
	const counts = baseSha ? parseAheadBehind(git(mainRepo, ['rev-list', '--left-right', '--count', `${baseSha}...refs/heads/${name}`])) : null;
	let classification;
	if (name === 'main' || name === 'master') classification = 'main';
	else if (effectiveBase && name === effectiveBase) classification = 'base';
	else if (!baseSha) classification = 'unknown_base';
	else if (counts === null) classification = 'probe_failed';
	else if (counts.ahead > 0) classification = 'unmerged_keep';
	else classification = 'landed_droppable';

	branches.push({
		name,
		sha,
		date,
		ahead: counts ? counts.ahead : null,
		behind: counts ? counts.behind : null,
		classification,
	});
}

const out = { main_repo: mainRepo, base_ref: effectiveBase, base_sha: baseSha, local_only_base: localOnlyBase, caller_cwd: cwd, worktrees, orphan_branches: branches };
if (asJson) {
	console.log(JSON.stringify(out, null, 2));
} else {
	const fmt = (a, b) => (a === null || b === null ? '?/?' : `+${a}/-${b}`);
	console.log(`Repo: ${mainRepo} (base: ${effectiveBase || 'none'}${baseSha ? ` @ ${baseSha.slice(0, 8)}` : ''}${localOnlyBase ? ' [local-only]' : ''}, caller cwd: ${cwd})`);
	console.log(`\nWorktrees (${worktrees.length}):`);
	for (const w of worktrees) {
		const mark = w.is_cwd ? ' [CWD]' : '';
		console.log(`  - ${w.classification.padEnd(17)} | ${fmt(w.ahead, w.behind).padEnd(9)} | dirty=${w.dirty_count ?? '?'} | ${w.branch || 'detached'} (${w.head}) | ${w.path}${mark}`);
	}
	if (branches.length) {
		console.log(`\nLocal branches without worktree (${branches.length}):`);
		for (const b of branches) {
			console.log(`  - ${b.classification.padEnd(17)} | ${fmt(b.ahead, b.behind).padEnd(9)} | ${b.date} | ${b.name} (${b.sha})`);
		}
	}
	const droppableWt = worktrees.filter(w => w.classification === 'landed_droppable').length;
	const droppableBr = branches.filter(b => b.classification === 'landed_droppable').length;
	console.log(`\nSummary: ${droppableWt} droppable worktree(s), ${droppableBr} droppable branch(es). Always run removals from ${mainRepo} (never from inside a target worktree).`);
}
