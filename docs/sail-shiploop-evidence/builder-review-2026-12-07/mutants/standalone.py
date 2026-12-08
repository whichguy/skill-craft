"""How many mutants the same operators make on a page script when it stands in a file of its own.

Usage:
  python3 -I standalone.py SCRIPTS_DIR NODE BUILD_DIR MODULE_REL [MODULE_REL ...]

Each MODULE_REL is a build module that exports ``renderPage`` or ``renderGameHtml``. Node renders the page; the
executable ``<script>`` bodies are cut out and handed to ``shiploop_mutation.candidates`` as ``page.js`` (every line
wanted). The count is a reference for what the embedded-script scan of the same code reaches. Printed as JSON.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

RENDER = ("const m = require(process.argv[1]); const f = m.renderPage || m.renderGameHtml;"
          " process.stdout.write(f());")
SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.DOTALL | re.IGNORECASE)


def main(argv):
    if len(argv) < 4:
        print(__doc__)
        return 2
    sys.path.insert(0, str(Path(argv[0]).resolve()))
    import shiploop_mutation as mutation

    node, root = argv[1], Path(argv[2]).resolve()
    out = {}
    for rel in argv[3:]:
        html = subprocess.run([node, "-e", RENDER, str(root / rel)], cwd=root, check=True, capture_output=True,
                              text=True, timeout=60).stdout
        bodies = SCRIPT.findall(html)
        script = "\n".join(bodies)
        rows = mutation.candidates(script, list(range(1, len(script.splitlines()) + 1)), path="page.js")
        ops = {}
        for row in rows:
            ops[row["operator"]] = ops.get(row["operator"], 0) + 1
        out[rel] = {"scripts": len(bodies), "script_lines": len(script.splitlines()), "mutants": len(rows),
                    "by_operator": ops}
    print(json.dumps(out, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
