---
bump: minor
---
Discovery now lists in `needed_inputs` every input the request depends on that the run cannot make (an API key, an account, a sign-in, a licence, a device, a file or data only its owner holds), with where each already is, by name only; every later stage's packet shows those inputs.
When an input is found nowhere and the request does not say what to do without it, the run stops at discovery and asks the user once, for all such inputs together, before anything is planned.
To keep an unattended run going, say in the request what to do without an input (for example "if a provider's key cannot be found, test that provider against a mock and say so").
