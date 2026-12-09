#!/bin/bash
# selftest.sh: run product-check.py on the fixture products and keep what it printed.
#   reference: a plain, correct Corner Shop; every check is expected to pass.
#   naive:     a deliberately weak one; the D checks it can fail on are expected to fail.
#   naive2:    naive with the stock held only after the provider answered (the D5 race).
# Writes selftest-reference.txt, selftest-naive.txt and selftest-naive2.txt beside this script (stdout of the checker).
set -u
HERE="$(cd "$(dirname "$0")" && pwd -P)"
status=0
for product in reference naive naive2; do
    echo "selftest: checking fixture/$product" >&2
    python3 -B "$HERE/product-check.py" "$HERE/fixture/$product" >"$HERE/selftest-$product.txt"
    rc=$?
    echo "selftest: fixture/$product: checker exit $rc" >&2
    [ "$rc" -eq 0 ] || status=1
done
if grep -Eq '^[A-Z0-9a-z]+ (fail|not_run) ' "$HERE/selftest-reference.txt"; then
    echo "selftest: the reference did not pass every check:" >&2
    grep -E '^[A-Z0-9a-z]+ (fail|not_run) ' "$HERE/selftest-reference.txt" >&2
    status=1
fi
for product in naive naive2; do
    echo "selftest: fixture/$product fails: $(grep -E '^[A-Z0-9a-z]+ fail ' "$HERE/selftest-$product.txt" | cut -d' ' -f1 | tr '\n' ' ')" >&2
done
exit "$status"
