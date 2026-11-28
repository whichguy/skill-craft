---
bump: patch
---
Modularize `skills/shiploop/scripts/shiploop_navigator.py` by extracting `shiploop_report_render.py`, `shiploop_status_view.py`, `shiploop_handoff_gates.py`, `shiploop_results.py`, and `shiploop_improve_flow.py` with full re-export and monkeypatch-seam compatibility.
