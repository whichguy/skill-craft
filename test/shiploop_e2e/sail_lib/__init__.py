"""Sail the ShipLoop campaign engine package."""
from __future__ import annotations

from pathlib import Path
import sys

HARNESS = Path(__file__).resolve().parents[1]
ROOT = HARNESS.parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

__all__ = [
    "HARNESS",
    "ROOT",
]
