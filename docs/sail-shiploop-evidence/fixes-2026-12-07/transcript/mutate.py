"""Mutation checks of HostTranscriptTest: each mutant of keep_transcript / the hook must turn at least one test red."""
import importlib.util, io, os, shutil, sys, unittest
from pathlib import Path
from unittest import mock
worktree = Path(sys.argv[1])
os.chdir(worktree)
sys.path.insert(0, str(worktree / "test"))
spec = importlib.util.spec_from_file_location("hosts_tests", worktree / "test" / "shiploop-e2e-hosts.test.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
hosts = mod.hosts

def newest(self, env, session_id):
    brain = Path(env["HOME"]) / ".gemini" / "antigravity-cli" / "brain"
    folders = sorted(brain.iterdir(), key=lambda p: max(f.stat().st_mtime for f in p.rglob("*") if f.is_file()))
    return folders[-1] / ".system_generated" / "logs" / "transcript_full.jsonl"

real_keep = hosts.keep_transcript
mutants = {
    "move instead of copy": mock.patch.object(hosts.shutil, "copyfile", shutil.move),
    "newest folder instead of the session id": mock.patch.object(hosts.AntigravityHost, "transcript_path", newest),
    "no copy at a session end in run_agent": mock.patch.object(hosts, "keep_transcript", lambda *a: {}),
    "missing transcript fails silently (no record)": mock.patch.object(
        hosts, "keep_transcript", lambda t, e, f: (lambda r: {} if r.get("host_transcript") is None else r)(real_keep(t, e, f))),
    "hook ignored (every host copies)": mock.patch.object(hosts.Host, "transcript_path", hosts.AntigravityHost.transcript_path),
}
for name, patch in mutants.items():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(mod.HostTranscriptTest)
    with patch:
        result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    print(f"{name}: {len(result.failures) + len(result.errors)} of {result.testsRun} red")
