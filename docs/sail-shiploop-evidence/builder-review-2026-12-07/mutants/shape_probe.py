"""Which shapes of page script ShipLoop's ``candidates()`` reaches, beyond the four builds.

Usage:
  python3 -I shape_probe.py SCRIPTS_DIR

Every case holds the same page-script statement (``if (score > 1) go();``) in a different shape. Prints, per case,
the mutants made on the line that holds it. An empty list means that shape stays out of reach.
"""

import json
import sys
from pathlib import Path

STMT = "if (score > 1) go();"
CASES = {
    "template literal with <script> (the builds' shape)": (
        "server.js", "function page() {\n  return `<html><body><script>\n    " + STMT
        + "\n  </script></body></html>`;\n}\n"),
    "one string per line, joined": (
        "server.js", "const PAGE = [\n  '<html><body><script>',\n  '    " + STMT
        + "',\n  '</script></body></html>',\n].join('\\n');\n"),
    "string concatenation per line": (
        "server.js", "let html = '<html><body><script>';\nhtml += '" + STMT + "';\nhtml += '</script></body></html>';\n"),
    "client script served from a string, no <script> tag": (
        "server.js", "const CLIENT_JS = `\n    " + STMT + "\n`;\nmodule.exports = { CLIENT_JS };\n"),
    "inline event handler attribute in markup": (
        "page.html", "<html><body>\n  <button onclick=\"" + STMT + "\">Go</button>\n</body></html>\n"),
    "<script> in a markup file": ("page.html", "<html><body><script>\n    " + STMT + "\n</script></body></html>\n"),
    "page script in a .js file of its own": ("public/app.js", "    " + STMT + "\n"),
    "Python f-string page": (
        "app.py", "def page(limit):\n    return f\"\"\"<script>\n    " + STMT + "\n</script>\"\"\"\n"),
    "Python str.format page (placeholder {0} on the line)": (
        "app.py", ("def page(limit):\n    return \"\"\"<script>\n    if (score > {0}) go();\n</script>\"\"\""
                   ".format(limit)\n")),
}


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    sys.path.insert(0, str(Path(argv[0]).resolve()))
    import shiploop_mutation as mutation

    for label, (path, text) in CASES.items():
        lines = text.splitlines()
        target = next(n for n, line in enumerate(lines, 1) if "score > " in line)
        try:
            rows = mutation.candidates(text, list(range(1, len(lines) + 1)), path=path)
        except TypeError:
            rows = mutation.candidates(text, list(range(1, len(lines) + 1)))
        print(json.dumps({"case": label, "mutants_on_statement_line": [
            r["original"] + "->" + r["replacement"] for r in rows if r["line"] == target]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
