import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	extractObjective,
	formatCheckpointSummary,
	isCancelCommand,
	isCompactCommand,
	isFinishFeatureTrigger,
	nextCreatedEpoch,
	pruneOldStates,
	readState,
	readStdinJson,
	sanitizeId,
	writeState
} from './agy-state-lib.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const GOAL_STATE_SCRIPT = path.join(__dirname, 'agy-goal-state.mjs');

function run() {
	const input = readStdinJson();
	const rawId = typeof input.conversationId === 'string' ? input.conversationId.trim() : '';
	const invocationNum = input.invocationNum;
	const lastUserInput = typeof input.lastUserInput === 'string' ? input.lastUserInput : '';

	if (invocationNum !== 0 || !rawId) {
		process.stdout.write('{}');
		return;
	}

	const conversationId = sanitizeId(rawId);
	const now = new Date().toISOString();
	const state = readState(conversationId);

	if (state?.status === 'active' && isCancelCommand(lastUserInput)) {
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

	if (state?.status === 'active' && isCompactCommand(lastUserInput)) {
		writeState(conversationId, {
			...state,
			needsRecoveryInject: true,
			updatedAt: now
		});
		process.stdout.write('{}');
		return;
	}

	if (state?.status === 'active' && state.needsRecoveryInject === true) {
		writeState(conversationId, {
			...state,
			needsRecoveryInject: false,
			updatedAt: now
		});
		const summary = formatCheckpointSummary(state);
		const objective = state.objective || 'Current conversation finish-feature objective';
		const msg =
			`[finish-feature recovered after /compact] Active Goal loop restored. ` +
			`Thread: ${conversationId} | CreatedEpoch: ${state.createdAtEpoch}. ` +
			`Objective: ${objective}.` +
			(summary ? ` Saved state — ${summary}.` : '') +
			` Reload finish-feature SKILL.md if missing from context, inspect the private Run Ledger (and run checkpoint.py show ` +
			`with --thread ${conversationId} --created ${state.createdAtEpoch} if initialized — skip only when the repo uses an equivalent durable coordinator) before external actions, update milestones via ` +
			`\`node "${GOAL_STATE_SCRIPT}" checkpoint\`, and run \`complete\` only after closure gates pass.`;
		process.stdout.write(
			JSON.stringify({
				injectSteps: [{ systemMessage: { systemMessage: msg } }],
				terminationBehavior: ''
			})
		);
		return;
	}

	if (isFinishFeatureTrigger(lastUserInput)) {
		if (state?.status === 'active') {
			process.stdout.write('{}');
			return;
		}

		if (state?.status === 'paused') {
			const msg =
				`[finish-feature paused Goal detected] A paused finish-feature Goal already exists for this conversation ` +
				`(Thread: ${conversationId}, CreatedEpoch: ${state.createdAtEpoch}, Reason: ${state.pauseReason || 'unspecified'}). ` +
				`Do not silently overwrite it. Either run \`node "${GOAL_STATE_SCRIPT}" resume\` to continue it, ` +
				`or follow the successor-Goal handoff rules in references/recovery.md before running \`start --reset\`.`;
			process.stdout.write(
				JSON.stringify({
					injectSteps: [{ systemMessage: { systemMessage: msg } }],
					terminationBehavior: ''
				})
			);
			return;
		}

		const createdAtEpoch = nextCreatedEpoch(state);
		writeState(conversationId, {
			status: 'active',
			conversationId,
			createdAtEpoch,
			...(Number.isInteger(state?.createdAtEpoch)
				? { previousCreatedAtEpoch: state.createdAtEpoch }
				: {}),
			objective: extractObjective(lastUserInput),
			triggerInput: lastUserInput,
			startedAt: now,
			updatedAt: now,
			continuations: 0,
			maxContinuations: 0,
			fastStallStreak: 0,
			needsRecoveryInject: false
		});
		pruneOldStates();

		const msg =
			`[finish-feature loop armed] Goal stop-hook is active for this conversation ` +
			`(Thread: ${conversationId}, CreatedEpoch: ${createdAtEpoch} for checkpoint.py --thread / --created). ` +
			`If the user asked for planning or advice alone (read-only), immediately run \`node "${GOAL_STATE_SCRIPT}" cancel\` without editing or publishing. ` +
			`Otherwise read finish-feature SKILL.md and references/host-antigravity.md, sync the exact objective via ` +
			`\`node "${GOAL_STATE_SCRIPT}" start --objective "<objective>"\`, record worktree/plan/note/target via ` +
			`\`checkpoint\`, challenge every new or materially changed plan (and closure) through independent read-only review, ` +
			`and run \`complete\` only after all closure gates pass.`;

		process.stdout.write(
			JSON.stringify({
				injectSteps: [{ systemMessage: { systemMessage: msg } }],
				terminationBehavior: ''
			})
		);
		return;
	}

	process.stdout.write('{}');
}

try {
	run();
} catch {
	process.stdout.write('{}');
}
