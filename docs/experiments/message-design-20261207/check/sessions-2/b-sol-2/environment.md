# Corner Shop environment
## Targets and runtimes
Local development, verification and delivery use Node.js built-ins. Verified runtime is Node v26.12.1. Both services bind IPv4 loopback.
## Commands
`node provider.js`, `node shop.js`, `node --test`, and `node --check` for syntax.
## Skills
ShipLoop manages local delivery. The empty baseline contains no repo-local skills.
## Harnesses and suites
Node test runner for shared rules. Local Chrome is available for browser verification.
## ID convention
R-<n> identifies requirements. AD-<n> names architecture decisions.
## Access and accounts
Local browser and two local Node processes. No credentials or external services.
## Platform facts
The initial Git tree is empty. Use built-in HTTP, file and timer APIs.
Observability in place: none found (checked: baseline Git tree).
## Release and promotion
Guarded Git return to the original local checkout. No remote configured or deployment configured. PORT defaults to 4310. PROVIDER_PORT defaults to 4311. DATA_FILE points to the shop's state file.
