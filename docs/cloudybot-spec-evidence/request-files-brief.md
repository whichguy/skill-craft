# Brief: keep the CloudyBot and BreezyBot requests in their own files

You are an implementation worker. Read this whole brief before starting. Work only in the worktree you create (step 0).
Commit nothing, push nothing, and do not touch the main checkout's files.

## Why

`test/shiploop_e2e/cases.json` holds each E2E case's request as one JSON string on one line. The `cloudybot` request is
128,339 characters and `breezybot` is 64,625. Two authors edit them several times an hour. Git cannot merge two edits
to one line, so every concurrent edit has had to be carried over by a script. The owner approved moving both requests
into their own markdown files so Git can merge edits line by line.

The request text itself must not change by one byte. This is a move plus the small harness change that reads the file.

## What exists today (read these before changing anything)

- `test/shiploop_e2e/boundary.py`: `source_file`, `prompt_file`, `load_case_prompt`, `fingerprint`, and the
  qualification snapshot function that lists `cases.json`, `suites.json` and each case's `prompt_file` for hashing.
- `test/shiploop_e2e/run.py`: `CASES`, `catalog()`, `load_case`, `case_opening`, `with_prefix`, `run_prefix`, and about
  eight other places that do `json.loads(CASES.read_text())`.
- `test/shiploop_e2e/iterate.py` and `test/shiploop_e2e/scorecard.py` also read the catalog directly. Search every
  module in `test/shiploop_e2e/` for other reads of `cases.json` (not `step_cases.json`, which is a different catalog
  and stays as it is).
- The existing catalog key `prompt_file` (with `prompt_sha256`) is a different feature, added by commit `ed1b57ab4`:
  a pinned literal opening whose first line must be the host's own invocation, refused with `--seed-at` and
  `--planning-review none`. No case uses it today. **Leave it exactly as it is.** It does not fit this move: its hash
  lives in `cases.json` (a line both authors would change on every edit), and it bypasses `host.invoke`.
- Tests that use the catalog through `run.catalog()` / `run.load_case` (for example
  `test/shiploop-e2e-cloudybot.test.py`, which covers both cases) and tests that read `cases.json` directly with
  `json.loads`. Many tests patch `run.CASES` to a temporary catalog in a temporary folder.
- `test/shiploop_e2e/SPEC.md` (the harness's specification; see its definition of **Case** and the clause that says
  the fingerprint's `case` part is the case's entry in `cases.json`) and `test/shiploop_e2e/README.md`.

Before editing, read the full commit message of `ed1b57ab4` (`git log -1 --format=%B ed1b57ab4`) and the recent
messages touching `test/shiploop_e2e/boundary.py` and the catalog readers, so that earlier decisions are kept.

## Step 0: worktree

```
RAND=$(openssl rand -hex 3)
git -C /Users/dadleet/src/skill-craft worktree add ".claude/worktrees/request-files-${RAND}" -b "request-files-${RAND}" main
```

Base it on local `main` (it is ahead of `origin/main`; the requests exist only there). Record the base commit's full
hash from `git rev-parse` and report it. Use `git -C <worktree>` with explicit paths for every git command. Never
`git add -A`. Do not stage or commit anything.

Scratch folder for your scripts and logs: `/private/tmp/claude-501/s/945974794774/scratchpad/request-files/`.

## The contract to build

1. **New catalog key `request_file`** (a string): a path relative to the catalog file's own folder, naming a UTF-8
   text file. The case's request is that file's text exactly: the bytes decoded as UTF-8, nothing stripped, no newline
   translation.
2. **One reader** in `boundary.py` (name it to fit the module; say `read_catalog(path)`): parses the catalog at `path`,
   and for every case entry that has `request_file`:
   - refuses (a `ValueError` that names the case) when the entry also has `prompt`, `prompt_file` or `prompt_sha256`;
   - resolves the path with `source_file(path.parent, value)`, so the same containment rules apply (relative, inside
     the folder, a real file);
   - reads the bytes, decodes strictly as UTF-8, and refuses text that is empty or whitespace only or holds a NUL
     (the same rule `load_case_prompt` applies to a pinned prompt);
   - sets `entry["prompt"]` to the text and keeps `request_file` in the entry.
   Entries without `request_file` are returned unchanged.
3. **Every read of the case catalog in the harness modules goes through that reader.** After this change no module in
   `test/shiploop_e2e/` parses `cases.json` by itself. A consumer then sees `prompt` on every case as before, so
   `load_case`, `with_prefix` (which renames the prefix inside the prompt), seeding, grading and the fingerprint keep
   working without knowing where the text came from. Resolve paths against the folder of the catalog actually read,
   so tests that patch `run.CASES` to a temporary catalog keep working.
4. **A refused request file stops a run before any setup**, with a message that names the case and the file, in the
   same style `load_case` uses for a refused prompt (`SystemExit`, no traceback). Look at how each entry point
   surfaces a broken catalog today and stay consistent; do not add new behaviour for catalogs that have no
   `request_file`.
5. **The qualification snapshot** hashes each named case's request file, the way it does a `prompt_file`.
6. **The fingerprint's `case` part** must change when a request file's text changes. With every read going through
   the reader the entry already carries the text; prove it with a test instead of adding a second code path.

Keep it small. No fallbacks, aliases, caches or migration shims: one supported way to read the catalog. No size or
count limit on a request file.

## The move

Write a rerunnable script in your scratch folder, `move_requests.py`, run as
`python3 -B move_requests.py --cases <path to cases.json> --case cloudybot --case breezybot`. For each named case it:

- takes the case's inline `prompt` string and writes its UTF-8 bytes, unchanged, to `requests/<case>.md` beside the
  catalog (write bytes; no added or removed final newline: today `breezybot` ends with a newline and `cloudybot`
  does not, and both must stay as they are);
- replaces, in the catalog's text, exactly the one line that holds that case's `"prompt": ...` with
  `"request_file": "requests/<case>.md",` at the same indentation and with the same trailing comma or lack of one.
  Every other byte of `cases.json` stays as it was;
- then checks, and exits non-zero with the reason if any check fails: the new catalog parses; every other case's
  entry equals its old entry; the moved case's entry equals the old one with `prompt` swapped for `request_file`; the
  reader returns a `prompt` for the moved case that equals the old string exactly (compare the strings and their
  UTF-8 bytes); the catalog's diff is one changed line per moved case.

It must be safe to run again on a newer `cases.json` that still has the inline prompts (I will rerun it on the latest
`main` right before the merge, because the other author keeps committing to those two lines). A case that already
has `request_file` and no `prompt` is reported as already moved and left alone.

Do not edit the request text. Do not reflow, trim or normalise it.

## Tests

Put new tests in the existing suite that fits (the catalog and prompt-file tests are in
`test/shiploop-e2e-qualification.test.py`; the two cases' own pins are in `test/shiploop-e2e-cloudybot.test.py`).
Follow the files' existing style.

- Reader: a `request_file` becomes `prompt` byte for byte (cover a text with no final newline, one with a final
  newline, and non-ASCII characters). Refusals: `request_file` together with `prompt`; together with `prompt_file`;
  a missing file; a path that escapes the folder; an absolute path; invalid UTF-8; an empty file; a NUL.
- A run entry point given a catalog with a refused request file exits with the message and does no setup (use the
  cheapest existing pattern in the suite for "refused before setup").
- Fingerprint: editing the request file changes the `case` digest of a catalog read through the reader.
- The real catalog: `cloudybot` and `breezybot` name `requests/cloudybot.md` and `requests/breezybot.md` and carry no
  inline `prompt` in the JSON file; and every file in `test/shiploop_e2e/requests/` is named by exactly one case.
  Say why in the test's comment: a tool that writes a request back into `cases.json` would leave the file stale and
  unread.
- Any existing test that reads the two cases' `prompt` straight from the JSON must read through the reader or
  `run.catalog()` instead. Find them by running the suites, not by guessing.

## Documents

- `test/shiploop_e2e/SPEC.md`: say, where a **Case** is defined and where the fingerprint's `case` part is described,
  that a case's request is either inline or in a file named by `request_file`, that the catalog as read carries it as
  the case's prompt, and that the `case` part covers its text. Plain words; cite symbols, never line numbers.
- `test/shiploop_e2e/README.md`: a short paragraph on where a request lives and how to edit one (edit the markdown
  file; `cases.json` only names it), and how `request_file` differs from the pinned `prompt_file`.
- Do not edit `docs/cloudybot-spec-journal.md` or anything under `docs/`; I write the record.

## Suite selection

A changed `test/shiploop_e2e/requests/<case>.md` must make the quick tier run at least the suite that pins that
request (`shiploop-e2e-cloudybot`). Check what `test/suite_catalog.py` selects for that path (the way
`bash test/run-all.sh --group quick --changed-from <base>` does). If it already selects the E2E family through the
folder prefix, as it does for `cases.json`, change nothing and report what it selects. If it selects nothing, add the
mapping the way the catalog does it for `cases.json` and keep `test/test-groups.test.py` green.

## Do not

- Do not commit, stage, push, or change `main`'s checkout. Do not touch `plugins/`, any marketplace catalog,
  `CHANGELOG.md`, `gemini-extension.json` or any `version` field (release output). No change note is needed (no skill
  source changes).
- Do not change `prompt_file` behaviour, `step_cases.json`, any case's checks, or any request text.
- Do not run or add Hermes suites. Do not launch any live E2E run (nothing that starts a model or touches an org).
- Do not stop any process you did not start.

## Checks to run and report

Capture each command's own exit code (not a pipe's). Write long output to a file in your scratch folder and report its
last lines. Name log files `.log.txt` (`*.log` is git-ignored here).

1. `python3 -B move_requests.py ...` on the worktree's `cases.json`: its own checks pass.
2. Byte proof, independent of the script: for both cases, the `prompt` in `git show <base>:test/shiploop_e2e/cases.json`
   equals the text of the new file (strings and bytes), and `git -C <worktree> diff --stat` for `cases.json` shows two
   changed lines.
3. `python3 -B test/shiploop-e2e-cloudybot.test.py` (about 25 s) and each suite you added tests to.
4. `python3 -B test/test-groups.test.py`.
5. Lint the changed Python files: `ruff check --select E9,F <files>`; and `git -C <worktree> diff --check`.
6. The quick tier the way CI runs it, from the worktree: `bash test/run-all.sh --group quick --changed-from <base>`.
   It may take 10 to 20 minutes; run it in the background and wait for it. Report its summary and every failing
   suite. For a failure, run the same suite on the unchanged base before calling it caused by this change, and say
   which it is.
7. A search showing no module under `test/shiploop_e2e/` still parses `cases.json` by itself.

## Report back

- The base commit (full hash), the worktree path and branch.
- Every file changed or added, one line each on what and why. The reader's name and exact contract as built.
- The catalog call sites you switched (file and function names).
- What the suite selection picks for a changed request file.
- Each check's command, exit code and result line; failures with their cause and whether they fail on the base too.
- Anything that surprised you, anything you chose between and why, and anything you left undone.
- The exact commands to redo the move on a newer `main` (reset the catalog file, fast-forward, rerun the script).

State only what you ran and saw.
