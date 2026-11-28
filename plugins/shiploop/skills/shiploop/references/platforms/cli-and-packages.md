# CLI and reusable packages development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when changing the distribution target, CLI entrypoint, or public package contract. Distinguish the package's public contract (exported symbols, module entrypoints, CLI commands/flags, exit codes, machine output schemas) from internal helpers so callers never bind to accidental implementation paths.

Design CLI streams, exit codes, and non-interactive behavior explicitly:
- **`stdout` vs. `stderr`:** write machine-readable payloads (`--json`, CSV, requested artifacts) strictly to `stdout`; route progress banners, warnings, prompts, and diagnostics to `stderr` so piped pipelines stay uncorrupted. Never let debug logs or stack traces pollute `--json` output.
- **Exit codes & failures:** return `0` only on full contract success, distinct nonzero codes on usage/validation vs. runtime/auth failures, and actionable error messages naming the flag/field and remediation.
- **Non-interactive & CI ergonomics:** support non-interactive flags (`--yes`, explicit value flags), honor `NO_COLOR` / `TERM=dumb` / non-TTY detection without hanging on interactive prompts, and resolve user config/cache/state via XDG directories or explicit CLI overrides rather than hardcoding `$HOME` paths in libraries.
- **Package distribution hygiene:** declare runtime dependencies, peer/optional extras, minimum runtime versions, and export maps (`exports` / `__all__`) explicitly; keep workspace caches, build outputs, and secret test fixtures out of published tarballs/wheels (`.npmignore` / `MANIFEST.in` / `files`).

## Testing

Use readable test reporters (`pytest -v`, `python -m unittest -v`, `node --test`, Jest `--verbose`) with isolated `HOME`, `XDG_*`, and temporary working directories per test (`os.devnull` / closed `stdin` for non-TTY tests).

In addition to unit tests of internal modules, always execute:
1. Subprocess CLI tests invoking the real binary/module entrypoint with positive, invalid-flag, missing-input, non-TTY, and `--json` stream-separation assertions (`stdout` parses cleanly as JSON while errors go to `stderr`);
2. A clean-room distribution smoke check (`npm pack` / `python -m build` installed into a fresh temporary venv/directory outside the source tree) confirming every runtime asset, data file, and entrypoint resolves from the built package without touching repo-relative paths.

## Tool state

Packaging and build tools write artifacts inside the project: `dist/`, `build/`, `*.egg-info/`, and packed `*.tgz` / `*.whl` tarballs belong in `.gitignore`; unignored, clean-room distribution tests leave tracked/untracked build files that read as product changes to ShipLoop's checks.
