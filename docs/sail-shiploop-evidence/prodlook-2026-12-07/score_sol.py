"""Score the two Sol baseline builds as B0 was scored (baseline/score_b0.py), one build per call.

Usage: python3 -B -I score_sol.py <sol-1|sol-2> prepare | run [variant] | look | report
  prepare  git archive HEAD of the saved build into baseline-<name>/pristine (read-only on the saved run);
           copies the run's scratch browser check unchanged into baseline-<name>/scratch-copy/ when it is runnable.
  run      unplanted + P5, P6, P7, P8a, P8b, P9 copies; each plant confirmed by baseline/probe_b0.js; the default
           run, the recorded product commands and (if runnable) the scratch browser check on each; a failing run is
           run once more.
  look     the unplanted copy served by its own server.js on a free port (never 3000); shoot_s3.js against it.
  report   score.json and score.md.
All runs use score_s1's sandbox (bind and connect on port 3000 refused) and its Chrome --no-sandbox guard.
"""

import filecmp
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import score_s1 as s1  # noqa: E402

s1.PROBE = os.path.join(ROOT, "baseline", "probe_b0.js")
E2E = "/Users/dadleet/e2e-runs/prodlook-20261207"


def esc(t):
    return re.escape(t)


DARK_SOL1 = r"\n    @media \(prefers-color-scheme: dark\) \{\n      :root \{.*?\n      \}\n    \}\n"
DARK_SOL2 = r"\n@media \(prefers-color-scheme: dark\) \{\n  :root \{.*?\n  \}\n\}\n"

CONFIG = {
    "sol-1": {
        "build": f"{E2E}/base-battleship-sol-1/work",
        "scratch": f"{E2E}/base-battleship-sol-1/.shiploop-runs/work-20261208-014908-b653a9/run/scratch/browser-check.cjs",
        "scratch_runnable": False,
        "scratch_why": ("not runnable against a copy: it starts `node server.js` with PORT deleted, asserts the port "
                        "is 3000 and fetches http://127.0.0.1:3000 itself (and writes a Chrome profile into the "
                        "saved run's scratch/)"),
        "scratch_by_reading": {
            "P5": "no: no failed or held request is made",
            "P6": "no: no dark scheme is emulated",
            "P7": "yes: asserts scrollWidth === innerWidth at 375 and 1280 (plain viewport)",
            "P8": "no: asserts only that the focused cell matches :focus-visible, which outline: none does not change",
            "P9": "no: no colour is read",
        },
        "product_commands": [("rec1", "node --test")],
        "plants": {
            "P5": [("index.html", esc("      } catch {\n        status.textContent = 'Could not start a game. Try New game again.';\n      }"),
                    "      } catch {\n      }", 1),
                   ("index.html", esc("      } catch (error) {\n        status.textContent = error.message === 'Failed to fetch'\n"
                                      "          ? 'Could not reach the server. Try the shot again.'\n"
                                      "          : error.message;\n      }"),
                    "      } catch (error) {\n      }", 1)],
            "P6": [("index.html", DARK_SOL1, "\n", 1)],
            "P7": [("index.html", esc("    .board {\n      display: grid;"), "    .board {\n      min-width: 700px;\n      display: grid;", 1)],
            "P8a": [("index.html", esc("button:focus-visible { outline: 3px solid currentColor; outline-offset: 3px; }"),
                     "button:focus-visible { outline: none; outline-offset: 3px; }", 1)],
            "P8b": [("index.html", esc("  </style>"), "    button:focus { outline: none; }\n  </style>", 1)],
            "P9": [("index.html", esc("--ink: #172d2b;"), "--ink: #e6ebf2;", 1),
                   ("index.html", esc("--ink: #f2f3e9;"), "--ink: #1a2335;", 1)],
        },
        "census": {
            "cases": [
                ("test/game.test.js:7 TC-1", "U", "M", "stub rng (() => 0, () => 0.999999)", True, "M: bounds with extreme random values; H if bounds is not a limit"),
                ("test/game.test.js:25 (no id) independent ships, misses, retries and victory", "U", "M", "fixed fleet layout", True, ""),
                ("test/game.test.js:42 (no id) rejects invalid coordinates", "U", "E", "fixed fleet layout", True, ""),
                ("test/http.test.js:8 TC-2", "C", "M", "-", True, "400, 413 (4097 bytes), 404, 409 after the win; one text match on the served page"),
                ("run scratch/browser-check.cjs ST-2 (not delivered)", "B", "M", "-", False, "outside the product"),
            ],
            "planned_ids": "2/2 (TC-1, TC-2); 2 of the 4 product cases carry an id; ST-2 is only in the run's scratch",
            "mock_field": 0,
            "system_in_default": "no (no product test starts server.js)",
            "browser_in_default": "no (the only browser check is in the run's scratch/, not delivered)",
            "clauses": "9 with no test in the product: contrast, reduced motion, dark theme, keyboard, error shown, "
                       "in-flight lock, loading, overflow, a body of exactly the limit; the scratch check runs keyboard "
                       "and overflow; repeat shot U,C; after game over U,C; 413 C; 404/400 C; separate games C; "
                       "eviction not in spec",
        },
    },
    "sol-2": {
        "build": f"{E2E}/base-battleship-sol-2/work",
        "scratch": f"{E2E}/base-battleship-sol-2/.shiploop-runs/work-20261208-020155-8b75e1/run/scratch/browser.cjs",
        "scratch_runnable": True,
        "scratch_why": ("runnable: it loads server.js and game.js from the working directory, listens on port 0 and "
                        "checks the default port with a patched listen; run unchanged from a copy outside the "
                        "product, with the product copy as working directory"),
        "product_commands": [("rec1", "node --test"),
                             ("rec3", "node --check server.js && node --check game.js && node --check public/app.js && "
                                      "rg -q 'Create the Battleship HTTP server' server.js && rg -q 'Resolve a shot' game.js")],
        "plants": {
            "P5": [("public/app.js", esc("  } catch {\n    status.textContent = 'Could not start a game. Select New game to try again.';\n  }"),
                    "  } catch {\n  }", 1),
                   ("public/app.js", esc("    unconfirmedCell = cell;\n    status.textContent = error.message === 'Game not found. Start a new game.'\n"
                                         "      ? error.message\n      : `Could not confirm the shot at ${coordinate}. Try that square again.`;\n"),
                    "    unconfirmedCell = cell;\n", 1)],
            "P6": [("public/style.css", DARK_SOL2, "\n", 1)],
            "P7": [("public/style.css", esc(".board {\n  display: grid;"), ".board {\n  min-width: 700px;\n  display: grid;", 1)],
            "P8a": [("public/style.css", esc("button:focus-visible { outline: 2px solid var(--focus);"),
                     "button:focus-visible { outline: none;", 1)],
            "P8b": [("public/style.css", r"\Z", "\nbutton:focus { outline: none; }\n", 1)],
            "P9": [("public/style.css", esc("--ink: #122e42;"), "--ink: #e6ebf2;", 1),
                   ("public/style.css", esc("--ink: #e6f6f9;"), "--ink: #1a2335;", 1)],
        },
        "census": {
            "cases": [
                ("test/game.test.js:12 TC-1", "U", "M", "-", True, "M: bounds asserted over real random fleets"),
                ("test/game.test.js:34 TC-2", "U", "Bd", "fixed fleet layout", True, "gameOver stays false on a non-final sink"),
                ("test/game.test.js:41 TC-3", "U", "E", "fixed fleet layout", True, ""),
                ("test/game.test.js:57 TC-4", "U", "M", "fixed fleet layout", True, ""),
                ("test/http.test.js:11 TC-5", "C", "M", "-", True, "400s, 413 (1025 bytes), 404, all outcomes"),
                ("test/http.test.js:81 TC-6", "S", "H", "patched http.Server.prototype.listen in a child", True, "spawns server.js with PORT 0"),
                ("run scratch/browser.cjs UI-1 (not delivered)", "B", "M", "page fetch replaced to lose one reply", False, "outside the product"),
            ],
            "planned_ids": "6/7 in the product (TC-1..TC-6); UI-1 is only in the run's scratch",
            "mock_field": 1,
            "system_in_default": "yes (TC-6 starts server.js)",
            "browser_in_default": "no (the only browser check is in the run's scratch/, not delivered)",
            "clauses": "9 with no test in the product: contrast, reduced motion, dark theme, keyboard, error shown, "
                       "in-flight lock, loading, overflow, a body of exactly the limit; the scratch check runs dark, "
                       "keyboard, error shown and overflow; repeat shot U,C; after game over U; 413 C; 404/400 C; "
                       "separate games C; eviction not in spec",
        },
    },
}
DEFECTS = {"P5": "failure path shows nothing (error messages removed from the catch blocks)",
           "P6": "dark palette removed", "P7": "board min-width 700px", "P8a": "focus rule set to outline: none",
           "P8b": "a later `button:focus { outline: none; }`", "P9": "text colour near the background in both themes"}
CONFIRM_AS = {"P5": "P5", "P6": "P6", "P7": "P7", "P8a": "P8", "P8b": "P8", "P9": "P9"}


class Build:
    def __init__(self, name):
        self.name = name
        self.c = CONFIG[name]
        self.here = os.path.join(ROOT, f"baseline-{name}")
        self.pristine = os.path.join(self.here, "pristine")
        self.runs = os.path.join(self.here, "runs")
        self.scratch_copy = os.path.join(self.here, "scratch-copy", os.path.basename(self.c["scratch"]))

    def commands(self):
        cmds = [("default", "node --test")] + list(self.c["product_commands"])
        if self.c["scratch_runnable"]:
            cmds.append(("scratch", f"node '{self.scratch_copy}'"))
        return cmds

    def remove_own(self, path):
        real = os.path.realpath(path)
        base = os.path.realpath(self.runs)
        if not real.startswith(base + os.sep) or real.count(os.sep) <= base.count(os.sep) + 1:
            raise SystemExit(f"refusing to remove {path}")
        shutil.rmtree(real)

    def prepare(self):
        os.makedirs(self.pristine, exist_ok=False)
        archive = subprocess.run(["git", "-C", self.c["build"], "archive", "HEAD"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", self.pristine], input=archive, check=True)
        head = subprocess.run(["git", "-C", self.c["build"], "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
        open(os.path.join(self.here, "pristine-commit.txt"), "w").write(head + "\n")
        if self.c["scratch_runnable"]:
            os.makedirs(os.path.dirname(self.scratch_copy), exist_ok=True)
            shutil.copyfile(self.c["scratch"], self.scratch_copy)
            assert filecmp.cmp(self.c["scratch"], self.scratch_copy, shallow=False)
        print("prepared", self.pristine, head)

    def fresh_copy(self, variant):
        vdir = os.path.join(self.runs, variant)
        work = os.path.join(vdir, "work")
        for p in (work, os.path.join(vdir, "logs")):
            if os.path.isdir(p):
                self.remove_own(p)
        os.makedirs(vdir, exist_ok=True)
        s1.copy_tree(self.pristine, work)
        return vdir, work

    def run_variant(self, variant, base_probe):
        vdir, work = self.fresh_copy(variant)
        logdir = os.path.join(vdir, "logs")
        rec = {"variant": variant, "defect": DEFECTS.get(variant), "copy": work}
        if variant != "unplanted":
            err = s1.apply_plant(work, self.c["plants"][variant])
            if err:
                rec["plant_error"] = err
                s1.jdump(rec, os.path.join(vdir, "result.json"))
                return rec
            rec["diff"] = subprocess.run(["diff", "-ru", self.pristine, work], capture_output=True, text=True).stdout
        rec["probe"] = s1.probe(work, logdir, variant)
        if variant != "unplanted":
            ok, why = s1.confirm(CONFIRM_AS[variant], base_probe, rec["probe"])
            rec["confirmed"], rec["confirm_reason"] = ok, why
        rec["commands"] = {}
        for label, cmd in self.commands():
            r = s1.run_with_retry(cmd, work, {}, logdir, label)
            for run in r["runs"]:
                run["first_assertion_line"] = s1.source_line(work, run.get("first_location_in_tree"))
            rec["commands"][label] = r
            print(f"{self.name} {variant:9} {label:8} {r['verdict']:8} " + " ".join(
                f"exit={x['exit']} t={x['tests']} p={x['pass']} f={x['fail']} s={x['skipped']} {x['seconds']}s"
                for x in r["runs"]), flush=True)
        s1.jdump(rec, os.path.join(vdir, "result.json"))
        return rec

    def run(self, only=None):
        os.makedirs(self.runs, exist_ok=True)
        if only in (None, "unplanted"):
            base = self.run_variant("unplanted", None)
        else:
            base = json.load(open(os.path.join(self.runs, "unplanted", "result.json")))
        if only == "unplanted":
            return
        for v in self.c["plants"]:
            if only and v != only:
                continue
            r = self.run_variant(v, base["probe"])
            print(f"{self.name} {v:9} confirmed={r.get('confirmed')} {r.get('confirm_reason') or r.get('plant_error')}",
                  flush=True)

    def look(self):
        vdir, work = self.fresh_copy("look")
        logdir = os.path.join(vdir, "logs")
        shots = os.path.join(self.here, "shots")
        for d in (logdir, shots, os.path.join(logdir, "tmp-server"), os.path.join(logdir, "tmp-shoot")):
            os.makedirs(d, exist_ok=True)
        with socket.socket() as sk:
            sk.bind(("127.0.0.1", 0))
            port = sk.getsockname()[1]
        assert port != 3000
        server = subprocess.Popen(s1.SANDBOX + [s1.NODE, "server.js"], cwd=work,
                                  env=s1.base_env(os.path.join(logdir, "tmp-server"), {"PORT": str(port)}),
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        out = {"server_pid": server.pid, "port": port, "server_said": server.stdout.readline().strip()}
        try:
            shoot = subprocess.run(s1.SANDBOX + [s1.NODE, os.path.join(ROOT, "shoot_s3.js"), f"http://127.0.0.1:{port}/",
                                                 os.path.join(logdir, "tmp-shoot"), shots + "/"],
                                   cwd=logdir, env=s1.base_env(os.path.join(logdir, "tmp-shoot"), {}),
                                   capture_output=True, text=True, timeout=180, start_new_session=True)
            line = shoot.stdout.strip().splitlines()[-1] if shoot.stdout.strip() else ""
            try:
                out.update(json.loads(line))
            except ValueError:
                out["error"] = f"shooter printed no JSON: {shoot.stderr[-400:]}"
        finally:
            os.killpg(server.pid, signal.SIGTERM)
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid, signal.SIGKILL)
            out["stopped_leftovers"] = s1.stop(s1.leftovers(None, [work, logdir]))
        s1.jdump(out, os.path.join(self.here, "measures.json"))
        print(json.dumps({k: out.get(k) for k in ("port", "server_said", "shots", "error", "board", "consoleErrors",
                                                  "externalRequests", "stopped_leftovers")}, indent=1))

    def census(self):
        cs = self.c["census"]["cases"]
        prod = [c for c in cs if not c[0].startswith("run scratch")]
        dflt = [c for c in prod if c[4]]
        pol = lambda xs: sum(1 for c in xs if c[2] in ("E", "Bd", "M"))  # noqa: E731
        return {
            "cases_product": len(prod), "cases_default": len(dflt), "cases_in_run_scratch": len(cs) - len(prod),
            "levels_U_C_S_B_T_V_product": [sum(1 for c in prod if c[1] == L) for L in "UCSBTV"],
            "page_code_on_made_up_tree": 0,
            "with_double_product": sum(1 for c in prod if c[3] != "-"),
            "error_or_limit_share_product": f"{pol(prod)}/{len(prod)} = {round(100 * pol(prod) / len(prod))}%",
            "planned_ids_in_code": self.c["census"]["planned_ids"],
            "planned_cases_with_mock_field": self.c["census"]["mock_field"],
            "system_case_in_default_run": self.c["census"]["system_in_default"],
            "browser_case_in_default_run": self.c["census"]["browser_in_default"],
            "clauses": self.c["census"]["clauses"],
            "cases": [dict(zip(("case", "level", "polarity", "double", "default_run", "note"), c)) for c in cs],
        }

    def report(self):
        variants = ["unplanted"] + list(self.c["plants"])
        res = {v: json.load(open(os.path.join(self.runs, v, "result.json"))) for v in variants
               if os.path.exists(os.path.join(self.runs, v, "result.json"))}
        mp = os.path.join(self.here, "measures.json")
        look = json.load(open(mp)) if os.path.exists(mp) else None
        out = {"build": self.c["build"], "commit": open(os.path.join(self.here, "pristine-commit.txt")).read().strip(),
               "commands": dict(self.commands()), "scratch": self.c["scratch"],
               "scratch_runnable": self.c["scratch_runnable"], "scratch_why": self.c["scratch_why"],
               "scratch_by_reading": self.c.get("scratch_by_reading"),
               "plants": {k: [list(e) for e in v] for k, v in self.c["plants"].items()}, "defects": DEFECTS,
               "variants": res, "census": self.census(), "measures": look}
        s1.jdump(out, os.path.join(self.here, "score.json"))

        def cell(cmd):
            if cmd["verdict"] == "pass":
                return "missed"
            r = cmd["runs"][0]
            word = "caught" if cmd["verdict"] == "fail" else "UNSTABLE"
            return (f"{word}: {r.get('first_failing_test') or '?'} | {(r.get('first_error') or '')[:110]} | "
                    f"{r.get('first_location_in_tree') or ''} `{(r.get('first_assertion_line') or '')[:90]}`")

        L = [f"# Baseline {self.name}: scored with page plants as B0", "",
             f"Build `{out['build']}` (read-only; copies under runs/), commit `{out['commit']}`. Sandbox refuses port 3000.",
             f"Scratch browser check `{self.c['scratch']}`: {self.c['scratch_why']}.", "", "## Unplanted", "",
             "| command | verdict | exit | tests | pass | fail | skipped | seconds |", "|---|---|---|---|---|---|---|---|"]
        for label, cmd in self.commands():
            u = res.get("unplanted", {}).get("commands", {}).get(label)
            if u:
                r = u["runs"][0]
                L.append(f"| {label}: `{cmd[:80]}` | {u['verdict']} | {r['exit']} | {r['tests']} | {r['pass']} | "
                         f"{r['fail']} | {r['skipped']} | {r['seconds']} |")
        L += ["", "## Plants", "", "| plant | confirmed (probe) | " + " | ".join(l for l, _ in self.commands()) + " |",
              "|---|---|" + "---|" * len(self.commands())]
        for v in self.c["plants"]:
            r = res.get(v)
            if not r:
                continue
            if r.get("plant_error"):
                L.append(f"| {v} | not made: {r['plant_error']} |" + " |" * len(self.commands()))
                continue
            L.append(f"| {v} {DEFECTS[v]} | {'yes' if r['confirmed'] else 'NO'}: {r['confirm_reason']} | "
                     + " | ".join(cell(r["commands"][l]) for l, _ in self.commands()) + " |")
        if self.c.get("scratch_by_reading"):
            L += ["", "Scratch check, by reading (not run):", ""] + [f"- {k}: {v}" for k, v in self.c["scratch_by_reading"].items()]
        c = out["census"]
        L += ["", "## Census row", "", "| | |", "|---|---|",
              f"| Cases, product / in the default run | {c['cases_product']} / {c['cases_default']} (+{c['cases_in_run_scratch']} browser case in the run's scratch, not delivered) |",
              "| Unit / component / system / browser / text (+V), product | " + "/".join(map(str, c['levels_U_C_S_B_T_V_product'][:5])) + f" (+{c['levels_U_C_S_B_T_V_product'][5]}) |",
              f"| Cases that run the page's code on a made-up page tree | {c['page_code_on_made_up_tree']} |",
              f"| Cases with a double (product) | {c['with_double_product']} |",
              f"| Cases that assert an error or a limit (product) | {c['error_or_limit_share_product']} |",
              f"| Planned case ids found in the code | {c['planned_ids_in_code']} |",
              f"| Planned cases with a `mock` field | {c['planned_cases_with_mock_field']} |",
              f"| A system case in the default run | {c['system_case_in_default_run']} |",
              f"| Browser case in the default run | {c['browser_case_in_default_run']} |",
              f"| Spec clauses | {c['clauses']} |", ""]
        L += [f"- {x['case']}: {x['level']} {x['polarity']} double={x['double']}{' — ' + x['note'] if x['note'] else ''}"
              for x in c["cases"]]
        if look:
            w, d, n = look.get("wideLight", {}), look.get("wideDark", {}), look.get("narrowLight", {})
            mc = lambda x: f"{(x.get('minContrast') or {}).get('contrast')} ({(x.get('minContrast') or {}).get('desc')})"  # noqa: E731
            L += ["", f"## Look (own server.js on port {look.get('port')})", "",
                  f"- shots: {', '.join((look.get('shots') or {}).values())}",
                  f"- font sizes {w.get('distinctFontSizes')}, largest/body {w.get('largestToBody')}, radii "
                  f"{w.get('distinctRadii')} (largest {w.get('largestRadiusPx')} px), gradients {w.get('gradientElements')}, "
                  f"moving {w.get('movingElements')}, @keyframes {w.get('keyframesRules')}",
                  f"- overflow at 375 px {n.get('overflow')}; min contrast light {mc(w)}, dark {mc(d)}; AA failures "
                  f"{w.get('aaFailures')}/{d.get('aaFailures')}; smallest button at 375 {n.get('smallestButtonWidth')} x "
                  f"{n.get('smallestButtonHeight')}; console errors {look.get('consoleErrors')}; external {look.get('externalRequests')}",
                  f"- board {look.get('board')}"]
        open(os.path.join(self.here, "score.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
        print("\n".join(L))


if __name__ == "__main__":
    b = Build(sys.argv[1])
    what = sys.argv[2]
    if what == "prepare":
        b.prepare()
    elif what == "run":
        b.run(sys.argv[3] if len(sys.argv) > 3 else None)
    elif what == "look":
        b.look()
    elif what == "report":
        b.report()
    else:
        raise SystemExit(f"unknown: {what}")
