"""Exercise resume and fix scenarios on an exported Sail engine with fake launchers (no model session).

Usage: python3 -B probe_merge.py TREE TMP_PARENT [SCENARIO ...] [--saved-state FILE]

TREE is an exported copy of the repository (git archive), TMP_PARENT a scratch folder for the temporary
repositories and campaigns. The fakes come from TREE's own test/shiploop-e2e-sail.test.py where they exist
(_init_temp_repo, _make_v2_review, _make_verdict, _sample_args); everything else is defined here.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import signal
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

P = argparse.ArgumentParser()
P.add_argument("tree")
P.add_argument("tmp_parent")
P.add_argument("scenarios", nargs="*")
P.add_argument("--saved-state")
OPTS = P.parse_args()

TREE = Path(OPTS.tree).resolve()
sys.path.insert(0, str(TREE / "test" / "shiploop_e2e"))
_spec = importlib.util.spec_from_file_location("sailtest", TREE / "test" / "shiploop-e2e-sail.test.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
voyage, git_ops, triage = T.voyage, T.git_ops, T.triage
_git = T._git


class Killed(BaseException):
    """Stands for SIGKILL: the probe restores the state file as it was on disk before `finally` ran."""


def minor(case: str) -> dict:
    return {
        "id": f"D-minor-{case}", "title": f"Minor fix on {case}",
        "evidence": [{"reference": "result.json", "observation": "o", "interpretation": "i"}],
        "mission_anchor": {"clause_id": "S-1", "relationship": "supports", "challenge": ""},
        "materiality": "minor", "confidence": "high", "potential_impact": "small", "alternatives": ["none"],
        "next_experiment": "none", "target": "shiploop", "files": ["skills/shiploop/SKILL.md"],
        "proposal": "tweak wording", "implementation_eligible": True, "proposed_disposition": "implement",
    }


def material(did: str) -> dict:
    d = minor(did)
    d.update(id=did, title=f"Material finding {did}", materiality="material", potential_impact="high",
             next_experiment="re-run", proposal="fix it")
    return d


def write_result(rdir: Path, case: str, passed: bool = True) -> None:
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "work" / ".git").mkdir(parents=True, exist_ok=True)
    (rdir / "result.json").write_text(json.dumps({
        "case": case, "pass": passed, "host": "antigravity", "model": "m", "effort": None,
        "invoked": {"pass": True}, "plugin": {"pass": True},
        "process": {"status": "exited", "returncode": 0, "elapsed_seconds": 1.0},
        "shiploop": {"status": "done", "stage": "handoff", "report_html": "report.html"},
        "cli": {"num_turns": 3, "cost_usd": 0.01}, "checks": [{"command": "true", "pass": passed}],
    }), encoding="utf-8")
    exp = rdir / "review-export"
    exp.mkdir(parents=True, exist_ok=True)
    (exp / "review-export.json").write_text(json.dumps({"docs": {"runs": {f"{case}-key": {"ok": True}}}}),
                                            encoding="utf-8")


class Harness:
    """One temporary repo and campaign; counts launches, reviews and fixes."""

    def __init__(self, base: Path, cases: str):
        self.repo, _ = T._init_temp_repo(base)
        self.out = base / "campaign"
        self.cases = cases
        self.launches: list[str] = []
        self.reviews: list[str] = []
        self.fixes: list[dict] = []
        self.kill_at: str | None = None
        self.snapshot: str | None = None
        self.review_plan: dict[str, list[dict]] = {}
        self.disposition = "defer"
        self.signal_in: str | None = None

    def sub(self, cmd, *, cwd, env, log_path, quiet, active_holder):
        case = cmd[cmd.index("--case") + 1]
        rdir = Path(cmd[cmd.index("--output") + 1])
        self.launches.append(rdir.name)
        if self.kill_at == rdir.name:
            self.snapshot = (self.out / "voyage-state.json").read_text(encoding="utf-8")
            rdir.mkdir(parents=True, exist_ok=True)
            raise Killed(rdir.name)
        if self.signal_in == f"run:{rdir.name}":
            signal.raise_signal(signal.SIGINT)
        write_result(rdir, case)
        return 0

    def review(self, run_dir, **_kw):
        self.reviews.append(run_dir.name)
        if self.signal_in == f"review:{run_dir.name}":
            signal.raise_signal(signal.SIGINT)
        return T._make_v2_review(list(self.review_plan.get(run_dir.name, [])))

    def judge(self, _run_dir, rev, **_kw):
        ass = []
        for d in rev.get("discoveries") or []:
            disp = "implement" if d["materiality"] == "material" else self.disposition
            ass.append({"id": d["id"], "status": "supported", "reason": "ok", "evidence": ["result.json"],
                        "disposition": disp})
        return T._make_verdict(rev, ass)

    def recording_fix(self, worktree, *, stage, mode, findings, cycle_num, case, **kw):
        self.fixes.append({
            "case": case, "cycle": cycle_num, "mode": mode, "ids": [f["id"] for f in findings],
            "head": _git(worktree, "rev-parse", "HEAD"),
            "dirty": _git(worktree, "status", "--porcelain=v1", "--untracked-files=no"),
            "stale_plan": (stage / "fix-plan.md").exists(),
        })
        skill = worktree / "skills" / "shiploop" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + f"fixed {case} c{cycle_num}\n", encoding="utf-8")
        _git(worktree, "add", "skills/shiploop/SKILL.md")
        _git(worktree, "commit", "-q", "-m", f"fix: {case} c{cycle_num}")
        return {"status": "applied", "mode": mode, "commit": _git(worktree, "rev-parse", "--short", "HEAD")}

    def run(self, fix_fn, *, resume=False, **over):
        args = T._sample_args(cases=self.cases, output=self.out, resume=resume, quiet=False, **over)
        buf = io.StringIO()
        rc: object
        plugin = self.repo / "plugins" / "shiploop"
        with mock.patch.object(voyage, "_build_worktree_plugin", return_value=plugin), redirect_stdout(buf):
            try:
                rc = voyage.run_voyage(
                    args, repo_root=self.repo, run_subprocess_fn=self.sub, review_fn=self.review,
                    judge_fn=self.judge, fix_fn=fix_fn,
                    hub_start_fn=lambda *a, **k: None, hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            except Killed as exc:
                rc = f"killed at {exc}"
            except Exception as exc:  # noqa: BLE001 - the probe reports what escaped
                rc = f"raised {type(exc).__name__}: {exc}"
        banners = [ln.split("[sail] ", 1)[1] for ln in buf.getvalue().splitlines() if "[sail] " in ln]
        keep = ("RESUMED", "ROLLED_BACK", "SYNCED", "TRIAGE", "FIXING", "PLANNING_FIXING", "HALT", "ADVANCING",
                "RE_ITERATING", "LAUNCHING", "CONFIRMATION", "RECOVERED", "PASS", "DONE")
        banners = [b.replace(str(self.out), "<campaign>") for b in banners if b.startswith(keep)]
        return rc, banners

    def state(self) -> dict:
        return json.loads((self.out / "voyage-state.json").read_text(encoding="utf-8"))

    def move_main(self, name="README.md"):
        (self.repo / name).write_text("main moved on\n", encoding="utf-8")
        _git(self.repo, "add", name)
        _git(self.repo, "commit", "-q", "-m", "docs: main moved on")


def dying_fix(info: dict, *, commit=True, uncommitted=True):
    def fn(worktree, *, stage, **_kw):
        info["pre"] = _git(worktree, "rev-parse", "HEAD")
        stage.mkdir(parents=True, exist_ok=True)
        (stage / "fix-plan.md").write_text("# plan of the session that died\n", encoding="utf-8")
        skill = worktree / "skills" / "shiploop" / "SKILL.md"
        if commit:
            skill.write_text("# partial improver commit\n", encoding="utf-8")
            _git(worktree, "add", "skills/shiploop/SKILL.md")
            _git(worktree, "commit", "-q", "-m", "improver: partial work")
        info["partial"] = _git(worktree, "rev-parse", "HEAD")
        if uncommitted:
            skill.write_text("# uncommitted improver edit\n", encoding="utf-8")
        raise RuntimeError("improver session died")
    return fn


def reachable(wt: Path, sha: str, tip: str = "HEAD") -> bool:
    return git_ops.git_run(wt, "merge-base", "--is-ancestor", sha, tip).returncode == 0


def att_summary(st: dict) -> list:
    rows = []
    for r in st["rungs"]:
        for a in r.get("attempts") or []:
            fx = a.get("fix")
            rows.append((r["case"], r.get("status"), a.get("cycle"), (a.get("triage") or {}).get("action"),
                         fx.get("status") if isinstance(fx, dict) else fx, "interrupted_fix" in a))
    return rows


def show(title: str, **kv) -> None:
    print(f"\n=== {title}")
    for k, v in kv.items():
        if isinstance(v, list) and v and isinstance(v[0], str) and k == "banners":
            print(f"{k}:")
            for b in v:
                print(f"    {b}")
        else:
            print(f"{k}: {v}")


def fix_rows(h: Harness, wt: Path | None = None) -> list:
    return [(f["case"], f["cycle"], f["mode"], f["head"][:8], "dirty" if f["dirty"] else "clean",
             "stale_plan" if f["stale_plan"] else "-") for f in h.fixes]


# ---------------------------------------------------------------- scenarios

def a_interrupted(base: Path, *, mode: str, main_moves: bool) -> None:
    h = Harness(base, "hello")
    if mode == "trivial":
        h.review_plan = {"hello-c1": [minor("hello")]}
    else:
        h.review_plan = {"hello-c1": [material("D-A"), material("D-B")]}
    info: dict = {}
    rc1, _b1 = h.run(dying_fix(info))
    st1 = h.state()
    wt = Path(st1["worktree"])
    on_disk_fix = st1["rungs"][0]["attempts"][0]["fix"]
    if main_moves:
        h.move_main()
    rc2, b2 = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    show(f"a. {mode} improver cut short, main {'moved' if main_moves else 'unchanged'}, then --resume",
         first_run=(rc1, st1["status"]), fix_on_disk_after_crash=on_disk_fix,
         resume_rc=rc2, banners=b2, launches=h.launches, fix_calls=fix_rows(h),
         pre_fix_sha=info["pre"][:8],
         pre_fix_sha_is_ancestor_of_refix_head=bool(h.fixes) and reachable(wt, info["pre"], h.fixes[0]["head"]),
         partial_commit_reachable_from_HEAD=reachable(wt, info["partial"]) if info["partial"] != info["pre"] else "n/a",
         final_status=st2["status"], total_fixes=st2["total_fixes"], attempts=att_summary(st2),
         interrupted_fix=st2["rungs"][0]["attempts"][0].get("interrupted_fix"),
         confirmation_smoke=st2.get("confirmation_smoke"))


def a_legacy_local_state(base: Path, *, commit: bool, uncommitted: bool, main_moves: bool) -> None:
    """A voyage of the local line cut short in its improver: no in_progress marker (fix null), pre_fix_sha set."""
    h = Harness(base, "hello")
    h.review_plan = {"hello-c1": [material("D-A")]}
    info: dict = {}
    h.run(dying_fix(info, commit=commit, uncommitted=uncommitted))
    st = h.state()
    att = st["rungs"][0]["attempts"][0]
    att["fix"] = None  # what the local line left on disk: it wrote no marker
    att["pre_fix_sha"] = info["pre"]
    (h.out / "voyage-state.json").write_text(json.dumps(st), encoding="utf-8")
    wt = Path(st["worktree"])
    if main_moves:
        h.move_main()
    rc, b = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    show(f"a-legacy. local-line state (fix null), improver left commit={commit} uncommitted={uncommitted}, "
         f"main {'moved' if main_moves else 'unchanged'}",
         resume_rc=rc, banners=b, launches=h.launches, fix_calls=fix_rows(h),
         partial_commit_reachable_from_HEAD=reachable(wt, info["partial"]) if commit else "n/a",
         final_status=st2["status"], stop_reason=st2.get("stop_reason"))


def b_recorded_triage(base: Path) -> None:
    h = Harness(base, "hello")
    h.review_plan = {"hello-c1": [material("D-A"), material("D-B")]}
    rc1, _ = h.run(h.recording_fix, max_cycles_per_rung=1)
    st1 = h.state()
    att = st1["rungs"][0]["attempts"][0]
    reviews_before = list(h.reviews)
    rc2, b2 = h.run(h.recording_fix, resume=True, max_cycles_per_rung=3)
    st2 = h.state()
    show("b. halt after triage was recorded (HALT_MAX_CYCLES), then --resume with a higher cap",
         first=(rc1, st1["status"]), recorded_keys=sorted(att.keys()),
         dossier_in_attempt=isinstance(att.get("dossier"), dict),
         resume_rc=rc2, banners=b2, launches=h.launches,
         reviews=reviews_before + ["|resume|"] + h.reviews[len(reviews_before):],
         fix_calls=fix_rows(h), final_status=st2["status"], attempts=att_summary(st2),
         open_defects=[(d["id"], d["status"], d.get("verified_cycle")) for d in st2.get("open_defects") or []])


def c_signal(base: Path, where: str) -> None:
    h = Harness(base, "hello")
    h.review_plan = {"hello-c1": [material("D-A")]}
    h.signal_in = where
    rc1, b1 = h.run(h.recording_fix)
    st1 = h.state()
    fixes_before = len(h.fixes)
    h.signal_in = None
    rc2, b2 = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    show(f"c. SIGINT during {where}",
         rc=rc1, banners_first=b1, fixes_started_before_resume=fixes_before,
         status=(st1["status"], st1.get("stop_reason")), attempts_after_halt=att_summary(st1),
         reviews=h.reviews, resume_rc=rc2, resume_banners=b2, launches=h.launches, fix_calls=fix_rows(h),
         final_status=st2["status"])


def d_trivial_save_gap(base: Path) -> None:
    h = Harness(base, "hello,csv-report")
    h.review_plan = {"hello-c1": [minor("hello")]}
    h.kill_at = "csv-report-c1"
    rc1, _b1 = h.run(h.recording_fix)
    # SIGKILL: the `finally` save never happened; put back what was on disk when csv-report launched.
    (h.out / "voyage-state.json").write_text(h.snapshot, encoding="utf-8")
    st1 = h.state()
    wt = Path(st1["worktree"])
    first_fix_head = _git(wt, "rev-parse", "HEAD")
    h.kill_at = None
    rc2, b2 = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    refs = _git(wt, "for-each-ref", "--format=%(refname)", "refs/shiploop-sail/")
    show("d. trivial fix applied on hello, killed (no save) while csv-report-c1 runs, then --resume",
         first=rc1, on_disk_at_kill=att_summary(st1), total_fixes_on_disk=st1["total_fixes"],
         resume_rc=rc2, banners=b2, launches=h.launches, fix_calls=fix_rows(h),
         first_fix_commit_reachable_from_HEAD=reachable(wt, first_fix_head),
         pinned_refs=refs.split(), final_status=st2["status"], total_fixes=st2["total_fixes"],
         attempts=att_summary(st2))


def e_defer() -> None:
    rev = T._make_v2_review([minor("hello")])
    out = {}
    for disp in ("defer", "implement", "owner_review", "investigate"):
        ver = T._make_verdict(rev, [{"id": "D-minor-hello", "status": "supported", "reason": "ok",
                                     "evidence": ["result.json"], "disposition": disp}])
        res = triage.triage_run({"pass": True}, rev, ver)
        out[disp] = (res["action"], len(res["trivial"]), (ver.get("validity") or {}).get("status"))
    show("e. judge disposition on a supported minor finding, passing run -> triage (action, trivial count, "
         "judge validity)", **out)


def f_rejected_trivial(base: Path) -> None:
    h = Harness(base, "hello")
    h.review_plan = {"hello-c1": [minor("hello")]}

    def rejecting(worktree, **_kw):
        return {"status": "rejected", "mode": "trivial", "reason": "red verification", "rejected_ref": None}

    rc1, _ = h.run(rejecting)
    st1 = h.state()
    rc2, b2 = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    show("f. trivial fix rejected (HALT_VERIFICATION_RED), then --resume (VOYAGE.md: 'the rung is already PASS, "
         "so it advances')",
         first=(rc1, st1["status"], st1["rungs"][0]["status"]), resume_rc=rc2, banners=b2,
         launches=h.launches, reviews=h.reviews, final_status=st2["status"], attempts=att_summary(st2))


def g_started_under_110(base: Path) -> None:
    """A 1.1.0 voyage cut short in a trivial fix: 1.1.0 set the rung PASS before the fix."""
    h = Harness(base, "hello")
    h.review_plan = {"hello-c1": [minor("hello")]}
    info: dict = {}
    h.run(dying_fix(info))
    st = h.state()
    r = st["rungs"][0]
    r["status"] = "PASS"
    st["passed_run_dirs"]["hello"] = r["attempts"][0]["run_dir"]
    st["dirty_fix_since_last_e2e"] = False
    for k in ("open_defects", "holistic_audit", "learning_records", "pre_fix_sha", "dossier"):
        st.pop(k, None)
        r["attempts"][0].pop(k, None)
    (h.out / "voyage-state.json").write_text(json.dumps(st), encoding="utf-8")
    rc, b = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    show("g. state written by 1.1.0, trivial fix cut short (rung already PASS), resumed by the merged engine",
         resume_rc=rc, banners=b, launches=h.launches, fix_calls=fix_rows(h), final_status=st2["status"],
         attempts=att_summary(st2), state_keys_added=sorted(set(st2) - set(st)))


def real_case(base: Path, saved: Path) -> None:
    """12-04 check: the third voyage's state cut back to its checkers-c3 halt, resumed with fakes."""
    src = json.loads(saved.read_text(encoding="utf-8"))
    h = Harness(base, "hello")
    wt, branch = git_ops.create_worktree(h.repo, "realcase")
    st = json.loads(json.dumps(src))
    st.update(worktree=str(wt), branch=branch, campaign_id="realcase", status="HALT_INTERRUPTED",
              stop_reason="interrupted by signal", hub_url=None)
    live = h.out / "live"
    for r in st["rungs"]:
        for a in r.get("attempts") or []:
            a["run_dir"] = str(live / Path(a["run_dir"]).name)
    chk = next(r for r in st["rungs"] if r["case"] == "checkers")
    chk["attempts"] = chk["attempts"][:-1]  # drop the attempt written after the halt
    chk["status"] = "pending"
    st["passed_run_dirs"] = {c: str(live / Path(p).name) for c, p in st["passed_run_dirs"].items() if c != "checkers"}
    for c, p in st["passed_run_dirs"].items():
        write_result(Path(p), c)
    for d in ("live", "logs", "stages"):
        (h.out / d).mkdir(parents=True, exist_ok=True)
    (h.out / "voyage-state.json").write_text(json.dumps(st), encoding="utf-8")
    last = chk["attempts"][-1]
    print("\n=== 5. real case: third voyage cut back to its checkers-c3 halt, resumed with fakes")
    print(f"recorded c3 attempt: action {last['triage']['action']} valid {last['triage'].get('assessment_valid')} "
          f"fix {last['fix']} record_ids key present: {'record_ids' in last}")
    calls: list = []

    def fix(worktree, *, case, cycle_num, mode, findings, record_ids, **_kw):
        calls.append({"case": case, "cycle": cycle_num, "mode": mode, "ids": [f["id"] for f in findings],
                      "record_ids": list(record_ids)})
        return {"status": "applied", "mode": mode, "commit": "abc1234"}

    rc, b = h.run(fix, resume=True)
    st2 = h.state()
    for line in b:
        print(f"[sail] {line}")
    print("rc", rc, "status", st2["status"], "stop_reason", st2.get("stop_reason"))
    print("launches", h.launches)
    print("fix_fn calls", calls)
    print("checkers attempts", [(a["cycle"], a["triage"]["action"], (a.get("fix") or {}).get("status"))
                                for a in next(r for r in st2["rungs"] if r["case"] == "checkers")["attempts"]])
    print("live dirs", sorted(p.name for p in live.iterdir()))
    print("holistic_audit gate_pass", (st2.get("holistic_audit") or {}).get("gate_pass"))


def old_engine_check(base: Path) -> None:
    """12-04 check 2, repeated: the dying improver of the rollback test, resumed (main moved on)."""
    h = Harness(base, "hello")
    h.review_plan = {"hello-c1": [material("D-A"), material("D-B")]}
    info: dict = {}
    h.run(dying_fix(info))
    st = h.state()
    print("\n=== 5. interrupted fix (12-04 'old engine' check), repeated on this engine")
    print("after crash: status", st["status"], "fix", st["rungs"][0]["attempts"][0]["fix"])
    h.move_main()
    h.launches.clear()
    h.launches.append("hello-c1")  # the first run's launch, as the 12-04 output counted it
    rc, _ = h.run(h.recording_fix, resume=True)
    st2 = h.state()
    wt = Path(st2["worktree"])
    print("resume rc", rc, "status", st2["status"], "launches", h.launches)
    print("partial improver commit reachable from sail branch HEAD after resume:", reachable(wt, info["partial"]))
    print("live dirs:", sorted(p.name for p in (h.out / "live").iterdir()))


SCEN = {
    "a1": lambda b: a_interrupted(b, mode="trivial", main_moves=False),
    "a2": lambda b: a_interrupted(b, mode="trivial", main_moves=True),
    "a3": lambda b: a_interrupted(b, mode="nontrivial", main_moves=False),
    "a4": lambda b: a_interrupted(b, mode="nontrivial", main_moves=True),
    "aL1": lambda b: a_legacy_local_state(b, commit=True, uncommitted=False, main_moves=False),
    "aL2": lambda b: a_legacy_local_state(b, commit=True, uncommitted=False, main_moves=True),
    "aL3": lambda b: a_legacy_local_state(b, commit=False, uncommitted=True, main_moves=False),
    "b": b_recorded_triage,
    "c1": lambda b: c_signal(b, "review:hello-c1"),
    "c2": lambda b: c_signal(b, "run:hello-c1"),
    "d": d_trivial_save_gap,
    "e": lambda _b: e_defer(),
    "f": f_rejected_trivial,
    "g": g_started_under_110,
    "old": old_engine_check,
}


def main() -> int:
    names = OPTS.scenarios or list(SCEN)
    if OPTS.saved_state and "real" not in names:
        names.append("real")
    for name in names:
        with tempfile.TemporaryDirectory(dir=OPTS.tmp_parent) as tmp:
            base = Path(tmp).resolve()
            try:
                if name == "real":
                    real_case(base, Path(OPTS.saved_state))
                else:
                    SCEN[name](base)
            except Exception as exc:  # noqa: BLE001 - report and go on to the next scenario
                print(f"\n=== {name}: probe error {type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
