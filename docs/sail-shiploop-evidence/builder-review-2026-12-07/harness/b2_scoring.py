"""B2: which files each mutation rule treats as product code, and the saved ratio counted again per rule.

Usage: python3 -I b2_scoring.py <out_json> <rule=export_root> [...] -- <label=run_folder> [...]

Each <export_root> holds test/shiploop_e2e/quality.py of one operator id (js-1, js-2, js-3); the script calls that
module's own ``targets(copy, exclude)`` on the run's saved quality copy (<run_folder>/quality/copy) with the case's
``exclude`` from the newest export's cases.json. Operators and masking are the same in js-1..js-3 (checked by diff),
so a file's saved per_file row (sites, killed, survived, not_run) is the same mutant set under every rule: the ratio
under a rule is the sum over the files that rule keeps. Nothing is run.

For every JavaScript file of the copy outside node_modules, the script also records plain signals used to judge
whether it is a test, check or probe script: assert imports, process exit on failure, child processes, a browser,
mentions in package.json scripts and in README files, and which files require it.
"""

import importlib.util
import json
import re
import sys
from pathlib import Path

SIGNALS = {
    "assert_import": re.compile(r"require\(\s*['\"](?:node:)?assert(?:/strict)?['\"]\s*\)|from\s+['\"](?:node:)?assert"),
    "node_test_import": re.compile(r"require\(\s*['\"]node:test['\"]\s*\)|from\s+['\"]node:test['\"]"),
    "exit_on_failure": re.compile(r"process\.exit\(\s*1\s*\)|process\.exitCode\s*=\s*1"),
    "child_process": re.compile(r"child_process"),
    "browser": re.compile(r"(?i)chrome|chromium|puppeteer|playwright|remote-debugging|devtools"),
    "http_requests": re.compile(r"\bfetch\(|http\.request\(|http\.get\("),
    "listen": re.compile(r"\.listen\("),
}
REQUIRE = re.compile(r"""(?:require\(\s*|from\s+|import\(\s*)['"](\.{1,2}/[^'"]+)['"]""")


def load_quality(root: Path, tag: str):
    path = root / "test" / "shiploop_e2e" / "quality.py"
    saved_path = list(sys.path)
    before = set(sys.modules)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(f"quality_{tag}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.path[:] = saved_path
    for name in set(sys.modules) - before:  # each export's harness modules are its own
        if name != f"quality_{tag}":
            del sys.modules[name]
    return module


def js_files(copy: Path) -> list[str]:
    out = []
    for p in sorted(copy.rglob("*")):
        if p.is_file() and p.suffix in (".js", ".mjs", ".cjs") and "node_modules" not in p.parts:
            out.append(p.relative_to(copy).as_posix())
    return out


def resolve(src: str, target: str, files: set[str]) -> str | None:
    base = Path(src).parent
    cand = (base / target).as_posix()
    parts: list[str] = []
    for part in cand.split("/"):
        if part == "..":
            if parts:
                parts.pop()
        elif part not in (".", ""):
            parts.append(part)
    name = "/".join(parts)
    for option in (name, name + ".js", name + "/index.js"):
        if option in files:
            return option
    return None


def main() -> None:
    args = sys.argv[1:]
    out = Path(args[0])
    sep = args.index("--")
    rules = [a.split("=", 1) for a in args[1:sep]]
    runs = [a.split("=", 1) for a in args[sep + 1:]]
    modules = {tag: load_quality(Path(root), tag) for tag, root in rules}
    cases = json.loads((Path(rules[-1][1]) / "test" / "shiploop_e2e" / "cases.json").read_text())
    cases = cases.get("cases", cases)
    report = {}
    for label, run in runs:
        run_dir = Path(run)
        copy = run_dir / "quality" / "copy"
        result = json.loads((run_dir / "result.json").read_text())
        invocation = json.loads((run_dir / "invocation.json").read_text()) if (run_dir / "invocation.json").is_file() else {}
        case = invocation.get("case") or ("checkers" if "checkers" in run_dir.name else "battleship")
        exclude = list(cases[case]["quality"]["mutation"].get("exclude") or [])
        files = js_files(copy)
        fileset = set(files)
        pkg = copy / "package.json"
        pkg_scripts = json.loads(pkg.read_text()).get("scripts", {}) if pkg.is_file() else {}
        readmes = " ".join(p.read_text(errors="replace") for p in copy.glob("*.md") if p.is_file())
        required_by: dict[str, list[str]] = {f: [] for f in files}
        texts = {f: (copy / f).read_text(errors="replace") for f in files}
        for f, text in texts.items():
            for m in REQUIRE.finditer(text):
                hit = resolve(f, m.group(1), fileset)
                if hit:
                    required_by[hit].append(f)
        per_rule = {tag: sorted(mod.targets(copy, exclude)) for tag, mod in modules.items()}
        mut = (result.get("quality") or {}).get("mutation") or {}
        per_file = mut.get("per_file") or {}
        recount = {}
        for tag, kept in per_rule.items():
            rows = [per_file[f] for f in kept if f in per_file]
            missing = [f for f in kept if f not in per_file]
            k = sum(r["killed"] for r in rows)
            s = sum(r["survived"] for r in rows)
            recount[tag] = {"files": kept, "killed": k, "survived": s,
                            "not_run": sum(r["not_run"] for r in rows),
                            "sites": sum(r["sites"] for r in rows),
                            "ratio": round(k / (k + s), 4) if k + s else None,
                            "files_without_saved_row": missing}
        # check: per_file sums equal saved totals, kills/survivors lists agree with per_file
        check = {}
        if per_file:
            check["per_file_killed_sum_equals_total"] = sum(r["killed"] for r in per_file.values()) == mut.get("killed")
            check["per_file_survived_sum_equals_total"] = sum(r["survived"] for r in per_file.values()) == mut.get("survived")
            by_file_k: dict[str, int] = {}
            for kill in mut.get("kills") or []:
                by_file_k[kill["file"]] = by_file_k.get(kill["file"], 0) + 1
            by_file_s: dict[str, int] = {}
            for surv in mut.get("survivors") or []:
                by_file_s[surv["file"]] = by_file_s.get(surv["file"], 0) + 1
            check["kills_list_matches_per_file"] = all(by_file_k.get(f, 0) == r["killed"] for f, r in per_file.items())
            check["survivors_list_matches_per_file"] = all(by_file_s.get(f, 0) == r["survived"] for f, r in per_file.items())
        signals = {}
        for f in files:
            text = texts[f]
            signals[f] = {
                **{name: bool(rx.search(text)) for name, rx in SIGNALS.items()},
                "in_package_scripts": [k for k, v in pkg_scripts.items() if f in v or Path(f).name in v],
                "in_readme": f in readmes or Path(f).name in readmes,
                "required_by": required_by[f],
                "lines": len(text.splitlines()),
                "under_rule": {tag: f in kept for tag, kept in per_rule.items()},
            }
        report[label] = {
            "run": run, "case": case, "exclude": exclude,
            "saved": {k: mut.get(k) for k in ("observed", "operator_id", "sites", "killed", "survived", "not_run",
                                               "ratio", "loaded_ratio", "reason")},
            "saved_checks": check, "package_scripts": pkg_scripts, "rules": recount, "signals": signals,
        }
    out.write_text(json.dumps(report, indent=2) + "\n")
    for label, r in report.items():
        print(f"== {label} saved {r['saved']['operator_id']} k{r['saved']['killed']} s{r['saved']['survived']} "
              f"r{r['saved']['ratio']} nr{r['saved']['not_run']} checks={r['saved_checks']}")
        for tag, rc in r["rules"].items():
            print(f"   {tag}: {rc['files']} -> {rc['killed']}/{rc['killed'] + rc['survived']} = {rc['ratio']}")


if __name__ == "__main__":
    main()
