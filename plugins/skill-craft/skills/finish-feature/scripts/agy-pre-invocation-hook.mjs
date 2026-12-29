import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	detectTriggerSkill,
	extractObjective,
	formatCheckpointSummary,
	formatOpenItemsSummary,
	inspectCheckpointInCommonDir,
	inspectCheckpointRecord,
	isCancelCommand,
	isCompactCommand,
	isFinishFeatureTrigger,
	isQuestionCardsReply,
	nextCreatedEpoch,
	pruneOldStates,
	readState,
	readStdinJson,
	resolveCheckpointTarget,
	resolveExistingRepo,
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

	if ((state?.status === 'active' || state?.status === 'paused') && isCancelCommand(lastUserInput)) {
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

	if (state?.status === 'paused' && isQuestionCardsReply(lastUserInput) && !isFinishFeatureTrigger(lastUserInput)) {
		const updated = {
			...state,
			status: 'active',
			resumedAt: now,
			updatedAt: now,
			fastStallStreak: 0
		};
		delete updated.pauseReason;
		writeState(conversationId, updated);
		const openSummary = formatOpenItemsSummary(updated);
		const msg =
			`[finish-feature resumed from Question Cards] Owner submitted Question Cards reply for paused Goal ` +
			`(Thread: ${conversationId}, CreatedEpoch: ${updated.createdAtEpoch}).` +
			(openSummary ? ` ${openSummary}.` : '') +
			` Apply the submitted decisions immediately, update items via \`node "${GOAL_STATE_SCRIPT}" open-item\`, ` +
			`execute all actionable items within owner rules, and run \`complete\` only when zero actionable and zero needs-owner items remain.`;
		process.stdout.write(
			JSON.stringify({
				injectSteps: [{ systemMessage: { systemMessage: msg } }],
				terminationBehavior: ''
			})
		);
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
		const openSummary = formatOpenItemsSummary(state);
		const objective = state.objective || 'Current conversation finish-feature objective';
		const msg =
			`[finish-feature recovered after /compact] Active Goal loop restored. ` +
			`Thread: ${conversationId} | CreatedEpoch: ${state.createdAtEpoch}. ` +
			`Objective: ${objective}.` +
			(summary ? ` Saved state — ${summary}.` : '') +
			(openSummary ? ` ${openSummary}.` : '') +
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
		let priorCheckpointNotice = '';
		if (Number.isInteger(state?.createdAtEpoch)) {
			const target = resolveCheckpointTarget(state, process.cwd());
			const priorRepo = target.repoPath;
			const priorCommon = target.commonDir;
			if (priorRepo || priorCommon) {
				const priorCp = priorRepo
					? inspectCheckpointRecord(priorRepo, conversationId, state.createdAtEpoch)
					: inspectCheckpointInCommonDir(priorCommon, conversationId, state.createdAtEpoch);
				if (priorCp.error) {
					priorCheckpointNotice =
						` [Prior Goal checkpoint warning] Could not inspect checkpoint.py record for previous ` +
						`CreatedEpoch ${state.createdAtEpoch} (${priorCp.path || priorRepo || priorCommon}): ${priorCp.error}. Reconcile before external submissions.`;
				} else if (priorCp.exists && priorCp.pending !== null) {
					const op = priorCp.pending?.operation || 'unknown';
					const targetName = priorCp.pending?.target || 'unknown';
					priorCheckpointNotice =
						` [Prior Goal pending submission] Previous CreatedEpoch ${state.createdAtEpoch} has an unresolved ` +
						`checkpoint.py submission (${op} -> ${targetName}). Follow references/recovery.md to reconcile before submitting.`;
				} else if (priorCp.exists && priorCp.historyCount > 0) {
					priorCheckpointNotice =
						` [Prior Goal reminder] Previous CreatedEpoch ${state.createdAtEpoch} has ${priorCp.historyCount} ` +
						`recorded checkpoint.py submission(s); check for confirmed jobs still running before related external submissions.`;
				}
			} else if (state.worktree || state.startingCheckout) {
				priorCheckpointNotice =
					` [Prior Goal checkpoint warning] Previous CreatedEpoch ${state.createdAtEpoch} recorded checkout path(s) ` +
					`that no longer exist (${state.worktree || state.startingCheckout}); verify prior submissions before external actions.`;
			}
		}

		const triggerSkill = detectTriggerSkill(lastUserInput) || 'finish-feature';
		writeState(conversationId, {
			status: 'active',
			conversationId,
			createdAtEpoch,
			...(Number.isInteger(state?.createdAtEpoch)
				? { previousCreatedAtEpoch: state.createdAtEpoch }
				: {}),
			triggerSkill,
			objective: extractObjective(lastUserInput),
			triggerInput: lastUserInput,
			startedAt: now,
			updatedAt: now,
			continuations: 0,
			maxContinuations: 0,
			fastStallStreak: 0,
			needsRecoveryInject: false,
			openItems: []
		});
		pruneOldStates();

		const msg =
			`[finish-feature loop armed] Goal stop-hook is active for this conversation ` +
			`(Skill: ${triggerSkill}, Thread: ${conversationId}, CreatedEpoch: ${createdAtEpoch} for checkpoint.py --thread / --created).` +
			priorCheckpointNotice +
			` If the user asked for planning or advice alone (read-only), immediately run \`node "${GOAL_STATE_SCRIPT}" cancel\` without editing or publishing. ` +
			`Otherwise read finish-feature SKILL.md and references/host-antigravity.md, sync the exact objective via ` +
			`\`node "${GOAL_STATE_SCRIPT}" start --objective "<objective>"\`, track open items via ` +
			`\`node "${GOAL_STATE_SCRIPT}" open-item --id <id> --status <actionable|needs-owner|deferred|dropped|done> --title "<title>" [--reason "<trigger>"]\` ` +
			`(iterate on actionable items under owner rules, present Question Cards + \`pause\` on needs-owner items, require a concrete trigger for deferred), ` +
			`record worktree/plan/note/target via \`checkpoint\`, challenge every new or materially changed plan (and closure) through independent read-only review, ` +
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
