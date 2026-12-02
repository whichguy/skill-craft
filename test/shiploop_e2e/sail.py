#!/usr/bin/env python3
"""Sail the ShipLoop: progressive sea-trial voyages, live Hub, triage, fixes, and autopilot delivery."""
from __future__ import annotations

from pathlib import Path
import sys

HARNESS = Path(__file__).resolve().parent
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from sail_lib.voyage import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
