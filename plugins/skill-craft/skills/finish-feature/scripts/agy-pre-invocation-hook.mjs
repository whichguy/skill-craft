import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	clearPauseFields,
	detectTriggerSkill,
	extractObjective,
	formatCheckpointSummary,
	formatOpenItemsSummary,
	inspectCheckpointInCommonDir,
	inspectCheckpointRecord,
	isCancelCommand,
	isCompactCommand,
	isFinishFeatureTrigger,
	nextCreatedEpoch,
	parseQuestionCardsReply,
	pruneOldStates,
	readState,
	readStdinJson,
	resolveCheckpointTarget,
	sanitizeId,
	withStateLock,
	writeState
} from './agy-state-lib.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const GOAL_STATE_SCRIPT = path.join(__dirname, 'agy-goal-state.mjs');

function emitMessage(msg) {
	process.stdout.write(
		JSON.stringify({
			injectSteps: [{ systemMessage: { systemMessage: msg } }],
			terminationBehavior: ''
		})
	);
}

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

	const output = withStateLock(conversationId, () => {
		const state = readState(conversationId);

		if (state?.status === 'paused') {
			const card = parseQuestionCardsReply(lastUserInput);
			if (card.matched) {
				const consumed = Array.isArray(state.consumedRoundIds) ? state.consumedRoundIds : [];
				const roundMatches =
					state.pauseKind === 'question-cards' &&
					typeof state.pendingRoundId === 'string' &&
					state.pendingRoundId.length > 0 &&
					card.roundId === state.pendingRoundId;
				if (roundMatches && !consumed.includes(card.roundId) && card.hasBody) {
					const updated = {
						...state,
						status: 'active',
						consumedRoundIds: [...consumed, card.roundId],
						resumedAt: now,
						updatedAt: now,
						fastStallStreak: 0
					};
					clearPauseFields(updated);
					writeState(conversationId, updated);
					const openSummary = formatOpenItemsSummary(updated);
					return (
						`[finish-feature resumed from Question Cards] Matched pending round ${card.roundId} (${card.label}) for paused Goal ` +
						`(Thread: ${conversationId}, CreatedEpoch: ${updated.createdAtEpoch}).` +
						(openSummary ? ` ${openSummary}.` : '') +
						` Verify the submitted round ID, questions, answers, and any final limits against question-cards/SKILL.md ` +
						`before applying decisions (do not treat partial or mismatched replies as blanket approval). ` +
						`Update open items via \`node "${GOAL_STATE_SCRIPT}" open-item\` and keep iterating until zero actionable and zero needs-owner items remain.`
					);
				}
				const why = !card.hasBody
					? 'reply body is empty (header-only)'
					: consumed.includes(card.roundId)
						? `round ${card.roundId} was already consumed`
						: state.pauseKind !== 'question-cards'
							? `Goal is paused with kind "${state.pauseKind || 'manual'}" (not question-cards)`
							: `round ${card.roundId} does not match pending round "${state.pendingRoundId || 'unset'}"`;
				return (
					`[finish-feature auto-resume skipped] Kept Goal paused (${why}). ` +
					`Verify this card reply manually and run \`node "${GOAL_STATE_SCRIPT}" resume\` (or \`cancel\`) only if it answers the paused decision.`
				);
			}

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
				return null;
			}

			if (isCompactCommand(lastUserInput)) {
				writeState(conversationId, {
					...state,
					needsRecoveryInject: true,
					updatedAt: now
				});
				return null;
			}

			if (state.needsRecoveryInject === true) {
				writeState(conversationId, {
					...state,
					needsRecoveryInject: false,
					updatedAt: now
				});
				const summary = formatCheckpointSummary(state);
				const openSummary = formatOpenItemsSummary(state);
				const skillsToReload =
					state.triggerSkill === 'shape-and-ship'
						? 'shape-and-ship/SKILL.md and finish-feature/SKILL.md'
						: 'finish-feature/SKILL.md';
				return (
					`[finish-feature recovered after /compact] Paused Goal restored (NOT resumed). ` +
					`Thread: ${conversationId} | CreatedEpoch: ${state.createdAtEpoch} | ` +
					`PauseKind: ${state.pauseKind || 'manual'}` +
					(state.pendingRoundId ? ` | PendingRound: ${state.pendingRoundId}` : '') +
					` | Reason: ${state.pauseReason || 'unspecified'}. ` +
					`Objective: ${state.objective || 'Current conversation objective'}.` +
					(summary ? ` Saved state — ${summary}.` : '') +
					(openSummary ? ` ${openSummary}.` : '') +
					` Reload ${skillsToReload} if missing from context and run \`node "${GOAL_STATE_SCRIPT}" resume\` (or \`cancel\`) once resolved.`
				);
			}

			if (isFinishFeatureTrigger(lastUserInput)) {
				return (
					`[finish-feature paused Goal detected] A paused finish-feature Goal already exists for this conversation ` +
					`(Thread: ${conversationId}, CreatedEpoch: ${state.createdAtEpoch}, Reason: ${state.pauseReason || 'unspecified'}` +
					(state.pendingRoundId ? `, Round: ${state.pendingRoundId}` : '') +
					`). Do not silently overwrite it. Either run \`node "${GOAL_STATE_SCRIPT}" resume\` to continue it, ` +
					`or follow the successor-Goal handoff rules in references/recovery.md before running \`start --reset\`.`
				);
			}

			return (
				`[finish-feature paused] Goal is paused (${state.pauseReason || 'awaiting decision'}` +
				(state.pendingRoundId ? `, round ${state.pendingRoundId}` : '') +
				`). If the owner answered or redirected in chat, verify their instruction and run \`node "${GOAL_STATE_SCRIPT}" resume\` (or \`cancel\`).`
			);
		}

		if (state?.status === 'active' && isCancelCommand(lastUserInput)) {
			const updated = {
				...state,
				status: 'cancelled',
				cancelledAt: now,
				updatedAt: now,
				needsRecoveryInject: false
			};
			clearPauseFields(updated);
			writeState(conversationId, updated);
			return null;
		}

		if (state?.status === 'stalled' && state.pendingStallNotice === true && !isCancelCommand(lastUserInput) && !isFinishFeatureTrigger(lastUserInput)) {
			const updated = { ...state, updatedAt: now };
			delete updated.pendingStallNotice;
			writeState(conversationId, updated);
			const openSummary = formatOpenItemsSummary(state);
			return (
				`[finish-feature stalled] Prior Goal stopped after repeated fast stalls ` +
				`(Thread: ${conversationId}, CreatedEpoch: ${state.createdAtEpoch}, StalledAt: ${state.stalledAt || 'unknown'}).` +
				(openSummary ? ` ${openSummary}.` : '') +
				` Resolve the blocking issue, then run \`node "${GOAL_STATE_SCRIPT}" resume\` to continue or \`cancel\` to stop.`
			);
		}

		if (state?.status === 'active' && isCompactCommand(lastUserInput)) {
			writeState(conversationId, {
				...state,
				needsRecoveryInject: true,
				updatedAt: now
			});
			return null;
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
			const skillsToReload =
				state.triggerSkill === 'shape-and-ship'
					? 'shape-and-ship/SKILL.md and finish-feature/SKILL.md'
					: 'finish-feature/SKILL.md';
			return (
				`[finish-feature recovered after /compact] Active Goal loop restored. ` +
				`Thread: ${conversationId} | CreatedEpoch: ${state.createdAtEpoch}. ` +
				`Objective: ${objective}.` +
				(summary ? ` Saved state — ${summary}.` : '') +
				(openSummary ? ` ${openSummary}.` : '') +
				` Reload ${skillsToReload} if missing from context, inspect the private Run Ledger (and run checkpoint.py show ` +
				`with --thread ${conversationId} --created ${state.createdAtEpoch} if initialized — skip only when the repo uses an equivalent durable coordinator) before external actions, update milestones via ` +
				`\`node "${GOAL_STATE_SCRIPT}" checkpoint\`, and run \`complete\` only after closure gates pass.`
			);
		}

		if (isFinishFeatureTrigger(lastUserInput)) {
			if (state?.status === 'active') {
				return null;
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
				closurePolicy: 'reconciled',
				objective: extractObjective(lastUserInput),
				triggerInput: lastUserInput,
				startedAt: now,
				updatedAt: now,
				continuations: 0,
				maxContinuations: 0,
				fastStallStreak: 0,
				needsRecoveryInject: false,
				openItems: [],
				consumedRoundIds: []
			});
			pruneOldStates();

			return (
				`[finish-feature loop armed] Goal stop-hook is active for this conversation ` +
				`(Skill: ${triggerSkill}, Thread: ${conversationId}, CreatedEpoch: ${createdAtEpoch} for checkpoint.py --thread / --created).` +
				priorCheckpointNotice +
				` If the user asked for planning or advice alone (read-only), immediately run \`node "${GOAL_STATE_SCRIPT}" cancel\` without editing or publishing. ` +
				`Otherwise read finish-feature SKILL.md and references/host-antigravity.md, sync the exact objective via ` +
				`\`node "${GOAL_STATE_SCRIPT}" start --skill ${triggerSkill} --objective "<objective>"\`, track open items via ` +
				`\`node "${GOAL_STATE_SCRIPT}" open-item --id <id> --status <actionable|needs-owner|deferred|dropped|done> --title "<title>" [--reason "<trigger>"]\` ` +
				`(iterate on actionable items under owner rules; for needs-owner items run \`pause --kind question-cards --round <roundId> --reason "..."\` BEFORE calling \`present_question_cards(roundId: <roundId>)\` as the final tool call, and run \`resume\` on confirmed presentation error; require a concrete trigger for deferred/dropped), ` +
				`record worktree/plan/note/target via \`checkpoint\`, challenge every new or materially changed plan (and closure) through independent read-only review, ` +
				`and run \`complete\` only after all closure gates pass (pass \`--reconciled-empty "<basis>"\` if zero open items were recorded).`
			);
		}

		return null;
	});

	if (output) emitMessage(output);
	else process.stdout.write('{}');
}

try {
	run();
} catch (err) {
	if (err && err.code === 'STATE_LOCK_CONTENTION') {
		process.stderr.write(`${err.message}\n`);
		emitMessage(`[finish-feature state lock busy] ${err.message} Wait briefly and retry.`);
	} else {
		process.stderr.write(`finish-feature PreInvocation hook error: ${err instanceof Error ? err.message : String(err)}\n`);
		process.stdout.write('{}');
	}
}
