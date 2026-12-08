# Rules for every code worker of the sail-fixes round (2026-12-07)

You are one of several workers fixing review findings in the repository `whichguy/skill-craft`. Each worker has
its own git worktree and its own list of files. The main session reviews your report, writes the journal and the
commit message, and has the commit made by another worker.

## Where you work

- Edit only inside YOUR worktree (its path is in your brief) and only the files your brief lists, plus tests in
  the test file your brief names. If a fix needs a file that is not on your list, do not edit it: say so in
  your report with the exact change you would make.
- Read anything you like, anywhere in the repository and in the saved runs your brief names.
- The review record is in another worktree, read-only for you:
  `/Users/dadleet/src/skill-craft/.claude/worktrees/sail-fixes-40e954/docs/sail-shiploop-journal.md` and
  `/Users/dadleet/src/skill-craft/.claude/worktrees/sail-fixes-40e954/docs/sail-shiploop-evidence/`.
- Scratch files (probes, logs) go under
  `/private/tmp/claude-501/s/574173668006/scratchpad/sf-40e954/<your stream name>/`. Create that folder. Never
  write a scratch file inside a worktree.

## Git

- Do NOT commit, stage, stash, reset, clean, push, or switch branches. Leave your changes as plain modified and
  new files in your worktree. Reading git (`log`, `show`, `diff`, `blame`, `status`) is fine.
- Always `git -C <path> ...`. Never `cd` into a repository to run git.
- Before you change a function, read the full messages of the commits that last changed it
  (`git -C <worktree> log -L :<function>:<file>` or `git log -S'<symbol>' --format='%H%n%B' -- <file>`), and
  keep earlier decisions unless your evidence says otherwise. Name any such commit by its FULL hash in your
  report, copied from git output, never typed from memory.

## How to fix

- Order for each item: write a test that fails on the unchanged code for the reason the finding gives, run it
  and keep the failing output; make the smallest change that fixes it; run the test again; then run the whole
  test file(s) your brief names. A fix with no test that failed first is not done; say so if you could not
  write one, and why.
- Where your brief names saved runs or an evidence script, run the fixed code on them too and report the
  numbers. Saved runs are read-only: copy a file out before a script that might write next to it.
- Keep it simple. No compatibility shims, fallbacks, aliases or migration code for older versions. No new size
  or count limits on text; if something must be bounded, say what was left out and where the whole of it is.
- Engine and harness comments name no E2E case and no run. Plain words in comments and messages.
- Do not weaken or delete an existing test to make it pass. If an existing test encodes the behaviour your item
  changes, change that test and name it in your report with the behaviour it gave up.
- Tests run with `python3 -B <test file>` from the worktree root (see `test/suite_catalog.py`). On this Mac
  the harness needs Python 3.13 or later; check `python3 --version` first. Some test files need a git
  repository around them (a worktree is one).
- When the code is complete, lint the files you changed with the repository's own lint step (look in
  `.github/workflows/` and `test/run-all.sh` for it) and at least `python3 -m py_compile` on each.
- A new test file must be registered in `test/suite_catalog.py`; prefer adding tests to the file your brief
  names.

## Safety

- Stop only processes you started, by pid. Never `pkill -f`, never `killall`.
- Never `rm -rf` a path held in a variable; remove scratch files by literal path.
- zsh: `for x in $LIST` does not split; write `${VAR}` with braces before a colon or slash; quote heredocs
  (`<<'EOF'`).
- Never copy environment variables, tokens, e-mail addresses or another process's command line into a file or
  into your report.
- Start no model session, no E2E run and no voyage. Use fakes and saved records only.
- Send nothing to any outside service except read-only `gh` calls on this repository's own CI when your brief
  asks for them.

## Your report (plain text, short)

1. Per item: done / not done; the files and functions changed; the test added (name) and its failing output
   line before the fix; the result after.
2. The test files you ran, each with its final summary line copied from the output (counts).
3. Lint result.
4. Numbers from saved runs or evidence scripts, where your brief asks.
5. Anything you decided that the brief did not settle, with the reason; anything surprising; anything the
   brief got wrong.
6. Changes you did not make because they are outside your files.
7. `git -C <your worktree> status --short` output.

Do not write the journal, a change note outside your brief, or a commit message.
