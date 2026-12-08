# Roundtable environment

## Targets and runtimes

Development, verification and delivery are local. Node.js and a modern browser are the runtimes. Node v26 was available at baseline. The UI uses standard browser APIs, and the server uses Node built-ins.

## Commands

Run `node server.js` and open http://localhost:4300. Set `PORT` to select another port. Run `node --test` from the repository root.

## Skills

ShipLoop handles isolated local delivery. The initially empty repository supplied no repository-specific skill.

## Harnesses and suites

The Node test runner covers state rules and local HTTP. Use an installed Chromium browser to verify accessibility roles, interaction and layout at the specified widths.

## ID convention

Living requirements use R-n. Tests use descriptive names.

## Access and accounts

The room is local and uses an in-page Maya identity.

## Platform facts

The repository began with an empty baseline and supplied no house conventions or reusable implementation.
Observability in place: none found (checked: empty Git baseline).

## Release and promotion

Return reviewed files to the original local Git checkout and verify from a clean copy. The initial repository supplied no CI or deployment configuration.
