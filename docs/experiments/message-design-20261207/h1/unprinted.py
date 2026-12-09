"""List shiploop_prompts str constants that print in no packet.

A constant counts as printed when (a) its whitespace-normalised text (or its first 120 normalised characters, for
constants that a renderer edits) is inside the rendered corpus, or (b) another script module names it.
Usage: python3 -B unprinted.py <scripts dir>
"""
import re
import sys
from pathlib import Path

scripts = Path(sys.argv[1])
sys.path.insert(0, str(scripts))
import shiploop_prompts as p  # noqa: E402
import shiploop_reference as ref  # noqa: E402
import shiploop_stage_spec as ss  # noqa: E402


def norm(t):
    return " ".join(t.split())


corpus = []
for stage in p.STAGES:
    for d in p.DELEGATIONS:
        for pr in ss.PLANNING_REVIEW_MODES:
            for em in (None, "navigator-worktree", "in-place"):
                corpus.append(p.prompt(stage, delegation=d, planning_review=pr, execution_mode=em))
                corpus.append(p.prompt_split(stage, delegation=d, planning_review=pr, execution_mode=em)[1])
        corpus.append(p.improve_prompt(stage, delegation=d))
        corpus.append(p.improve_stage_prompt(stage, delegation=d))
for d in p.DELEGATIONS:
    for imp in (True, False):
        corpus.append(p.inner_context(d, improve=imp))
for pr in ss.PLANNING_REVIEW_MODES:
    corpus.append(ref.render({"planning_review": pr, "repo": "/r", "run_id": "R"}, Path("/run"), "x"))
for sb in (True, False):
    corpus.append(p.planning_review_focus(sb))
corpus += [p.END_REVIEW_FOCUS, p.REFLECT_REVISION_REVIEW_FOCUS, p.IMPLEMENT_STEP_REVIEW_FOCUS]
big = norm("\n".join(corpus))

others = {f.name: f.read_text() for f in scripts.glob("*.py") if f.name != "shiploop_prompts.py"}
own = (scripts / "shiploop_prompts.py").read_text()

for name in sorted(vars(p)):
    value = getattr(p, name)
    if not isinstance(value, str) or len(value) < 80:
        continue
    n = norm(value)
    whole = n in big
    head = n[:120] in big
    users = sorted(f for f, src in others.items() if re.search(r"\." + re.escape(name) + r"\b", src))
    own_uses = len(re.findall(r"\b" + re.escape(name) + r"\b", own)) - 1
    if not whole:
        print(f"{name}: {len(value)} chars; whole-in-corpus={whole} head-in-corpus={head} "
              f"named-by-other-modules={users or 'none'} other-uses-in-module={own_uses}")
