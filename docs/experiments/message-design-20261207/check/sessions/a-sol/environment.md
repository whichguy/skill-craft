# Roundtable environment

## Targets and runtimes

Local Node.js and browser only. Node v26.12.1 observed at discovery. Chrome is installed under /Applications. No dependencies or accounts.

## Commands

- `node server.js` starts local delivery on port 4300 by default. Use `PORT` to override it.
- `node --test` runs the suite. Baseline at 894e812 was empty and had zero tests.

## Platform facts

Built-in Node HTTP and browser HTML, CSS and JavaScript. No inherited conventions.
Observability in place: none found (checked: baseline Git tree).

## Access and accounts

No sign-in or credentials required.

## Skills

No repository-local skills in baseline.

## Release and promotion

Verify in the isolated worktree and return to the original local branch. Empty baseline has no CI or deploy configuration.

## ID convention

Tests describe their behavioral obligation in their names.

## Harnesses and suites

Use node:test for pure state transitions and real local HTTP. Run a separate Chrome DevTools browser smoke for rendered acceptance. Browser tooling is external to the app and requires no npm packages.
