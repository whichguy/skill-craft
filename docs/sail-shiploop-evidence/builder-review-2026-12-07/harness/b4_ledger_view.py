"""B4: the ledger view handed to the reviewer, from an exported learning_records.reviewer_view.

Usage: python3 -I b4_ledger_view.py <export_root> <ledger_copy>
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "test" / "shiploop_e2e"))
import learning_records

view = learning_records.reviewer_view(Path(sys.argv[2]))
hidden = re.findall(r"(\d+) more lines? not shown", view)
print({"chars": len(view), "lines": len(view.splitlines()), "hidden_note": hidden,
       "ledger_rows": sum(1 for line in Path(sys.argv[2]).read_text().splitlines() if line.strip())})
