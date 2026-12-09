# Script-driver probe: pre-registered operationalization (written 2026-12-08 08:01 PST, before any submission)

Written after rendering three pre-fix packets to see their Result template format (exploration only: no result
was submitted and no validator was read), and before any probe submission.

## The fill rule (from the caller's brief, unchanged)

Build the result JSON only from text the packet shows. Keys exactly as the Result template prints them. A placeholder
is filled only from what the packet says about that field (an enumeration, an example, a stated form); otherwise a
plain generic value of the template's type: text `x-<field>`, an id in its placeholder's form (`R-<n>` -> `R-1`), a
list keeps the element count the template shows (empty stays empty). Never read the validator, `shiploop_expectations.py`,
`shiploop_test_loop.py` or the tests to choose a value. Run-specific values a packet points to come from the files the
packet names, as a model would.

## How `probe.py` applies it, mechanically (sub-rules fixed here)

- T0. The template is the JSON inside the ```` ```shiploop-state ```` block after the packet's `Result template:` line.
  If it does not parse as JSON, the stage is recorded as "template not JSON" (a finding), not repaired.
- T1. Every key and every non-placeholder value (literal strings such as `"check"`, `"done"`, `"C1"`, `"TC-1"`, printed
  absolute paths, booleans, numbers, empty lists) is kept exactly as printed.
- T2. A placeholder is a string equal to `"..."` or containing a `<...>` span. The whole string value is replaced.
- T3 (id form). A placeholder whose text is an id form (`R-<n>`, `<R-<n> or AD-<n>>`, `TC-<n>`) becomes the first
  form with `<n>` = 1 (`R-1`).
- T4 (enumeration inside the placeholder). A placeholder whose own text names concrete stage names (from the
  packet's stage vocabulary: intake ... handoff) takes the first concrete stage it names
  (e.g. `<a later outer stage, or reflect-and-revise from test-spec or document>` -> `reflect-and-revise`).
- T5 (absolute path). A placeholder asking for an absolute path of a file this stage wrote: the first file in the
  packet's line `This stage keeps these up to date (create them if missing): ...`, expanded with the packet's
  `KNOWLEDGE =` / `RUN =` symbols; if the packet has no such line, the action's pass-log path the packet prints
  (`This action's pass log ...: RUN/notes/<action>.md`), which the driver creates with one generic line, as that
  packet line invites.
- T6 (repository file). A placeholder asking for a repository-relative or existing file, path or glob (not a *new*
  file): the first tracked file of the packet's `WORKTREE` (sorted `git ls-files`, excluding the knowledge home and
  dot-files). A placeholder for a *new* file gets `x-<field>` (a path that does not exist).
- T7 (everything else). `x-<key>`, where `<key>` is the nearest enclosing object key.
- T8. Every forced choice is logged with the rule (T3-T7) and the packet line number it came from.

## What the driver does besides the result file (not governed by the fill rule)

- Earlier stages: walked with the commit's own `test/shiploop-test-loop.test.py` `TestLoopTests` helpers
  (`drive_to`, `complete`), i.e. synthetic results written by test authors.
- At an inner stage under test, the stage's Until Loop is run to a satisfied end with the commit's own
  `test/shiploop_loop_support.finish_loop` (the packet tells the model to run that loop; its reports are not the
  stage result). Knowledge files are created when missing with `test/shiploop_knowledge_support.write`, as the
  helpers do. Product files the helper's test stages write (`fixed.txt`, `retained.txt`) are written the same way.
- Submission: the result is written to the inbox path the packet's `Callback` line names, and that printed callback
  command is run as a subprocess (the real CLI), environment `SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off
  SHIPLOOP_KEEPALIVE=off`, private `XDG_STATE_HOME`, `TMPDIR` under the scratchpad.
- One submission per stage per commit. A refusal is recorded; nothing is repaired. In the HEAD walk only, a refused
  stage is then advanced with the helper's own synthetic result so the walk can reach the next stage.
- Improve child stages are finished with the helper's `finish_improve` and are not measured.
