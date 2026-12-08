---
bump: minor
---
A run with a user interface now writes each interface quality as its own acceptance line that a check reads from the rendered interface, and plans one rendered observation per line and per recorded visual choice at test-spec and system-test-author.
The test and system-test-author stages now show that a case on a rendered interface, or on a subject the mutation check does not sample (a stylesheet, markup, configuration, copy), can fail: they break the product, see the case fail, restore it, and record each in the new optional `break_checks` result field (`[{"id", "break", "failure"}]`).
System-test-author now writes its tests as files of the product's own repository, never in the run's scratch folder, so every recorded command reruns from a fresh checkout after the run folder is gone.
At system-test-author, a host-dependent system command whose cases no `break_checks` entry names gets a notice (never a refusal) that its cases were not shown to fail.
