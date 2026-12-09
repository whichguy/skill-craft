# Environment

## Targets and runtimes
Local macOS checkout. Node v26.12.1 observed, using only built-in Node APIs and browser APIs. See the node-express (Node portions) and ui platform guidance.

## Commands
`node provider.js`, `node shop.js`, and `node --test`. Use `node --check` for JavaScript syntax.

## Skills
No repository-local skill or instructions exist at the baseline.

## Harnesses and suites
Use the built-in test runner for order transitions and isolated loopback HTTP for integration.

## ID convention
Requirements use R-n. Tests name the condition and expected result.

## Access and accounts
Use local loopback and temporary test data. No accounts or credentials required.

## Platform facts
The repository begins empty. Use plain Node and browser JavaScript. Observability in place: none found (checked git ls-files on the empty baseline).

## Release and promotion
Return reviewed files to the original local checkout. The empty baseline has no automation or deployment triggers.
