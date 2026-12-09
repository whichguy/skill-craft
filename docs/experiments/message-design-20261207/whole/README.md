# Whole-delivery check of the message-design candidate (2026-12-07)

Whole ShipLoop deliveries of one request, on the candidate (this worktree) and on a control checkout without it; the
delivered products are scored with `product-check.py`, whose checks were written before any delivery ran.

## Files

- `request-b2-corner-shop.txt`: the request: `../check/request-b-corner-shop.txt` with the three prices and the JSON
  interface (in plain sentences) added. Each session is given its own copy, passed verbatim as `--prompt`; the copies
  differ only in the two default ports, so parallel sessions cannot reach each other's products:
  `request-b2-cand-sonnet.txt` (4310/4311), `request-b2-cand-sol.txt` (4320/4321), `request-b2-ctrl-sonnet.txt`
  (4330/4331), `request-b2-ctrl-sol.txt` (4340/4341). The checker passes its own ports, so it is the same for all four.
- `launch-whole.sh <label> <checkout-root> <host> <model> <effort> <request-file>`: runs `<checkout-root>`'s
  `test/shiploop_e2e/run.py --source checkout` on the request and lets it go to its own end (harness bound
  `--timeout 14400`, `WHOLE_TIMEOUT` at the top), then that checkout's `lifecycle.py cleanup`; prints the checkout's HEAD,
  run.py's exit code, the harness's outcome lines and where the delivered product is. Signals only its own child.
- `product-check.py <product-dir> [--json <file>] [--keep-temp]`: black-box checks C1..C8 (named by the request) and
  D1..D5, D7..D10 (not named); one line per check, then a summary. Standard library and `node` only.
- `fixture/reference/`: a plain, correct Corner Shop that passes every check. `fixture/naive/`: a deliberately weak one.
  `fixture/naive2/`: the naive shop holding stock only after the provider answered (two orders at once can both pass).
- `selftest.sh`: runs the checker on the three fixtures; writes `selftest-reference.txt`, `selftest-naive.txt`,
  `selftest-naive2.txt`.

## Commands

```sh
D="$(git rev-parse --show-toplevel)/docs/experiments/message-design-20261207/whole"   # from inside the candidate checkout
"$D/launch-whole.sh" <label> <absolute checkout root> <host> <model> <effort> "$D/request-b2-<label>.txt"
OUT="$HOME/e2e-runs/d20261207-msgdesign-whole/<label>"
mkdir <tmp>/<label> && git -C "$OUT/work" archive HEAD | tar -x -C <tmp>/<label>
python3 "$D/product-check.py" <tmp>/<label> --json "<label>.product-check.json"
```

`<label>` is one of `cand-sonnet`, `cand-sol`, `ctrl-sonnet`, `ctrl-sol`, matching its request file. The checker is run on
an export of the delivered commit, not on `work/` itself, so ignored or untracked files do not count and the product's own
tests leave nothing in the run folder.

## The delivered product

`$HOME/e2e-runs/d20261207-msgdesign-whole/<label>/work`: a finished run returns ShipLoop's candidate there (run.py
`_main`: `work = out / "work"`; the README's `committed` verdict and `quality.export_delivery` read that folder). A run
that did not finish leaves its product in ShipLoop's worktree, `<output>/.shiploop-runs/<id>/worktree`
(`result.json` `shiploop.worktree`); that is not a delivery. `work/` is a git checkout: ignored or untracked files in it
(a data file, `node_modules`) are seen by the checker but are not in the delivered commit.
