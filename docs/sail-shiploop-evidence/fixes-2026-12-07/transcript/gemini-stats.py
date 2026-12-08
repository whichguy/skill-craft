"""Run one test of the hosts file with every os.stat/os.lstat in the test process recorded, each path resolved through its
links at the moment of the call, and count the calls that land under the real home's .gemini folder. Counts only."""
import importlib.util, io, os, sys, threading, unittest
from pathlib import Path
from unittest import mock
worktree, test_name = Path(sys.argv[1]), sys.argv[2]
real_gemini = os.path.realpath(os.path.join(os.path.expanduser("~"), ".gemini"))
os.chdir(worktree)
sys.path.insert(0, str(worktree / "test"))
spec = importlib.util.spec_from_file_location("hosts_tests", worktree / "test" / "shiploop-e2e-hosts.test.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
guard = threading.local()
seen = []  # (named .gemini, resolves under the real ~/.gemini, names brain)
real_stat, real_lstat = os.stat, os.lstat

def note(path):
    if getattr(guard, "busy", False) or not isinstance(path, (str, bytes, os.PathLike)):
        return
    guard.busy = True
    try:
        text = os.fsdecode(path)
        resolved = os.path.realpath(text)
        under = resolved == real_gemini or resolved.startswith(real_gemini + os.sep)
        seen.append((".gemini" in text, under, "brain" in text))
    finally:
        guard.busy = False

def stat(path, *a, **k):
    note(path)
    return real_stat(path, *a, **k)

def lstat(path, *a, **k):
    note(path)
    return real_lstat(path, *a, **k)

suite = unittest.defaultTestLoader.loadTestsFromName(test_name, mod.AntigravityHostTest)
with mock.patch.object(os, "stat", stat), mock.patch.object(os, "lstat", lstat):
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
print(f"test ok={result.wasSuccessful()} stats={len(seen)} naming .gemini={sum(s[0] for s in seen)} "
      f"landing under the real ~/.gemini={sum(s[1] for s in seen)} of them under brain/={sum(s[1] and s[2] for s in seen)}")
