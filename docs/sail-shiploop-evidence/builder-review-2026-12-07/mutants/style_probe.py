"""Where ShipLoop's ``candidates()`` does and does not make a mutant inside a style rule, by file shape.

Usage:
  python3 -I style_probe.py SCRIPTS_DIR

Each case is one small file holding the same CSS rule (``margin: 0 auto; z-index: 10``) and, where it fits, one
page-script line (``const ok = a > 1;``). Prints, per case, the mutants on the CSS line and on the script line.
"""

import json
import sys
from pathlib import Path

CSS = "    .board { margin: 0 auto; z-index: 10; }"
JS = "    const ok = a > 1;"
CASES = {
    "page.html (<style> in a markup file)": ("page.html", "<html><head>\n  <style>\n" + CSS + "\n  </style>\n"
                                             "  <script>\n" + JS + "\n  </script>\n</head></html>\n"),
    "server.js (<style> in a template literal)": ("server.js", "function page() {\n  return `<html><head>\n"
                                                  "  <style>\n" + CSS + "\n  </style>\n  <script>\n" + JS
                                                  + "\n  </script>\n</head></html>`;\n}\n"),
    "view.ejs (<style> in a template file)": ("view.ejs", "<html><head>\n  <style>\n" + CSS + "\n  </style>\n"
                                              "  <script>\n" + JS + "\n  </script>\n</head></html>\n"),
    "page.php (<style> in a PHP page)": ("page.php", "<html><head>\n  <style>\n" + CSS + "\n  </style>\n"
                                         "  <script>\n" + JS + "\n  </script>\n</head></html>\n"),
    "styles.js (CSS in a JS string served as a stylesheet)": ("styles.js", "module.exports = `\n" + CSS + "\n`;\n"),
    "app.js (style set by page script)": ("app.js", "    board.style.zIndex = 10 + 1;\n" + JS + "\n"),
}


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    sys.path.insert(0, str(Path(argv[0]).resolve()))
    import shiploop_mutation as mutation

    for label, (path, text) in CASES.items():
        lines = text.splitlines()
        wanted = list(range(1, len(lines) + 1))
        try:
            rows = mutation.candidates(text, wanted, path=path)
        except TypeError:  # versions before 12da98278 take no path
            rows = mutation.candidates(text, wanted)
        css_line = next((n for n, line in enumerate(lines, 1) if "margin" in line or "zIndex" in line), None)
        js_line = next((n for n, line in enumerate(lines, 1) if "const ok" in line), None)
        on_css = [r["original"] + "->" + r["replacement"] for r in rows if r["line"] == css_line]
        on_js = [r["original"] + "->" + r["replacement"] for r in rows if r["line"] == js_line]
        print(json.dumps({"case": label, "style_line_mutants": on_css, "script_line_mutants": on_js}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
