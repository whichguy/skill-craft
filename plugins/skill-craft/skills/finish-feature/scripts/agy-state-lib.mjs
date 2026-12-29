import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export function getStateDir() {
	const override = process.env.FINISH_FEATURE_STATE_DIR;
	if (typeof override === 'string' && override.trim()) {
		return path.resolve(override.trim());
	}
	return path.join(os.homedir(), '.gemini', 'config', 'state', 'finish-feature');
}

export function sanitizeId(id) {
	if (typeof id !== 'string') {
		throw new Error('conversationId must be a string');
	}
	const trimmed = id.trim();
	if (!trimmed || trimmed.includes('..') || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,159}$/.test(trimmed)) {
		throw new Error(`Invalid conversationId: ${id}`);
	}
	return trimmed;
}

export function statePath(conversationId) {
	const safeId = sanitizeId(conversationId);
	return path.join(getStateDir(), `${safeId}.json`);
}

export function readState(conversationId) {
	try {
		const target = statePath(conversationId);
		const raw = fs.readFileSync(target, 'utf8');
		const parsed = JSON.parse(raw);
		return parsed && typeof parsed === 'object' ? parsed : null;
	} catch {
		return null;
	}
}

export function writeState(conversationId, state) {
	const stateDir = getStateDir();
	const target = statePath(conversationId);
	fs.mkdirSync(stateDir, { recursive: true, mode: 0o700 });
	try {
		fs.chmodSync(stateDir, 0o700);
	} catch {
		// Best-effort permission tightening
	}
	const tmp = `${target}.${process.pid}.${Date.now()}.tmp`;
	fs.writeFileSync(tmp, JSON.stringify(state, null, 2) + '\n', { encoding: 'utf8', mode: 0o600 });
	fs.renameSync(tmp, target);
	return state;
}

export function pruneOldStates(maxAgeDays = 14) {
	try {
		const stateDir = getStateDir();
		if (!fs.existsSync(stateDir)) return;
		const cutoffMs = Date.now() - maxAgeDays * 24 * 60 * 60 * 1000;
		for (const entry of fs.readdirSync(stateDir)) {
			if (!entry.endsWith('.json')) continue;
			const full = path.join(stateDir, entry);
			try {
				const st = fs.statSync(full);
				if (st.mtimeMs >= cutoffMs) continue;
				const parsed = JSON.parse(fs.readFileSync(full, 'utf8'));
				if (parsed?.status !== 'active' && parsed?.status !== 'paused') {
					fs.unlinkSync(full);
				}
			} catch {
				// Best-effort cleanup
			}
		}
	} catch {
		// Never throw
	}
}

export function readStdinJson() {
	try {
		const raw = fs.readFileSync(0, 'utf8');
		if (!raw || !raw.trim()) return {};
		const parsed = JSON.parse(raw);
		return parsed && typeof parsed === 'object' ? parsed : {};
	} catch {
		return {};
	}
}

export const OPEN_ITEM_STATUSES = new Set(['actionable', 'needs-owner', 'deferred', 'dropped', 'done']);
export const ROUND_ID_RE = /^[a-z0-9][a-z0-9_-]{0,63}$/;
export const PAUSE_KINDS = new Set(['question-cards', 'manual']);
export const TRIGGER_SKILLS = new Set(['finish-feature', 'shape-and-ship']);
export const OPEN_ITEM_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/;
export const MAX_CONSUMED_ROUND_IDS = 64;
const CARD_HEADER_RE = /^(Question Cards|Grill with Docs|GrillMe)\s*·\s*([a-z0-9][a-z0-9_-]{0,63})\s*$/i;

function syncSleepMs(ms) {
	const buf = new SharedArrayBuffer(4);
	Atomics.wait(new Int32Array(buf), 0, 0, Math.max(1, ms));
}

export function withStateLock(conversationId, fn, { maxWaitMs = 2500, retryMs = 25 } = {}) {
	const stateDir = getStateDir();
	const lockPath = `${statePath(conversationId)}.lock`;
	fs.mkdirSync(stateDir, { recursive: true, mode: 0o700 });
	try {
		fs.chmodSync(stateDir, 0o700);
	} catch {
		// Best-effort permission tightening
	}
	const nonce = crypto.randomBytes(12).toString('hex');
	const deadline = Date.now() + maxWaitMs;
	let acquired = false;
	let lastOwner = '';

	while (!acquired) {
		try {
			const fd = fs.openSync(lockPath, 'wx', 0o600);
			try {
				const meta = JSON.stringify({
					pid: process.pid,
					nonce,
					acquiredAt: new Date().toISOString()
				});
				fs.writeFileSync(fd, meta + '\n', { encoding: 'utf8' });
			} finally {
				fs.closeSync(fd);
			}
			acquired = true;
		} catch (err) {
			if (err && err.code !== 'EEXIST') throw err;
			try {
				const raw = fs.readFileSync(lockPath, 'utf8').trim();
				const owner = JSON.parse(raw);
				lastOwner = `pid=${owner.pid ?? 'unknown'}, acquiredAt=${owner.acquiredAt ?? 'unknown'}`;
			} catch {
				lastOwner = 'owner metadata unreadable';
			}
			if (Date.now() >= deadline) {
				const lockErr = new Error(
					`State lock busy for conversation ${conversationId} after ${maxWaitMs}ms (${lastOwner}). ` +
						`Refusing to steal a potentially live lock at ${lockPath}.`
				);
				lockErr.code = 'STATE_LOCK_CONTENTION';
				throw lockErr;
			}
			syncSleepMs(retryMs);
		}
	}

	try {
		return fn();
	} finally {
		try {
			const raw = fs.readFileSync(lockPath, 'utf8');
			const parsed = JSON.parse(raw);
			if (parsed && parsed.nonce === nonce) {
				fs.unlinkSync(lockPath);
			}
		} catch {
			// Never unlink a lock whose ownership cannot be confirmed
		}
	}
}

export function detectTriggerSkill(text) {
	if (typeof text !== 'string') return null;
	// Only accept an optional exact /goal prefix before the slash skill token so /goal-other /shape-and-ship does not arm.
	const directRe =
		/^\s*(?:\/goal\s+)?\/(?:[a-z0-9_-]+:)?(finish-feature|shape-and-ship)(?![a-z0-9_/-])(?:\s|$)/i;
	const directMatch = directRe.exec(text);
	if (directMatch) {
		return directMatch[1].toLowerCase();
	}
	if (!/^\s*\/goal(?![a-z0-9_:-])(?:\s|$)/i.test(text)) {
		return null;
	}
	const triggerRe =
		/\bus(?:e|ing)\s+(?:the\s+)?(?:skill\s+)?(?:\$|\/)?(?:[a-z0-9_-]+:)?(finish-feature|shape-and-ship)(?![a-z0-9_/-])|(?<![\w/.-])(?:\/|\$)(?:[a-z0-9_-]+:)?(finish-feature|shape-and-ship)(?![a-z0-9_/-])/gi;
	const negationRe =
		/(?:\b(?:don['’]t|do\s+not|without|stop|avoid|never|refrain\s+from|instead\s+of)(?:[\s:]+[\w./'`"’-]+){0,3}|\b(?:not|no))[\s:("'`]*$/i;
	const sentenceBoundaryRe = /[.!?](?:\s|$)|[;\n]/g;
	let match;
	while ((match = triggerRe.exec(text)) !== null) {
		const before = text.slice(0, match.index);
		let boundaryEnd = 0;
		sentenceBoundaryRe.lastIndex = 0;
		let bm;
		while ((bm = sentenceBoundaryRe.exec(before)) !== null) {
			boundaryEnd = bm.index + bm[0].length;
		}
		const clause = before.slice(boundaryEnd);
		if (!negationRe.test(clause)) {
			return (match[1] || match[2]).toLowerCase();
		}
	}
	return null;
}

export function isFinishFeatureTrigger(text) {
	return detectTriggerSkill(text) !== null;
}

export function parseQuestionCardsReply(text) {
	if (typeof text !== 'string') return { matched: false };
	const normalized = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
	const lines = normalized.split('\n');
	let firstIdx = 0;
	while (firstIdx < lines.length && !lines[firstIdx].trim()) firstIdx += 1;
	if (firstIdx >= lines.length) return { matched: false };
	const firstLine = lines[firstIdx].trim();
	const match = CARD_HEADER_RE.exec(firstLine);
	if (!match) return { matched: false };
	const body = lines.slice(firstIdx + 1).join('\n').trim();
	return {
		matched: true,
		label: match[1],
		roundId: match[2].toLowerCase(),
		hasBody: body.length > 0,
		body
	};
}

export function isQuestionCardsReply(text) {
	const parsed = parseQuestionCardsReply(text);
	return parsed.matched && parsed.hasBody;
}

export function parseQuestionCardsReviewRequest(text) {
	if (typeof text !== 'string') return { matched: false };
	const normalized = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n').trimEnd();
	const marker = '\n\nSnapshot ';
	const idx = normalized.lastIndexOf(marker);
	if (idx <= 0) return { matched: false };
	const preamble = normalized.slice(0, idx);
	if (!/read-only contrarian review/i.test(preamble)) return { matched: false };
	const rawSnap = normalized.slice(idx + marker.length);
	let snap;
	try {
		snap = JSON.parse(rawSnap);
	} catch {
		return { matched: false };
	}
	if (!snap || typeof snap !== 'object' || Array.isArray(snap)) return { matched: false };
	if (typeof snap.round !== 'string' || !ROUND_ID_RE.test(snap.round)) return { matched: false };
	if (!['answer', 'question', 'round'].includes(snap.scope)) return { matched: false };
	if (!['forked', 'independent'].includes(snap.mode)) return { matched: false };
	if (!Number.isInteger(snap.index) || snap.index < 0) return { matched: false };
	return {
		matched: true,
		roundId: snap.round.toLowerCase(),
		scope: snap.scope,
		mode: snap.mode,
		index: snap.index
	};
}

export function appendConsumedRoundIds(existing, ids = []) {
	const seen = new Set();
	const out = [];
	for (const raw of [...(Array.isArray(existing) ? existing : []), ...(Array.isArray(ids) ? ids : [])]) {
		if (typeof raw !== 'string') continue;
		const id = raw.trim().toLowerCase();
		if (!id || seen.has(id)) continue;
		seen.add(id);
		out.push(id);
	}
	return out.length > MAX_CONSUMED_ROUND_IDS ? out.slice(-MAX_CONSUMED_ROUND_IDS) : out;
}

export function getPauseFamily(state) {
	if (!state || typeof state !== 'object') return [];
	const seen = new Set();
	const out = [];
	const candidates = [state.pendingRoundId, ...(Array.isArray(state.linkedRoundIds) ? state.linkedRoundIds : [])];
	for (const raw of candidates) {
		if (typeof raw !== 'string') continue;
		const id = raw.trim().toLowerCase();
		if (!id || !ROUND_ID_RE.test(id) || seen.has(id)) continue;
		seen.add(id);
		out.push(id);
	}
	return out;
}

export function isCompactCommand(text) {
	if (typeof text !== 'string') return false;
	return /^\s*\/compact(?:\s|$)/i.test(text);
}

export function isCancelCommand(text) {
	if (typeof text !== 'string') return false;
	if (parseQuestionCardsReply(text).matched) return false;
	return /^\s*(?:\/cancel|(?:stop|cancel|abort)(?:\s+(?:the\s+)?(?:current\s+)?(?:finish-feature|shape-and-ship|goal|loop))?)\s*[.!]?\s*$/i.test(
		text
	);
}

export function extractObjective(text) {
	const skill = detectTriggerSkill(text);
	const fallback =
		skill === 'shape-and-ship'
			? 'Current conversation shape-and-ship objective'
			: 'Current conversation finish-feature objective';
	if (typeof text !== 'string') return fallback;
	let stripped = text.replace(/^(\s*\/(?:[a-z0-9_-]+:)?[a-z0-9_-]+)+/i, '').trim();
	stripped = stripped
		.replace(
			/^(?:us(?:e|ing)\s+(?:the\s+)?(?:skill\s+)?)?(?:\$|\/)?(?:[a-z0-9_-]+:)?(?:finish-feature|shape-and-ship)\b(?:\s+to\b)?[\s:,-]*/i,
			''
		)
		.trim();
	return stripped || fallback;
}

export function upsertOpenItem(state, { id, status, title, reason, now = new Date().toISOString() }) {
	const safeId = typeof id === 'string' ? id.trim() : '';
	if (!OPEN_ITEM_ID_RE.test(safeId) || safeId.includes('..')) {
		throw new Error(`Invalid open-item --id: ${id} (expected 1-80 chars of [A-Za-z0-9._-])`);
	}
	const safeStatus = typeof status === 'string' ? status.trim().toLowerCase() : '';
	if (!OPEN_ITEM_STATUSES.has(safeStatus)) {
		throw new Error(
			`Invalid open-item --status: ${status} (expected one of: actionable, needs-owner, deferred, dropped, done)`
		);
	}
	const existingItems = Array.isArray(state?.openItems) ? state.openItems.map(item => ({ ...item })) : [];
	const idx = existingItems.findIndex(item => item && item.id === safeId);
	const prev = idx >= 0 ? existingItems[idx] : null;
	const resolvedTitle = title !== undefined ? String(title).trim() : (prev?.title || '');
	if (!resolvedTitle) {
		throw new Error(`Open-item --title is required when adding new item ${safeId}`);
	}
	const needsReason = safeStatus === 'deferred' || safeStatus === 'dropped' || safeStatus === 'needs-owner';
	const isStatusTransition = prev !== null && safeStatus !== prev.status;
	if (needsReason && isStatusTransition && (reason === undefined || !String(reason).trim())) {
		throw new Error(
			`Open-item --reason must be supplied explicitly when transitioning ${safeId} from "${prev.status}" to "${safeStatus}" (never inherit a prior status reason)`
		);
	}
	const resolvedReason =
		reason !== undefined ? String(reason).trim() : isStatusTransition ? '' : (prev?.reason || '');
	if (needsReason && !resolvedReason) {
		throw new Error(
			`Open-item --reason is required for status "${safeStatus}" (concrete trigger for deferred, rationale for dropped, or question summary for needs-owner)`
		);
	}
	const changed =
		prev === null ||
		prev.title !== resolvedTitle ||
		prev.status !== safeStatus ||
		(prev.reason || '') !== resolvedReason;
	const entry = {
		id: safeId,
		title: resolvedTitle,
		status: safeStatus,
		...(resolvedReason ? { reason: resolvedReason } : {}),
		updatedAt: changed ? now : (prev.updatedAt || now)
	};
	if (idx >= 0) existingItems[idx] = entry;
	else existingItems.push(entry);
	return { openItems: existingItems, changed };
}

export function clearPauseFields(state) {
	delete state.pauseReason;
	delete state.pauseKind;
	delete state.pendingRoundId;
	delete state.linkedRoundIds;
	delete state.pendingOpenItemIds;
}

export function formatOpenItemsSummary(state) {
	const items = Array.isArray(state?.openItems) ? state.openItems : [];
	if (items.length === 0) return '';
	const actionable = items.filter(i => i?.status === 'actionable');
	const needsOwner = items.filter(i => i?.status === 'needs-owner');
	const deferred = items.filter(i => i?.status === 'deferred');
	const parts = [];
	if (actionable.length > 0) {
		parts.push(`${actionable.length} actionable (${actionable.map(i => `${i.id}: ${i.title}`).join('; ')})`);
	}
	if (needsOwner.length > 0) {
		parts.push(`${needsOwner.length} needs-owner (${needsOwner.map(i => `${i.id}: ${i.title}`).join('; ')})`);
	}
	if (deferred.length > 0) {
		parts.push(`${deferred.length} deferred`);
	}
	return parts.length > 0 ? `OpenItems: ${parts.join(' | ')}` : '';
}

export function nextCreatedEpoch(existing) {
	const nowSec = Math.floor(Date.now() / 1000);
	const prev = Number.isInteger(existing?.createdAtEpoch) ? existing.createdAtEpoch : 0;
	return Math.max(nowSec, prev + 1);
}

export function formatCheckpointSummary(state) {
	if (!state || typeof state !== 'object') return '';
	const parts = [];
	if (state.worktree) parts.push(`Worktree: ${state.worktree}`);
	if (state.startingCheckout) parts.push(`StartingCheckout: ${state.startingCheckout}`);
	if (state.targetRef) parts.push(`Target: ${state.targetRef}`);
	if (state.planPath) parts.push(`Plan: ${state.planPath}`);
	if (state.notePath) parts.push(`Note: ${state.notePath}`);
	if (state.handoff) parts.push(`Handoff: ${state.handoff}`);
	return parts.join(' | ');
}

export function runGitCleanEnv(repoPath, args) {
	const env = { ...process.env };
	delete env.GIT_DIR;
	delete env.GIT_WORK_TREE;
	delete env.GIT_COMMON_DIR;
	delete env.GIT_INDEX_FILE;
	env.GIT_OPTIONAL_LOCKS = '0';
	try {
		const stdout = execFileSync('git', ['-C', repoPath, ...args], {
			encoding: 'utf8',
			env,
			stdio: ['ignore', 'pipe', 'pipe']
		});
		return { ok: true, stdout };
	} catch (err) {
		return {
			ok: false,
			stdout: typeof err?.stdout === 'string' ? err.stdout : '',
			stderr: typeof err?.stderr === 'string' ? err.stderr : ''
		};
	}
}

export function inspectCheckpointInCommonDir(commonDir, threadId, createdAtEpoch) {
	if (!commonDir || !threadId || !Number.isInteger(createdAtEpoch) || createdAtEpoch <= 0) {
		return { exists: false, pending: null, generation: null, historyCount: 0, path: null, error: null };
	}
	let commonReal;
	try {
		commonReal = fs.realpathSync(commonDir);
	} catch (err) {
		return {
			exists: false,
			pending: null,
			generation: null,
			historyCount: 0,
			path: commonDir,
			error: err instanceof Error ? err.message : String(err)
		};
	}
	const key = crypto.createHash('sha256').update(`${threadId}:${createdAtEpoch}`).digest('hex');
	const recordPath = path.join(commonReal, 'finish-feature', `${key}.json`);
	if (!fs.existsSync(recordPath)) {
		return { exists: false, pending: null, generation: null, historyCount: 0, path: recordPath, error: null };
	}
	try {
		if (fs.lstatSync(recordPath).isSymbolicLink()) {
			return {
				exists: true,
				pending: null,
				generation: null,
				historyCount: 0,
				path: recordPath,
				error: 'Unsafe symlink checkpoint record'
			};
		}
		const parsed = JSON.parse(fs.readFileSync(recordPath, 'utf8'));
		if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
			return {
				exists: true,
				pending: null,
				generation: null,
				historyCount: 0,
				path: recordPath,
				error: 'Invalid JSON object in checkpoint record'
			};
		}
		const ident = parsed.identity;
		const validIdentity =
			ident &&
			typeof ident === 'object' &&
			!Array.isArray(ident) &&
			ident.version === 1 &&
			ident.thread === threadId &&
			ident.created === createdAtEpoch &&
			ident.common === commonReal;
		const validHistory = Array.isArray(parsed.history);
		const hasPendingKey = Object.prototype.hasOwnProperty.call(parsed, 'pending');
		const validPending =
			hasPendingKey &&
			(parsed.pending === null || (typeof parsed.pending === 'object' && !Array.isArray(parsed.pending)));
		const validGeneration =
			Number.isInteger(parsed.generation) &&
			validHistory &&
			validPending &&
			parsed.generation === 2 * parsed.history.length + (parsed.pending !== null ? 1 : 0);
		if (!validIdentity || !validHistory || !validPending || !validGeneration) {
			return {
				exists: true,
				pending: null,
				generation: null,
				historyCount: Array.isArray(parsed.history) ? parsed.history.length : 0,
				path: recordPath,
				error: 'Corrupt or incompatible checkpoint record schema'
			};
		}
		return {
			exists: true,
			pending: parsed.pending,
			generation: parsed.generation,
			historyCount: parsed.history.length,
			path: recordPath,
			error: null
		};
	} catch (err) {
		return {
			exists: true,
			pending: null,
			generation: null,
			historyCount: 0,
			path: recordPath,
			error: err instanceof Error ? err.message : String(err)
		};
	}
}

export function resolveCheckpointTarget(state, cwd = process.cwd()) {
	const existing = resolveExistingRepo(state);
	if (existing) {
		return { repoPath: existing, commonDir: '' };
	}
	if (!state || typeof state !== 'object') {
		return { repoPath: '', commonDir: '' };
	}
	if (state.worktree || state.startingCheckout) {
		return { repoPath: '', commonDir: '' };
	}
	const topRes = runGitCleanEnv(cwd, ['rev-parse', '--show-toplevel']);
	if (topRes.ok && topRes.stdout.trim()) {
		return { repoPath: topRes.stdout.trim(), commonDir: '' };
	}
	const commonRes = runGitCleanEnv(cwd, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
	if (commonRes.ok && commonRes.stdout.trim()) {
		return { repoPath: '', commonDir: commonRes.stdout.trim() };
	}
	return { repoPath: '', commonDir: '' };
}

export function inspectCheckpointRecord(repoPath, threadId, createdAtEpoch) {
	if (!repoPath || !threadId || !Number.isInteger(createdAtEpoch) || createdAtEpoch <= 0) {
		return { exists: false, pending: null, generation: null, historyCount: 0, path: null, error: null };
	}
	const commonRes = runGitCleanEnv(repoPath, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
	if (!commonRes.ok) {
		return {
			exists: false,
			pending: null,
			generation: null,
			historyCount: 0,
			path: null,
			error: commonRes.stderr.trim() || 'Could not resolve git common dir'
		};
	}
	return inspectCheckpointInCommonDir(commonRes.stdout.trim(), threadId, createdAtEpoch);
}

export function resolveExistingRepo(state) {
	if (!state || typeof state !== 'object') return '';
	const worktree = typeof state.worktree === 'string' ? state.worktree.trim() : '';
	if (worktree && fs.existsSync(worktree)) return worktree;
	const startingCheckout = typeof state.startingCheckout === 'string' ? state.startingCheckout.trim() : '';
	if (startingCheckout && fs.existsSync(startingCheckout)) return startingCheckout;
	return '';
}

export function checkCompletionGates(
	state,
	{ allowUnpushed = false, allowNonAncestor = false, reconciledEmpty = '', cwd = process.cwd() } = {}
) {
	const blockers = [];
	const warnings = [];
	if (!state || typeof state !== 'object') {
		return { ok: true, blockers, warnings };
	}

	const worktree = typeof state.worktree === 'string' ? state.worktree.trim() : '';
	const worktreeHeadSha = typeof state.worktreeHeadSha === 'string' ? state.worktreeHeadSha.trim() : '';
	const startingCheckout = typeof state.startingCheckout === 'string' ? state.startingCheckout.trim() : '';
	const targetRef = (typeof state.targetRef === 'string' && state.targetRef.trim()) || 'origin/main';
	let fallbackCheckpointRepo = '';
	let fallbackCheckpointCommonDir = '';

	if (worktree && fs.existsSync(worktree)) {
		const tracked = runGitCleanEnv(worktree, ['status', '--porcelain', '--untracked-files=no']);
		if (!tracked.ok) {
			blockers.push(`Could not inspect git status in worktree ${worktree}.`);
		} else if (tracked.stdout.trim().length > 0) {
			blockers.push(`Worktree ${worktree} has uncommitted tracked changes (commit or revert before completing).`);
		}

		if (!allowUnpushed && !allowNonAncestor) {
			const ancestor = runGitCleanEnv(worktree, ['merge-base', '--is-ancestor', 'HEAD', targetRef]);
			if (!ancestor.ok) {
				blockers.push(
					`Worktree ${worktree} HEAD is not an ancestor of ${targetRef} (merge/push to ${targetRef} first, pass --allow-non-ancestor for verified squash-merge PRs, or pass --allow-unpushed for local-only runs).`
				);
			}
		}
	} else if (worktree) {
		// Worktree was recorded and removed before complete: fail closed instead of skipping Git gates.
		if (!startingCheckout || !fs.existsSync(startingCheckout)) {
			blockers.push(
				`Recorded worktree ${worktree} was removed and startingCheckout (${startingCheckout || 'unset'}) is unavailable to verify landed state.`
			);
		} else {
			const tracked = runGitCleanEnv(startingCheckout, ['status', '--porcelain', '--untracked-files=no']);
			if (!tracked.ok) {
				blockers.push(`Could not inspect git status in startingCheckout ${startingCheckout}.`);
			} else if (tracked.stdout.trim().length > 0) {
				blockers.push(
					`Starting checkout ${startingCheckout} has uncommitted tracked changes (commit or revert before completing).`
				);
			}

			if (!allowUnpushed && !allowNonAncestor) {
				if (!/^[0-9a-f]{7,64}$/i.test(worktreeHeadSha)) {
					blockers.push(
						`Recorded worktree ${worktree} was removed without a checkpointed worktreeHeadSha; cannot verify it landed on ${targetRef} (run checkpoint with worktree present or complete before removal, pass --allow-non-ancestor for verified squash-merge PRs, or pass --allow-unpushed for local-only runs).`
					);
				} else {
					const wtAncestor = runGitCleanEnv(startingCheckout, [
						'merge-base',
						'--is-ancestor',
						worktreeHeadSha,
						targetRef
					]);
					if (!wtAncestor.ok) {
						blockers.push(
							`Checkpointed worktree HEAD ${worktreeHeadSha} is not an ancestor of ${targetRef} (merge/push first, pass --allow-non-ancestor for verified squash-merge PRs, or pass --allow-unpushed for local-only runs).`
						);
					}
				}
				const scAncestor = runGitCleanEnv(startingCheckout, ['merge-base', '--is-ancestor', 'HEAD', targetRef]);
				if (!scAncestor.ok) {
					blockers.push(
						`Starting checkout ${startingCheckout} HEAD is not an ancestor of ${targetRef}.`
					);
				}
			}
		}
	} else if (startingCheckout && fs.existsSync(startingCheckout)) {
		const tracked = runGitCleanEnv(startingCheckout, ['status', '--porcelain', '--untracked-files=no']);
		if (!tracked.ok) {
			blockers.push(`Could not inspect git status in startingCheckout ${startingCheckout}.`);
		} else {
			if (tracked.stdout.trim().length > 0) {
				blockers.push(
					`Starting checkout ${startingCheckout} has uncommitted tracked changes (commit or revert before completing).`
				);
			}
			if (!allowUnpushed && !allowNonAncestor) {
				const scAncestor = runGitCleanEnv(startingCheckout, ['merge-base', '--is-ancestor', 'HEAD', targetRef]);
				if (!scAncestor.ok) {
					blockers.push(
						`Starting checkout ${startingCheckout} HEAD is not an ancestor of ${targetRef} (merge/push to ${targetRef} first, pass --allow-non-ancestor for verified squash-merge PRs, or pass --allow-unpushed for local-only runs).`
					);
				}
			}
		}
	} else if (startingCheckout) {
		blockers.push(`Recorded startingCheckout ${startingCheckout} does not exist; cannot verify landed state.`);
	} else {
		const topRes = runGitCleanEnv(cwd, ['rev-parse', '--show-toplevel']);
		const cwdTop = topRes.ok ? topRes.stdout.trim() : '';
		if (cwdTop) {
			fallbackCheckpointRepo = cwdTop;
			const tracked = runGitCleanEnv(cwdTop, ['status', '--porcelain', '--untracked-files=no']);
			if (!tracked.ok) {
				blockers.push(`Could not inspect git status in repository ${cwdTop}.`);
			} else if (tracked.stdout.trim().length > 0) {
				blockers.push(
					`Repository ${cwdTop} has uncommitted tracked changes (commit or revert before completing).`
				);
			}
			if (!allowUnpushed) {
				blockers.push(
					`No worktree or startingCheckout was checkpointed for Git repository ${cwdTop}; run checkpoint --worktree <path> --starting-checkout <path> before completing, or pass --allow-unpushed for local-only runs.`
				);
			}
		} else {
			const commonRes = runGitCleanEnv(cwd, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
			const commonDir = commonRes.ok ? commonRes.stdout.trim() : '';
			if (commonDir) {
				fallbackCheckpointCommonDir = commonDir;
				if (!allowUnpushed) {
					blockers.push(
						`No worktree or startingCheckout was checkpointed for Git repository (${commonDir}); run checkpoint --worktree <path> --starting-checkout <path> before completing, or pass --allow-unpushed for local-only runs.`
					);
				}
			}
		}
	}

	const repoForCheckpoint = resolveExistingRepo(state) || fallbackCheckpointRepo;
	if (state.conversationId && Number.isInteger(state.createdAtEpoch)) {
		const cp = repoForCheckpoint
			? inspectCheckpointRecord(repoForCheckpoint, state.conversationId, state.createdAtEpoch)
			: fallbackCheckpointCommonDir
				? inspectCheckpointInCommonDir(fallbackCheckpointCommonDir, state.conversationId, state.createdAtEpoch)
				: null;
		if (cp?.error) {
			blockers.push(
				`Could not inspect checkpoint.py record (${cp.path || repoForCheckpoint || fallbackCheckpointCommonDir}): ${cp.error}`
			);
		} else if (cp?.exists && cp.pending !== null) {
			const op = cp.pending?.operation || 'unknown';
			const target = cp.pending?.target || 'unknown';
			blockers.push(
				`Unresolved pending submission in checkpoint.py: ${op} -> ${target}; settle it before completing.`
			);
		}
	}

	const items = Array.isArray(state.openItems) ? state.openItems : [];
	if (state.openItems !== undefined && !Array.isArray(state.openItems)) {
		blockers.push('Corrupt openItems state (expected array); repair before completing.');
	} else {
		const invalid = [];
		const actionable = [];
		const needsOwner = [];
		const missingDeferredReason = [];
		const missingDroppedReason = [];
		const validDeferred = [];
		for (const item of items) {
			if (
				!item ||
				typeof item !== 'object' ||
				typeof item.id !== 'string' ||
				!OPEN_ITEM_ID_RE.test(item.id) ||
				!OPEN_ITEM_STATUSES.has(item.status)
			) {
				invalid.push(item?.id ? String(item.id) : '(missing id)');
				continue;
			}
			if (item.status === 'actionable') actionable.push(item);
			else if (item.status === 'needs-owner') needsOwner.push(item);
			else if (item.status === 'deferred') {
				if (typeof item.reason !== 'string' || !item.reason.trim()) missingDeferredReason.push(item);
				else validDeferred.push(item);
			} else if (item.status === 'dropped') {
				if (typeof item.reason !== 'string' || !item.reason.trim()) missingDroppedReason.push(item);
			}
		}
		if (invalid.length > 0) {
			blockers.push(`Invalid open-item record(s): ${invalid.join(', ')}.`);
		}
		if (actionable.length > 0) {
			blockers.push(
				`Actionable open item(s) remain: ${actionable.map(i => `${i.id} (${i.title || 'untitled'})`).join(', ')}. ` +
					`Decide within owner rules, execute, verify, and mark done (or reclassify with a concrete trigger).`
			);
		}
		if (needsOwner.length > 0) {
			blockers.push(
				`Owner-decision open item(s) remain: ${needsOwner.map(i => `${i.id} (${i.title || 'untitled'})`).join(', ')}. ` +
					`Pause with --kind question-cards --round <roundId>, then present Question Cards as the final tool call.`
			);
		}
		if (missingDeferredReason.length > 0) {
			blockers.push(
				`Deferred open item(s) missing concrete trigger/reason: ${missingDeferredReason.map(i => i.id).join(', ')}.`
			);
		}
		if (missingDroppedReason.length > 0) {
			blockers.push(
				`Dropped open item(s) missing rationale: ${missingDroppedReason.map(i => i.id).join(', ')}.`
			);
		}
		const resolvedReconciledEmpty =
			typeof reconciledEmpty === 'string' && reconciledEmpty.trim()
				? reconciledEmpty.trim()
				: typeof state.reconciledEmpty === 'string'
					? state.reconciledEmpty.trim()
					: '';
		if (state.closurePolicy === 'reconciled' && items.length === 0 && !resolvedReconciledEmpty) {
			blockers.push(
				'No open items were recorded under reconciled closure policy; record open items via open-item or pass --reconciled-empty "<basis>" confirming zero open obligations remain.'
			);
		}
		if (blockers.length === 0 && validDeferred.length > 0) {
			warnings.push(
				`Deferred open item(s): ${validDeferred.map(i => `${i.id} (${i.reason.trim()})`).join('; ')}.`
			);
		}
	}

	if (!allowUnpushed && startingCheckout && fs.existsSync(startingCheckout)) {
		const normalizedRef = targetRef.replace(/^refs\/remotes\//, '');
		const slashIdx = normalizedRef.indexOf('/');
		const expectedBranch = slashIdx > 0 ? normalizedRef.slice(slashIdx + 1) : '';
		if (expectedBranch) {
			const branchRes = runGitCleanEnv(startingCheckout, ['symbolic-ref', '--quiet', '--short', 'HEAD']);
			if (branchRes.ok && branchRes.stdout.trim() === expectedBranch) {
				const behindRes = runGitCleanEnv(startingCheckout, ['rev-list', '--count', '--end-of-options', `HEAD..${targetRef}`]);
				if (behindRes.ok) {
					const behind = Number.parseInt(behindRes.stdout.trim(), 10);
					if (Number.isInteger(behind) && behind > 0) {
						warnings.push(
							`Starting checkout ${startingCheckout} on ${expectedBranch} is ${behind} commit(s) behind ${targetRef}; fast-forward before handing off checkout-relative commands.`
						);
					}
				}
			}
		}
	}

	return { ok: blockers.length === 0, blockers, warnings };
}
