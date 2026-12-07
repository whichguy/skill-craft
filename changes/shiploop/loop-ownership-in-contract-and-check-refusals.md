---
bump: patch
---
Record run `loops/` script ownership (noting `shiploop check` writes `<action>-done.json` on pass) in every looped stage's Until Loop contract `context.authority` and in looped-stage `shiploop check` refusal footers (with a copy-ready `shiploop next` recovery command), and tighten `_RESULT_HEAD` so outcome `done` names only `< <Receipt dir>/<action>-done.json` while reserving `<<'EOF' ... EOF` for `send-back` or `blocked`.
