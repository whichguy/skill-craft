# Check after main moved again (2026-12-08, 20:56 to 21:02)

Read-only check by an Opus agent of what commit `8fcafad3cb7ffe8f4c718a6311b8e05d60a17072` (20:52, by another
author) did to the `breezybot` and `cloudybot` prompts in `test/shiploop_e2e/cases.json`, compared with
`d7de216ab6cb218fae18224bf6deb2d2feee54ff`. The branch `sf-tools-dae3f8` was fast-forwarded to it first.

## What the commit changed

Files: `test/shiploop_e2e/cases.json` (the two prompt lines) and `test/shiploop-e2e-cloudybot.test.py` (+8: the
phrases `auto-scroll`, `Jump to latest`, `collapsed-by-default`, `Expand All Details` required in both cases).
No field of any of the 34 cases changed except the two prompts. Line counts are unchanged; every change is
inside an existing line.

| Prompt | Before | After | Lines changed |
|---|---|---|---|
| BreezyBot | 57,980 characters, 175 lines | 58,944 (+964) | 92, 93, 98, 118 |
| CloudyBot | 105,028 characters, 291 lines | 106,007 (+979) | 190, 191, 200, 228 |

The added text is about the chat view: tool calls of one turn grouped in one container that is collapsed by
default, opens on a tool error and leaves approval cards and prose outside it; the sent prompt shown at once
and the view kept at the newest message, with a "Jump to latest" button after a manual scroll up; the test
tiers name both.

## What was checked on the new head

- Each case has one `## Appendix A` and one `## Appendix B`. Appendix A parses to the same value as the
  measured reference and is the same text; Appendix B equals it line for line (35 lines). The two cases'
  blocks are equal.
- Each of these occurs once in each case, before and after: `Stop-Reason & Recovery Contract`,
  `thinking-binding-controls-2026-08-01`, the sentence that sends record writes through `sf_write` or
  `sf_upsert_record`, `never its shape.`, `` `top_k` request field ``, ``after any `tool_result` blocks``.
- Offsets inside the first 6,000 characters are unchanged: BreezyBot `zero active scheduled or queued` at
  5,506; CloudyBot `zero active scheduled or queued jobs when idle` at 3,704 and `backpressure` at 2,373.
- `python3 test/shiploop-e2e-cloudybot.test.py`: 8 tests OK. `python3 test/shiploop-e2e-baseline.test.py`:
  165 tests OK.

## The new text read against the rest of each prompt

Nothing in it says how tool calls, tool results or the conversation are stored or sent again. No difference
was found against the `<context>` rule, the stop-reason paragraph, the 12-call ceiling, the approval-card
sentences or Appendix B.

Noted and left unedited:

1. Streaming. BreezyBot line 93 says the view stays at the bottom of "streamed replies"; CloudyBot line 200
   says "sticky incoming stream scroll". Neither request's transport sentence lists a streaming field, and
   nothing else says replies are streamed. The commit's own message calls it "sticky incoming-message scroll".
2. Two counts for one turn: the new container header counts tool calls, the existing chip counts steps (model
   calls); neither request says how they relate.
3. "Auto-expanded only on tool errors": the requests also produce error-flagged results that are not a
   failure of a tool that ran (the not-run results after a cut-off response, a failed commit after approval)
   and unflagged results for a rejected or superseded write. The new text does not say which count.
4. Whether tool calls before and after an approval card in one turn form one container or two is not said.
5. The two cases word the same feature differently ("rows" against "pill and drawer", and what the view
   stays pinned to).
6. Older than this commit, CloudyBot line 191: "(never storing raw private chain-of-thought)", while lines
   84 and 99 require byte-exact `thinking`/`content[]` preservation. A build that drops the reasoning blocks
   from storage cannot send the conversation again unchanged.
