# Planted defects in four ShipLoop builds: registration (2026-12-07)

Written and committed before the first defect is planted. Results go beside this file as
`planted-defects-results.md`; this file is not edited afterwards except to mark it superseded.

## Question

When a behaviour that a build's own spec promises is broken, do the tests that build wrote notice?

## The decision it serves

Whether ShipLoop's test prompts need to change, and where. The owner asked on 2026-12-07 to "look at the outcomes
of the ShipLoop itself and determine if we need to expand any of the prompts to make more effective or
better-organized test cases". Each reading leads to a different next step:

- (a) The controls are caught and the page defects are not, by any script the build has: the gap is the page's
  code and the non-functional lines of the spec. Candidate: each acceptance line of an interface requirement
  gets a check that executes it.
- (b) The page defects are caught by the build's browser or system script when that script is run by hand, and
  not by the product's own test command: the gap is organisation. The check exists and nothing runs it by
  default. Candidate: the delivered documents name every test command, and the test stage records which
  command covers which requirement.
- (c) Everything is caught by the product's own test command: no change to the test prompts on this evidence.
- (d) The controls are missed: the suite is weak at its core, and the first place to read is the test-spec
  stage, before anything about the page.

## Material

Four builds, tracked files only, copied to a scratch folder: A-b3 and B-b3 (Battleship), B-k3 and B-k1
(Checkers), from `~/e2e-runs/sail-first2-20261206-2110/live/battleship-c3/work` and
`~/e2e-runs/sail-pass-20261202-135838/live/{battleship-c3,checkers-c3,checkers-c1}/work`. One Antigravity model
built all four. Baseline taken by the reviewing session before this registration: the product's own test
command (`node --test` at the root) passes in all four, with 15, 14, 13 and 14 tests in 0.2 to 2.4 seconds.

## The ten defects

Each is planted alone in a fresh copy, as the smallest edit that produces it, fitted to that build's code. The
diff of every plant is kept.

Controls, expected to be caught:

- P1. A game rule is broken (Battleship: a ship counts as sunk one hit early; Checkers: a captured piece stays
  on the board).
- P2. The API accepts what the build's spec says it refuses (a repeated shot, an illegal move) as a normal one.
- P3. An unknown route answers 200.
- P4. The cap on request size is removed.

Page defects, each against a line of the build's own spec:

- P5. A failed request shows nothing (the page's error handler is emptied).
- P6. The dark theme is gone (the dark palette is removed, or the switch does nothing).
- P7. The narrow layout scrolls sideways (the board is forced to a minimum width of 700 pixels).
- P8. The focus ring is gone (`outline: none` on the focus rule).
- P9. Text contrast is under 4.5 to 1 (the main text colour set close to its background in both themes).
- P10. A click on a square never reaches the API (the page's request call is removed); the API itself works.

## Measures

For each build and defect, two cells:

- *default*: the product's own test command, `node --test` at the root. Caught means a non-zero exit, with the
  failing test named.
- *scripts*: every other test or check script the build has (its browser check, its system check), each run by
  hand the way its own header or the README says. Caught as above.

## Rules fixed in advance

- The unmodified copy must pass both measures first. A script that fails on the unmodified copy is reported as
  unusable and its cells are empty, not "missed".
- A defect that does not apply (the build has no such feature or no such spec line) is "n/a".
- A plant must leave the product running: `GET /` answers 200 with the right title, and for page defects the
  page still loads its script without a syntax error. A plant that breaks more than its defect is redone.
- A failing run is run once more; a result that differs between the two is reported as unstable.
- Plants run one after another, never side by side (some suites use a fixed port).
- Read against the decision: the share of applicable page-defect cells (P5 to P10) caught by *default*, and by
  *scripts*; and the same for the controls (P1 to P4). Under half of the page cells caught by *default* reads
  as a gap; which of (a) and (b) it is follows from the *scripts* column.

## Limits known before the run

Four builds by one model, of two requests. Ten defects chosen by the reviewing session from today's outcome
look, so they lean towards what that look found. A caught defect shows that one test fails, not that the suite
is good.
