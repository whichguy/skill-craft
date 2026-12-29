---
bump: patch
---
Clarify the Antigravity pause-before-`present_question_cards` ordering (`pause --kind question-cards --round <roundId>` before presenting the card as the final tool call, with immediate `resume` on confirmed presentation failure and manual fallback for review-return/side-pane cards), require fresh explicit reasons on `deferred`/`dropped` transitions, and document `--reconciled-empty` for closing with zero recorded open items.
