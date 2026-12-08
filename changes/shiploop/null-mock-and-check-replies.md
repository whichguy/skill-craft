---
bump: patch
---
A test-spec case may give `"mock": null` when it runs against no mock, as the test-spec packet says; it reads as a case with no `mock`, and any other value that is not a `simulates` and `plays` pair is still refused.
A refused `shiploop check` at an inner stage (a failing candidate run, a mutation check whose mutants all survive, a failing step Proof) no longer tells the model to start the Until Loop again, which the runtime refuses while the loop is still running: it says to fix the cause and check again (the Proof's reply names its routes inside the running loop).
Replies to a refused `complete` are unchanged.
