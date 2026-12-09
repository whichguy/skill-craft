"""Digest every text shiploop_prompts can print, and every module-level value except INTERACTION_DESIGN.

Usage: python3 -B digest.py <scripts dir> <out file>
Writes one line per text: <sha256> <name>. Excludes INTERACTION_DESIGN (the constant being retired) only from the
module-attribute sweep; every rendered text is included.
"""
import hashlib
import sys
from pathlib import Path

scripts = Path(sys.argv[1])
sys.path.insert(0, str(scripts))
import shiploop_prompts as p  # noqa: E402
import shiploop_reference as ref  # noqa: E402
import shiploop_stage_spec as ss  # noqa: E402

rows = []


def add(name, text):
    if not isinstance(text, str):
        text = repr(text)
    rows.append((name, hashlib.sha256(text.encode()).hexdigest()))


modes = ss.PLANNING_REVIEW_MODES
exec_modes = (None, "navigator-worktree", "in-place")
for stage in p.STAGES:
    for d in p.DELEGATIONS:
        for pr in modes:
            for em in exec_modes:
                for inter in (True, False):
                    osi = ("WI-1",) if stage == "reflect-and-revise" else ()
                    for one in (None,) + osi:
                        k = f"{stage}|{d}|{pr}|{em}|{inter}|{one}"
                        add("prompt|" + k, p.prompt(stage, delegation=d, planning_review=pr, execution_mode=em,
                                                    one_step_item=one, interactions=inter))
                        add("prompt_split|" + k, p.prompt_split(stage, delegation=d, planning_review=pr,
                                                                execution_mode=em, one_step_item=one,
                                                                interactions=inter))
                        add("duty|" + k, p.duty(stage, delegation=d, planning_review=pr, execution_mode=em,
                                                one_step_item=one, interactions=inter))
        add(f"improve_prompt|{stage}|{d}", p.improve_prompt(stage, delegation=d))
        add(f"improve_stage_prompt|{stage}|{d}", p.improve_stage_prompt(stage, delegation=d))
        add(f"for_steps(improve_prompt)|{stage}|{d}", p.for_steps(p.improve_prompt(stage, delegation=d), "2, 3", "a/, b/"))
    add(f"_improve_prompt|{stage}", p._improve_prompt(stage))
for d in p.DELEGATIONS:
    for imp in (True, False):
        add(f"inner_context|{d}|{imp}", p.inner_context(d, improve=imp))
for pr in modes:
    add(f"common_text|{pr}", p.common_text(pr))
    add(f"reference.render|{pr}", ref.render({"planning_review": pr, "repo": "/r", "run_id": "R"}, Path("/run"), "9.9.9"))
add("common_text|default", p.common_text())
for sb in (True, False):
    add(f"planning_review_focus|{sb}", p.planning_review_focus(sb))
for name in ("END_REVIEW_FOCUS", "REFLECT_REVISION_REVIEW_FOCUS", "IMPLEMENT_STEP_REVIEW_FOCUS", "PLANNING_REVIEW_FOCUS"):
    add(f"for_steps({name})", p.for_steps(getattr(p, name), "2, 3", "a/, b/"))
add("recovery_pointer", p.recovery_pointer("CMD"))
add("packet_pointer", p.packet_pointer("/x/packet.md", "END"))
add("callback_label", p.callback_label("/x/result.json"))
for stage in p.STAGES:
    add(f"summary_placeholder|{stage}", p.summary_placeholder(stage))

# Every module-level value (constants, tables, compiled patterns) except the retired constant and imported modules.
import types  # noqa: E402
for name in sorted(vars(p)):
    if name == "INTERACTION_DESIGN" or name.startswith("__"):
        continue
    value = getattr(p, name)
    if isinstance(value, (types.ModuleType, types.FunctionType, type)) or callable(value) and not hasattr(value, "pattern"):
        continue
    if hasattr(value, "pattern"):
        value = value.pattern
    add(f"attr|{name}", repr(value))

Path(sys.argv[2]).write_text("".join(f"{h} {n}\n" for n, h in rows))
print(len(rows), "texts digested")
