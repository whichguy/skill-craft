---
bump: patch
---
Have `shiploop check` write `<action>-done.json` for passing inner-loop `done` results and instruct explicit stdin redirection (`< <Receipt dir>/<action>-done.json` or `<<'EOF' ... EOF`) so `until_loop_ephemeral.py done` never blocks on a PTY stdin.
