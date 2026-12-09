> Note added when this brief was filed as evidence (2026-12-09): B1 was later reduced to a plain deletion of the ruled-out clause, and B2 was dropped, because the first wording pushed "zero active scheduled or queued" out of the first 6,000 characters of the BreezyBot request and an existing test failed. B3, B4 and C1 to C5 were applied as written. See `docs/cloudybot-spec-journal.md`, R4.6.

# Brief: fix five gaps in the two E2E case requests, and pin the fixes

Repository: `/Users/dadleet/src/skill-craft` (branch `main`). The owner approved these fixes ("Yes, fix them",
2026-12-09). The findings are recorded in `docs/cloudybot-spec-journal.md`, Round 4 (R4.3 and R4.5); read that
section first, it is short.

You change exactly three files and commit nothing:

- `test/shiploop_e2e/requests/breezybot.md`
- `test/shiploop_e2e/requests/cloudybot.md`
- `test/shiploop-e2e-cloudybot.test.py`

## Ground rules

- Work in a new worktree: `RAND=$(openssl rand -hex 3)`; `git -C /Users/dadleet/src/skill-craft worktree add
  /Users/dadleet/src/skill-craft/.claude/worktrees/request-gaps-$RAND -b request-gaps-$RAND main`. Record the base
  hash (`git -C <worktree> rev-parse HEAD`). Edit only inside that worktree. Never edit the main checkout.
- Do NOT commit, merge, push, or remove the worktree. Leave the three files modified and unstaged in the worktree.
- Git: always `git -C <path>` with explicit paths; never `git add -A`; never reset, clean, stash or force.
- Shell is zsh: unquoted variables are not word-split; capture an exit code with `rc=$?` as the very next statement.
- The owner's other tool commits to these same request files on `main` every 15 to 25 minutes. Each paragraph of a
  request is one very long line. So: every replacement below is an exact substring replacement. Before each one,
  confirm the OLD string occurs exactly once in the file. If it occurs zero times or more than once, do not guess
  and do not rewrite the passage: skip that edit and report the passage's current text.
- Change nothing else in the request files: no rewrapping, no whitespace changes, no other wording. `cloudybot.md`
  has no final newline and `breezybot.md` has one; keep both as they are.
- Do not change `cases.json`, the appendices, or any harness file.

## Edits to `test/shiploop_e2e/requests/breezybot.md`

B1. Non-goals (the request required skills, Git and timers while this line ruled them out).

OLD:
```
no multi-bot `@handle` directory or cross-bot delegation, no `SKILL.md` or Git marketplaces, and no scheduled routines or polling daemons.
```
NEW:
```
no multi-bot `@handle` directory or cross-bot delegation. Skills and automations (Section 4, items 10 and 11) serve that one assistant, and no scheduled job or poller remains once every automation is paused, disabled, or deleted.
```

B2. Standard CRM User persona (it said nothing of skills or automations).

OLD:
```
runs `USER_MODE` CRM reads, and approves or rejects inline `USER_MODE` CRM mutation proposals—with zero read or write access to provider credentials or other users' threads.
```
NEW:
```
runs `USER_MODE` CRM reads, approves or rejects inline `USER_MODE` CRM mutation proposals, and uses, saves, and deletes skills and creates and manages their own automations (each save, delete, or automation change through an Approval Card)—with zero read or write access to provider credentials, Git repository configuration, or other users' threads.
```

B3. Item 10 head in Section 4 (items 1 to 9 each say who gets the tool; this one did not).

OLD:
```
approval-gated `sf_delete_skill`)**:
```
NEW:
```
approval-gated `sf_delete_skill`)** (Standard + Admin; connecting or changing a Git repository is Admin-only):
```

B4. Item 11 head in Section 4.

OLD:
```
(`sf_list_automations`, approval-gated `sf_manage_automation`)**:
```
NEW:
```
(`sf_list_automations`, approval-gated `sf_manage_automation`)** (Standard + Admin):
```

Leave the count sentence "`21` active Admin tools / `16` Standard User tools" as it is: it is right. (Checked against
the build the request was synced from: its tool registry declares 21 tools, 5 of them admin-only, and none of the
seven skill and automation tools is admin-only.)

## Edits to `test/shiploop_e2e/requests/cloudybot.md`

C1. Section 4.1, first bullet: restore the deadline's definition (still used in five other places).

OLD:
```
background task completion, or authenticated inbound event), (b) **condition-based**
```
NEW:
```
background task completion, or authenticated inbound event, with an optional deadline that wakes it if the event never comes), (b) **condition-based**
```

C2. Same bullet: restore the repeating routine's end.

OLD:
```
(once at a time/delay or repeatedly on a scheduled cadence with an explicit time zone, daily cap, and optional bound Skill invoked automatically on each timer tick)
```
NEW:
```
(once at a time/delay, or repeatedly on a scheduled cadence with an explicit time zone until a stated end, with a daily cap and an optional bound Skill invoked automatically on each timer tick)
```

C3. Same bullet: the two automation tools are the routine and follow-up tools, and their confirmation rule is the one
the request already states under "Seen and Controlled" (a person's standing routine is confirmed before arming; "A bot
arming a follow-up inside the user's request needs no extra confirmation"). "approval-gated tool lifecycle" said
otherwise for follow-ups.

OLD:
```
with clean UI and approval-gated tool lifecycle (`sf_list_automations`, `sf_manage_automation`, `Test Fire` / `Run Now`, `Pause`/`Resume`, `Delete`).
```
NEW:
```
with clean UI and one tool lifecycle (`sf_list_automations` and `sf_manage_automation`, which are Section 3.1's routine and follow-up tools; `Test Fire` / `Run Now`, `Pause`/`Resume`, `Delete`), a person's standing routine being confirmed before it is armed and a bot's own follow-up armed without extra confirmation, as **Seen and Controlled** below states.
```

C4. Section 3.1, "Harness Tools" bullet: name the six tools in the registry, so there is one set.

OLD:
```
progressive `SKILL.md` loading, human-approved skill drafting, **memory save/read/edit/forget/compact** (Section 2.2), **routine and follow-up management** (arm, list, read, update, pause, cancel; Section 4.1),
```
NEW:
```
progressive `SKILL.md` loading (`sf_list_skills`, `sf_get_skill`; Section 3.3), human-approved skill drafting, editing, and deletion (`sf_save_skill`, `sf_delete_skill`), **memory save/read/edit/forget/compact** (Section 2.2), **routine and follow-up management** (`sf_list_automations`, `sf_manage_automation`: arm, list, read, update, pause, cancel; Section 4.1; an "automation" in these two tool names is a Routine),
```

C5. Section 3.4, first bullet: say what `Bidirectional` is. Section 3.5 and the worked trace keep the word.

OLD:
```
`PullOnly` | `PullRequest` | `DirectCommit` / `Bidirectional` write-back modes,
```
NEW:
```
`PullOnly` | `Bidirectional` sync direction (a `Bidirectional` source writes back by `PullRequest` or `DirectCommit`),
```

## Test to add in `test/shiploop-e2e-cloudybot.test.py`

Read how `test_requests_live_in_their_own_files` and `test_measured_tool_contract_is_word_for_word_in_both_cases`
(class `CloudyBotCatalogTests`) get both prompts (`run.catalog()`), and add ONE new test method next to them in that
class, in the file's own style, named `test_requests_do_not_rule_out_or_leave_undefined_what_they_require`. It asserts,
with a short message naming the rule on each assertion:

BreezyBot prompt:
- does not contain "no `SKILL.md`", "no scheduled routines", or "polling daemons";
- contains "approval-gated `sf_delete_skill`)** (Standard + Admin" and
  "approval-gated `sf_manage_automation`)** (Standard + Admin)".

CloudyBot prompt:
- contains "with an optional deadline that wakes it if the event never comes" and "until a stated end";
- the text from the heading line starting "### 3.1" up to the heading line starting "### 3.2" contains each of
  `sf_list_skills`, `sf_get_skill`, `sf_save_skill`, `sf_delete_skill`, `sf_list_automations`, `sf_manage_automation`
  (one registry names every tool the request names);
- does not contain "`DirectCommit` / `Bidirectional`" and does not contain "approval-gated tool lifecycle";
- contains "a `Bidirectional` source writes back by `PullRequest` or `DirectCommit`" and
  "a bot's own follow-up armed without extra confirmation".

A one-line docstring or comment says why the test exists: these sentences were lost or contradicted once when the
request was re-synced from a build (35ceda532), and nothing else in the suite would notice. Add nothing else to the
test file and change no existing test.

## Checks to run in the worktree (report each command's last lines and exit code)

1. `python3 -B test/shiploop-e2e-cloudybot.test.py` (expect 11 tests, OK)
2. `python3 -B test/shiploop-e2e-qualification.test.py` (expect 47, OK)
3. `python3 -B test/shiploop-e2e-baseline.test.py` (expect 165, OK)
4. `ruff check test/shiploop-e2e-cloudybot.test.py` (no NEW finding; if ruff reports something that is also present
   on the base, say so)
5. `git -C <worktree> diff --check` (no output)
6. `git -C <worktree> diff --stat` (exactly the three files)
7. Show that the new test fails on the base text: temporarily undo ONE request edit (for example B1) in the worktree,
   run the new test alone, confirm it fails with your message, then put the edit back and re-run check 1.

## Report

The worktree path and branch, the base hash, for each of B1 to B4 and C1 to C5 whether it was applied (or the current
text if its OLD string was not found exactly once), the checks' results, and `git -C <worktree> status --short`.
