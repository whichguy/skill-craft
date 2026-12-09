#!/usr/bin/env python3
"""Real file-observer/CLI tests; no browser or model-process claims."""
from __future__ import annotations

import errno
import contextlib
import fcntl
import http.client
import io
import json
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from unittest import mock
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/shiploop/scripts"
sys.path.insert(0, str(SCRIPTS))
import shiploop_navigator as navigator
import shiploop_progress as progress
import shiploop_progress_serve as viewer
import shiploop_store as store

CLI = SCRIPTS / "shiploop"


class RunCase(unittest.TestCase):
    """A run directory with saved state, the CLI, and observers that are stopped at the end of each test."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-progress-runtime-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.state_home = self.base / "state-home"
        env_patch = mock.patch.dict(os.environ, {
            "SHIPLOOP_STATE_HOME": str(self.state_home),
            "XDG_STATE_HOME": str(self.state_home),
        })
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.repo = self.base / "repo with spaces"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        self.run = self.base / "run"
        self.run.mkdir()
        (self.run / ".lock").touch()
        self.state = navigator.new_state(str(self.repo), "Add a progress view", improve_skill="")
        navigator.save(self.run, self.state)
        self.processes = []
        self.addCleanup(self.cleanup_observers)

    def cleanup_observers(self):
        """Stop every progress observer under the temporary folder and wait until each has released its run's lock.

        ``init`` with observation on starts a detached observer in each run folder it makes, not only in ``self.run``.
        An observer writes its pages and status until it releases the lock, so removing the folder before then can
        fail with "Directory not empty". One that does not stop within the deadline fails the test.
        """
        runs = {lock.parent for lock in self.base.rglob(progress.LOCK)}
        if self.run.exists():
            runs.add(self.run)
        for run in runs:
            progress.stop(run)
        deadline = time.monotonic() + 15
        while any(progress.running(run) for run in runs) and time.monotonic() < deadline:
            time.sleep(.05)
        still_running = {str(run): (run / progress.STATUS).read_text() if (run / progress.STATUS).is_file() else ""
                         for run in runs if progress.running(run)}
        try:
            progress._stop_server(quiet=True)
        except Exception:
            pass
        for process in self.processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
        if still_running:
            self.fail("progress observers still running 15 s after a stop request (run folder: status record): "
                      + json.dumps(still_running, indent=1))

    def cli(self, *args, auto="off"):
        return subprocess.run([sys.executable, "-B", str(CLI), *args],
                              capture_output=True, text=True, timeout=15,
                              env={**os.environ, "SHIPLOOP_PROGRESS": auto,
                                   "PYTHONDONTWRITEBYTECODE": "1"})

    def cli_ok(self, *args):
        """Run the CLI and require exit 0, showing its own output when it does not."""
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, f"{' '.join(args[2:])}: stdout={result.stdout!r} stderr={result.stderr!r}")
        return result

    def wait_for(self, predicate, timeout=6):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            observed = predicate()
            if observed:
                return observed
            time.sleep(.05)
        self.fail("observer did not reach expected file state within deadline")

    def page_contains(self, text):
        page = self.run / progress.PAGE
        return page.exists() and text in page.read_text()

    def start_observer(self):
        """Start once, then establish that the new observer actually published."""
        self.assertFalse(progress.running(self.run), "fresh start requires a stopped observer")
        status = self.run / progress.STATUS
        previous = json.loads(status.read_text())["instance"] if status.is_file() else None
        result = self.cli("view", "--run-dir", str(self.run), "--start", "--interval", ".1")
        # The CLI's bounded startup check can return before its detached child publishes.
        unconfirmed = (result.returncode == 2 and result.stdout == f"{self.run / progress.PAGE}\n"
                       and not result.stderr)
        self.assertTrue(result.returncode == 0 or unconfirmed,
                        f"view --start exit={result.returncode}: stdout={result.stdout!r} stderr={result.stderr!r}")

        def fresh_instance():
            if not status.is_file():
                return None
            record = json.loads(status.read_text())
            instance = record["instance"]
            if (instance and instance != previous and record["status"] == "watching"
                    and progress.running(self.run) and self.page_contains('data-mode="watch"')):
                return instance
            return None

        return self.wait_for(fresh_instance)

    def watch(self):
        process = subprocess.Popen([sys.executable, "-B", str(CLI), "view", "--run-dir", str(self.run),
                                    "--watch", "--interval", ".1", "--idle-timeout", "10"],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL,
                                   env={**os.environ, "SHIPLOOP_PROGRESS": "off"})
        self.processes.append(process)
        self.wait_for(lambda: (self.run / progress.PAGE).is_file())
        return process


class ProgressTests(RunCase):
    def test_snapshot_is_portable_and_does_not_change_authority(self):
        before = (self.run / "state.md").read_bytes()
        result = self.cli("view", "--run-dir", str(self.run))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.page_contains("Add a progress view"))
        self.assertEqual(before, (self.run / "state.md").read_bytes())
        self.assertFalse((self.run / "report.html").exists())
        self.assertFalse(progress.running(self.run))

    def test_open_observer_updates_document_between_transitions(self):
        docs = self.repo / "docs"
        docs.mkdir()
        architecture = docs / "ARCHITECTURE.md"
        architecture.write_text("# Architecture\nFirst design text")
        before = (self.run / "state.md").read_bytes()
        self.watch()
        self.wait_for(lambda: self.page_contains("First design text"))
        store.atomic_write_text(architecture, "# Architecture\nRevised design while parent is parked")
        self.wait_for(lambda: self.page_contains("Revised design while parent is parked"))
        self.assertEqual(before, (self.run / "state.md").read_bytes())

    def test_observer_updates_accepted_transition(self):
        self.watch()
        self.state = navigator.apply(self.state, navigator.current_action(self.state)["id"],
                                     {"outcome": "done", "summary": "Scope accepted for the progress page."})
        with (self.run / ".lock").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            navigator.save(self.run, self.state)
        self.wait_for(lambda: self.page_contains("Scope accepted for the progress page."))

    def test_pending_transaction_is_never_recovered(self):
        journal = self.run / "transaction.md"
        journal.write_text("An interrupted transaction must belong to ShipLoop")
        before = (self.run / "state.md").read_bytes()
        result = self.cli("view", "--run-dir", str(self.run))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(journal.read_text(), "An interrupted transaction must belong to ShipLoop")
        self.assertEqual(before, (self.run / "state.md").read_bytes())
        self.assertFalse((self.run / progress.PAGE).exists())

    def test_busy_lock_skips_without_blocking(self):
        with (self.run / ".lock").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            started = time.monotonic()
            result = self.cli("view", "--run-dir", str(self.run))
            self.assertEqual(result.returncode, 2)
            self.assertLess(time.monotonic() - started, 3)

    def test_duplicate_start_and_cooperative_stop_then_restart(self):
        identity = self.start_observer()
        self.cli_ok("view", "--run-dir", str(self.run), "--start")
        self.assertEqual(identity, json.loads((self.run / progress.STATUS).read_text())["instance"])
        self.cli_ok("view", "--run-dir", str(self.run), "--stop")
        self.wait_for(lambda: not progress.running(self.run))
        with mock.patch.dict(os.environ, {"SHIPLOOP_PROGRESS": "watch"}):
            progress.ensure(self.run)
        self.assertFalse(progress.running(self.run))
        self.cli_ok("view", "--run-dir", str(self.run))
        self.assertEqual(json.loads((self.run / progress.STATUS).read_text())["status"], "snapshot")
        self.assertNotEqual(self.start_observer(), identity)

    def test_default_init_starts_observer_after_cli_exits(self):
        for path in self.run.iterdir():
            if path.is_file():
                path.unlink()
        # Existing navigator.save created directories; use a genuinely fresh run.
        self.run = self.base / "automatic #1? <run>"
        result = self.cli("init", "--repo", str(self.repo), "--run-dir", str(self.run),
                          "--prompt", "Default progress creation", auto="watch")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.wait_for(lambda: self.page_contains("Default progress creation"))
        self.assertTrue(progress.running(self.run))
        link = next(line for line in result.stdout.splitlines()
                    if line.startswith("Progress view: "))
        target = link.split("[HTML file](<", 1)[1].split(">)", 1)[0]
        parsed = urlsplit(target)
        self.assertEqual(parsed.query, "")
        self.assertEqual(parsed.fragment, "")
        self.assertNotIn("<", target)
        self.assertNotIn(">", target)
        page = Path(unquote(parsed.path))
        self.assertEqual(page, self.run / "progress.html")
        self.assertTrue(page.is_file())

    def test_terminal_snapshot_reconciles_and_stops(self):
        process = self.watch()
        result = self.cli("halt", "--run-dir", str(self.run), "--reason", "Synthetic terminal test")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.wait_for(lambda: process.poll() is not None)
        self.assertTrue(self.page_contains("Synthetic terminal test"))
        self.assertEqual(json.loads((self.run / progress.STATUS).read_text())["status"], "final")
        self.assertTrue((self.run / "report.html").is_file())

    def test_failed_render_preserves_last_good_file(self):
        self.assertEqual(progress.observe(self.run, watch=False), 0)
        before = [(self.run / name).read_bytes() for name in (progress.PAGE, progress.CONTENT)]
        with mock.patch("shiploop_progress_render.render_main", side_effect=ValueError("synthetic renderer failure")):
            self.assertEqual(progress.observe(self.run, watch=False), 2)
        self.assertEqual(before, [(self.run / name).read_bytes() for name in (progress.PAGE, progress.CONTENT)])

    def test_one_snapshot_writes_the_page_its_content_script_and_the_version_script(self):
        self.assertEqual(progress.observe(self.run, watch=False), 0)
        page = (self.run / progress.PAGE).read_text()
        call = "window.__shiploopProgress&&window.__shiploopProgress("
        content = (self.run / progress.CONTENT).read_text()
        self.assertTrue(content.startswith(call) and content.endswith(");\n"))
        content = json.loads(content[len(call):-3])
        self.assertEqual(sorted(content), ["main", "title", "version"])
        # The content script carries exactly the <main> the page holds, so an open page ends up where a fresh
        # load would.
        self.assertIn(content["main"], page)
        self.assertIn('data-version="' + content["version"] + '"', content["main"])
        call = "window.__shiploopVersion&&window.__shiploopVersion("
        version = (self.run / progress.VERSION).read_text()
        self.assertTrue(version.startswith(call) and version.endswith(");\n"))
        version = json.loads(version[len(call):-3])
        self.assertEqual(version["schema"], "shiploop-progress-version/v1")
        self.assertEqual(version["progress"], content["version"])
        self.assertEqual(version["status"], "snapshot")
        self.assertEqual(version["observed_at"], json.loads((self.run / progress.STATUS).read_text())["observed_at"])
        import shiploop_trace as trace
        self.assertTrue(version["trace"])
        self.assertIn('"version":"' + version["trace"] + '"', (self.run / trace.CONTENT).read_text())

    def test_the_page_version_ignores_the_observer_clock_and_follows_what_the_page_shows(self):
        key = progress.page_key("source", "watch", False, "", "ok")
        self.assertEqual(key, progress.page_key("source", "watch", False, "", "ok"))
        for other in (("other", "watch", False, "", "ok"), ("source", "snapshot", False, "", "ok"),
                      ("source", "watch", True, "", "ok"), ("source", "watch", False, "failed", "ok"),
                      ("source", "watch", False, "", "unavailable")):
            self.assertNotEqual(key, progress.page_key(*other))
        # A "<" cannot end the script element of a page that inlines the same payload.
        self.assertNotIn("<", progress._call("__shiploopProgress", {"main": "<main></main>"}))

    def test_restarted_observer_replaces_stale_status_before_start_succeeds(self):
        self.assertEqual(progress.observe(self.run, watch=False), 0)
        old = json.loads((self.run / progress.STATUS).read_text())["instance"]
        old_page = (self.run / progress.PAGE).read_bytes()
        (self.repo / "ARCHITECTURE.md").write_text("A newly saved architecture draft")
        real_popen = subprocess.Popen
        instance = None

        def retain_process(*args, **kwargs):
            nonlocal instance
            command = args[0]
            instance = command[command.index("--instance") + 1]
            process = real_popen(*args, **kwargs)
            self.processes.append(process)
            return process

        # Keep the real child handle until cleanup stops the observer and waits for it.
        with mock.patch.object(progress.subprocess, "Popen", side_effect=retain_process):
            started = progress.start(self.run, interval=.1)
        self.assertEqual(len(self.processes), 1)
        process = self.processes[0]
        self.assertTrue(instance)

        def fresh_publication():
            record = json.loads((self.run / progress.STATUS).read_text())
            if (record["instance"] == instance and record["instance"] != old
                    and record["pid"] == process.pid and record["status"] == "watching"
                    and progress.running(self.run) and process.poll() is None
                    and (self.run / progress.PAGE).read_bytes() != old_page
                    and self.page_contains('data-mode="watch"')
                    and self.page_contains("A newly saved architecture draft")):
                return record
            return None

        if started:
            # Success must already mean fresh publication; waiting here would hide premature True.
            self.assertTrue(fresh_publication())
        else:
            # A bounded start can leave this same child alive before its first publication.
            self.assertIsNone(process.poll(), "unconfirmed observer exited before publication")
            self.wait_for(fresh_publication)
        record = json.loads((self.run / progress.STATUS).read_text())
        self.assertNotEqual(record["instance"], old)
        self.assertTrue(self.page_contains("A newly saved architecture draft"))

    def test_terminal_one_shot_remains_a_snapshot(self):
        result = self.cli("halt", "--run-dir", str(self.run), "--reason", "stop fixture")
        self.assertEqual(result.returncode, 0, result.stderr)
        with mock.patch("shiploop_progress.publish", wraps=progress.publish) as publish:
            self.assertEqual(progress.observe(self.run, watch=False), 0)
            self.assertFalse(publish.call_args.kwargs["final"])
        self.assertEqual(json.loads((self.run / progress.STATUS).read_text())["status"], "snapshot")

    def test_failed_shutdown_render_still_records_stop(self):
        real_publish = progress.publish
        calls = 0
        def publish(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls > 1:
                raise ValueError("cannot render stopped page")
            return real_publish(*args, **kwargs)
        with mock.patch("shiploop_progress.publish", side_effect=publish):
            progress.observe(self.run, watch=True, interval=.1, idle_timeout=.1)
        record = json.loads((self.run / progress.STATUS).read_text())
        self.assertIn("final display publication failed", record["status"])
        self.assertIn("stopped_at", record)
        self.assertFalse(progress.running(self.run))

    def test_progress_output_symlink_cannot_overwrite_target(self):
        target = self.base / "outside"
        target.write_text("preserve")
        (self.run / progress.PAGE).symlink_to(target)
        result = self.cli("view", "--run-dir", str(self.run))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(target.read_text(), "preserve")

    def test_missing_run_and_bad_intervals_are_refused(self):
        missing = self.base / "missing"
        self.assertEqual(self.cli("view", "--run-dir", str(missing)).returncode, 2)
        self.assertFalse(missing.exists())
        for interval in ("0", "nan", "inf", "-1"):
            result = self.cli("view", "--run-dir", str(self.run), "--interval", interval)
            self.assertNotEqual(result.returncode, 0)

    def test_status_does_not_create_or_recover_files(self):
        before = sorted(str(p.relative_to(self.run)) for p in self.run.rglob("*"))
        result = self.cli("view", "--run-dir", str(self.run), "--status")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["running"])
        self.assertEqual(before, sorted(str(p.relative_to(self.run)) for p in self.run.rglob("*")))


class ViewerTests(RunCase):
    """``view --serve``: the opt-in, read-only, loopback-only browser viewer."""

    def serve(self, *extra, run=None, command=None):
        """Start the viewer on a free port and return (process, port) once it has announced its address."""
        argv = command or [sys.executable, "-B", str(CLI), "view", "--run-dir", str(run or self.run), "--serve",
                           "--port", "0", "--interval", ".1", *extra]
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, env={**os.environ, "SHIPLOOP_PROGRESS": "off"})
        self.processes.append(process)

        def stop():
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()
        self.addCleanup(stop)
        ready, _, _ = select.select([process.stdout], [], [], 10)
        line = process.stdout.readline() if ready else ""
        match = re.search(r"^ShipLoop (?:viewer|hub): http://[^/:]+:(\d+)/ ", line)
        self.assertIsNotNone(match, f"announcement {line!r}; exit {process.poll()}")
        return process, int(match.group(1))

    def get(self, port, path="/", method="GET", host=None):
        """One request with the Host and the raw path as given; (status, lower-case headers, body)."""
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            connection.putheader("Host", host or f"127.0.0.1:{port}")
            connection.endheaders()
            response = connection.getresponse()
            return response.status, {k.lower(): v for k, v in response.getheaders()}, response.read()
        finally:
            connection.close()

    def test_viewer_serves_the_published_pages_read_only(self):
        before = (self.run / "state.md").read_bytes()
        _, port = self.serve()
        self.wait_for(lambda: self.page_contains("Add a progress view"))
        status, headers, body = self.get(port)
        self.assertEqual(status, 200)
        self.assertIn(b"Add a progress view", body)
        self.assertEqual(headers["content-type"], "text/html; charset=utf-8")
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertIn("default-src 'none'", headers["content-security-policy"])
        self.assertEqual(self.get(port, "/progress.html")[2], body)
        status, headers, empty = self.get(port, method="HEAD")
        self.assertEqual((status, empty), (200, b""))
        self.assertEqual(int(headers["content-length"]), len(body))
        # The observer publishes the trace page; the report appears only when the run ends.
        self.assertEqual(self.get(port, "/trace.html")[0], 200)
        # The scripts an open page loads to update in place: served as scripts, and admitted by the policy.
        self.assertIn("script-src 'unsafe-inline' 'self'", headers["content-security-policy"])
        for path, call in (("/progress-version.js", b"window.__shiploopVersion&&"),
                           ("/progress-content.js", b"window.__shiploopProgress&&"),
                           ("/trace-content.js", b"window.__shiploopTrace&&")):
            status, headers, script = self.get(port, path)
            self.assertEqual((status, headers["content-type"]), (200, "text/javascript; charset=utf-8"), path)
            self.assertEqual(headers["x-content-type-options"], "nosniff")
            self.assertTrue(script.startswith(call), path)
        self.assertEqual(self.get(port, "/state.js")[0], 404)
        self.assertEqual(self.get(port, "/report.html")[0], 404)
        (self.run / "report.html").write_text("<p>report page</p>")
        self.assertEqual(self.get(port, "/report.html")[2], b"<p>report page</p>")
        # Nothing else in the run directory is reachable, however the path is spelled.
        for path in ("/state.md", "/../state.md", "/%2e%2e/state.md", "/progress-observer.json", "/notes/", "//state.md",
                     "/progress.html/"):
            with self.subTest(path=path):
                self.assertEqual(self.get(port, path)[0], 404)
        # It never accepts a change.
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            with self.subTest(method=method):
                status, headers, _ = self.get(port, "/", method=method)
                self.assertEqual((status, headers["allow"]), (405, "GET, HEAD"))
        self.assertEqual(before, (self.run / "state.md").read_bytes())

    def test_viewer_refuses_a_request_for_a_name_other_than_its_own(self):
        _, port = self.serve()
        self.wait_for(lambda: self.page_contains("Add a progress view"))
        # A page on another site that resolves its own name to 127.0.0.1 must not read the run.
        for host in ("evil.example", f"evil.example:{port}", "127.0.0.1", f"127.0.0.1:{port + 1}"):
            with self.subTest(host=host):
                self.assertEqual(self.get(port, host=host)[0], 403)
        self.assertEqual(self.get(port, host=f"localhost:{port}")[0], 200)

    def test_viewer_refuses_a_page_that_is_a_link_or_has_another_name(self):
        outside = self.base / "outside"
        outside.write_text("secret outside the run")
        (self.run / progress.PAGE).symlink_to(outside)
        os.link(outside, self.run / "report.html")
        _, port = self.serve()
        for path in ("/", "/progress.html", "/report.html"):
            with self.subTest(path=path):
                status, _, body = self.get(port, path)
                self.assertEqual(status, 403)
                self.assertNotIn(b"secret", body)

    def test_viewer_listens_on_loopback_when_requested_and_local_by_default(self):
        loopback_server = viewer.bind(self.run, 0, bind_host="127.0.0.1")
        self.addCleanup(loopback_server.server_close)
        self.assertEqual(loopback_server.server_address[0], "127.0.0.1")
        self.assertEqual(loopback_server.display_host_name, "127.0.0.1")

        default_server = viewer.bind(self.run, 0)
        self.addCleanup(default_server.server_close)
        self.assertIn(default_server.server_address[0], ("0.0.0.0", "127.0.0.1"))
        self.assertEqual(default_server.display_host_name, viewer.display_host(default_server.bind_host))
        self.assertIn(viewer.LOOPBACK_V4, default_server.allowed_networks)

    def test_viewer_enforces_local_24_and_tailscale_client_networks_and_host_headers(self):
        import ipaddress
        from urllib.parse import urlsplit

        lan_ip = ipaddress.IPv4Address("192.168.1.187")
        ts_ip = ipaddress.IPv4Address("100.67.242.36")
        nets_lan_only = viewer.allowed_client_networks("0.0.0.0", (lan_ip,))
        self.assertTrue(viewer.client_allowed("127.0.0.1", nets_lan_only))
        self.assertTrue(viewer.client_allowed("::1", nets_lan_only))
        self.assertTrue(viewer.client_allowed("::ffff:127.0.0.1", nets_lan_only))
        self.assertTrue(viewer.client_allowed("192.168.1.42", nets_lan_only))
        self.assertFalse(viewer.client_allowed("192.168.2.5", nets_lan_only))
        self.assertFalse(viewer.client_allowed("10.0.0.5", nets_lan_only))
        self.assertFalse(viewer.client_allowed("8.8.8.8", nets_lan_only))
        self.assertFalse(viewer.client_allowed("100.99.1.1", nets_lan_only))

        nets_with_ts = viewer.allowed_client_networks("0.0.0.0", (lan_ip, ts_ip))
        self.assertTrue(viewer.client_allowed("100.99.1.1", nets_with_ts))
        self.assertTrue(viewer.client_allowed("192.168.1.42", nets_with_ts))
        self.assertFalse(viewer.client_allowed("192.168.2.5", nets_with_ts))

        (self.run / progress.PAGE).write_text("<h1>viewer ok</h1>")
        server = viewer.bind(self.run, 0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), thread.join(timeout=2), server.server_close()))

        self.assertEqual(self.get(port, host=f"{server.display_host_name}:{port}")[0], 200)
        self.assertEqual(self.get(port, host=f"127.0.0.1:{port}")[0], 200)
        self.assertEqual(self.get(port, host=f"evil.example:{port}")[0], 403)

        orig_nets = server.allowed_networks
        server.allowed_networks = (ipaddress.IPv4Network("192.168.1.0/24"),)
        try:
            status, _, body = self.get(port, host=f"127.0.0.1:{port}")
            self.assertEqual((status, body), (403, b"Forbidden client\n"))
        finally:
            server.allowed_networks = orig_nets

        import shiploop_registry as registry
        short = viewer.short_hostname()
        if short:
            with mock.patch.dict(os.environ, {"SHIPLOOP_VIEWER_URL": f"http://{short}:49999/"}):
                ext = registry.external_viewer_url()
                self.assertIsNotNone(ext)
                self.assertEqual(urlsplit(ext).hostname, short)
        with mock.patch.dict(os.environ, {"SHIPLOOP_VIEWER_URL": "http://evil.example:49999/"}):
            self.assertIsNone(registry.external_viewer_url())

    def test_default_port_is_stable_per_run_and_moves_on_when_taken(self):
        port = viewer.default_port(Path("/runs/a"))
        self.assertEqual(port, viewer.default_port(Path("/runs/a")))
        self.assertNotEqual(port, viewer.default_port(Path("/runs/b")))
        self.assertTrue(viewer.PORT_BASE <= port < viewer.PORT_BASE + viewer.PORT_SPAN)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            taken = probe.getsockname()[1]
        with socket.socket() as holder:
            holder.bind(("127.0.0.1", taken))
            holder.listen(1)
            with mock.patch.object(viewer, "default_port", return_value=taken):
                server = viewer.bind(self.run, None)
            self.addCleanup(server.server_close)
            self.assertTrue(taken < server.server_address[1] <= taken + viewer.PORT_TRIES)
            with self.assertRaises(OSError) as refused:
                viewer.bind(self.run, taken)  # an explicit port is taken as given
            self.assertEqual(refused.exception.errno, errno.EADDRINUSE)

    def test_interrupt_ends_the_viewer_and_frees_its_port(self):
        lines = []
        with mock.patch.object(viewer._Server, "serve_forever", side_effect=KeyboardInterrupt):
            self.assertEqual(viewer.serve(self.run, port=0, out=lines.append), 0)
        expected_host = re.escape(viewer.display_host())
        match = re.search(rf"^ShipLoop viewer: http://{expected_host}:(\d+)/ \(read-only", lines[0])
        self.assertIsNotNone(match, lines)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", int(match.group(1))), timeout=2).close()

    def test_port_belongs_to_serve_and_must_be_a_port(self):
        for args in (("--port", "1"), ("--start", "--serve"), ("--serve", "--port", "70000"), ("--serve", "--port", "-1")):
            with self.subTest(args=args):
                result = self.cli("view", "--run-dir", str(self.run), *args)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(progress.running(self.run))

    def test_serving_restarts_observation_after_it_was_stopped(self):
        self.start_observer()
        self.cli_ok("view", "--run-dir", str(self.run), "--stop")
        self.wait_for(lambda: not progress.running(self.run))
        self.assertTrue((self.run / progress.DISABLED).exists())
        self.serve()
        self.wait_for(lambda: progress.running(self.run))
        self.assertFalse((self.run / progress.DISABLED).exists())

    def test_serving_a_finished_run_shows_what_it_published_and_starts_no_observer(self):
        self.cli_ok("halt", "--run-dir", str(self.run), "--reason", "Synthetic terminal test")
        _, port = self.serve()
        status, _, body = self.get(port)
        self.assertEqual((status, body), (404, b"progress.html is not published yet\n"))
        self.assertFalse((self.run / progress.LOCK).exists())

    def test_hub_serves_multiple_concurrent_runs_and_shared_repo_warnings(self):
        import shiploop_registry as registry
        repo_a = self.base / "repo-a"
        repo_b = self.base / "repo-b"
        for repo in (repo_a, repo_b):
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        run_a1, run_a2, run_b1 = self.base / "run-a1", self.base / "run-a2", self.base / "run-b1"
        runs_meta = []
        for idx, (rdir, repo, prompt) in enumerate((
            (run_a1, repo_a, "First feature on repo A"),
            (run_a2, repo_a, "Second feature on repo A"),
            (run_b1, repo_b, "Feature on repo B"),
        ), start=1):
            rdir.mkdir()
            (rdir / ".lock").touch()
            st = navigator.new_state(str(repo), prompt, improve_skill="")
            st["run_id"] = f"run-multi-{idx}"
            navigator.save(rdir, st)
            progress.observe(rdir, watch=False)
            registry.register_run(rdir, st)
            runs_meta.append((registry.safe_run_key(st["run_id"], rdir), prompt))
        argv = [sys.executable, "-B", str(CLI), "view", "--serve", "--port", "0", "--interval", ".1"]
        _, port = self.serve(command=argv)
        status, _, api_body = self.get(port, "/api/runs")
        self.assertEqual(status, 200)
        payload = json.loads(api_body)
        self.assertEqual(payload["counts"]["total"], 3)
        by_key = {item["run_key"]: item for item in payload["runs"]}
        for key, prompt in runs_meta:
            self.assertIn(key, by_key)
            s_html, _, body_html = self.get(port, f"/runs/{key}/progress.html")
            self.assertEqual(s_html, 200)
            self.assertIn(prompt.encode(), body_html)
            self.assertEqual(self.get(port, f"/runs/{key}/trace.html")[0], 200)
            self.assertEqual(self.get(port, f"/runs/{key}/progress-version.js")[0], 200)
        self.assertTrue(by_key[runs_meta[0][0]]["shared_repo_peers"])
        self.assertTrue(by_key[runs_meta[1][0]]["shared_repo_peers"])
        self.assertEqual(by_key[runs_meta[2][0]]["shared_repo_peers"], [])
        self.assertIn(str(repo_a), payload["shared_repo_conflicts"])
        hub_status, _, hub_html = self.get(port, "/")
        self.assertEqual(hub_status, 200)
        self.assertIn(b"ShipLoop Hub", hub_html)
        self.assertIn(b"/api/runs", hub_html)
        self.assertIn(b"plan_sandboxes", hub_html)
        self.assertIn(b"plan_questions", hub_html)
        self.assertIn("plan_sandboxes", by_key[runs_meta[0][0]]["inflight"])
        self.assertIn("plan_questions", by_key[runs_meta[0][0]]["inflight"])
        self.assertEqual(self.get(port, "/runs/does-not-exist/progress.html")[0], 404)
        self.assertEqual(self.get(port, f"/runs/{runs_meta[0][0]}/state.md")[0], 404)
        self.assertEqual(self.get(port, "/runs/../../etc/passwd")[0], 404)
        self.assertEqual(self.get(port, "/", host="evil.example")[0], 403)
        self.assertEqual(self.get(port, "/api/runs", method="POST")[0], 405)

    def test_background_serve_stop_server_and_live_hub_recommendation(self):
        import shiploop_registry as registry
        started = self.cli_ok("view", "--serve", "--background", "--port", "0", "--interval", ".1")
        match = re.search(r"http://([^/:]+):(\d+)/", started.stdout)
        self.assertIsNotNone(match, started.stdout)
        host, port = match.group(1), int(match.group(2))
        self.wait_for(lambda: registry.active_viewer() is not None)
        info = registry.active_viewer()
        self.assertEqual(info["mode"], "hub")
        self.assertEqual(info["url"].rstrip("/"), f"http://{host}:{port}")
        run2 = self.base / "run2"
        run2.mkdir()
        (run2 / ".lock").touch()
        state2 = navigator.new_state(str(self.repo), "Concurrent second run", improve_skill="")
        state2["run_id"] = "run-concurrent-2"
        navigator.save(run2, state2)
        line = navigator._progress_view_line(None, run2, state2)
        self.assertIn(f"http://{host}:{port}/runs/run-concurrent-2/", line)
        self.assertIn(f"all runs http://{host}:{port}/", line)
        self.assertIn("share both URLs with the user", line)
        stopped = self.cli_ok("view", "--stop-server")
        self.assertIn("stopped", stopped.stdout.lower())
        self.wait_for(lambda: registry.active_viewer() is None)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=1).close()

    def test_runs_list_and_status_watch_cli(self):
        import shiploop_registry as registry
        halted_dir = self.base / "halted-run"
        halted_dir.mkdir()
        (halted_dir / ".lock").touch()
        halted_state = navigator.control(
            navigator.new_state(str(self.repo), "Halted CLI run", improve_skill=""),
            "halt", "Done here.",
        )
        halted_state["run_id"] = "run-halted-cli"
        navigator.save(halted_dir, halted_state)
        registry.register_run(self.run, self.state)
        registry.register_run(halted_dir, halted_state)
        all_res = self.cli_ok("runs", "--json")
        rows = json.loads(all_res.stdout)["runs"]
        self.assertEqual({r["run_id"] for r in rows}, {self.state["run_id"], "run-halted-cli"})
        active_res = self.cli_ok("runs", "--active", "--json")
        active_rows = json.loads(active_res.stdout)["runs"]
        self.assertEqual([r["run_id"] for r in active_rows], [self.state["run_id"]])
        text_res = self.cli_ok("runs")
        self.assertIn("Add a progress view", text_res.stdout)
        watch_res = self.cli_ok("status", "--run-dir", str(halted_dir), "--watch", "--interval", ".1")
        self.assertIn("=== ShipLoop status ===", watch_res.stdout)
        self.assertIn("halted at intake", watch_res.stdout)

    def test_runs_prune_removes_stale_entries_and_hub_surfaces_planning_and_ux(self):
        import shiploop_registry as registry
        # Register one stale (deleted) dir, one malformed JSON, and one active run in planning with experiments.
        stale_dir = self.base / "deleted-run"
        stale_reg = registry.registry_dir() / "stale-deleted.json"
        stale_reg.parent.mkdir(parents=True, exist_ok=True)
        stale_reg.write_text(json.dumps({"run_dir": str(stale_dir), "run_id": "stale-1"}))
        bad_reg = registry.registry_dir() / "broken.json"
        bad_reg.write_text("{not-json")

        plan_dir = self.base / "plan-run"
        plan_dir.mkdir()
        (plan_dir / ".lock").touch()
        st = navigator.new_state(str(self.repo), "Plan hub observability", improve_skill="")
        for _ in range(15):
            if navigator.current_stage(st) == "plan":
                break
            aid = navigator.current_action(st)["id"]
            stage = navigator.current_stage(st)
            st = navigator.apply(st, aid, {"outcome": "done", "summary": f"Accepted {stage}."})
            if st.get("active_improve") is not None:
                st = navigator.finish_improve(
                    st, aid,
                    {"summary": f"Reviewed {stage}.", "review_refs": ["ok"], "check_refs": ["ok"], "lessons": "none"},
                )
        self.assertEqual(navigator.current_stage(st), "plan")
        st["run_id"] = "run-plan-hub"
        navigator.save(plan_dir, st)
        exp_dir = plan_dir / "experiments" / "exp-hub"
        exp_dir.mkdir(parents=True)
        (exp_dir / "decision.md").write_text("# Decision\nVerified streaming export.\n")
        (plan_dir / "experiments" / "plan-iter-1.md").write_text("# Draft 1\n")
        registry.register_run(plan_dir, st)

        # CLI --prune cleans stale & broken records while preserving valid runs.
        pruned_res = self.cli_ok("runs", "--prune", "--json")
        pruned_payload = json.loads(pruned_res.stdout)
        self.assertEqual(sorted(pruned_payload["pruned"]), ["broken", "stale-deleted"])
        self.assertFalse(stale_reg.exists())
        self.assertFalse(bad_reg.exists())
        by_id = {r["run_id"]: r for r in pruned_payload["runs"]}
        self.assertIn("run-plan-hub", by_id)
        self.assertIn("exp-hub", by_id["run-plan-hub"]["planning_summary"])
        self.assertIn("1 draft snapshot", by_id["run-plan-hub"]["planning_summary"])

        # Text `--prune` output announces pruned count and includes planning summary.
        stale_reg.write_text(json.dumps({"run_dir": str(stale_dir), "run_id": "stale-2"}))
        text_pruned = self.cli_ok("runs", "--prune")
        self.assertIn("Pruned 1 stale registry entry(s).", text_pruned.stdout)
        self.assertIn("exp-hub", text_pruned.stdout)

        # Hub HTML contains dynamic title badge, planning summary chip support, and copy button.
        self.assertIn('document.title = (c.attention > 0 ? "(" + c.attention + ") " : "")', viewer._HUB_HTML)
        self.assertIn("r.planning_summary", viewer._HUB_HTML)
        self.assertIn("btn-copy", viewer._HUB_HTML)
        self.assertIn("Copy resume cmd", viewer._HUB_HTML)

        # Hub cache invalidates when experiments/ decision changes.
        cache = {}
        first = viewer.hub_runs_payload(cache=cache)
        row1 = next(r for r in first["runs"] if r["run_id"] == "run-plan-hub")
        self.assertIn("exp-hub", row1["planning_summary"])
        (plan_dir / "experiments" / "exp-2").mkdir()
        (plan_dir / "experiments" / "exp-2" / "decision.md").write_text("# Decision 2\nBounded reader.\n")
        os.utime(plan_dir / "experiments" / "exp-2" / "decision.md",
                 ns=(time.time_ns() + 10_000_000, time.time_ns() + 10_000_000))
        second = viewer.hub_runs_payload(cache=cache)
        row2 = next(r for r in second["runs"] if r["run_id"] == "run-plan-hub")
        self.assertIn("exp-2", row2["planning_summary"])

    def test_first_packet_suggests_a_command_that_serves_the_run(self):
        self.run = self.base / "suggested run"
        result = self.cli("init", "--repo", str(self.repo), "--run-dir", str(self.run), "--prompt", "Serve this run")
        self.assertEqual(result.returncode, 0, result.stderr)
        line = next(line for line in result.stdout.splitlines() if line.startswith("Progress view: "))
        self.assertIn("do not run foreground --serve yourself", line)
        hub_match = re.search(r"(python3 \S+ view --serve)\b", line)
        self.assertIsNotNone(hub_match, line)
        single_part = line.split(" or ", 1)[1].split(" (this run only)", 1)[0]
        argv = shlex.split(single_part)
        self.assertEqual((argv[0], argv[2], argv[-1]), ("python3", "view", "--serve"))
        self.assertEqual(argv[3], f"--run-dir={self.run}")
        _, port = self.serve(command=[sys.executable, "-B", *argv[1:], "--port", "0", "--interval", ".1"])
        self.wait_for(lambda: self.page_contains("Serve this run"))
        self.assertIn(b"Serve this run", self.get(port)[2])

    def test_later_packets_do_not_repeat_the_command(self):
        first = navigator._progress_view_line(None, self.run, self.state)
        self.assertIn("view --serve", first)
        self.assertIn("view --run-dir=", first)
        self.assertTrue(first.startswith("Progress view: [HTML file](<"))
        accepted = navigator.apply(self.state, navigator.current_action(self.state)["id"],
                                   {"outcome": "done", "summary": "Scope accepted for the viewer."})
        later = navigator._progress_view_line(None, self.run, accepted)
        self.assertEqual(first.split(" Recommend to the user", 1)[0], later)
        self.assertNotIn("--serve", later)


class StartupReportingTests(unittest.TestCase):
    """Caller reporting only: no process, server, observer wait, or workflow transition."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="progress-startup-reporting-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        state = navigator.new_state(str(self.repo), "Synthetic startup", improve_skill="")
        (self.root / "state.md").write_text(store.dumps(state))
        for patcher in (mock.patch.object(progress.subprocess, "Popen", side_effect=AssertionError("no process")),
                        mock.patch.object(progress.time, "sleep", side_effect=AssertionError("no wait"))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def set_page(self, present):
        page = self.root / progress.PAGE
        if present:
            page.write_text("old page; freshness unconfirmed")
        elif page.exists():
            page.unlink()

    def test_explicit_start_reports_pending_alive_with_missing_or_old_page(self):
        for present in (False, True):
            with self.subTest(page_present=present):
                self.set_page(present)
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(progress, "start", return_value=False), \
                        mock.patch.object(progress, "running", return_value=True) as running, \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = progress.main(["--run-dir", str(self.root), "--start"])
                self.assertEqual(code, 0)
                running.assert_called_once_with(self.root)
                self.assertIn("was running when checked", out.getvalue())
                self.assertIn("pending confirmation", out.getvalue())
                self.assertIn("Wait", out.getvalue())
                self.assertIn("Target page (may not be ready): " + str(self.root / progress.PAGE), out.getvalue())
                self.assertNotEqual(out.getvalue(), str(self.root / progress.PAGE) + "\n")
                self.assertEqual(err.getvalue(), "")
                self.assertEqual((self.root / progress.PAGE).exists(), present)

    def test_explicit_start_failure_stays_unavailable_even_with_old_page(self):
        for present in (False, True):
            with self.subTest(page_present=present):
                self.set_page(present)
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(progress, "start", return_value=False), \
                        mock.patch.object(progress, "running", return_value=False), \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = progress.main(["--run-dir", str(self.root), "--start"])
                self.assertEqual(code, 2)
                self.assertIn("unavailable", err.getvalue())
                self.assertNotIn("pending", err.getvalue())
                self.assertEqual(out.getvalue(), "")

    def test_ready_explicit_start_keeps_path_only_output(self):
        self.set_page(True)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(progress, "start", return_value=True), \
                mock.patch.object(progress, "running") as running, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = progress.main(["--run-dir", str(self.root), "--start"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), str(self.root / progress.PAGE) + "\n")
        self.assertEqual(err.getvalue(), "")
        running.assert_not_called()

    def test_ensure_distinguishes_pending_from_unavailable_without_a_page(self):
        for alive in (True, False):
            with self.subTest(running_at_check=alive):
                err = io.StringIO()
                with mock.patch.dict(os.environ, {"SHIPLOOP_PROGRESS": "watch"}), \
                        mock.patch.object(progress, "start", return_value=False), \
                        mock.patch.object(progress, "running", return_value=alive), \
                        contextlib.redirect_stderr(err):
                    progress.ensure(self.root)
                self.assertEqual("pending confirmation" in err.getvalue(), alive)
                self.assertEqual("unavailable" in err.getvalue(), not alive)
                self.assertFalse((self.root / progress.PAGE).exists())

    def test_serve_continues_read_only_while_start_publication_is_pending(self):
        for present in (False, True):
            with self.subTest(page_present=present):
                self.set_page(present)
                err = io.StringIO()
                with mock.patch.object(progress, "start", return_value=False) as start, \
                        mock.patch.object(progress, "running", return_value=True), \
                        mock.patch.object(viewer, "serve", return_value=7) as serve, \
                        contextlib.redirect_stderr(err):
                    code = progress.serve(self.root, port=0, interval=.1, idle_timeout=10)
                self.assertEqual(code, 7)
                start.assert_called_once_with(self.root, interval=.1, idle_timeout=10)
                serve.assert_called_once_with(self.root, port=0)
                self.assertIn("pending confirmation", err.getvalue())
                self.assertIn("Serving read-only; pages may not be published yet", err.getvalue())
                self.assertNotIn("unavailable", err.getvalue())
                self.assertEqual((self.root / progress.PAGE).exists(), present)


class ObservationGenerationTests(unittest.TestCase):
    """One-shot fixture observations only; no detached observer or HTTP server."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="progress-generation-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        (self.root / ".lock").touch()
        self.state = navigator.new_state(str(self.repo), "Synthetic generation", improve_skill="")
        (self.root / "state.md").write_text(store.dumps(self.state))

    def published_models(self):
        """Read the actual trace payload and progress browser inputs from disk."""
        page = (self.root / "trace.html").read_text()
        start = page.index("const TRACE = ") + len("const TRACE = ")
        trace_model = json.loads(page[start:page.index(";\n", start)])
        page = (self.root / progress.PAGE).read_text()
        progress_inputs = dict(re.findall(r'data-([a-z-]+)="([^"]*)"', page))
        self.assertEqual(trace_model["observed_at"], progress_inputs["observed-at"])
        self.assertEqual(trace_model["observer"]["mode"], progress_inputs["mode"])
        self.assertEqual(str(trace_model["observer"]["final"]).lower(), progress_inputs["final"])
        return trace_model, progress_inputs

    def test_snapshot_trace_explicitly_disables_reload(self):
        self.assertEqual(progress.observe(self.root, watch=False), 0)
        model, inputs = self.published_models()
        self.assertEqual(model["observer"], {"mode": "snapshot", "final": False, "error": ""})

    def test_an_idle_watch_rewrites_no_page_and_the_version_script_carries_the_heartbeat(self):
        import shiploop_story as story
        clock = [100.0]
        models, activity, beats, pages = [], [], [], []
        real_publish, real_sample, real_announce = progress.publish, progress.sample, progress.announce
        def sample(*args, **kwargs):
            value = real_sample(*args, **kwargs)
            activity.append((value["source_fingerprint"], value["activity_fingerprint"]))
            return value
        def publish(*args, **kwargs):
            key = real_publish(*args, **kwargs)
            models.append(self.published_models()[0])
            return key
        def announce(*args, **kwargs):
            real_announce(*args, **kwargs)
            beats.append(kwargs)
            pages.append(((self.root / progress.PAGE).read_bytes(), (self.root / "trace.html").read_bytes()))
        def sleep(interval):
            clock[0] += interval
        with mock.patch.object(progress.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(progress.time, "sleep", side_effect=sleep), \
                mock.patch.object(story, "utc", side_effect=lambda: f"2026-11-14T00:00:{int(clock[0] - 100):02d}Z"), \
                mock.patch.object(progress, "sample", side_effect=sample), \
                mock.patch.object(progress, "publish", side_effect=publish), \
                mock.patch.object(progress, "announce", side_effect=announce):
            self.assertEqual(progress.observe(self.root, watch=True, interval=1, idle_timeout=2), 0)
        self.assertEqual(len(activity), 3)  # Heartbeats must not extend the idle deadline.
        self.assertEqual(len(set(activity)), 1)
        # One publication while watching, then the stopped one: the two idle samples wrote no page.
        self.assertEqual([model["observer"]["mode"] for model in models], ["watch", "snapshot"])
        self.assertIn("idle timeout", models[-1]["observer"]["error"])
        watching = [beat for beat in beats if beat["status"] == "watching"]
        self.assertEqual(len(watching), 3)
        self.assertEqual(len({beat["progress"] for beat in watching}), 1)
        self.assertEqual(len({beat["trace"] for beat in watching}), 1)
        self.assertEqual(len({beat["observed_at"] for beat in watching}), 3)
        self.assertEqual(len(set(pages[:3])), 1)
        self.assertIn("idle timeout", beats[-1]["status"])
        self.assertNotEqual(beats[-1]["progress"], watching[0]["progress"])
        self.assertFalse(hasattr(progress, "HEARTBEAT"))

    def test_terminal_watch_publishes_nonfinal_then_reconciled_final(self):
        self.state.update(status="halted", status_reason="Fixture terminal reconciliation")
        (self.root / "state.md").write_text(store.dumps(self.state))
        clock = [100.0]
        models = []
        real_publish = progress.publish
        def publish(*args, **kwargs):
            key = real_publish(*args, **kwargs)
            models.append(self.published_models()[0])
            return key
        def sleep(interval):
            clock[0] += interval
        with mock.patch.object(progress.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(progress.time, "sleep", side_effect=sleep), \
                mock.patch.object(progress, "publish", side_effect=publish):
            self.assertEqual(progress.observe(self.root, watch=True, interval=1), 0)
        self.assertEqual([model["observer"]["final"] for model in models], [False, True])
        self.assertTrue(all(model["observer"]["mode"] == "watch" for model in models))
        self.assertEqual(json.loads((self.root / progress.STATUS).read_text())["status"], "final")

    def test_trace_publication_recovers_on_unchanged_watch_content(self):
        import shiploop_trace as trace
        clock = [100.0]
        statuses = []
        real_write, real_publish = trace.write_live, progress.publish
        attempts = [0]
        def write(*args, **kwargs):
            attempts[0] += 1
            if attempts[0] == 1:
                raise OSError("fixture transient trace publication error")
            return real_write(*args, **kwargs)
        def publish(*args, **kwargs):
            key = real_publish(*args, **kwargs)
            statuses.append(args[1]["trace_publication"]["status"])
            if statuses[-1] == "ok" and kwargs["mode"] == "watch":
                model, inputs = self.published_models()
                self.assertEqual(model["observer"]["error"], "")
                # Stop cooperatively after the successful retry.
                (self.root / progress.DISABLED).write_text("fixture request")
            return key
        def sleep(interval):
            clock[0] += interval
        with mock.patch.object(progress.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(progress.time, "sleep", side_effect=sleep), \
                mock.patch.object(trace, "write_live", side_effect=write), \
                mock.patch.object(progress, "publish", side_effect=publish):
            self.assertEqual(progress.observe(self.root, watch=True, interval=1), 0)
        self.assertEqual(statuses, ["unavailable", "ok", "ok"])
        model, inputs = self.published_models()
        self.assertEqual(model["observer"]["mode"], "snapshot")
        self.assertIn("stopped by request", model["observer"]["error"])
        status = json.loads((self.root / progress.STATUS).read_text())
        self.assertEqual(status["trace_publication"]["status"], "ok")

    def test_busy_and_pending_transaction_do_not_parse_or_recover(self):
        import shiploop_progress_data as data
        with (self.root / ".lock").open() as handle, mock.patch.object(store, "recover", side_effect=AssertionError("no recovery")), mock.patch.object(data, "build_snapshot") as build:
            fcntl.flock(handle, fcntl.LOCK_EX)
            self.assertIsNone(progress.sample(self.root))
            build.assert_not_called()
            fcntl.flock(handle, fcntl.LOCK_UN)
            journal = self.root / store.JOURNAL_NAME
            journal.write_text("owned by workflow")
            self.assertIsNone(progress.sample(self.root))
            self.assertEqual(journal.read_text(), "owned by workflow")
            build.assert_not_called()

    def test_core_lock_released_before_projection_and_trace_uses_captured_generation(self):
        import shiploop_progress_data as data
        import shiploop_trace as trace
        original = data.build_snapshot
        def project(root, **kwargs):
            with (root / ".lock").open() as handle:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return original(root, **kwargs)
        with mock.patch.object(data, "build_snapshot", side_effect=project):
            snapshot = progress.sample(self.root)
        action = navigator.current_action(self.state)["id"]
        updated = navigator.apply(self.state, action, {"outcome": "done", "summary": "Later generation"})
        (self.root / "state.md").write_text(store.dumps(updated))
        model = trace.build(self.root, core=snapshot.core, captures=snapshot.captures)
        self.assertEqual(model["run"]["revision"], snapshot["run"]["revision"])
        self.assertNotEqual(model["run"]["revision"], updated["revision"])
        self.assertNotIn("state_raw", json.dumps(snapshot))

    def test_trace_publication_failure_is_visible_in_page_and_status(self):
        import shiploop_trace as trace
        with mock.patch.object(trace, "write_live", side_effect=OSError("fixture publication failure")):
            self.assertEqual(progress.observe(self.root, watch=False), 0)
        status = json.loads((self.root / progress.STATUS).read_text())
        self.assertEqual(status["trace_publication"]["status"], "unavailable")
        self.assertIn("Trace publication failed", (self.root / progress.PAGE).read_text())

    def test_stat_gate_skips_projection_when_idle_and_invalidates_on_doc_or_loop_change(self):
        import shiploop_progress_data as data
        clock = [100.0]
        calls = [0]
        real_build = data.build_snapshot
        def counting_build(*args, **kwargs):
            calls[0] += 1
            return real_build(*args, **kwargs)
        heartbeats = []
        def sleep(interval):
            clock[0] += interval
            ver = (self.root / progress.VERSION).read_text()
            heartbeats.append(ver)
            if len(heartbeats) >= 3:
                (self.root / progress.DISABLED).write_text("stop after idle ticks")
        with mock.patch.object(progress.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(progress.time, "sleep", side_effect=sleep), \
                mock.patch.object(data, "build_snapshot", side_effect=counting_build):
            self.assertEqual(progress.observe(self.root, watch=True, interval=1, idle_timeout=30), 0)
        # First sample builds snapshot; idle sleep ticks reuse stat signature without calling build_snapshot.
        self.assertEqual(calls[0], 1)
        self.assertGreaterEqual(len(heartbeats), 3)
        snap = progress.sample(self.root)
        sig_before = snap.watch_sig
        (self.repo / "docs" / "shiploop").mkdir(parents=True)
        (self.repo / "docs" / "shiploop" / "spec.md").write_text("# Spec\n")
        self.assertNotEqual(progress._watch_signature(self.root, snap), sig_before)
        snap2 = progress.sample(self.root)
        sig_before_loop = snap2.watch_sig
        (self.root / "loops").mkdir(exist_ok=True)
        (self.root / "loops" / "step.md").write_text("# Loop contract\n")
        self.assertNotEqual(progress._watch_signature(self.root, snap2), sig_before_loop)
        snap3 = progress.sample(self.root)
        sig_before_exp = snap3.watch_sig
        (self.root / "experiments" / "exp-1").mkdir(parents=True)
        (self.root / "experiments" / "exp-1" / "decision.md").write_text("# Exp 1\n")
        sig_after_exp = progress._watch_signature(self.root, snap3)
        self.assertNotEqual(sig_after_exp, sig_before_exp)
        (self.root / "experiments" / "plan-iter-1.md").write_text("# Draft 1\n")
        self.assertNotEqual(progress._watch_signature(self.root, snap3), sig_after_exp)
        imp_exp = self.repo / ".shiploop-improve" / ".experiments" / self.state["run_id"] / "act-1" / "probe-a"
        imp_exp.mkdir(parents=True)
        (imp_exp / "decision.md").write_text("# Improve probe\n")
        snap4 = progress.sample(self.root)
        self.assertNotEqual(progress._watch_signature(self.root, snap4), snap3.watch_sig)
        imp_sig1 = snap4.watch_sig
        (imp_exp / "decision.md").write_text("# Improve probe updated\n")
        os.utime(imp_exp / "decision.md", ns=(time.time_ns() + 10_000_000, time.time_ns() + 10_000_000))
        self.assertNotEqual(progress._watch_signature(self.root, snap4), imp_sig1)

    def test_idle_timeout_marks_page_revivable_while_snapshot_omits_it(self):
        clock = [100.0]
        def sleep(interval):
            clock[0] += interval
        with mock.patch.object(progress.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(progress.time, "sleep", side_effect=sleep):
            self.assertEqual(progress.observe(self.root, watch=True, interval=1, idle_timeout=1.5), 0)
        page_text = (self.root / progress.PAGE).read_text()
        self.assertIn('data-revivable="true"', page_text)
        self.assertEqual(progress.observe(self.root, watch=False), 0)
        snap_page = (self.root / progress.PAGE).read_text()
        self.assertIn('data-revivable="false"', snap_page)

    def test_registry_is_resilient_to_read_only_state_home(self):
        import shiploop_registry as registry
        blocking_file = self.root / "not-a-directory"
        blocking_file.write_text("file")
        with mock.patch.dict(os.environ, {"SHIPLOOP_STATE_HOME": str(blocking_file)}):
            self.assertFalse(registry.register_run(self.root, self.state))
            self.assertIsNone(registry.active_viewer())
            self.assertEqual(registry.prune_registry(), [])


class HubModelAndServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-hub-model-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.state_home = self.base / "state-home"
        env_patch = mock.patch.dict(os.environ, {
            "SHIPLOOP_STATE_HOME": str(self.state_home),
            "XDG_STATE_HOME": str(self.state_home),
            "SHIPLOOP_KEEPALIVE_HOME": str(self.state_home / "keepalive"),
        })
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.repo = self.base / "demo-repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)

    def _make_run(self, name: str, prompt: str, *, run_id: str | None = None, improve_skill: str = "") -> tuple[Path, dict]:
        rdir = self.base / name
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / ".lock").touch()
        st = navigator.new_state(str(self.repo), prompt, improve_skill=improve_skill)
        if run_id:
            st["run_id"] = run_id
        navigator.save(rdir, st)
        return rdir, st

    def _start_hub(self):
        server = viewer.bind_hub(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, server.server_address[1]

    def _http(self, port: int, path: str, *, method: str = "GET", host: str | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request(method, path, headers={"Host": host or f"127.0.0.1:{port}"})
            resp = conn.getresponse()
            return resp.status, dict(resp.getheaders()), resp.read()
        finally:
            conn.close()

    def test_registry_captures_model_effort_and_uses_state_cache(self):
        import shiploop_registry as registry
        rdir, st = self._make_run("r-cache", "Add billing webhook handler", run_id="run-cache-1")
        bindings = self.state_home / "keepalive" / "bindings"
        bindings.mkdir(parents=True)
        (bindings / "b1.json").write_text(json.dumps({
            "run_dir": str(rdir),
            "host": "claude",
            "observed_model": "claude-opus-4-5",
            "observed_effort": "high",
            "updated_at": "2026-11-25T10:00:00Z",
        }))
        registry.register_run(rdir, st, host="claude")
        state_cache: dict = {}
        first = registry.discover_runs(state_cache=state_cache)
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["model"], "claude-opus-4-5")
        self.assertEqual(first[0]["effort"], "high")
        self.assertIn(str(rdir), state_cache)

        with mock.patch.object(registry.store, "loads", side_effect=AssertionError("should use state_cache")):
            second = registry.discover_runs(state_cache=state_cache)
        self.assertEqual(second[0]["run_id"], "run-cache-1")

        aid = navigator.current_action(st)["id"]
        st2 = navigator.apply(st, aid, {"outcome": "done", "summary": "Scoped webhook handler."})
        navigator.save(rdir, st2)
        os.utime(rdir / "state.md", ns=(os.stat(rdir / "state.md").st_mtime_ns + 5_000_000,) * 2)
        third = registry.discover_runs(state_cache=state_cache)
        self.assertEqual(third[0]["state"]["revision"], st2["revision"])

    def test_default_cwd_roots_disabled_when_isolated(self):
        import shiploop_registry as registry
        self.assertEqual(registry.default_cwd_roots(), ())

    def test_build_run_detail_captures_transitions_commits_gates_notes_and_artifacts(self):
        import shiploop_hub_model as hub_model
        import shiploop_observation_io as obs_io
        import shiploop_trace as trace

        rdir, st = self._make_run(
            "r-rich",
            "Implement webhook signing. Add verification tests.",
            run_id="run-rich-1",
            improve_skill="improve",
        )
        a_intake = navigator.current_action(st)["id"]
        trace.record(rdir, "packet", action=a_intake, stage="intake", item=None, rev=st["revision"],
                     chars=20, printed=20, whole=True)
        trace.record_model(str(rdir), "codex", "sess1", model="gpt-5.4", effort="xhigh", stage="intake")
        st = navigator.apply(st, a_intake, {
            "outcome": "done",
            "headline": "Mapped webhook signing request",
            "summary": "S1: webhook signing. S2: verification tests.",
            "evidence_refs": ["S1"],
        })

        (rdir / "owner-notes").mkdir(exist_ok=True)
        (rdir / "owner-notes" / "N1.md").write_text("Reuse stdlib hmac; no extra dependency.\n")
        a_disc = navigator.current_action(st)["id"]
        trace.record(rdir, "packet", action=a_disc, stage="discovery", item=None, rev=st["revision"],
                     chars=20, printed=20, whole=True)
        trace.record(rdir, "command", verb="complete", action=a_disc, exit=2, error="Missing notes row for N1")
        st = navigator.apply(st, a_disc, {
            "outcome": "done",
            "headline": "Found existing webhook module",
            "summary": "Located webhook router in src/hooks.py.",
            "notes": [{"note": "N1", "did": "applied", "detail": "Recorded stdlib hmac constraint."}],
        })

        a_res = navigator.current_action(st)["id"]
        st = navigator.apply(st, a_res, {"outcome": "done", "summary": "Researched webhook patterns."})
        a_spec = navigator.current_action(st)["id"]
        st = navigator.apply(st, a_spec, {
            "outcome": "done",
            "headline": "Defined webhook signing spec",
            "summary": "Specifying HMAC-SHA256 verification.",
            "defaults": [],
        })
        st = navigator.finish_improve(st, a_spec, {
            "summary": "Reviewed spec.",
            "review_refs": ["ok"],
            "check_refs": ["ok"],
            "lessons": "Verified HMAC timing-safe compare.",
        })
        (rdir / "commits").mkdir(exist_ok=True)
        (rdir / "commits" / f"{a_spec}.txt").write_text("abc1234deadbeef\n")
        (rdir / "tests").mkdir(exist_ok=True)
        (rdir / "tests" / f"{a_spec}-verify1.md").write_text(store.dumps({
            "schema": "shiploop-test-run-1",
            "kind": "verify",
            "action": a_spec,
            "stage": "spec",
            "passed": True,
            "reused": False,
            "runs": [{"command": "pytest", "count": 12, "status": "passed"}],
        }, "Test run"))
        (rdir / "checks").mkdir(exist_ok=True)
        (rdir / "checks" / f"{a_spec}.md").write_text(store.dumps({
            "schema": "shiploop-check-answer-1",
            "action": a_spec,
            "stage": "spec",
            "answer": "yes",
            "gate_lines": ["tests: pytest 12 passed"],
        }, "Check answer"))
        (rdir / "improve" / a_spec).mkdir(parents=True, exist_ok=True)
        (rdir / "improve" / a_spec / "receipt.md").write_text(store.dumps({
            "passes": 2,
            "runtime_phase": "done",
            "lessons": "Verified HMAC timing-safe compare.",
        }, "Improve receipt"))

        a_cur = navigator.current_action(st)["id"]
        (rdir / "notes").mkdir(exist_ok=True)
        (rdir / "notes" / f"{a_cur}.md").write_text("Pass 1: inspecting routes\nPass 2: checking tests\n")
        (rdir / "loops").mkdir(exist_ok=True)
        (rdir / "loops" / f"{a_cur}-terminal.json").write_text(json.dumps({
            "status": "running",
            "progress": {"action_number": 2},
            "last_report": {"exit_assessment": "continue", "handoff": "Checking auth middleware next."},
        }))
        (rdir / "checks" / f"{a_cur}.md").write_text(store.dumps({
            "schema": "shiploop-check-answer-1",
            "action": a_cur,
            "stage": "test-strategy",
            "answer": "yes",
            "created_at": "2026-11-25T11:00:00Z",
            "gate_lines": ["lint: 0 issues (ok)"],
        }, "Check answer"))
        navigator.save(rdir, st)

        detail = hub_model.build_run_detail(rdir)
        self.assertEqual(detail["schema"], hub_model.SCHEMA)
        self.assertEqual(detail["run"]["model"], "gpt-5.4")
        self.assertEqual(detail["run"]["effort"], "xhigh")
        self.assertEqual(detail["live_now"]["loop"]["iteration"], 2)
        self.assertIn("Checking auth middleware", detail["live_now"]["loop"]["handoff"])
        self.assertTrue(detail["live_now"]["last_check"]["yes"])
        self.assertIn("Pass 2: checking tests", detail["live_now"]["pass_log"]["tail"])

        cards = detail["story_cards"]
        self.assertEqual(len(cards), 5)
        c_disc = cards[1]
        self.assertEqual(c_disc["headline"], "Found existing webhook module")
        self.assertEqual(c_disc["owner_notes_handled"][0]["did"], "applied")
        self.assertIn("1 refused callback", c_disc["transition_note"]["text"])
        c_spec = cards[3]
        self.assertEqual(c_spec["commit_sha"], "abc1234deadbeef")
        self.assertEqual(c_spec["improve"]["passes"], 2)
        self.assertIn("timing-safe", c_spec["improve"]["lessons"])
        self.assertEqual(cards[0]["model_label"], "codex:gpt-5.4/xhigh")
        self.assertTrue(any(g["kind"] == "verify" and g["passed"] for g in c_spec["gates"]))

        art = hub_model.read_run_artifact(rdir, st, "run", f"notes/{a_cur}.md")
        self.assertIn("Pass 2: checking tests", art["content"])
        (rdir / "notes" / "secret.md").write_text("OPENAI_API_KEY=sk-1234567890abcdefghijklmnop\n")
        redacted = hub_model.read_run_artifact(rdir, st, "run", "notes/secret.md")
        self.assertTrue(redacted["withheld"])
        self.assertNotIn("sk-1234567890", redacted["content"])
        with self.assertRaises(PermissionError):
            hub_model.read_run_artifact(rdir, st, "run", "state.md")
        with self.assertRaises(ValueError):
            hub_model.read_run_artifact(rdir, st, "run", "../etc/passwd")
        link = rdir / "notes" / "sym.md"
        link.symlink_to(rdir / "state.md")
        with self.assertRaises((OSError, obs_io._UnsafeSource, ValueError)):
            hub_model.read_run_artifact(rdir, st, "run", "notes/sym.md")

    def test_hub_transition_notes_repo_artifacts_and_token_stats(self):
        import shiploop_hub_model as hub_model
        import shiploop_observation_io as obs_io

        sb = hub_model._transition_note(
            {"stage": "test", "outcome": "send-back", "workitem": "W1"},
            {"summary": "Flaky assertion on timeout."},
            None,
            is_last_history=True,
            current_stage="implement",
            current_status="active",
            refusals=0,
            decision_answer=None,
        )
        self.assertEqual(sb["kind"], "send-back")
        self.assertIn("Sent back", sb["text"])
        self.assertIn("Flaky assertion", sb["text"])

        aw = hub_model._transition_note(
            {"stage": "reflect-and-revise", "outcome": "add-work"},
            {"work_items": [{"id": "W3"}, {"id": "W4"}]},
            None,
            is_last_history=True,
            current_stage="implement",
            current_status="active",
            refusals=0,
            decision_answer=None,
        )
        self.assertEqual(aw["kind"], "add-work")
        self.assertIn("W3, W4", aw["text"])

        rp = hub_model._transition_note(
            {"stage": "test", "outcome": "done"},
            {"replan_remaining": {"affects": ["W2"], "reason": "Split schema migration"}},
            None,
            is_last_history=False,
            current_stage="test",
            current_status="active",
            refusals=0,
            decision_answer=None,
        )
        self.assertEqual(rp["kind"], "replan")
        self.assertIn("W2", rp["text"])

        bl = hub_model._transition_note(
            {"stage": "spec", "outcome": "blocked"},
            {"summary": "Need API quota tier."},
            None,
            is_last_history=True,
            current_stage="spec",
            current_status="blocked",
            refusals=0,
            decision_answer="Use standard tier.",
        )
        self.assertEqual(bl["kind"], "blocked")
        self.assertIn("Use standard tier.", bl["text"])

        rdir, st = self._make_run("r-repo-art", "Verify repo artifacts and token telemetry", run_id="run-repo-art")
        (self.repo / "docs" / "shiploop").mkdir(parents=True, exist_ok=True)
        (self.repo / "docs" / "shiploop" / "spec.md").write_text("# Spec\n")
        (self.repo / "evidence").mkdir(parents=True, exist_ok=True)
        (self.repo / "evidence" / "rel.txt").write_text("relative proof ok\n")
        abs_ref = self.repo / "evidence" / "abs.json"
        abs_ref.write_text('{"ok":true}\n')
        (self.repo / "secret.py").write_text("SECRET='nope'\n")

        aid = navigator.current_action(st)["id"]
        st = navigator.apply(st, aid, {
            "outcome": "done",
            "headline": "Mapped request",
            "summary": "Captured evidence.",
            "evidence_refs": ["evidence/rel.txt", str(abs_ref)],
        })
        navigator.save(rdir, st)

        (rdir / "trace.jsonl").write_text(
            json.dumps({
                "v": 1, "ts": 1000, "at": "2026-11-25T10:00:00Z",
                "kind": "command", "action": aid, "verb": "complete", "exit": 0,
                "duration_ms": 1450,
                "usage": {"input_tokens": 1200, "output_tokens": 300, "cached_tokens": 400},
            }) + "\n"
        )
        detail = hub_model.build_run_detail(rdir)
        self.assertEqual(detail["run"]["token_usage"]["total_tokens"], 1500)
        self.assertEqual(detail["story_cards"][0]["token_usage"]["input_tokens"], 1200)
        self.assertEqual(detail["story_cards"][0]["events"][0]["ms"], 1450)
        self.assertEqual(detail["story_cards"][0]["events"][0]["usage"]["output_tokens"], 300)

        spec_art = hub_model.read_run_artifact(rdir, st, "repo", "docs/shiploop/spec.md")
        self.assertEqual(spec_art["content"], "# Spec\n")
        rel_art = hub_model.read_run_artifact(rdir, st, "repo", "evidence/rel.txt")
        self.assertEqual(rel_art["content"], "relative proof ok\n")
        abs_art = hub_model.read_run_artifact(rdir, st, "repo", "evidence/abs.json")
        self.assertEqual(abs_art["content"], '{"ok":true}\n')
        with self.assertRaises(PermissionError):
            hub_model.read_run_artifact(rdir, st, "repo", "secret.py")

        orig = rdir / "notes" / "orig.md"
        orig.parent.mkdir(exist_ok=True)
        orig.write_text("one copy\n")
        hard = rdir / "notes" / "hard.md"
        os.link(orig, hard)
        with self.assertRaises((OSError, obs_io._UnsafeSource, ValueError)):
            hub_model.read_run_artifact(rdir, st, "run", "notes/hard.md")

    def test_hub_auto_poll_cache_invalidation_and_eviction(self):
        import shiploop_hub_model as hub_model
        import shiploop_registry as registry

        rdir, st = self._make_run("r-auto", "Test auto poll and cache lifecycle", run_id="run-auto-1")
        registry.register_run(rdir, st)

        sig_alive = hub_model.detail_watch_signature(rdir, st, entry={"host": "codex", "model": "gpt-5.4", "effort": "high", "owner_alive": True})
        sig_dead = hub_model.detail_watch_signature(rdir, st, entry={"host": "codex", "model": "gpt-5.4", "effort": "high", "owner_alive": False})
        sig_model = hub_model.detail_watch_signature(rdir, st, entry={"host": "codex", "model": "gpt-5.5", "effort": "high", "owner_alive": True})
        self.assertNotEqual(sig_alive, sig_dead)
        self.assertNotEqual(sig_alive, sig_model)

        server, port = self._start_hub()
        s1, _, b1 = self._http(port, "/api/poll?auto=1&run=&runs_v=&run_v=")
        self.assertEqual(s1, 200)
        p1 = json.loads(b1)
        self.assertEqual(p1["selected_run"], "run-auto-1")
        self.assertIn("runs_payload", p1)
        self.assertEqual(p1["detail"]["run"]["run_id"], "run-auto-1")
        self.assertIn(str(rdir), server.detail_cache)

        shutil.rmtree(rdir)
        s2, _, _ = self._http(port, "/api/runs")
        self.assertEqual(s2, 200)
        self.assertNotIn(str(rdir), server.detail_cache)

    def test_hub_consumes_canonical_trace_usage_and_active_paused_telemetry(self):
        import shiploop_hub_model as hub_model
        import shiploop_trace as trace

        rdir, st = self._make_run("r-canon-tel", "Test canonical trace usage and paused time", run_id="run-canon-tel")
        aid = navigator.current_action(st)["id"]
        st = navigator.apply(st, aid, {"outcome": "done", "headline": "Intake done", "summary": "Scoped task."})
        navigator.save(rdir, st)

        (rdir / "timeline.json").write_text(json.dumps({
            "started": "2026-11-25T10:00:00Z",
            "entered": {aid: "2026-11-25T10:00:00Z"},
            "accepted": {aid: "2026-11-25T10:02:00Z"},
            "paused_seconds": {aid: 30.0},
        }))
        trace.record_usage(
            str(rdir), "codex", "sess-canon",
            usage={"input": 1000, "cached_input": 200, "output": 100, "total": 1100, "context_tokens": 900, "turns": 1},
            action=aid, stage="intake", model="gpt-6.2-astra", effort="high",
            basis="session_cumulative",
        )
        trace.record_usage(
            str(rdir), "codex", "sess-canon",
            usage={"input": 1800, "cached_input": 500, "output": 250, "total": 2050, "context_tokens": 1400, "turns": 2},
            action=aid, stage="intake", model="gpt-6.2-astra", effort="high",
            basis="session_cumulative",
        )

        detail = hub_model.build_run_detail(rdir)
        self.assertEqual(detail["run"]["token_usage"]["total_tokens"], 2050)
        self.assertEqual(detail["run"]["token_usage"]["peak_context"], 1400)
        self.assertEqual(detail["run"]["paused_seconds"], 30.0)
        self.assertIsNotNone(detail["run"]["active_seconds"])
        self.assertGreater(detail["run"]["elapsed_seconds"], detail["run"]["active_seconds"])
        card = detail["story_cards"][0]
        self.assertEqual(card["token_usage"]["total_tokens"], 2050)
        self.assertEqual(card["token_usage"]["input_tokens"], 1800)
        self.assertEqual(card["duration_seconds"], 90)
        self.assertEqual(card["paused_seconds"], 30.0)
        self.assertEqual(card["active_seconds"], 90.0)
        self.assertEqual(card["duration_basis"], "recorded_entry")
        self.assertIn("gpt-6.2-astra/high", card["model_label"])

    def test_hub_sort_order_poll_delta_and_artifact_http_endpoints(self):
        import shiploop_registry as registry
        import shiploop_trace as trace

        r_old, st_old = self._make_run("r-old", "Older active run", run_id="run-old")
        r_new, st_new = self._make_run("r-new", "Newer active run", run_id="run-new")
        trace.record(r_old, "command", verb="init", exit=0)
        (r_old / "timeline.json").write_text(json.dumps({"started": "2026-11-25T08:00:00Z", "accepted": {}}))
        (r_new / "timeline.json").write_text(json.dumps({"started": "2026-11-25T10:00:00Z", "accepted": {}}))
        (r_old / "trace.jsonl").write_text(json.dumps({"v": 1, "ts": 1000, "at": "2026-11-25T08:00:00Z", "kind": "packet", "action": navigator.current_action(st_old)["id"]}) + "\n")
        (r_new / "trace.jsonl").write_text(json.dumps({"v": 1, "ts": 2000, "at": "2026-11-25T10:00:00Z", "kind": "packet", "action": navigator.current_action(st_new)["id"]}) + "\n")
        registry.register_run(r_old, st_old)
        registry.register_run(r_new, st_new)

        _, port = self._start_hub()
        s1, _, b1 = self._http(port, "/api/poll?run=run-new&runs_v=&run_v=")
        self.assertEqual(s1, 200)
        p1 = json.loads(b1)
        self.assertFalse(p1["unchanged"])
        self.assertEqual([r["run_id"] for r in p1["runs_payload"]["runs"]], ["run-new", "run-old"])

        rv, dv = p1["runs_version"], p1["run_version"]
        s2, _, b2 = self._http(port, f"/api/poll?run=run-new&runs_v={rv}&run_v={dv}")
        self.assertEqual(s2, 200)
        p2 = json.loads(b2)
        self.assertTrue(p2["unchanged"])
        self.assertNotIn("runs_payload", p2)
        self.assertNotIn("detail", p2)
        self.assertLess(len(b2), 250)

        sd, _, bd = self._http(port, "/api/runs/run-new/detail")
        self.assertEqual(sd, 200)
        self.assertEqual(json.loads(bd)["run"]["run_id"], "run-new")
        self.assertEqual(self._http(port, "/api/runs/missing/detail")[0], 404)

        (r_new / "notes").mkdir(exist_ok=True)
        (r_new / "notes" / "check.md").write_text("hello artifact\n")
        sa, _, ba = self._http(port, "/api/runs/run-new/artifact?scope=run&path=notes/check.md")
        self.assertEqual(sa, 200)
        self.assertEqual(json.loads(ba)["content"], "hello artifact\n")
        self.assertEqual(self._http(port, "/api/runs/run-new/artifact?scope=run&path=state.md")[0], 403)
        self.assertEqual(self._http(port, "/api/runs/run-new/artifact?scope=run&path=notes/missing.md")[0], 404)
        self.assertEqual(self._http(port, "/api/poll", method="POST")[0], 405)
        self.assertEqual(self._http(port, "/api/poll", host="evil.example")[0], 403)

    def test_hub_html_enforces_2_second_polling_floor_and_csp_invariants(self):
        import shiploop_hub_page as hub_page

        html = hub_page.HUB_HTML
        self.assertIn("const MIN_POLL_MS = 2000;", html)
        self.assertNotIn("border-color:dashed", html)
        self.assertNotIn("<iframe", html.lower())
        for match in re.finditer(r"setInterval\s*\(([\s\S]{0,400}?)\)", html):
            self.assertNotIn("fetch", match.group(1))
            self.assertNotIn("doPoll", match.group(1))
        cleaned_html = html.replace("http://www.w3.org/2000/svg", "")
        self.assertNotIn("https://", cleaned_html)
        self.assertNotIn("http://", cleaned_html)
        self.assertNotIn("innerHTML", html)
        node_bin = shutil.which("node")
        if node_bin:
            js = html.split("<script>", 1)[1].rsplit("</script>", 1)[0]
            with tempfile.NamedTemporaryFile("w", suffix=".js") as tmp_js:
                tmp_js.write(js)
                tmp_js.flush()
                res = subprocess.run([node_bin, "--check", tmp_js.name], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stderr)

    def test_hub_envelopes_fields_watch_signatures_and_http_serving(self):
        import shiploop_hub_model as hub_model
        import shiploop_progress as progress
        import shiploop_registry as registry

        rdir, st = self._make_run("r-env", "Envelope & spilled fields viewer test", run_id="run-env-1")
        aid1 = navigator.current_action(st)["id"]
        (rdir / "packets" / "sent").mkdir(parents=True, exist_ok=True)
        (rdir / "packets" / f"{aid1}.md").write_text("Full intake packet\nSee RUN/fields/" + aid1 + "-follows.md\n")
        (rdir / "packets" / "sent" / f"{aid1}-1-head.md").write_text("Stdout envelope 1\nSee RUN/fields/" + aid1 + "-follows.md\n")
        (rdir / "fields").mkdir(exist_ok=True)
        (rdir / "fields" / f"{aid1}-follows.md").write_text("# Followed scope\nFull lines.\n")
        (rdir / "trace.jsonl").write_text(
            json.dumps({
                "v": 1, "ts": 1000.0, "at": "2026-11-30T10:00:00Z", "kind": "packet",
                "action": aid1, "stage": "intake",
                "file": f"packets/{aid1}.md",
                "head_file": f"packets/sent/{aid1}-1-head.md",
                "chars": 12000, "printed": 45, "whole": False,
            }) + "\n"
        )
        st = navigator.apply(st, aid1, {"outcome": "done", "headline": "Intake done", "summary": "Scoped."})
        navigator.save(rdir, st)

        aid2 = navigator.current_action(st)["id"]
        (rdir / "packets" / f"{aid2}.md").write_text("Full discovery packet\n")
        (rdir / "packets" / "sent" / f"{aid2}-2-head.md").write_text("Discovery stdout envelope\n")
        (rdir / "fields" / f"{aid2}-product-diff.patch").write_text("diff --git a/x b/x\n+ok\n")
        with (rdir / "trace.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "v": 1, "ts": 2000.0, "at": "2026-11-30T10:05:00Z", "kind": "packet",
                "action": aid2, "stage": "discovery",
                "file": f"packets/{aid2}.md",
                "head_file": f"packets/sent/{aid2}-2-head.md",
                "chars": 15000, "printed": 26, "whole": False,
            }) + "\n")

        detail = hub_model.build_run_detail(rdir)
        # Story card packet event summary must be populated (not blank)
        self.assertIn("printed head", detail["story_cards"][0]["events"][0]["summary"])
        self.assertEqual(detail["story_cards"][0]["events"][0]["head_file"], f"packets/sent/{aid1}-1-head.md")
        self.assertEqual([f["label"] for f in detail["story_cards"][0]["fields"]], ["follows.md"])
        # Active stage card & live_now expose head_file and spilled fields including .patch
        self.assertEqual(detail["live_now"]["head_file"], f"packets/sent/{aid2}-2-head.md")
        self.assertEqual([f["label"] for f in detail["live_now"]["fields"]], ["product-diff.patch"])
        self.assertEqual([f["label"] for f in detail["story_cards"][1]["fields"]], ["product-diff.patch"])
        self.assertEqual(
            {(f["action"], f["stage"], f["label"]) for f in detail["fields"]},
            {(aid1, "intake", "follows.md"), (aid2, "discovery", "product-diff.patch")},
        )

        # Watch signatures must invalidate when fields/ or packets/ change without state revision bump
        sig_d0 = hub_model.detail_watch_signature(rdir, st)
        sig_w0 = progress._watch_signature(rdir)
        (rdir / "fields" / f"{aid2}-extra.md").write_text("new field\n")
        self.assertNotEqual(sig_d0, hub_model.detail_watch_signature(rdir, st))
        self.assertNotEqual(sig_w0, progress._watch_signature(rdir))
        sig_d1 = hub_model.detail_watch_signature(rdir, st)
        sig_w1 = progress._watch_signature(rdir)
        (rdir / "packets" / f"{aid2}.md").write_text("Updated packet\n")
        self.assertNotEqual(sig_d1, hub_model.detail_watch_signature(rdir, st))
        self.assertNotEqual(sig_w1, progress._watch_signature(rdir))

        registry.register_run(rdir, st)
        _, port = self._start_hub()
        s_root, _, b_root = self._http(port, "/")
        self.assertEqual(s_root, 200)
        html_body = b_root.decode("utf-8")
        self.assertIn("View envelope", html_body)
        self.assertIn("drawer-refs", html_body)
        self.assertIn("SPILLED PACKET FIELDS", html_body)

        sd, _, bd = self._http(port, "/api/runs/run-env-1/detail")
        self.assertEqual(sd, 200)
        detail_http = json.loads(bd)
        self.assertEqual(detail_http["live_now"]["head_file"], f"packets/sent/{aid2}-2-head.md")
        self.assertEqual(len(detail_http["fields"]), 3)

        for rel, expected_sub in (
            (f"packets/sent/{aid1}-1-head.md", "Stdout envelope 1"),
            (f"fields/{aid1}-follows.md", "# Followed scope"),
            (f"fields/{aid2}-product-diff.patch", "+ok"),
        ):
            sa, _, ba = self._http(port, f"/api/runs/run-env-1/artifact?scope=run&path={rel}")
            self.assertEqual(sa, 200)
            self.assertIn(expected_sub, json.loads(ba)["content"])

        _, _, p0_raw = self._http(port, "/api/poll?run=run-env-1&runs_v=&run_v=")
        p0 = json.loads(p0_raw)
        (rdir / "fields" / f"{aid2}-poll-added.md").write_text("arrived later\n")
        _, _, p1_raw = self._http(
            port,
            f"/api/poll?run=run-env-1&runs_v={p0['runs_version']}&run_v={p0['run_version']}",
        )
        p1 = json.loads(p1_raw)
        self.assertFalse(p1["unchanged"])
        self.assertNotEqual(p1["run_version"], p0["run_version"])
        self.assertEqual(len(p1["detail"]["fields"]), 4)

    def test_hub_top_stats_filter_nulls_and_close_drawer_on_switch(self):
        import shiploop_hub_model as hub_model
        import shiploop_hub_page as hub_page

        html = hub_page.HUB_HTML
        self.assertIn('.filter(Boolean));', html.split('document.getElementById("top-stats").replaceChildren', 1)[1].split(");", 1)[0] + ");")
        self.assertIn("closeDrawer();", html.split("const selectRun = ", 1)[1].split("};", 1)[0])
        self.assertIn("if (state.overview) closeDrawer();", html.split('document.getElementById("mode-overview").addEventListener', 1)[1].split("syncUrl();", 1)[0])

        # Verify completed improve_action spilled fields attribute to reviewed story card & parent stage
        rdir, st = self._make_run("r-imp-fld", "Improve field attribution", run_id="run-imp-fld", improve_skill="improve")
        for st_name in ("intake", "discovery", "research"):
            aid = navigator.current_action(st)["id"]
            st = navigator.apply(st, aid, {"outcome": "done", "headline": f"{st_name} done", "summary": f"Done {st_name}."})
        a_spec = navigator.current_action(st)["id"]
        st = navigator.apply(st, a_spec, {"outcome": "done", "headline": "Spec done", "summary": "Scoped.", "defaults": []})
        st = navigator.finish_improve(st, a_spec, {
            "summary": "Reviewed spec.",
            "review_refs": ["ok"],
            "check_refs": ["ok"],
            "lessons": "Clean spec.",
        })
        imp_aid = st["improve_results"][a_spec].get("improve_action") or "imp-deadbeef1234"
        st["improve_results"][a_spec]["improve_action"] = imp_aid
        navigator.save(rdir, st)
        (rdir / "fields").mkdir(exist_ok=True)
        (rdir / "fields" / f"{imp_aid}-follows.md").write_text("Improve spilled field\n")

        detail = hub_model.build_run_detail(rdir)
        spec_card = next(c for c in detail["story_cards"] if c["action"] == a_spec)
        self.assertEqual([f["label"] for f in spec_card["fields"]], ["follows.md"])
        self.assertEqual(detail["fields"][0]["stage"], "improve (spec)")


class AutoManagedViewerTests(RunCase):
    def test_init_auto_starts_hub_emits_live_url_and_halt_stops_it(self):
        import shiploop_registry as registry
        fresh_run = self.base / "auto-init-run"
        result = self.cli("init", "--repo", str(self.repo), "--run-dir", str(fresh_run),
                          "--prompt", "Auto hub lifecycle", auto="watch")
        self.assertEqual(result.returncode, 0, result.stderr)
        first_line = result.stdout.splitlines()[0]
        self.assertTrue(first_line.startswith("ShipLoop navigator |"), first_line)
        view_line = next(line for line in result.stdout.splitlines() if line.startswith("Progress view: "))
        self.assertRegex(view_line, r"https?://[^/:]+:\d+/runs/")
        self.assertIn("share both URLs with the user", view_line)
        info = registry.active_viewer()
        self.assertIsNotNone(info)
        self.assertEqual(info["managed_by"], "auto")
        port = info["port"]
        self.cli_ok("halt", "--run-dir", str(fresh_run), "--reason", "Stop run one")
        self.wait_for(lambda: registry.active_viewer() is None)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=1).close()

    def test_auto_viewer_survives_first_run_halt_while_second_active_then_stops(self):
        import shiploop_registry as registry
        run1 = self.base / "auto-r1"
        run2 = self.base / "auto-r2"
        self.assertEqual(self.cli("init", "--repo", str(self.repo), "--run-dir", str(run1),
                                  "--prompt", "Run one", auto="watch").returncode, 0)
        self.assertEqual(self.cli("init", "--repo", str(self.repo), "--run-dir", str(run2),
                                  "--prompt", "Run two", auto="watch").returncode, 0)
        self.wait_for(lambda: registry.active_viewer() is not None)
        pid_before = registry.active_viewer()["pid"]
        self.cli_ok("halt", "--run-dir", str(run1), "--reason", "First finished")
        time.sleep(0.3)
        still = registry.active_viewer()
        self.assertIsNotNone(still)
        self.assertEqual(still["pid"], pid_before)
        self.cli_ok("halt", "--run-dir", str(run2), "--reason", "Second finished")
        self.wait_for(lambda: registry.active_viewer() is None)

    def test_explicit_background_promotes_auto_viewer_and_survives_halt(self):
        import shiploop_registry as registry
        run1 = self.base / "promote-r1"
        self.assertEqual(self.cli("init", "--repo", str(self.repo), "--run-dir", str(run1),
                                  "--prompt", "Promote auto viewer", auto="watch").returncode, 0)
        self.wait_for(lambda: registry.active_viewer() is not None)
        self.cli_ok("view", "--serve", "--background")
        promoted = registry.active_viewer()
        self.assertIsNotNone(promoted)
        self.assertEqual(promoted["managed_by"], "user")
        self.cli_ok("halt", "--run-dir", str(run1), "--reason", "Halt must keep user viewer")
        time.sleep(0.3)
        self.assertIsNotNone(registry.active_viewer())
        self.cli_ok("view", "--stop-server")
        self.wait_for(lambda: registry.active_viewer() is None)

    def test_auto_hub_that_cannot_read_its_runs_stops_after_idle_timeout(self):
        """A failing reading is an idle tick: the hub stops idle_timeout after its last change, or its start.

        Before, the watchdog's reading raised, the error was swallowed and the hub ran forever: on 2026-12-08, 14 auto
        hubs from test runs since 2026-11-30 were still alive, each started from a package copy its test had deleted
        before the hub's first reading (ModuleNotFoundError: shiploop_hub_model on every reading). The hub runs in a
        child process, bounded by a timeout, so code that never stops fails here instead of hanging the suite.
        """
        program = textwrap.dedent("""\
            import json, sys, time
            sys.path.insert(0, sys.argv[1])
            import shiploop_progress_serve as viewer
            good_readings = int(sys.argv[2])
            seen = {"calls": 0, "last_good": None}

            def get_runs_payload(self):
                seen["calls"] += 1
                if seen["calls"] <= good_readings:
                    seen["last_good"] = time.monotonic()
                    # An active run that changes at every reading, as during real work.
                    return {"runs": [{"status": "active"}], "runs_version": str(seen["calls"])}
                raise ModuleNotFoundError("No module named 'shiploop_hub_model'")

            viewer._HubServer.get_runs_payload = get_runs_payload
            serve_with_wakeup = viewer._serve_with_wakeup
            viewer._serve_with_wakeup = lambda server, *, watch_tick=None, watch_interval=5.0: serve_with_wakeup(
                server, watch_tick=watch_tick, watch_interval=0.1)
            started = time.monotonic()
            code = viewer.serve_hub(port=0, bind_host="127.0.0.1", managed_by="auto", idle_timeout=1.0,
                                    auto_grace=0.2, require_lock=True, out=lambda text: None)
            stopped = time.monotonic()
            print(json.dumps({"code": code, "calls": seen["calls"], "since_start": stopped - started,
                              "since_last_good": None if seen["last_good"] is None else stopped - seen["last_good"]}))
        """)
        for good_readings in (0, 5):
            with self.subTest(good_readings=good_readings):
                try:
                    finished = subprocess.run(
                        [sys.executable, "-B", "-c", program, str(SCRIPTS), str(good_readings)],
                        capture_output=True, text=True, timeout=20,
                        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
                except subprocess.TimeoutExpired:  # run() has killed the hub
                    finished = None
                if finished is None:
                    self.fail("auto hub whose runs cannot be read was still running after 20 s (idle_timeout 1 s)")
                self.assertEqual(finished.returncode, 0, finished.stderr)
                result = json.loads(finished.stdout)
                self.assertEqual(result["code"], 0, result)
                self.assertGreater(result["calls"], good_readings, result)
                # Never at once: a failing reading leaves last_activity where it was.
                since = result["since_start"] if good_readings == 0 else result["since_last_good"]
                self.assertGreaterEqual(since, 1.0, result)
                self.assertLess(since, 10.0, result)
                import shiploop_registry as registry
                self.assertIsNone(registry.active_viewer())

    def test_block_on_close_fast_shutdown_with_idle_preconnect_socket(self):
        import shiploop_registry as registry
        started = self.cli_ok("view", "--serve", "--background", "--port", "0", "--interval", ".1")
        match = re.search(r"http://[^/:]+:(\d+)/", started.stdout)
        self.assertIsNotNone(match, started.stdout)
        port = int(match.group(1))
        idle_sock = socket.create_connection(("127.0.0.1", port), timeout=2)
        self.addCleanup(idle_sock.close)
        t0 = time.monotonic()
        self.cli_ok("view", "--stop-server")
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 2.0, f"shutdown stalled on idle client socket ({elapsed:.2f}s)")
        self.assertIsNone(registry.active_viewer())

    def test_scan_run_parent_discovers_nested_e2e_runs_and_external_viewer_url(self):
        import shiploop_registry as registry
        live_root = self.base / "campaign" / "live"
        nested_run = live_root / "checkers-01" / ".shiploop-runs" / "work-20261129-161832" / "run"
        nested_run.mkdir(parents=True)
        st = navigator.new_state(str(self.repo), "Nested E2E run", improve_skill="")
        st["run_id"] = "nested-checkers-1"
        navigator.save(nested_run, st)
        discovered = registry.discover_runs(extra_roots=(live_root,), include_keepalive=False)
        self.assertEqual([r["run_id"] for r in discovered], ["nested-checkers-1"])

        ext_run = self.base / "ext-viewer-run"
        res = subprocess.run(
            [sys.executable, "-B", str(CLI), "init", "--repo", str(self.repo),
             "--run-dir", str(ext_run), "--prompt", "External hub run"],
            capture_output=True, text=True, timeout=15,
            env={**os.environ, "SHIPLOOP_PROGRESS": "watch",
                 "SHIPLOOP_VIEWER_URL": "http://127.0.0.1:49999/", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        line = next(ln for ln in res.stdout.splitlines() if ln.startswith("Progress view: "))
        self.assertIn("http://127.0.0.1:49999/runs/", line)
        self.assertIsNone(registry.active_viewer())


if __name__ == "__main__":
    unittest.main()
