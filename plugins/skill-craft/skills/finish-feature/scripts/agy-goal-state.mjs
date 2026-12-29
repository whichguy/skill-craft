import fs from 'node:fs';
import {
	checkCompletionGates,
	clearPauseFields,
	nextCreatedEpoch,
	PAUSE_KINDS,
	pruneOldStates,
	readState,
	ROUND_ID_RE,
	runGitCleanEnv,
	sanitizeId,
	TRIGGER_SKILLS,
	upsertOpenItem,
	withStateLock,
	writeState
} from './agy-state-lib.mjs';

const BOOLEAN_FLAGS = new Set(['reset', 'allow-unpushed', 'allow-non-ancestor']);

function parseArgs(argv) {
	const [subcommand, ...rest] = argv;
	const flags = {};
	for (let i = 0; i < rest.length; i += 1) {
		const token = rest[i];
		if (!token.startsWith('--')) continue;
		const key = token.slice(2);
		if (BOOLEAN_FLAGS.has(key)) {
			flags[key] = true;
			continue;
		}
		const val = rest[i + 1];
		if (val === undefined || val.startsWith('--')) {
			throw new Error(`Missing value for --${key}`);
		}
		flags[key] = val;
		i += 1;
	}
	return { subcommand, flags };
}

function resolveConversationId(flags) {
	const raw = flags.conversation || process.env.ANTIGRAVITY_CONVERSATION_ID || '';
	if (!raw.trim()) {
		throw new Error('Missing conversation ID: pass --conversation <id> or set ANTIGRAVITY_CONVERSATION_ID');
	}
	return sanitizeId(raw);
}

function parseNonNegativeInt(raw, fallback) {
	if (raw === undefined) return fallback;
	const n = Number.parseInt(String(raw), 10);
	if (!Number.isFinite(n) || n < 0) {
		throw new Error(`Expected non-negative integer, got: ${raw}`);
	}
	return n;
}

function setOrClearStringField(target, key, rawValue) {
	if (rawValue === undefined) return;
	const trimmed = String(rawValue).trim();
	if (trimmed) target[key] = trimmed;
	else delete target[key];
}

function main() {
	const { subcommand, flags } = parseArgs(process.argv.slice(2));
	if (!subcommand) {
		throw new Error(
			'Usage: agy-goal-state.mjs <start|checkpoint|open-item|status|complete|pause|resume|cancel> [options]'
		);
	}

	const conversationId = resolveConversationId(flags);
	if (subcommand === 'status') {
		const existing = readState(conversationId);
		process.stdout.write(JSON.stringify(existing || { status: 'none' }, null, 2) + '\n');
		return;
	}

	const now = new Date().toISOString();
	withStateLock(conversationId, () => {
		const existing = readState(conversationId);

		if (subcommand === 'start') {
			if (existing?.status === 'paused' && !flags.reset) {
				const roundInfo = existing.pendingRoundId ? `, round ${existing.pendingRoundId}` : '';
				throw new Error(
					`Cannot start over a paused Goal for ${conversationId} ` +
						`(reason: ${existing.pauseReason || 'unspecified'}${roundInfo}). ` +
						`Run \`resume\` to continue it, or follow successor-Goal handoff rules before passing \`--reset\`.`
				);
			}
			const defaultMax = Number.isFinite(existing?.maxContinuations) ? existing.maxContinuations : 0;
			const maxContinuations = parseNonNegativeInt(flags['max-continuations'], defaultMax);
			let triggerSkill = existing?.triggerSkill || 'finish-feature';
			if (flags.skill !== undefined) {
				const rawSkill = String(flags.skill).trim().toLowerCase();
				if (!TRIGGER_SKILLS.has(rawSkill)) {
					throw new Error(`Invalid --skill: ${flags.skill} (expected finish-feature or shape-and-ship)`);
				}
				triggerSkill = rawSkill;
			}
			if (existing?.status === 'active' && !flags.reset) {
				const createdAtEpoch = Number.isInteger(existing.createdAtEpoch)
					? existing.createdAtEpoch
					: nextCreatedEpoch(existing);
				const updated = {
					...existing,
					createdAtEpoch,
					triggerSkill,
					...(existing.closurePolicy ? {} : { closurePolicy: 'reconciled' }),
					...(flags.objective ? { objective: flags.objective.trim() } : {}),
					...(flags['max-continuations'] !== undefined ? { maxContinuations } : {}),
					updatedAt: now
				};
				writeState(conversationId, updated);
				process.stdout.write(JSON.stringify(updated, null, 2) + '\n');
				return;
			}

			const createdAtEpoch = nextCreatedEpoch(existing);
			const fresh = {
				status: 'active',
				conversationId,
				createdAtEpoch,
				...(Number.isInteger(existing?.createdAtEpoch)
					? { previousCreatedAtEpoch: existing.createdAtEpoch }
					: {}),
				triggerSkill,
				closurePolicy: 'reconciled',
				objective: (flags.objective || `Current conversation ${triggerSkill} objective`).trim(),
				startedAt: now,
				updatedAt: now,
				continuations: 0,
				maxContinuations,
				fastStallStreak: 0,
				needsRecoveryInject: false,
				openItems: [],
				consumedRoundIds: []
			};
			writeState(conversationId, fresh);
			pruneOldStates();
			process.stdout.write(JSON.stringify(fresh, null, 2) + '\n');
			return;
		}

		if (!existing) {
			throw new Error(`No finish-feature goal state found for conversation ${conversationId}`);
		}

		if (subcommand === 'checkpoint') {
			const updated = { ...existing };
			if (flags.objective !== undefined) {
				updated.objective = flags.objective.trim() || existing.objective;
			}
			setOrClearStringField(updated, 'worktree', flags.worktree);
			setOrClearStringField(updated, 'startingCheckout', flags['starting-checkout']);
			setOrClearStringField(updated, 'targetRef', flags['target-ref']);
			setOrClearStringField(updated, 'planPath', flags.plan);
			setOrClearStringField(updated, 'notePath', flags.note);
			setOrClearStringField(updated, 'handoff', flags.handoff);
			if (flags['head-sha'] !== undefined) {
				const trimmedSha = String(flags['head-sha']).trim();
				if (trimmedSha && !/^[0-9a-f]{7,64}$/i.test(trimmedSha)) {
					throw new Error(`Invalid --head-sha: expected 7-64 hex chars, got: ${flags['head-sha']}`);
				}
				setOrClearStringField(updated, 'worktreeHeadSha', trimmedSha);
			} else {
				if (flags.worktree !== undefined && updated.worktree !== existing.worktree) {
					delete updated.worktreeHeadSha;
				}
				if (updated.worktree && fs.existsSync(updated.worktree)) {
					const shaRes = runGitCleanEnv(updated.worktree, ['rev-parse', 'HEAD']);
					if (shaRes.ok && shaRes.stdout.trim()) {
						updated.worktreeHeadSha = shaRes.stdout.trim();
					} else {
						delete updated.worktreeHeadSha;
					}
				}
			}

			const checkpointFields = [
				'objective',
				'worktree',
				'startingCheckout',
				'targetRef',
				'planPath',
				'notePath',
				'handoff',
				'worktreeHeadSha'
			];
			const changed = checkpointFields.some(k => (existing[k] ?? null) !== (updated[k] ?? null));
			updated.updatedAt = now;
			if (changed) {
				updated.lastCheckpointAt = now;
				updated.fastStallStreak = 0;
			}

			writeState(conversationId, updated);
			process.stdout.write(JSON.stringify(updated, null, 2) + '\n');
			return;
		}

		if (subcommand === 'open-item') {
			const { openItems, changed } = upsertOpenItem(existing, {
				id: flags.id,
				status: flags.status,
				title: flags.title,
				reason: flags.reason,
				now
			});
			const updated = {
				...existing,
				openItems,
				updatedAt: now
			};
			if (changed) {
				updated.lastCheckpointAt = now;
				updated.fastStallStreak = 0;
			}
			writeState(conversationId, updated);
			process.stdout.write(JSON.stringify(updated, null, 2) + '\n');
			return;
		}

		if (subcommand === 'complete') {
			const reconciledEmpty =
				flags['reconciled-empty'] !== undefined
					? String(flags['reconciled-empty']).trim()
					: typeof existing.reconciledEmpty === 'string'
						? existing.reconciledEmpty.trim()
						: '';
			const gates = checkCompletionGates(existing, {
				allowUnpushed: Boolean(flags['allow-unpushed']),
				allowNonAncestor: Boolean(flags['allow-non-ancestor']),
				reconciledEmpty
			});
			if (!gates.ok) {
				const payload = {
					ok: false,
					status: existing.status,
					blockers: gates.blockers,
					warnings: gates.warnings
				};
				process.stdout.write(JSON.stringify(payload, null, 2) + '\n');
				process.stderr.write(`Cannot complete finish-feature loop:\n- ${gates.blockers.join('\n- ')}\n`);
				process.exitCode = 1;
				return;
			}

			const updated = {
				...existing,
				status: 'completed',
				completedAt: now,
				updatedAt: now,
				summary: (flags.summary || existing.summary || '').trim(),
				...(reconciledEmpty ? { reconciledEmpty } : {}),
				needsRecoveryInject: false
			};
			clearPauseFields(updated);
			delete updated.pendingStallNotice;
			writeState(conversationId, updated);
			const output = gates.warnings.length > 0 ? { ...updated, warnings: gates.warnings } : updated;
			process.stdout.write(JSON.stringify(output, null, 2) + '\n');
			return;
		}

		if (subcommand === 'pause') {
			const kind = flags.kind !== undefined ? String(flags.kind).trim().toLowerCase() : 'manual';
			if (!PAUSE_KINDS.has(kind)) {
				throw new Error(`Invalid pause --kind: ${flags.kind} (expected question-cards or manual)`);
			}
			let pendingRoundId = '';
			if (flags.round !== undefined) {
				pendingRoundId = String(flags.round).trim().toLowerCase();
				if (!ROUND_ID_RE.test(pendingRoundId)) {
					throw new Error(
						`Invalid pause --round: ${flags.round} (expected lowercase alphanumeric start, then [a-z0-9_-], max 64 chars)`
					);
				}
			}
			if (kind === 'question-cards' && !pendingRoundId) {
				throw new Error(
					'pause --kind question-cards requires --round <roundId> so auto-resume binds to the exact Question Cards round'
				);
			}
			const consumed = Array.isArray(existing.consumedRoundIds) ? existing.consumedRoundIds : [];
			if (pendingRoundId && consumed.includes(pendingRoundId)) {
				throw new Error(
					`Round ${pendingRoundId} was already consumed; mint a fresh roundId for a new pause or partial follow-up.`
				);
			}
			const updated = {
				...existing,
				status: 'paused',
				pauseKind: kind,
				pauseReason: (flags.reason || 'Paused for user decision').trim(),
				updatedAt: now
			};
			if (pendingRoundId) updated.pendingRoundId = pendingRoundId;
			else delete updated.pendingRoundId;
			delete updated.pendingStallNotice;
			writeState(conversationId, updated);
			process.stdout.write(JSON.stringify(updated, null, 2) + '\n');
			return;
		}

		if (subcommand === 'resume') {
			const updated = {
				...existing,
				status: 'active',
				fastStallStreak: 0,
				updatedAt: now
			};
			clearPauseFields(updated);
			delete updated.pendingStallNotice;
			writeState(conversationId, updated);
			process.stdout.write(JSON.stringify(updated, null, 2) + '\n');
			return;
		}

		if (subcommand === 'cancel') {
			const updated = {
				...existing,
				status: 'cancelled',
				cancelledAt: now,
				updatedAt: now,
				needsRecoveryInject: false
			};
			clearPauseFields(updated);
			delete updated.pendingStallNotice;
			writeState(conversationId, updated);
			process.stdout.write(JSON.stringify(updated, null, 2) + '\n');
			return;
		}

		throw new Error(`Unknown subcommand: ${subcommand}`);
	});
}

try {
	main();
} catch (err) {
	process.stderr.write(`${err instanceof Error ? err.message : String(err)}\n`);
	process.exit(1);
}
