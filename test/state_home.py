"""Keep a suite's state out of the developer's ~/.local/state.

Until Loop's session stacks and ShipLoop's keepalive records live under
``$XDG_STATE_HOME`` (default ``~/.local/state``), keyed to the host session the
process runs in.  A suite run inside a Claude Code or Grok session inherits that
session's markers, so without this its records land in the developer's state
under the live session's key.  ``run_suites.run_process`` gives every suite a
private state home and fails one that leaves anything there; ``isolate`` gives a
suite the same protection when it runs on its own, as
``python3 -B test/<name>.test.py``.

Both also turn ShipLoop's progress view off (``SHIPLOOP_PROGRESS=off``), so a
suite run alone gets the environment the runner gives it.  With the default
``watch``, a suite's ``init`` or ``next`` started a detached per-run observer
and an auto hub; the hub outlived the suite (the state home and package copies
it read were deleted under it), and on 2026-12-08 fourteen such hubs from
single-file runs held the ports from ShipLoop's default hub port up.  A suite
that tests the progress view turns it on for the processes it starts.
"""

from __future__ import annotations

import atexit
import os
from pathlib import Path
import shutil
import tempfile


# The stores' own overrides, which would send the suite's state to the developer's directories (as in run_suites).
STATE_OVERRIDES = ("UNTIL_LOOP_STATE_DIR", "SHIPLOOP_KEEPALIVE_HOME", "SHIPLOOP_STATE_HOME")


def isolate() -> Path:
    """Give this process, and every process it starts, a private XDG_STATE_HOME removed at exit, and no progress view.

    Call it once at module level, before anything copies ``os.environ``.  The
    path is resolved because macOS temporary paths sit under the /var symlink,
    which Until Loop refuses as a state root.  ``SHIPLOOP_PROGRESS`` is set to
    ``off`` whatever it was, as ``run_suites.run_process`` sets it.
    """
    path = Path(tempfile.mkdtemp(prefix="skill-craft-suite-state-")).resolve()
    for key in STATE_OVERRIDES:
        os.environ.pop(key, None)
    os.environ["XDG_STATE_HOME"] = str(path)
    os.environ["SHIPLOOP_PROGRESS"] = "off"
    atexit.register(shutil.rmtree, path, True)
    return path
