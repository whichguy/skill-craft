"""Plan packet sizes for one fixture (scratch evidence; writes nothing into the worktree).

A copy of ../gate/sizes.py with one more line: the characters from `Result template:` to the first `Allowed outcomes`
(what `sed -n '/Result template:/,/Allowed outcomes/p'` prints, less the Allowed outcomes line itself), and the packet's
size with the tree's absolute path (printed in the callback command) shown as "<tree>", so trees at different paths
compare.

Usage: python3 -B sizes.py <worktree> <label>

Fixture: a pure-navigator walk of a new run ("/simulation-only/repo", request "Concern fixture.", improve_skill "",
default delegation and planning review) to its first plan action, every earlier stage answered with a synthetic done
result, then ``navigator.render(None, Path("/simulation-only/run"), state)`` -- the same walk and render as
ConcernMapTests.state_at_step_plan in test/shiploop-navigator-contract.test.py, stopped at plan.
"""
import sys
from pathlib import Path

WT = Path(sys.argv[1]).resolve()
LABEL = sys.argv[2]
sys.path.insert(0, str(WT / "skills/shiploop/scripts"))
sys.dont_write_bytecode = True
import shiploop_navigator as navigator

state = navigator.new_state("/simulation-only/repo", "Concern fixture.", improve_skill="")
for _ in range(60):
    stage = navigator.current_stage(state)
    if stage == "plan" and state["active_improve"] is None:
        break
    action = navigator.current_action(state)["id"]
    state = navigator.apply(state, action, {"outcome": "done", "summary": "Synthetic."})
    if state["active_improve"] is not None:
        state = navigator.finish_improve(state, action, {"summary": "Synthetic review.", "review_refs": ["synthetic://r"],
                                                         "check_refs": ["synthetic://c"]})
else:
    raise SystemExit("plan not reached")

packet = navigator.render(None, Path("/simulation-only/run"), state)
start = packet.index("Result template:")
end = packet.index("References (symbols")
checked = next(line for line in packet.splitlines() if line.startswith("Checked by: "))
lines = packet[start:end].splitlines()
notes = [line for line in lines if line.startswith("`concerns`: ")]
print(f"[{LABEL}] plan packet characters: {len(packet)}")
print(f"[{LABEL}] plan packet characters, tree path as <tree> ({packet.count(str(WT))} occurrences): "
      f"{len(packet.replace(str(WT), '<tree>'))}")
print(f"[{LABEL}] result-template block (Result template: .. References) characters: {end - start}")
print(f"[{LABEL}] Checked by line characters: {len(checked)}")
print(f"[{LABEL}] Result template: .. first Allowed outcomes characters: {packet.index('Allowed outcomes') - start}")
for line in notes:
    print(f"[{LABEL}] template line {line.split()[1]} characters: {len(line)}")
