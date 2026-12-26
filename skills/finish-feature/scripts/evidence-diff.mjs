#!/usr/bin/env node
// Fail-closed, read-only Git comparison between a previously tested revision and a candidate revision.
// Usage:
//   node evidence-diff.mjs --repo <path> --tested <rev> [--candidate <ref>] [--base <ref>] [--old-base <ref>] [--new-base <ref>] [--json]

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const MAX_LIST = 25;

const SHARED_INPUT_PATTERNS = [
	/(?:^|\/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|go\.sum)$/,
	/(?:^|\/)(?:package\.json|pyproject\.toml|tsconfig(?:\.[^/]+)?\.json|sfdx-project\.json)$/,
	/^\.github\//,
	/(?:^|\/)(?:Makefile|Dockerfile(?:\.[^/]+)?)$/,
	/\.config\.[^/]+$/,
	/(?:^|\/)(?:AGENTS\.md|CLAUDE\.md)$/,
	/(?:Prompt|Template|Schema|Instructions)/,
];

function parseArgs(argv) {
	const opts = {
		repo: '',
		tested: '',
		candidate: '',
		candidateExplicit: false,
		base: 'origin/main',
		oldBase: '',
		newBase: '',
		asJson: false,
	};
	for (let i = 0; i < argv.length; i++) {
		const a = argv[i];
		if (a === '--json') {
			opts.asJson = true;
		} else if (
			a === '--repo' ||
			a === '--tested' ||
			a === '--candidate' ||
			a === '--base' ||
			a === '--old-base' ||
			a === '--new-base'
		) {
			const val = argv[i + 1];
			if (!val || val.startsWith('-')) {
				throw new Error(`Missing or invalid value for ${a}`);
			}
			if (a === '--repo') opts.repo = val;
			else if (a === '--tested') opts.tested = val;
			else if (a === '--candidate') {
				opts.candidate = val;
				opts.candidateExplicit = true;
			} else if (a === '--base') opts.base = val;
			else if (a === '--old-base') opts.oldBase = val;
			else if (a === '--new-base') opts.newBase = val;
			i++;
		} else {
			throw new Error(`Unknown argument: ${a}`);
		}
	}
	if (!opts.repo || !opts.tested) {
		throw new Error('Usage: evidence-diff.mjs --repo <path> --tested <rev> [--candidate <ref>] [--base <ref>] [--old-base <ref>] [--new-base <ref>] [--json]');
	}
	return opts;
}

function makeGitEnv() {
	const env = { ...process.env };
	delete env.GIT_DIR;
	delete env.GIT_WORK_TREE;
	delete env.GIT_COMMON_DIR;
	delete env.GIT_INDEX_FILE;
	env.GIT_OPTIONAL_LOCKS = '0';
	return env;
}

const gitEnv = makeGitEnv();

function git(repo, args, { allowFail = false } = {}) {
	try {
		const stdout = execFileSync('git', ['-C', repo, ...args], {
			env: gitEnv,
			encoding: 'utf8',
			stdio: ['ignore', 'pipe', 'pipe'],
			maxBuffer: 64 * 1024 * 1024,
		});
		return { ok: true, stdout };
	} catch (err) {
		if (allowFail) {
			return {
				ok: false,
				stdout: typeof err?.stdout === 'string' ? err.stdout : '',
				stderr: typeof err?.stderr === 'string' ? err.stderr : '',
			};
		}
		throw err;
	}
}

function resolveObj(repo, ref, suffix) {
	const res = git(repo, ['rev-parse', '--verify', '--quiet', '--end-of-options', `${ref}${suffix}`], { allowFail: true });
	const sha = res.stdout.trim();
	return res.ok && /^[0-9a-f]{40,64}$/i.test(sha) ? sha : '';
}

function mergeBases(repo, a, b) {
	const res = git(repo, ['merge-base', '--all', '--end-of-options', a, b], { allowFail: true });
	if (!res.ok) return [];
	return res.stdout.split('\n').map((s) => s.trim()).filter((s) => /^[0-9a-f]{40,64}$/i.test(s));
}

function isAncestor(repo, anc, desc) {
	return git(repo, ['merge-base', '--is-ancestor', '--end-of-options', anc, desc], { allowFail: true }).ok;
}

function parseDirtyFiles(porcelainZ) {
	const tokens = porcelainZ.split('\0');
	const files = [];
	for (let i = 0; i < tokens.length; i++) {
		const entry = tokens[i];
		if (!entry) continue;
		const status = entry.slice(0, 2);
		const filePath = entry.slice(3);
		files.push(filePath);
		// Rename/copy entries carry an extra NUL-terminated source path.
		if (status.includes('R') || status.includes('C')) i++;
	}
	return files;
}

function parseRawDiffZ(rawZ) {
	const map = new Map();
	const tokens = rawZ.split('\0');
	for (let i = 0; i < tokens.length; i++) {
		const meta = tokens[i];
		if (!meta) continue;
		// Format: ":<srcMode> <dstMode> <srcSha> <dstSha> <status>"
		const filePath = tokens[++i];
		if (filePath === undefined) break;
		const parts = meta.replace(/^:/, '').split(/\s+/);
		const dstMode = parts[1] || '';
		const dstSha = parts[3] || '';
		const status = parts[4] || '';
		map.set(filePath, { status, mode: dstMode, dstSha });
	}
	return map;
}

function parseNameOnlyZ(textZ) {
	return textZ.split('\0').filter(Boolean);
}

function isSharedInputRisk(filePath) {
	return SHARED_INPUT_PATTERNS.some((re) => re.test(filePath));
}

function cap(list) {
	return list.slice(0, MAX_LIST);
}

function emit(payload, asJson) {
	if (asJson) {
		process.stdout.write(`${JSON.stringify(payload)}\n`);
		return;
	}
	const eq = payload.provesEquivalence ? 'provesEquivalence=true' : 'provesEquivalence=false';
	const extra = payload.reason ? ` (${payload.reason})` : '';
	process.stdout.write(`${payload.verdict}${extra} [${eq}]\n`);
	process.stdout.write(`${JSON.stringify(payload)}\n`);
}

function evaluate(opts) {
	const repoPath = path.resolve(opts.repo);
	if (!fs.existsSync(repoPath)) {
		throw new Error(`Repository path does not exist: ${repoPath}`);
	}
	const inside = git(repoPath, ['rev-parse', '--show-toplevel'], { allowFail: true });
	if (!inside.ok) {
		throw new Error(`Not a git repository: ${repoPath}`);
	}

	const candidateRef = opts.candidateExplicit ? opts.candidate : 'HEAD';
	const testedSha = resolveObj(repoPath, opts.tested, '^{commit}');
	const testedTree = testedSha ? resolveObj(repoPath, testedSha, '^{tree}') : '';
	const candidateSha = resolveObj(repoPath, candidateRef, '^{commit}');
	const candidateTree = candidateSha ? resolveObj(repoPath, candidateSha, '^{tree}') : '';

	if (!testedSha || !testedTree || !candidateSha || !candidateTree) {
		return {
			verdict: 'UNKNOWN_REV',
			reason: 'unresolved_ref',
			provesEquivalence: false,
			tested: opts.tested,
			candidate: candidateRef,
			testedSha: testedSha || null,
			candidateSha: candidateSha || null,
		};
	}

	// Dirty worktree check whenever --candidate refers to the checked-out worktree state.
	const isBare = git(repoPath, ['rev-parse', '--is-bare-repository'], { allowFail: true }).stdout.trim() === 'true';
	if (!isBare) {
		const repoHeadSha = resolveObj(repoPath, 'HEAD', '^{commit}');
		const repoBranch = git(repoPath, ['symbolic-ref', '--quiet', '--short', 'HEAD'], { allowFail: true }).stdout.trim();
		const refersToWorktree =
			!opts.candidateExplicit ||
			candidateRef === 'HEAD' ||
			candidateRef === '@' ||
			(repoBranch && candidateRef === repoBranch) ||
			(repoHeadSha && candidateSha === repoHeadSha);

		if (refersToWorktree) {
			const statusRes = git(repoPath, ['status', '--porcelain=v1', '-z', '-uall', '--ignore-submodules=none'], { allowFail: true });
			if (!statusRes.ok) {
				return {
					verdict: 'UNKNOWN_REV',
					reason: 'status_failed',
					provesEquivalence: false,
					testedSha,
					candidateSha,
				};
			}
			const dirty = parseDirtyFiles(statusRes.stdout);
			if (dirty.length > 0) {
				return {
					verdict: 'DIRTY_WORKTREE',
					provesEquivalence: false,
					testedSha,
					candidateSha,
					testedTree,
					candidateTree,
					dirtyFiles: cap(dirty),
					totalDirtyFiles: dirty.length,
					note: 'Working tree has uncommitted changes; candidate commit proof does not cover dirty edits.',
				};
			}
		}
	}

	if (testedSha === candidateSha) {
		return {
			verdict: 'SAME_COMMIT',
			provesEquivalence: true,
			testedSha,
			candidateSha,
			testedTree,
			candidateTree,
		};
	}

	if (testedTree === candidateTree) {
		return {
			verdict: 'IDENTICAL_TREE',
			provesEquivalence: true,
			testedSha,
			candidateSha,
			testedTree,
			candidateTree,
			note: 'Different commit SHAs with byte-identical tree contents.',
		};
	}

	// Base resolution (fail closed on missing, ambiguous, post-land collapsed, or rewritten bases).
	let newBaseSha = '';
	let baseSha = '';
	if (opts.newBase) {
		newBaseSha = resolveObj(repoPath, opts.newBase, '^{commit}');
		if (!newBaseSha) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'unresolved_new_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				newBase: opts.newBase,
			};
		}
	} else {
		baseSha = resolveObj(repoPath, opts.base, '^{commit}');
		if (!baseSha) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'unresolved_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				base: opts.base,
			};
		}
		const candBases = mergeBases(repoPath, candidateSha, baseSha);
		if (candBases.length === 0) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'no_merge_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				base: opts.base,
			};
		}
		if (candBases.length > 1) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'ambiguous_merge_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				base: opts.base,
			};
		}
		newBaseSha = candBases[0];
	}

	let oldBaseSha = '';
	if (opts.oldBase) {
		oldBaseSha = resolveObj(repoPath, opts.oldBase, '^{commit}');
		if (!oldBaseSha) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'unresolved_old_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				oldBase: opts.oldBase,
			};
		}
	} else {
		const targetForOld = opts.newBase ? newBaseSha : baseSha;
		const testedBases = mergeBases(repoPath, testedSha, targetForOld);
		if (testedBases.length === 0) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'no_merge_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				base: opts.newBase || opts.base,
			};
		}
		if (testedBases.length > 1) {
			return {
				verdict: 'UNKNOWN_REV',
				reason: 'ambiguous_merge_base',
				provesEquivalence: false,
				testedSha,
				candidateSha,
				base: opts.newBase || opts.base,
			};
		}
		oldBaseSha = testedBases[0];
	}

	// Post-land collapse guard: if base already contains tested or candidate (including ancestor
	// containment when a follow-up commit sits on top of a landed commit), fail closed.
	if (
		oldBaseSha === testedSha ||
		newBaseSha === candidateSha ||
		isAncestor(repoPath, testedSha, newBaseSha) ||
		isAncestor(repoPath, candidateSha, oldBaseSha)
	) {
		return {
			verdict: 'UNKNOWN_REV',
			reason: 'base_contains_revision',
			provesEquivalence: false,
			testedSha,
			candidateSha,
			oldBaseSha,
			newBaseSha,
			note: 'Base ref already contains tested or candidate revision; pass the pre-land base commits or check the unmerged candidate.',
		};
	}

	if (!isAncestor(repoPath, oldBaseSha, testedSha) || !isAncestor(repoPath, newBaseSha, candidateSha)) {
		return {
			verdict: 'UNKNOWN_REV',
			reason: 'base_not_ancestor_of_revision',
			provesEquivalence: false,
			testedSha,
			candidateSha,
			oldBaseSha,
			newBaseSha,
			note: 'Supplied base is not an ancestor of its corresponding revision (tested or candidate).',
		};
	}

	if (!isAncestor(repoPath, oldBaseSha, newBaseSha)) {
		return {
			verdict: 'UNKNOWN_REV',
			reason: 'base_not_ancestor',
			provesEquivalence: false,
			testedSha,
			candidateSha,
			oldBaseSha,
			newBaseSha,
			note: 'Old base is not an ancestor of new base (base may have been rewritten or force-pushed).',
		};
	}

	const testedDiffRes = git(repoPath, ['diff', '--raw', '--no-renames', '--no-abbrev', '-z', oldBaseSha, testedSha], { allowFail: true });
	const candDiffRes = git(repoPath, ['diff', '--raw', '--no-renames', '--no-abbrev', '-z', newBaseSha, candidateSha], { allowFail: true });
	const interveningNamesRes = git(repoPath, ['diff', '--name-only', '--no-renames', '-z', oldBaseSha, newBaseSha], { allowFail: true });
	const countRes = git(repoPath, ['rev-list', '--count', `${oldBaseSha}..${newBaseSha}`], { allowFail: true });

	if (!testedDiffRes.ok || !candDiffRes.ok || !interveningNamesRes.ok || !countRes.ok) {
		return {
			verdict: 'UNKNOWN_REV',
			reason: 'diff_failed',
			provesEquivalence: false,
			testedSha,
			candidateSha,
			oldBaseSha,
			newBaseSha,
		};
	}

	const testedMap = parseRawDiffZ(testedDiffRes.stdout);
	const candMap = parseRawDiffZ(candDiffRes.stdout);
	const interveningFiles = parseNameOnlyZ(interveningNamesRes.stdout).sort();
	const interveningCommits = Number.parseInt(countRes.stdout.trim(), 10) || 0;

	const featurePaths = new Set([...testedMap.keys(), ...candMap.keys()]);
	const featureDeltaFiles = [];
	for (const p of [...featurePaths].sort()) {
		const a = testedMap.get(p);
		const b = candMap.get(p);
		if (!a || !b || a.status !== b.status || a.mode !== b.mode || a.dstSha !== b.dstSha) {
			featureDeltaFiles.push(p);
		}
	}

	const overlapFiles = interveningFiles.filter((p) => featurePaths.has(p));
	const sharedInputRiskFiles = interveningFiles.filter(isSharedInputRisk);

	if (featureDeltaFiles.length === 0 && overlapFiles.length === 0 && interveningCommits > 0) {
		return {
			verdict: 'MAIN_MOVED_FEATURE_UNCHANGED',
			provesEquivalence: false,
			testedSha,
			candidateSha,
			testedTree,
			candidateTree,
			oldBaseSha,
			newBaseSha,
			interveningCommits,
			interveningFiles: cap(interveningFiles),
			totalInterveningFiles: interveningFiles.length,
			sharedInputRiskFiles: cap(sharedInputRiskFiles),
			totalSharedInputRiskFiles: sharedInputRiskFiles.length,
			featureDeltaFiles: [],
			overlapFiles: [],
			note: 'Feature diff unchanged, but intervening base commits may affect shared runtime/build/query/test inputs; reassess per iteration.md and run mandatory candidate gates.',
		};
	}

	return {
		verdict: 'FEATURE_CHANGED',
		provesEquivalence: false,
		testedSha,
		candidateSha,
		testedTree,
		candidateTree,
		oldBaseSha,
		newBaseSha,
		interveningCommits,
		interveningFiles: cap(interveningFiles),
		totalInterveningFiles: interveningFiles.length,
		sharedInputRiskFiles: cap(sharedInputRiskFiles),
		totalSharedInputRiskFiles: sharedInputRiskFiles.length,
		featureDeltaFiles: cap(featureDeltaFiles),
		totalFeatureDeltaFiles: featureDeltaFiles.length,
		overlapFiles: cap(overlapFiles),
		totalOverlapFiles: overlapFiles.length,
	};
}

try {
	const opts = parseArgs(process.argv.slice(2));
	const result = evaluate(opts);
	emit(result, opts.asJson);
} catch (err) {
	const msg = err instanceof Error ? err.message : String(err);
	process.stderr.write(`${msg}\n`);
	process.exit(2);
}
