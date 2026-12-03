---
bump: patch
---
Reconcile inner-loop close-out instructions with standalone `shiploop complete` callbacks (closing in two commands: `check && done_argv < <action>-done.json` without hand-editing `<action>-done.json`, then standalone `complete`), and add generic ephemeral-port test-isolation guidance (with Node illustration) forbidding fixed/default-port binding or probing in automated tests.
