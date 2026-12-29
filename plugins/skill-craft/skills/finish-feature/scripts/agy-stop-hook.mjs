import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	formatCheckpointSummary,
	formatOpenItemsSummary,
	isCancelCommand,
	readState,
	readStdinJson,
	sanitizeId,
	writeState
} from './agy-state-lib.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const GOAL_STATE_SCRIPT = path.join(__dirname, 'agy-goal-state.mjs');

const FAST_STALL_WINDOW_MS = 45_000;
const MAX_FAST_STALLS = 5;

function run() {
	const input = readStdinJson();
	const rawId = typeof input.conversationId === 'string' ? input.conversationId.trim() : '';
	if (!rawId) {
		process.stdout.write('{}');
		return;
	}

	const conversationId = sanitizeId(rawId);
	const state = readState(conversationId);
	if (!state || state.status !== 'active') {
		process.stdout.write('{}');
		return;
	}

	if (input.fullyIdle !== true || input.terminationReason !== 'NO_TOOL_CALL') {
		process.stdout.write('{}');
		return;
	}

	const nowMs = Date.now();
	const now = new Date(nowMs).toISOString();
	const lastUserInput = typeof input.lastUserInput === 'string' ? input.lastUserInput : '';

	if (isCancelCommand(lastUserInput)) {
		writeState(conversationId, {
			...state,
			status: 'cancelled',
			cancelledAt: now,
			updatedAt: now,
			needsRecoveryInject: false
		});
		process.stdout.write('{}');
		return;
	}

	const continuations = Number.isFinite(state.continuations) ? state.continuations : 0;
	const maxContinuations = Number.isFinite(state.maxContinuations) ? state.maxContinuations : 0;
	if (maxContinuations > 0 && continuations >= maxContinuations) {
		writeState(conversationId, {
			...state,
			status: 'max_continuations',
			updatedAt: now
		});
		process.stdout.write('{}');
		return;
	}

	const prevStopMs = Date.parse(state.lastStopAt || '');
	const currentCheckpointAt = state.lastCheckpointAt || null;
	const prevCheckpointAt = state.lastStopCheckpointAt || null;
	let fastStallStreak = 0;
	if (
		Number.isFinite(prevStopMs) &&
		nowMs - prevStopMs < FAST_STALL_WINDOW_MS &&
		currentCheckpointAt === prevCheckpointAt
	) {
		fastStallStreak = (Number.isFinite(state.fastStallStreak) ? state.fastStallStreak : 0) + 1;
	}

	if (fastStallStreak >= MAX_FAST_STALLS) {
		writeState(conversationId, {
			...state,
			status: 'stalled',
			fastStallStreak,
			lastStopAt: now,
			lastStopCheckpointAt: currentCheckpointAt,
			updatedAt: now
		});
		process.stdout.write('{}');
		return;
	}

	const nextContinuation = continuations + 1;
	writeState(conversationId, {
		...state,
		continuations: nextContinuation,
		fastStallStreak,
		lastStopAt: now,
		lastStopCheckpointAt: currentCheckpointAt,
		updatedAt: now
	});

	const startedMs = Date.parse(state.startedAt || '');
	const elapsedMin = Number.isFinite(startedMs) ? Math.max(0, Math.round((nowMs - startedMs) / 60000)) : 0;
	const objective = state.objective || 'Current conversation finish-feature objective';
	const checkpointSummary = formatCheckpointSummary(state);
	const openItemsSummary = formatOpenItemsSummary(state);

	const result = {
		decision: 'continue',
		reason:
			`[finish-feature active — continuation #${nextContinuation}, elapsed ${elapsedMin}m] ` +
			`Thread: ${conversationId} | CreatedEpoch: ${state.createdAtEpoch}. ` +
			`Objective: ${objective}.` +
			(checkpointSummary ? ` Checkpoint — ${checkpointSummary}.` : '') +
			(openItemsSummary ? ` ${openItemsSummary}.` : '') +
			` Do not stop early. Recover current obligations from the private Run Ledger` +
			` (and \`checkpoint.py show\` if initialized — skip only when the repo uses an equivalent durable coordinator). ` +
			`Triage remaining open items via \`node "${GOAL_STATE_SCRIPT}" open-item\`: execute actionable items autonomously within owner rules, ` +
			`present Question Cards and \`pause\` for needs-owner items, and require a concrete trigger for any deferred item. ` +
			`Ensure every new or materially changed plan (and final closure) is challenged read-only by an independent reviewer, ` +
			`verified checkpoints are landed and CI-verified on remote main, ` +
			`and milestones are recorded with \`node "${GOAL_STATE_SCRIPT}" checkpoint\` (record final \`checkpoint\` capturing worktreeHeadSha before removing a worktree). ` +
			`Only when all closure gates pass (zero actionable and zero needs-owner open items, clean worktree, landed/ancestor on target ref or verified squash PR, settled checkpoint.py records if initialized, and cleanup), ` +
			`run \`node "${GOAL_STATE_SCRIPT}" complete --summary "<summary>"\` (or \`pause --reason "..."\` if blocked on an owner decision, or \`cancel\` if asked to stop).`
	};
	process.stdout.write(JSON.stringify(result));
}

try {
	run();
} catch {
	process.stdout.write('{}');
}
