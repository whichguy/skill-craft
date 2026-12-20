# Portable Claude handoff

Use one entry per selected conversation. Include only visible content relevant to the task. Keep unrelated chats, hidden reasoning, system prompts, private credentials, and raw tool output out of the handoff. Mark any history you could not read.

```markdown
# Claude to Codex handoff

Destination Codex project and local root
Source Claude project and selected scope
Requested mode (preview or apply)

## Original conversation title

- Source kind (regular Claude or Claude Code)
- Stable chat ID and private link, or CLI transcript UUID and path
- Related sources (fork, earlier transfer, or continuation)
- Source through (latest included stable message ID, or the fallback below)
- Goal and scope
- Last owner decisions and constraints
- Progress reported by the source and evidence available to check
- Open decisions, blockers, or next concrete step
- Repository, source branch, worktree and commit if known, with observed and inferred details distinguished
- Evidence or attachments that need separate access
```

A recorded boundary refers to the last substantive message included. Ignore timestamp changes caused by opening a chat, automated status pings, and billing-limit notices. If there is no message ID, use the visible timestamp and a SHA-256 digest of the last included message when a local tool can compute it. Normalize line endings to LF and trim only leading and trailing whitespace before hashing the visible text locally. Transfer only the digest. When hashing is unavailable, use the visible timestamp and an exact short non-sensitive excerpt. Keep the same convention on later runs. If you cannot reliably match the boundary, compare the visible context manually and suppress an uncertain refresh. Do not invent stable IDs. If a continuation or export combines material from multiple chats, keep their identities distinct.

In Claude, give the user a file or block and a request they can paste into Codex. The examples use the Skill Craft marketplace name. For a standalone installation, use `$project-chat-sync`. For preparation or an ambiguous apply request, use:

> Use $skill-craft:project-chat-sync to preview this handoff against my Codex project. Show which chats are new, changed, or already mirrored.

If the user asked to apply the sync, supply this request for the user to run in Codex:

> Use $skill-craft:project-chat-sync to apply this handoff. Create the missing Codex mirrors and append a read-only context refresh to the matched chats that have a new delta. Keep the work paused after restoring context.

Use the signed-in Claude conversation UI or a user-provided scoped source first. If an export is needed, the user can request one in Claude Settings → Privacy. Use only the selected conversations from the export. An export can omit attachments, artifact contents, or some messages. Do not request the account export, open the user's email, or create a public share link as part of a preview.

- [Claude data export](https://support.claude.com/en/articles/9450526-export-your-claude-data)
- [Custom skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
