"""Probe: learning_records.reviewer_view on the ledger as the reviewer gets it; size, lines and the last lines.

Usage: python3 -B probe_view.py <worktree> <ledger> <out text file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "test" / "shiploop_e2e"))
import learning_records  # noqa: E402

view = learning_records.reviewer_view(Path(sys.argv[2]))
Path(sys.argv[3]).write_text(view)
print({"chars": len(view), "lines": len(view.splitlines())})
print("--- last 3 lines")
print("\n".join(view.splitlines()[-3:]))
