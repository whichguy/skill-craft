"""Where a line of a build file sits: an independent line-range rule, not ShipLoop's own scanner.

- A ``.html``/``.htm`` file is a page file: lines strictly between an opening ``<script>`` tag (no ``src=``) and its
  ``</script>`` are ``page-script-own-file``; lines strictly between ``<style>`` and ``</style>`` are ``style``; every
  other line (tags, text, the boundary lines) is ``markup``.
- Any other file: if it holds a page (the first line with ``<!doctype`` or ``<html`` to the last line with
  ``</html>``), the lines of that range are classed the same way, with ``page-script-in-string`` for script lines;
  every line outside the range is ``server`` (code that runs in Node: a server, a rules module, a page module's own
  function wrapper).
"""

PAGE_SUFFIXES = (".html", ".htm")


def _classify_range(lines, start, end, script_place, places):
    in_script = in_style = False
    for number in range(start, end + 1):
        low = lines[number - 1].lower()
        if in_script:
            if "</script" in low:
                in_script = False
                places[number] = "markup"
            else:
                places[number] = script_place
        elif in_style:
            if "</style" in low:
                in_style = False
                places[number] = "markup"
            else:
                places[number] = "style"
        else:
            places[number] = "markup"
            if "<script" in low and "src=" not in low and "</script" not in low:
                in_script = True
            elif "<style" in low and "</style" not in low:
                in_style = True


def place_map(rel, text):
    """({line number: place}, [the page range as [start, end], or empty])."""
    lines = text.splitlines()
    places = {n: "server" for n in range(1, len(lines) + 1)}
    if rel.lower().endswith(PAGE_SUFFIXES):
        _classify_range(lines, 1, len(lines), "page-script-own-file", places)
        return places, [1, len(lines)]
    starts = [n for n, line in enumerate(lines, 1) if "<!doctype" in line.lower() or "<html" in line.lower()]
    ends = [n for n, line in enumerate(lines, 1) if "</html>" in line.lower()]
    if not starts or not ends or ends[-1] < starts[0]:
        return places, []
    _classify_range(lines, starts[0], ends[-1], "page-script-in-string", places)
    return places, [starts[0], ends[-1]]
