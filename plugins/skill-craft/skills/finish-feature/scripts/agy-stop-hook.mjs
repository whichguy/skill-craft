import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	clearPauseFields,
	formatCheckpointSummary,
	formatOpenItemsSummary,
	isCancelCommand,
	readState,
	readStdinJson,
	sanitizeId,
	withStateLock,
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
	if (input.fullyIdle !== true || input.terminationReason !== 'NO_TOOL_CALL') {
		process.stdout.write('{}');
		return;
	}

	const result = withStateLock(conversationId, () => {
		const state = readState(conversationId);
		if (!state || state.status !== 'active') {
			return {};
		}

		const nowMs = Date.now();
		const now = new Date(nowMs).toISOString();
		const lastUserInput = typeof input.lastUserInput === 'string' ? input.lastUserInput : '';

		if (isCancelCommand(lastUserInput)) {
			const updated = {
				...state,
				status: 'cancelled',
				cancelledAt: now,
				updatedAt: now,
				needsRecoveryInject: false
			};
			clearPauseFields(updated);
			delete updated.pendingStallNotice;
			writeState(conversationId, updated);
			return {};
		}

		const continuations = Number.isFinite(state.continuations) ? state.continuations : 0;
		const maxContinuations = Number.isFinite(state.maxContinuations) ? state.maxContinuations : 0;
		if (maxContinuations > 0 && continuations >= maxContinuations) {
			writeState(conversationId, {
				...state,
				status: 'max_continuations',
				updatedAt: now
			});
			return {};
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
			const stalledOpenItems = Array.isArray(state.openItems)
				? state.openItems.filter(i => i?.status === 'actionable' || i?.status === 'needs-owner')
				: [];
			writeState(conversationId, {
				...state,
				status: 'stalled',
				stalledAt: now,
				stalledOpenItems,
				pendingStallNotice: true,
				fastStallStreak,
				lastStopAt: now,
				lastStopCheckpointAt: currentCheckpointAt,
				updatedAt: now
			});
			process.stderr.write(
				`[finish-feature stalled] Stopped after ${fastStallStreak} rapid turns without progress (${conversationId}). ` +
					`Inspect via agy-goal-state.mjs status.\n`
			);
			return {};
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

		return {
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
				`for needs-owner items run \`pause --kind question-cards --round <roundId> --reason "..."\` BEFORE calling \`present_question_cards(roundId: <roundId>)\` as the final tool call (run \`resume\` on confirmed presentation error), ` +
				`and require a concrete trigger for deferred/dropped items. ` +
				`Ensure every new or materially changed plan (and final closure) is challenged read-only by an independent reviewer, ` +
				`verified checkpoints are landed and CI-verified on remote main, ` +
				`and milestones are recorded with \`node "${GOAL_STATE_SCRIPT}" checkpoint\` (record final \`checkpoint\` capturing worktreeHeadSha before removing a worktree). ` +
				`Only when all closure gates pass (zero actionable and zero needs-owner open items, clean worktree, landed/ancestor on target ref or verified squash PR, settled checkpoint.py records if initialized, and cleanup), ` +
				`run \`node "${GOAL_STATE_SCRIPT}" complete --summary "<summary>"\` (pass \`--reconciled-empty "<basis>"\` if zero open items were recorded).`
		};
	});

	process.stdout.write(JSON.stringify(result));
}

try {
	run();
} catch (err) {
	process.stderr.write(`finish-feature Stop hook error: ${err instanceof Error ? err.message : String(err)}\n`);
	process.stdout.write('{}');
}
