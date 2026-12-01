"""Model-written fields that a packet prints as required text: whole within a print budget, or spilled to a run file.

ShipLoop accepts a field of any length (owner, 2026-10-28: plan F2/Q4 of
docs/shiploop-planning-speed-and-caps-plan-2026-10-28.md).  Before, a gate refused a step's task, Proof or criteria, a
work item's context, its open assumptions or concern rows, a step's notes, the test layers and a headline once they
passed the size the later packets were measured at, and each refusal cost the model a rewrite (3-5 per run in the D7
before-runs).  A required block of a packet still prints such a field by value while it fits the block's print budget.
A longer one prints its leading lines that fit (the first cut to the budget when it alone passes it), then one line
naming the run file that holds it whole:

    RUN/fields/<action>-<field>.md

``<action>`` is the accepted action whose result holds the field, ``<field>`` names it inside that result (``S1-task``,
``W2-concerns``, ``test-layers``).  ``shiploop_navigator.emit`` writes each file, from state alone, before it prints the
packet that names it: a cleared context finds the file the packet names (S-6), and the printed text stays small (S-7).
"""

from __future__ import annotations

import hashlib
import re
import textwrap
from typing import List, NamedTuple, Optional, Sequence, Tuple

DIR = "fields"
# Guard: the longest one path component of a field file's name may be, so a model-written ID cannot make the name too long
# for the filesystem (action and field each get one component).
COMPONENT_MAX = 80
# Display: the fewest characters of a block's first body line that a packet prints when only the block's label fits.
MIN_SHOWN_CHARS = 80
# Display: wrap spilled field-file lines past this width so host file readers with 2,000-char line caps never clip.
FIELD_WRAP_WIDTH = 1_600
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


class Shown(NamedTuple):
    """What a packet prints for one field, and the run file to write when the field passed its budget."""

    lines: List[str]
    file: Optional[Tuple[str, str]]  # (run-relative path, the whole field) when the field was cut; None when whole


def component(name: str) -> str:
    """``name`` as one safe path component: itself when it is made of letters, digits, ``.``, ``_`` and ``-`` and fits
    ``COMPONENT_MAX``; else those characters of it (anything else becomes ``_``, leading dots go) and a short digest of
    the original, so a step ID such as ``S1/../../x`` or a very long one names a file inside ``RUN/fields/`` and two
    different IDs never name the same file."""
    safe = _UNSAFE.sub("_", name).lstrip(".")
    if safe and safe == name and len(safe) <= COMPONENT_MAX:
        return safe
    digest = hashlib.sha256(name.encode("utf-8", "surrogatepass")).hexdigest()[:8]
    return (safe[:COMPONENT_MAX - 9] or "_") + "-" + digest


def path(action: str, field: str) -> str:
    """The run-relative file that holds ``field`` of ``action``'s result whole."""
    return DIR + "/" + component(action) + "-" + component(field) + ".md"


def cut(text: str, budget: int) -> str:
    """``text`` when it fits ``budget`` characters, else its first ``budget - 1`` and an ellipsis."""
    return text if len(text) <= budget else text[:budget - 1].rstrip() + "…"


def inline(text: str, budget: int, action: str, field: str) -> Shown:
    """A field printed on its label's line (a step's task or Proof): ``text`` as it is while it fits ``budget``; else the
    start of it on one line (whitespace collapsed), cut to the budget, then the file that holds it.  The file keeps the
    field as written, so a spilled Proof runs as it is."""
    if len(text) <= budget:
        return Shown([text], None)
    relative = path(action, field)
    return Shown([cut(" ".join(text.split()), budget) + " (cut here: RUN/" + relative + " holds all " + f"{len(text):,}"
                  + " characters)"], (relative, text.strip("\n") + "\n"))


def wrap_lines(lines: Sequence[str], width: int = FIELD_WRAP_WIDTH) -> List[str]:
    """Soft-wrap long single lines inside spilled field files without breaking tokens or adding noise under ``width``."""
    wrapped: List[str] = []
    for raw in lines:
        line = str(raw)
        if len(line) <= width:
            wrapped.append(line)
            continue
        indent = line[:len(line) - len(line.lstrip(" "))] + "  "
        wrapped.extend(textwrap.wrap(line, width=width, subsequent_indent=indent,
                                     break_long_words=False, break_on_hyphens=False) or [line])
    return wrapped


def block(lines: Sequence[str], size: int, budget: int, action: str, field: str, indent: str = "",
          header: int = 0, *, wrap: bool = False) -> Shown:
    """The lines of a required block (concern rows, criteria, test layers): all of them while ``size``, the field's own
    measure, fits ``budget``; else the leading lines that fit the budget, at least the first (cut to it), then a line
    naming the file that holds every line.  ``header`` is how many leading lines are labels: when only they fit, the
    first line after them is printed cut to what is left (at least ``MIN_SHOWN_CHARS``), so the block still shows some of
    its content."""
    if size <= budget:
        return Shown(list(lines), None)
    relative = path(action, field)
    shown: List[str] = []
    used = 0
    for line in lines:
        if shown and used + len(line) + 1 > budget:
            break
        shown.append(line if shown else cut(line, budget))
        used += len(shown[-1]) + 1
    if header and len(shown) <= header < len(lines):
        shown.append(cut(lines[len(shown)], max(budget - used, MIN_SHOWN_CHARS)))
    left = len(lines) - len(shown)
    told = (f"{left} more line{'s' if left != 1 else ''} not printed here" if left else "cut here")
    file_lines = wrap_lines(lines) if wrap else list(lines)
    return Shown(shown + [indent + "(" + told + ": RUN/" + relative + " holds all " + str(len(file_lines)) + " whole)"],
                 (relative, "\n".join(file_lines) + "\n"))


__all__ = ("COMPONENT_MAX", "DIR", "FIELD_WRAP_WIDTH", "MIN_SHOWN_CHARS", "Shown",
           "block", "component", "cut", "inline", "path", "wrap_lines")
