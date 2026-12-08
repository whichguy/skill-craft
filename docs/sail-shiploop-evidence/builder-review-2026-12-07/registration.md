# Review of the builder session's two commits of 2026-12-07 afternoon: registration

Written and committed before the first check runs. Results go beside this file as `results-mutants.md` and
`results-harness.md`; this file is not edited afterwards except to mark it superseded.

## Why

The owner decided on 2026-12-07 (about 15:05 PST, answering "Should the Antigravity session build these items
while this session stays on review?"): "Yes, review only". The session that builds works in the canonical
checkout. Between 13:40 and 13:46 PST it committed two changes on that checkout's local `main` that touch items
of the review journaled the same afternoon:

- `d72cb2128e84f1bc3a7d7027758c634cea9362e6`: ShipLoop's mutation check now makes mutants inside a page script
  that sits in a string of a server file; a line in the interface guide about putting page logic in files a test
  can import; the shape of the `mock` field shown in the test-spec duty.
- `b8a9a414ff5fa6934e977497a12df68fbabb0e84`: the E2E harness. The repair session is handed a digest of the
  failures instead of the last 40 lines; the harness's mutation scoring (now `js-3`) no longer treats
  `scripts/…check…` files as product code; the dossier reads Antigravity's cut commands differently; an option
  of the voyage ladder; two adaptations to the shortened Until Loop replies.

Both commit messages name their own remaining unknown: no run after the change. Nothing here runs a model. The
checks use the saved builds and the saved voyage records, which is the cheapest instrument that can say whether
each change does on real material what the journal's finding asked for.

## The decisions these checks serve

What stays on the pending list, and what the builder session is told:

- Step 9d and decision D15 (ShipLoop's own "plant a defect, refuse if no test fails" check reaches the page):
  done, part done, or open, and for which part of a page.
- What the changed gate will do on the next voyage, as a number that can be counted there (how many page mutants
  it makes and how many the build's own tests kill today).
- Step 8c (a repair is handed the failing test), Step 9b (the harness's mutation scoring), Step 8f (the three
  readers found blind): done or open, each shown on the saved record that exposed it.

## Check A: page mutants on the four builds planted this afternoon

Material: the four builds of `tests-2026-12-07/planted-defects-registration.md` (A-b3, B-b3, B-k3, B-k1),
fresh copies of their tracked files; ShipLoop's scripts exported from `b8a9a414ff5fa6934e977497a12df68fbabb0e84`
and, for the "before" count, from `438927e365987071c275aa0a998d413f5e8ba1de`, into a scratch folder. The
canonical checkout is read, never written.

Measures, per build:

1. The mutants ShipLoop's `candidates()` yields over the build's whole product (every tracked product file
   treated as changed), before and after the change, counted by where they sit: server code; page script inside
   a string of a server file; page script in a file of its own; a style rule; markup.
2. For the page mutants made after the change (all of them when a build has 40 or fewer, otherwise 40 drawn with
   a fixed seed, the seed recorded): each applied alone to a fresh copy, the build's own test command
   (`node --test` at the root) run, killed or survived recorded. The unmodified copy must pass first.
3. Reach: for each page defect of this afternoon (P5 to P10) in each build, whether at least one mutant is made
   on the lines that defect's patch changed.

Readings fixed in advance:

- (a) Page-script mutants are made in every build that has page script, and fewer than half survive: the script
  half of 9d is done and costs a run little.
- (b) They are made, and half or more survive: the instrument now reaches the page script and the builds' tests
  do not. On the next voyage the gate will refuse where it accepted before. That is a change in what a run
  costs, to be counted on that voyage (passes of the test loop, minutes of the test stage) and told to the owner
  before a release.
- (c) No page mutant in a build that has page script: the instrument does not reach that shape of build. The
  shape is named for the builder session.
- Styles: if no mutant sits in a style rule, the three style defects that passed every check in 4 of 4 builds
  (board too wide, focus ring gone, contrast near 1 to 1) stay out of the instrument's reach, and D15 stays open
  for styles.

## Check B: the harness changes on the saved records

Material: the harness exported from `b8a9a414ff5fa6934e977497a12df68fbabb0e84`; the saved voyage
`~/e2e-runs/sail-first2-20261206-2110` and the nine builds.

- B1, the repair digest (finding J4, step 8c). The new digest function is run on the saved output of the first,
  failed verification of the voyage's third fix. Done if the digest holds the failing test's name and its
  assertion; open if not.
- B2, the mutation scoring (finding T5, step 9b). For each of the nine builds, the files the `js-3` rule treats
  as product code are listed; any test, check or probe script among them is named. Where the saved quality
  record keeps each mutant with its file, the ratio is counted again under the new rule without running
  anything. Done if no build's own test or check script is mutated; part done if some still are.
- B3, the dossier's count of stages done twice (finding J7, step 8f). The new dossier code is run on the saved
  record of Battleship cycle 1, where the trace shows stages accepted more than once (counted by hand from the
  trace's own rows). Done if the count is no longer zero where the trace shows rework; open if it is still zero.
- B4, the other readers of J7 (the flow page's empty `reads`, the misnamed tool, the ledger view cut at 6,000
  characters, `shiploop trace` handed to no role): read in the new code; each marked touched or not touched.
- B5, the changes that answer no finding of the journal (the voyage ladder option, the host folder, the planning
  boundary): read once for a change in what a voyage does or in what earlier numbers mean; anything found is
  named, nothing is measured.

## Rules

- Nothing of the builder session's is edited, committed, reverted or pushed. Code is run from an exported copy.
- A check that cannot be run as written is reported as not run, with the reason, not replaced by another.
- Runs go one after another (some suites use a fixed port). Only this check's own processes are stopped, by pid.
- A failing run is run once more; a result that differs between the two is reported as unstable.

## Limits known before the run

The same four builds by one Antigravity model as this afternoon. "Every product file treated as changed" is more
than a real run's work item changes, so the counts are an upper reach, not what one gate call samples (a real
call samples eight). The checks say what the changed code does on yesterday's builds; what a model does when the
gate refuses is only seen on a live run.
