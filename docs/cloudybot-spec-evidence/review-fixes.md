# Review fixes R1 to R10 (CloudyBot request), then move to current main

From my read of every rewritten line. Each is an exact replacement on your final transformed prompt
(`final/prompt_ff117ea69.md`); assert one occurrence of each anchor. New section numbering throughout.

**R1. 3.1 intro: the Standard Users sentence broke the lead-in to the tool list.**
Remove `: Standard Users receive the CRM read/write, environment, Flow, harness, and enabled connector tools; Tooling API mutation, `sf_modify_schema`, `sf_tooling_execute_apex`, and Connector Catalog administration are exposed only to holders of the matching admin Custom Permissions.` after `silently dropping scheduled or live work)` so the paragraph ends `...live work):` as it did.
Insert, immediately before `**Models only propose; deterministic harness gates enforce**`:
`Standard Users receive the CRM read/write, environment, Flow, harness, and enabled connector tools; Tooling API mutation, `sf_modify_schema`, `sf_tooling_execute_apex`, and Connector Catalog administration are exposed only to holders of the matching admin Custom Permissions. `

**R2. 2.1 Configuration: per-bot skill bindings and scope restrictions were dropped.**
Replace `permitted `@handle` delegates, Abilities that may only narrow org/group/user access, and eligible audience`
with `permitted `@handle` delegates, per-bot enabled skill bindings, Abilities and tool/CRM/Tooling-API scope restrictions (which may only narrow org/group/user access), and eligible audience`

**R3. 2.1 Bot Profile, Initiative: a check-in level only exists for an entry bot (Section 4.2).**
Replace `which events it may wait on, and its check-in level.`
with `which events it may wait on, and, for an entry bot, its check-in level (Section 4.2).`

**R4. 4.1 One Mechanism: creation in plain language and in the UI was dropped.**
Append to the end of the `- **One Mechanism, Three Ways to Wake**:` bullet:
` A person creates, edits, and deletes routines both in chat and in the UI, stating the schedule in natural language or naming a Salesforce record/event condition.`

**R5. 4.1 Seen and Controlled: delete was dropped.**
Replace `pause, resume, or cancel, and "stop checking on that" works in chat.`
with `pause, resume, cancel, or delete, and "stop checking on that" works in chat.`

**R6. 4.1 Follow-Ups: four follow-up results beside the five turn outcomes of Section 5.1.**
Replace `Every follow-up wake ends in exactly one of **Resolved**`
with `Every follow-up wake leaves the follow-up in exactly one of **Resolved**`
and append to the end of that bullet:
` These four are the follow-up's own result, shown in the Routines & Follow-ups list and in Since You Were Away; the wake's turn still ends in one Section 5.1 outcome (`Done` when Resolved or Gave up, `Waiting` when Not yet, `Needs You` when it needs the user).`
In scenario 14 leave `the four outcomes `Resolved`, `Not yet`, `Needs You`, `Gave up`` but change `the four outcomes` to `the four follow-up results`.

**R7. 6.3 Exposed Tools: two requirements of the old Layer 5 text that the new text no longer states.**
Append to the end of the `- **One Snapshot**:` bullet:
` No exposed tool is ever truncated or dropped to fit a budget; progressive discovery is the only reduction.`
In the `- **Never Duplicated in the System Message**:` bullet, insert after its first sentence (after `inside the wire system message.`):
` Each tool's native description states in a sentence its category, target surface, execution/approval behavior, and declared executing identity, so the model still plans with them (the four Appendix A descriptions stay word for word).`

**R8. 8.3 worked trace, step 1: the admin previews a bot that step 2 has not created yet.**
Replace `previews `@dealdesk`'s compiled 4-layer system message` with `previews `@chief`'s compiled 4-layer system message`.

**R9. Proof that a wake really fires.** (An earlier build passed its routine tests by calling the wake handler
directly; no platform-fired run was ever observed.)
Append to the end of 8.2 item 4 (`**Controllable MCP Server Double, Clock & Event Source**`):
` Beside the doubles, at least one once-wake armed a short time ahead and one record-change wake are fired by the platform itself in `de` and observed landing their turn in the bot's thread, then cleaned up; a test that calls the wake handler directly is not that proof.`
In scenario 14, insert before `, headless org jobs vs.`:
`; one platform-fired once-wake and one platform-fired record-change wake observed landing in the thread`
(so the parenthesis about bot-armed follow-ups closes first: place it right after that closing parenthesis).

**R10. 8.2 fault injection: list grammar after the appended faults.**
Replace `, and conflicting memory updates triggering` with `, conflicting memory updates triggering`.

## Then
1. Check sentence lengths again (none of yours over 1,000) and the refused-string lists.
2. Move to current main: `git -C /Users/dadleet/src/skill-craft rev-parse main`. Port with port_delta.py from
   ff117ea69 to that commit (expect 0 spans for 78a27e2c2; port whatever is there), fast-forward the worktree, write
   the prompt and source with write_case.py, re-apply the test patch (main's test file gained a line in the
   BreezyBot method) and the README patch.
3. Run only: `python3 -B test/shiploop-e2e-cloudybot.test.py`, ruff, `git diff --check`, check5 (metrics), check6
   (lost-line proof against main's prompt).
4. Save for the record, under `final/`: `prompt_<commit>.md`, `test_<commit>.patch`, the check5 and check6 outputs as
   `metrics.txt` and `lost-line-proof.txt`, and the cloudybot test's last lines as `test-output.txt`.
5. Report in a few lines: the commit the worktree is on, `git status --short`, test result, metrics (characters,
   bytes, sentences, longest sentence of yours, count over 1,000), any R item whose anchor differed, and stop. Do
   not commit.

Speed matters: the other editor commits to this line every 10 to 15 minutes.
