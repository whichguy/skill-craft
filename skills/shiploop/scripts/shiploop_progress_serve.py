"""Read-only browser viewer: serve one run or the multi-run hub to loopback, local /24, or Tailscale.

ShipLoop starts an automatic background hub (``shiploop view --serve --background --auto``)
for new active runs when no viewer or ``SHIPLOOP_VIEWER_URL`` is active, and stops that
auto-managed hub once its runs reach a terminal state. Users may also run ``shiploop view
--serve`` (or ``--background``) themselves, which stays alive until explicitly stopped. It
answers GET and HEAD only, reads run files without modifying workflow state, enforces client
source-network allowlists (loopback + local ``/24`` subnets + Tailscale when configured),
Host-header checks, and Content-Security-Policy guards.
"""
from __future__ import annotations

from datetime import datetime, timezone
import errno
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import selectors
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Iterable, Mapping, Sequence
from urllib.parse import parse_qs, urlsplit
import zlib

from shiploop_hub_page import HUB_HTML as _HUB_HTML

HOST = "127.0.0.1"
DEFAULT_BIND_HOST = "0.0.0.0"
LOOPBACK_V4 = ipaddress.IPv4Network("127.0.0.0/8")
LOOPBACK_V6 = ipaddress.IPv6Network("::1/128")
TAILSCALE_V4 = ipaddress.IPv4Network("100.64.0.0/10")
TAILSCALE_V6 = ipaddress.IPv6Network("fd7a:115c:a1e0::/48")
_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_INET_ADDR_RE = re.compile(r"\binet (?:addr:)?(\d+\.\d+\.\d+\.\d+)\b")
# Single-run default port comes from the run directory; the multi-run hub uses a stable default port.
PORT_BASE = 40000
PORT_SPAN = 20000
PORT_TRIES = 50
DEFAULT_HUB_PORT = 41730

HTML = "text/html; charset=utf-8"
SCRIPT = "text/javascript; charset=utf-8"
JSON = "application/json; charset=utf-8"
PAGES = {
    "/": ("progress.html", HTML),
    "/progress.html": ("progress.html", HTML),
    "/trace.html": ("trace.html", HTML),
    "/report.html": ("report.html", HTML),
    "/progress-version.js": ("progress-version.js", SCRIPT),
    "/progress-content.js": ("progress-content.js", SCRIPT),
    "/trace-content.js": ("trace-content.js", SCRIPT),
}
# Per-run pages are self-contained and only load their sibling update scripts.
POLICY = (
    "default-src 'none'; script-src 'unsafe-inline' 'self'; style-src 'unsafe-inline'; img-src data:; "
    "font-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# The hub dashboard fetches /api/runs on the same origin only.
HUB_POLICY = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
    "font-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def short_hostname() -> str:
    """Lowercase single-label hostname for URL advertisement, or ``""`` when unavailable."""
    raw = socket.gethostname().strip().rstrip(".")
    label = raw.split(".", 1)[0].lower() if raw else ""
    if not label or label == "localhost" or not _HOST_LABEL_RE.match(label):
        return ""
    return label


def resolved_bind_host(bind_host: str | None = None) -> str:
    """Effective socket bind IPv4 string from ``bind_host`` or ``SHIPLOOP_VIEWER_BIND``."""
    raw = (bind_host if bind_host is not None else os.environ.get("SHIPLOOP_VIEWER_BIND", "")).strip()
    if not raw:
        return DEFAULT_BIND_HOST
    low = raw.lower()
    if low in ("localhost", "loopback", HOST):
        return HOST
    if low in ("local", "lan", "all", DEFAULT_BIND_HOST):
        return DEFAULT_BIND_HOST
    try:
        return str(ipaddress.IPv4Address(raw))
    except ValueError as exc:
        raise ValueError(f"Invalid viewer bind host: {raw!r}") from exc


def display_host(bind_host: str | None = None) -> str:
    """Hostname to print in advertised viewer URLs."""
    if resolved_bind_host(bind_host) == HOST:
        return HOST
    return short_hostname() or HOST


def local_ipv4_addresses() -> frozenset[ipaddress.IPv4Address]:
    """Best-effort set of non-loopback IPv4 addresses configured on this host."""
    found: set[ipaddress.IPv4Address] = set()

    def _add(raw_ip: str) -> None:
        try:
            addr = ipaddress.IPv4Address(raw_ip)
        except ValueError:
            return
        if not addr.is_loopback and not addr.is_unspecified:
            found.add(addr)

    host_candidates = [socket.gethostname().strip()]
    short = short_hostname()
    if short and short not in host_candidates:
        host_candidates.append(short)
    for name in host_candidates:
        if not name:
            continue
        try:
            for item in socket.getaddrinfo(name, None, socket.AF_INET):
                if item[4]:
                    _add(str(item[4][0]))
        except OSError:
            pass
    for probe_target in ("10.255.255.255", "192.0.2.1"):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect((probe_target, 1))
            _add(str(sock.getsockname()[0]))
        except OSError:
            pass
        finally:
            sock.close()
    # Tailscale `utun` interfaces may not map to `<host>.local`; read local interface addresses if none matched yet.
    if not any(addr in TAILSCALE_V4 for addr in found):
        for argv in (["ifconfig"], ["ip", "-4", "-o", "addr"]):
            try:
                done = subprocess.run(
                    argv, capture_output=True, text=True, timeout=1, stdin=subprocess.DEVNULL, check=False,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            if done.returncode == 0:
                for match in _INET_ADDR_RE.finditer(done.stdout):
                    _add(match.group(1))
                break
    return frozenset(found)


def allowed_client_networks(
    bind_host: str,
    local_ips: Iterable[ipaddress.IPv4Address] | None = None,
) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Client source CIDRs permitted to connect: loopback, plus local ``/24`` and Tailscale when non-loopback."""
    nets: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = [LOOPBACK_V4, LOOPBACK_V6]
    if bind_host != HOST:
        if bind_host != DEFAULT_BIND_HOST:
            try:
                ips: Iterable[ipaddress.IPv4Address] = (ipaddress.IPv4Address(bind_host),)
            except ValueError:
                ips = ()
        else:
            ips = local_ipv4_addresses() if local_ips is None else local_ips
        for addr in sorted(ips, key=int):
            if addr in TAILSCALE_V4:
                for ts_net in (TAILSCALE_V4, TAILSCALE_V6):
                    if ts_net not in nets:
                        nets.append(ts_net)
            elif (addr.is_private or addr.is_link_local) and not addr.is_loopback:
                subnet = ipaddress.IPv4Network(f"{addr}/24", strict=False)
                if subnet not in nets:
                    nets.append(subnet)
    return tuple(nets)


def client_allowed(
    client_ip: str,
    networks: Sequence[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> bool:
    """True when ``client_ip`` belongs to one of ``networks``."""
    try:
        addr = ipaddress.ip_address(str(client_ip or "").split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return any(addr in net for net in networks)


def allowed_host_names(
    bind_host: str,
    local_ips: Iterable[ipaddress.IPv4Address] | None = None,
) -> frozenset[str]:
    """Lowercase hostnames/IPs (without port) valid in ``Host`` headers and ``SHIPLOOP_VIEWER_URL``."""
    names: set[str] = {HOST, "localhost", "[::1]"}
    if bind_host != HOST:
        short = short_hostname()
        full = socket.gethostname().strip().rstrip(".").lower()
        if short:
            names.add(short)
            names.add(f"{short}.local")
        if full:
            names.add(full)
        ips = local_ipv4_addresses() if local_ips is None else local_ips
        for addr in ips:
            names.add(str(addr))
            if addr in TAILSCALE_V4:
                try:
                    rdns = socket.gethostbyaddr(str(addr))[0].strip().rstrip(".").lower()
                except OSError:
                    rdns = ""
                if rdns:
                    names.add(rdns)
                    names.add(rdns.split(".", 1)[0])
    return frozenset(names)


def scope_label(
    bind_host: str,
    networks: Sequence[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> str:
    """Human-readable client reachability label for banners and metadata."""
    if bind_host == HOST:
        return "this machine only"
    if TAILSCALE_V4 in networks:
        return "local /24 & Tailscale"
    return "local /24 only"


def default_port(root: Path) -> int:
    """The port one run's single-run viewer tries first."""
    return PORT_BASE + zlib.crc32(str(root).encode("utf-8")) % PORT_SPAN


def read_page(root: Path, name: str) -> bytes:
    """The bytes of one published page; FileNotFoundError when absent, ValueError when it is not a plain file."""
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(root / name, flags)
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise ValueError(f"{name} is not a regular file") from exc
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f"{name} is not a regular unlinked file")
        return handle.read()


class _ViewerServerBase(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True
    block_on_close = False
    bind_host: str = DEFAULT_BIND_HOST
    display_host_name: str = HOST
    allowed_networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (LOOPBACK_V4, LOOPBACK_V6)
    _allowed_host_names: frozenset[str] = frozenset({HOST, "localhost", "[::1]"})
    scope_desc: str = "this machine only"

    def allowed_hosts(self) -> frozenset[str]:
        port = self.server_address[1]
        return frozenset(f"{name}:{port}" for name in self._allowed_host_names)

    def client_is_allowed(self, client_ip: str) -> bool:
        return client_allowed(client_ip, self.allowed_networks)


def _bind_viewer_socket(
    server_cls: type[_ViewerServerBase],
    handler_cls: type[BaseHTTPRequestHandler],
    ports: Sequence[int],
    bind_host: str | None = None,
) -> _ViewerServerBase:
    """Bind ``server_cls`` using resolved bind address (falling back to loopback if 0.0.0.0 is EACCES)."""
    requested = resolved_bind_host(bind_host)
    bind_attempts = [requested] if requested == HOST else [requested, HOST]
    for effective_bind in bind_attempts:
        for candidate in ports:
            try:
                server = server_cls((effective_bind, candidate), handler_cls)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EPERM) and effective_bind != HOST:
                    break
                if exc.errno != errno.EADDRINUSE or candidate == ports[-1]:
                    raise
                continue
            ips = local_ipv4_addresses() if effective_bind != HOST else frozenset()
            if effective_bind not in (HOST, DEFAULT_BIND_HOST):
                ips = frozenset({ipaddress.IPv4Address(effective_bind)})
            server.bind_host = effective_bind
            server.display_host_name = display_host(effective_bind)
            server.allowed_networks = allowed_client_networks(effective_bind, ips)
            server._allowed_host_names = allowed_host_names(effective_bind, ips)
            server.scope_desc = scope_label(effective_bind, server.allowed_networks)
            return server
    raise OSError(errno.EADDRINUSE, "no free port to serve on")


class _Server(_ViewerServerBase):
    root: Path


class _Handler(BaseHTTPRequestHandler):
    server: _Server
    server_version = "ShipLoopViewer"
    sys_version = ""
    timeout = 5.0

    def version_string(self) -> str:
        return self.server_version

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - stdlib signature
        pass  # the terminal shows the address, not a line per check

    def _send(self, status: int, body: bytes, *, head: bool, kind: str = "text/plain; charset=utf-8",
              allow: str = "", policy: str = POLICY, extra_headers: Mapping[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", policy)
        if allow:
            self.send_header("Allow", allow)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _serve(self, *, head: bool) -> None:
        if not self.server.client_is_allowed(self.client_address[0]):
            return self._send(403, b"Forbidden client\n", head=head)
        # A page on another site that resolves its own name to loopback/host must not read these pages.
        if (self.headers.get("Host") or "").lower() not in self.server.allowed_hosts():
            return self._send(403, b"Unknown host\n", head=head)
        name, kind = PAGES.get(urlsplit(self.path).path, (None, ""))
        if name is None:
            return self._send(404, b"Not found\n", head=head)
        try:
            body = read_page(self.server.root, name)
        except FileNotFoundError:
            return self._send(404, f"{name} is not published yet\n".encode(), head=head)
        except (OSError, ValueError):
            return self._send(403, f"{name} is not a plain file\n".encode(), head=head)
        self._send(200, body, head=head, kind=kind)

    def do_GET(self) -> None:  # noqa: N802
        self._serve(head=False)

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve(head=True)

    def _read_only(self) -> None:
        self._send(405, b"This viewer is read-only\n", head=False, allow="GET, HEAD")

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _read_only


def bind(root: Path, port: int | None, bind_host: str | None = None) -> _Server:
    """A listening server for ``root``."""
    ports = [port] if port is not None else [default_port(root) + step for step in range(PORT_TRIES)]
    server = _bind_viewer_socket(_Server, _Handler, ports, bind_host=bind_host)
    assert isinstance(server, _Server)
    server.root = root
    return server


def _write_viewer_record(
    lock_fd: int | None,
    mode: str,
    port: int,
    run_dir: Path | None = None,
    run_id: str = "",
    managed_by: str = "user",
    host_name: str = HOST,
    bind_host: str = HOST,
    scope: str = "this machine only",
) -> int | None:
    """Acquire ``viewer.lock`` if not already held, publish ``viewer.json``, and return the lock fd."""
    try:
        import shiploop_registry as registry
        if lock_fd is None:
            lock_fd = registry.acquire_viewer_lock()
        if lock_fd is None:
            return None
        pid = os.getpid()
        registry.write_viewer_info({
            "pid": pid,
            "lstart": registry.process_lstart(pid),
            "host": host_name,
            "bind_host": bind_host,
            "scope": scope,
            "port": port,
            "url": f"http://{host_name}:{port}",
            "mode": mode,
            "managed_by": managed_by,
            "state_home": str(registry.state_home()),
            "run_dir": str(run_dir) if run_dir is not None else "",
            "run_id": run_id,
            "started_at": registry.now_utc(),
            "cli": str(Path(__file__).resolve().parent / "shiploop"),
        })
        return lock_fd
    except OSError:
        return None


def _release_viewer(lock_fd: int | None) -> None:
    if lock_fd is None:
        return
    try:
        import shiploop_registry as registry
        registry.clear_viewer_info(os.getpid())
    except OSError:
        pass
    try:
        import fcntl
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(lock_fd)
    except OSError:
        pass


def _serve_with_wakeup(
    server: ThreadingHTTPServer,
    *,
    watch_tick: Callable[[], bool] | None = None,
    watch_interval: float = 5.0,
) -> None:
    """Run ``server.serve_forever()`` with an async-signal-safe wakeup pipe for SIGTERM/SIGINT & watchdog."""
    wake_r, wake_w = os.pipe()
    os.set_blocking(wake_r, False)
    os.set_blocking(wake_w, False)
    on_main = threading.current_thread() is threading.main_thread()
    prev_sigterm = signal.getsignal(signal.SIGTERM) if on_main else None
    prev_sigint = signal.getsignal(signal.SIGINT) if on_main else None

    def _wake(_signum: int, _frame: Any) -> None:
        try:
            os.write(wake_w, b"\x01")
        except BaseException:  # noqa: BLE001 - strictly async-signal-safe pipe write
            pass

    def _watcher() -> None:
        sel = selectors.DefaultSelector()
        sel.register(wake_r, selectors.EVENT_READ)
        try:
            while True:
                timeout = watch_interval if watch_tick is not None else None
                events = sel.select(timeout=timeout)
                if events:
                    data = b""
                    try:
                        data = os.read(wake_r, 64)
                    except OSError:
                        pass
                    if b"\x01" in data:
                        server.shutdown()
                    return
                if watch_tick is not None:
                    try:
                        if watch_tick():
                            server.shutdown()
                            return
                    except Exception:  # noqa: BLE001 - watchdog must never crash server
                        # Last resort only: a tick that cannot read its inputs must decide for itself (the auto
                        # hub's counts as idle), because an error swallowed here is a tick that never stops the hub.
                        pass
        finally:
            sel.close()

    watcher = threading.Thread(target=_watcher, daemon=True)
    watcher.start()
    if on_main:
        signal.signal(signal.SIGTERM, _wake)
        signal.signal(signal.SIGINT, _wake)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        if on_main:
            if prev_sigterm is not None:
                signal.signal(signal.SIGTERM, prev_sigterm)
            if prev_sigint is not None:
                signal.signal(signal.SIGINT, prev_sigint)
        try:
            os.write(wake_w, b"\x00")
        except OSError:
            pass
        watcher.join(timeout=2.0)
        for fd in (wake_r, wake_w):
            try:
                os.close(fd)
            except OSError:
                pass


def serve(
    root: Path,
    *,
    port: int | None = None,
    bind_host: str | None = None,
    out: Callable[[str], None] | None = None,
) -> int:
    """Serve ``root``'s pages until interrupted; the address is announced once it is listening."""
    server = bind(root, port, bind_host=bind_host)
    actual_port = server.server_address[1]
    lock_fd = _write_viewer_record(
        None,
        "single",
        actual_port,
        run_dir=root,
        managed_by="user",
        host_name=server.display_host_name,
        bind_host=server.bind_host,
        scope=server.scope_desc,
    )
    say = out or (lambda text: print(text, flush=True))
    say(f"ShipLoop viewer: http://{server.display_host_name}:{actual_port}/ (read-only, {server.scope_desc}; Ctrl-C stops it)")
    try:
        _serve_with_wakeup(server)
    finally:
        # Close the listening socket BEFORE releasing viewer.lock so callers never observe lock-free + port-bound.
        server.server_close()
        _release_viewer(lock_fd)
    return 0


# ---------------------------------------------------------------- Multi-run hub

def _stat_mtime(path: Path) -> int:
    try:
        return path.lstat().st_mtime_ns
    except OSError:
        return 0


def _stat_size(path: Path) -> int:
    try:
        return path.lstat().st_size
    except OSError:
        return 0


def _read_json_safe(path: Path, limit: int = 256 * 1024) -> dict[str, Any]:
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return {}
    try:
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
                return {}
            data = json.loads(handle.read(limit + 1).decode("utf-8"))
            return data if isinstance(data, dict) else {}
    except (OSError, UnicodeError, ValueError):
        return {}


def _experiments_mtime(run_dir: Path) -> int:
    exp_dir = run_dir / "experiments"
    latest = _stat_mtime(exp_dir)
    try:
        if exp_dir.is_dir() and not exp_dir.is_symlink():
            for child in sorted(exp_dir.iterdir())[:24]:
                if child.is_symlink():
                    continue
                latest = max(latest, _stat_mtime(child))
                if child.is_dir():
                    latest = max(latest, _stat_mtime(child / "decision.md"), _stat_mtime(child / "meta.json"))
    except OSError:
        pass
    return latest


def _run_cache_key(run_dir: Path, state: Mapping[str, Any]) -> tuple[Any, ...]:
    action_id = ""
    try:
        import shiploop_navigator as navigator
        cur = navigator.current_action(state)
        if isinstance(cur, Mapping):
            action_id = str(cur.get("id") or "")
    except Exception:  # noqa: BLE001
        pass
    return (
        state.get("revision"),
        state.get("status"),
        _stat_mtime(run_dir / "state.md"),
        _stat_mtime(run_dir / "timeline.json"),
        _stat_mtime(run_dir / "trace.jsonl"),
        _stat_size(run_dir / "trace.jsonl"),
        _stat_mtime(run_dir / "progress-observer.json"),
        _stat_mtime(run_dir / "callback-attempts"),
        _stat_mtime(run_dir / "owner-notes"),
        _experiments_mtime(run_dir),
        _stat_mtime(run_dir / f"loops/{action_id}-terminal.json") if action_id else 0,
        _stat_mtime(run_dir / f"checks/{action_id}.md") if action_id else 0,
        _stat_mtime(run_dir / "report.html"),
    )


def _priority_bucket(display_status: str) -> int:
    if display_status in ("awaiting", "service", "blocked"):
        return 0
    if display_status in ("active", "reviewing"):
        return 1
    if display_status == "paused":
        return 2
    return 3


def _parse_iso_ts(stamp: Any) -> float:
    if not isinstance(stamp, str) or not stamp:
        return 0.0
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except (ValueError, OverflowError, OSError):
        return 0.0


def hub_runs_payload(
    extra_roots: Sequence[Path | str] = (),
    *,
    cache: dict[str, tuple[tuple[Any, ...], dict[str, Any]]] | None = None,
    state_cache: dict[str, tuple[int, int, Mapping[str, Any]]] | None = None,
    viewer_info: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the JSON payload for ``GET /api/runs`` and ``shiploop runs --json``."""
    import shiploop_hub_model as hub_model
    import shiploop_navigator as navigator
    import shiploop_privacy as privacy
    import shiploop_progress as progress
    import shiploop_progress_data as data
    import shiploop_registry as registry
    import shiploop_story as story_data

    discovered = registry.discover_runs(extra_roots=extra_roots, state_cache=state_cache)
    conflicts = registry.shared_source_repo_conflicts(discovered)
    runs_out: list[dict[str, Any]] = []
    seen_dirs: set[str] = set()

    for entry in discovered:
        run_dir_str = entry["run_dir"]
        seen_dirs.add(run_dir_str)
        run_path = Path(run_dir_str)
        state = entry["state"]
        cache_key = _run_cache_key(run_path, state)
        cached = cache.get(run_dir_str) if cache is not None else None
        if cached is not None and cached[0] == cache_key:
            projected = dict(cached[1])
        else:
            try:
                navigator.validate(state)
            except Exception:  # noqa: BLE001
                continue
            display_status, display_label = navigator.display_status(state)
            timeline = {}
            tl_raw = registry._read_regular_bytes(run_path / "timeline.json", 1024 * 1024)
            if tl_raw is not None:
                try:
                    timeline, _ = story_data.normalise_timeline(json.loads(tl_raw.decode("utf-8")))
                except (UnicodeError, ValueError):
                    timeline = {}
            facts = navigator.narrative_facts(state, timeline or None)
            where = navigator._status_where(state)
            next_label, next_text = navigator._status_next(state)
            inflight = data.inflight_activity(run_path, state, timeline=timeline)
            goal = navigator._status_text(navigator._title_from_prompt(state.get("prompt") or ""), 110)
            goal = privacy.redact_text(goal)
            reason = privacy.redact_text(str(state.get("status_reason") or ""))
            obs_record = _read_json_safe(run_path / progress.STATUS, 16 * 1024)
            obs_running = False
            try:
                obs_running = progress.running(run_path)
            except (OSError, ValueError):
                obs_running = False
            planning_summary = ""
            try:
                import shiploop_planning_status as planning_status
                obs = planning_status.plan_observability(run_path, state)
                planning_summary = " · ".join(
                    " ".join(line.split()) for line in planning_status.status_lines(obs) if line.strip()
                )
            except Exception:  # noqa: BLE001
                planning_summary = ""
            extras = hub_model.run_summary_extras(run_path, state, timeline, entry)
            terminal = state.get("status") in ("done", "halted")
            has_report = terminal and (run_path / "report.html").is_file()
            key = entry["run_key"]
            projected = {
                "run_id": entry["run_id"],
                "run_key": key,
                "run_dir": run_dir_str,
                "repo": entry["repo"],
                "source_repo": entry["source_repo"],
                "repo_name": Path(entry["source_repo"] or entry["repo"]).name or entry["repo"],
                "workspace_root": entry["workspace_root"],
                "execution_mode": entry["execution_mode"],
                "delegation": entry["delegation"],
                "host": entry["host"],
                "status": state.get("status"),
                "display_status": display_status,
                "display_label": display_label,
                "priority_bucket": _priority_bucket(display_status),
                "goal": goal,
                "revision": state.get("revision"),
                "stage": navigator.current_stage(state),
                "where": where,
                "next_label": next_label,
                "next_text": next_text,
                "reason": reason,
                "planning_summary": planning_summary,
                "phases": facts["phases"],
                "inflight": inflight,
                "observer": {
                    "running": obs_running,
                    "status": obs_record.get("status", ""),
                    "observed_at": obs_record.get("observed_at", ""),
                },
                "urls": {
                    "progress": f"/runs/{key}/progress.html",
                    "trace": f"/runs/{key}/trace.html",
                    "report": f"/runs/{key}/report.html" if has_report else None,
                },
                **extras,
            }
            if cache is not None:
                cache[run_dir_str] = (cache_key, projected)

        # Keep live owner liveness & shared-repo conflict tags fresh even when state files are cached.
        source_abs = os.path.abspath(str(projected.get("source_repo") or projected.get("repo") or ""))
        conflict_peers = [rid for rid in conflicts.get(source_abs, ()) if rid != projected["run_id"]]
        attention: list[str] = []
        ds = projected["display_status"]
        if ds == "awaiting":
            attention.append("Waiting on you")
        elif ds == "service":
            attention.append("Waiting on service")
        elif ds == "blocked":
            attention.append("Blocked")
        if projected["status"] == "active" and entry["owner_alive"] is False:
            attention.append("Host owner process not running")
        if conflict_peers:
            attention.append(f"Shares source repo with {', '.join(conflict_peers)}")
        projected = {
            **projected,
            "run_key": entry["run_key"],
            "model": entry.get("model") or projected.get("model", ""),
            "effort": entry.get("effort") or projected.get("effort", ""),
            "urls": {
                "progress": f"/runs/{entry['run_key']}/progress.html",
                "trace": f"/runs/{entry['run_key']}/trace.html",
                "report": (f"/runs/{entry['run_key']}/report.html"
                           if projected["urls"].get("report") else None),
            },
            "keepalive": {
                "owner": entry["keepalive_owner"],
                "alive": entry["owner_alive"],
            },
            "shared_repo_peers": conflict_peers,
            "attention_reasons": attention,
        }
        if attention and projected["priority_bucket"] > 0 and projected["status"] not in ("done", "halted"):
            projected["priority_bucket"] = 0
        runs_out.append(projected)

    if cache is not None:
        for stale in list(cache):
            if stale not in seen_dirs:
                del cache[stale]

    # Within each priority bucket, show highest attention count and newest activity first.
    runs_out.sort(key=lambda row: (
        row["priority_bucket"],
        -len(row["attention_reasons"]),
        -_parse_iso_ts(row["inflight"].get("last_event_at")),
        row["run_id"],
    ))

    counts = {
        "total": len(runs_out),
        "attention": sum(1 for r in runs_out if r["priority_bucket"] == 0),
        "active": sum(1 for r in runs_out if r["display_status"] in ("active", "reviewing")),
        "paused": sum(1 for r in runs_out if r["display_status"] == "paused"),
        "done": sum(1 for r in runs_out if r["display_status"] in ("done", "halted")),
    }
    version_basis = json.dumps(
        {"counts": counts, "conflicts": conflicts, "runs": runs_out},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    runs_version = hashlib.sha256(version_basis).hexdigest()[:16]
    return {
        "schema": "shiploop-hub/v1",
        "runs_version": runs_version,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "viewer": dict(viewer_info) if viewer_info else registry.active_viewer(),
        "shared_repo_conflicts": conflicts,
        "counts": counts,
        "runs": runs_out,
    }


class _HubServer(_ViewerServerBase):
    extra_roots: tuple[Path, ...]
    cache: dict[str, tuple[tuple[Any, ...], dict[str, Any]]]
    state_cache: dict[str, tuple[int, int, Mapping[str, Any]]]
    detail_cache: dict[str, tuple[tuple[Any, ...], str, dict[str, Any]]]
    viewer_info: dict[str, Any]
    _lock: threading.RLock
    _run_map: dict[str, Path]
    _run_entries: dict[str, dict[str, Any]]

    def _update_run_index(self, runs: Sequence[Mapping[str, Any]]) -> None:
        with self._lock:
            self._run_map = {str(row["run_key"]): Path(str(row["run_dir"])) for row in runs}
            self._run_entries = {str(row["run_key"]): dict(row) for row in runs}

    def get_runs_payload(self) -> dict[str, Any]:
        with self._lock:
            payload = hub_runs_payload(
                self.extra_roots,
                cache=self.cache,
                state_cache=self.state_cache,
                viewer_info=self.viewer_info,
            )
            runs = payload["runs"]
            self._update_run_index(runs)
            seen_dirs = {str(row["run_dir"]) for row in runs}
            for stale in list(self.detail_cache):
                if stale not in seen_dirs:
                    del self.detail_cache[stale]
            return payload

    def resolve_run_dir(self, run_key: str) -> Path | None:
        with self._lock:
            found = self._run_map.get(run_key)
        if found is not None and found.is_dir() and not found.is_symlink():
            return found
        import shiploop_registry as registry
        with self._lock:
            discovered = registry.discover_runs(extra_roots=self.extra_roots, state_cache=self.state_cache)
            self._run_map = {item["run_key"]: Path(item["run_dir"]) for item in discovered}
            self._run_entries = {item["run_key"]: dict(item) for item in discovered}
            return self._run_map.get(run_key)

    def _load_state_cached(self, run_dir: Path) -> Mapping[str, Any]:
        run_dir_str = str(run_dir)
        state_path = run_dir / "state.md"
        info = state_path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("state.md is not a regular file")
        with self._lock:
            cached = self.state_cache.get(run_dir_str)
        if cached is not None and cached[0] == info.st_mtime_ns and cached[1] == info.st_size:
            return cached[2]
        import shiploop_hub_model as hub_model
        state = hub_model.load_state_safe(run_dir)
        with self._lock:
            self.state_cache[run_dir_str] = (info.st_mtime_ns, info.st_size, state)
        return state

    def get_run_detail(self, run_key: str) -> tuple[str, dict[str, Any]] | None:
        run_dir = self.resolve_run_dir(run_key)
        if run_dir is None:
            return None
        import shiploop_hub_model as hub_model
        with self._lock:
            entry = self._run_entries.get(run_key)
        try:
            state = self._load_state_cached(run_dir)
            sig = hub_model.detail_watch_signature(run_dir, state, entry=entry)
        except (OSError, ValueError):
            return None
        ver = hub_model.detail_version_digest(sig)
        run_dir_str = str(run_dir)
        with self._lock:
            cached = self.detail_cache.get(run_dir_str)
        if cached is not None and cached[0] == sig:
            return cached[1], dict(cached[2])
        try:
            detail = hub_model.build_run_detail(run_dir, entry=entry)
        except (OSError, ValueError):
            return None
        with self._lock:
            self.detail_cache[run_dir_str] = (sig, ver, detail)
        return ver, detail


class _HubHandler(BaseHTTPRequestHandler):
    server: _HubServer
    server_version = "ShipLoopHub"
    sys_version = ""
    timeout = 5.0

    def version_string(self) -> str:
        return self.server_version

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass

    def _send(self, status: int, body: bytes, *, head: bool, kind: str = "text/plain; charset=utf-8",
              allow: str = "", policy: str = HUB_POLICY, extra_headers: Mapping[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", policy)
        if allow:
            self.send_header("Allow", allow)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _send_json(self, status: int, payload: Any, *, head: bool) -> None:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(status, raw, head=head, kind=JSON, policy=HUB_POLICY)

    def _serve_run_page(self, run_dir: Path, subpath: str, *, head: bool) -> None:
        name, kind = PAGES.get("/" + subpath.lstrip("/"), (None, ""))
        if name is None:
            return self._send(404, b"Not found\n", head=head, policy=POLICY)
        if not head and name in ("progress.html", "trace.html"):
            try:
                import shiploop_progress as progress
                if not progress.finished(run_dir) and not (run_dir / progress.DISABLED).exists():
                    if not (run_dir / name).exists():
                        progress.observe(run_dir, watch=False)
                    if not progress.running(run_dir):
                        progress.ensure(run_dir)
            except Exception:  # noqa: BLE001 - best-effort wakeup when viewing a run
                pass
        try:
            body = read_page(run_dir, name)
        except FileNotFoundError:
            return self._send(404, f"{name} is not published yet\n".encode(), head=head, policy=POLICY)
        except (OSError, ValueError):
            return self._send(403, f"{name} is not a plain file\n".encode(), head=head, policy=POLICY)
        self._send(200, body, head=head, kind=kind, policy=POLICY)

    def _serve(self, *, head: bool) -> None:
        if not self.server.client_is_allowed(self.client_address[0]):
            return self._send(403, b"Forbidden client\n", head=head)
        if (self.headers.get("Host") or "").lower() not in self.server.allowed_hosts():
            return self._send(403, b"Unknown host\n", head=head)
        parsed = urlsplit(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            return self._send(200, _HUB_HTML.encode("utf-8"), head=head, kind=HTML, policy=HUB_POLICY)
        if path == "/api/runs":
            payload = self.server.get_runs_payload()
            return self._send_json(200, payload, head=head)
        if path == "/api/poll":
            qs = parse_qs(parsed.query, keep_blank_values=True)
            req_run = (qs.get("run") or [""])[0].strip()
            auto_select = (qs.get("auto") or [""])[0].strip() == "1"
            client_runs_v = (qs.get("runs_v") or [""])[0].strip()
            client_run_v = (qs.get("run_v") or [""])[0].strip()

            runs_payload = self.server.get_runs_payload()
            runs_version = str(runs_payload.get("runs_version") or "")
            runs_changed = client_runs_v != runs_version

            if not req_run and auto_select and runs_payload["runs"]:
                req_run = str(runs_payload["runs"][0]["run_key"])

            detail_res = self.server.get_run_detail(req_run) if req_run else None
            detail_missing = bool(req_run and detail_res is None)
            run_version = detail_res[0] if detail_res is not None else ""
            detail_changed = bool(detail_res is not None and client_run_v != run_version)

            if not runs_changed and not detail_changed and not detail_missing:
                return self._send_json(200, {
                    "schema": "shiploop-hub-poll/v1",
                    "unchanged": True,
                    "selected_run": req_run,
                    "runs_version": runs_version,
                    "run_version": run_version,
                    "generated_at": runs_payload["generated_at"],
                }, head=head)

            body: dict[str, Any] = {
                "schema": "shiploop-hub-poll/v1",
                "unchanged": False,
                "selected_run": req_run,
                "runs_version": runs_version,
                "run_version": run_version,
                "generated_at": runs_payload["generated_at"],
            }
            if runs_changed:
                body["runs_payload"] = runs_payload
            if detail_changed and detail_res is not None:
                body["detail"] = detail_res[1]
            elif detail_missing:
                body["detail_error"] = "not_found"
            return self._send_json(200, body, head=head)

        if path.startswith("/api/runs/"):
            rest = path[len("/api/runs/"):]
            run_key, sep, sub = rest.partition("/")
            if not sep or not run_key:
                return self._send(404, b"Not found\n", head=head)
            if sub == "detail":
                res = self.server.get_run_detail(run_key)
                if res is None:
                    return self._send(404, b"Unknown run\n", head=head)
                return self._send_json(200, res[1], head=head)
            if sub == "artifact":
                run_dir = self.server.resolve_run_dir(run_key)
                if run_dir is None:
                    return self._send(404, b"Unknown run\n", head=head)
                qs = parse_qs(parsed.query, keep_blank_values=True)
                scope = (qs.get("scope") or ["run"])[0].strip()
                rel_path = (qs.get("path") or [""])[0]
                if not rel_path or scope not in ("run", "repo"):
                    return self._send(400, b"Invalid artifact parameters\n", head=head)
                import shiploop_hub_model as hub_model
                import shiploop_observation_io as obs_io
                try:
                    st = self.server._load_state_cached(run_dir)
                    artifact = hub_model.read_run_artifact(run_dir, st, scope, rel_path)
                except FileNotFoundError:
                    return self._send(404, b"Artifact not found\n", head=head)
                except (PermissionError, obs_io._UnsafeSource, ValueError) as exc:
                    return self._send(403, (str(exc) + "\n").encode("utf-8"), head=head)
                except OSError:
                    return self._send(403, b"Artifact unavailable\n", head=head)
                return self._send_json(200, artifact, head=head)
            return self._send(404, b"Not found\n", head=head)

        if path.startswith("/runs/"):
            rest = path[len("/runs/"):]
            if "/" not in rest:
                return self._send(302, b"", head=head, extra_headers={"Location": f"/runs/{rest}/"})
            run_key, _, sub = rest.partition("/")
            run_dir = self.server.resolve_run_dir(run_key)
            if run_dir is None:
                return self._send(404, b"Unknown run\n", head=head, policy=POLICY)
            return self._serve_run_page(run_dir, sub, head=head)
        self._send(404, b"Not found\n", head=head)

    def do_GET(self) -> None:  # noqa: N802
        self._serve(head=False)

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve(head=True)

    def _read_only(self) -> None:
        self._send(405, b"This viewer is read-only\n", head=False, allow="GET, HEAD")

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _read_only


def bind_hub(
    extra_roots: Sequence[Path | str] = (),
    port: int | None = None,
    bind_host: str | None = None,
) -> _HubServer:
    """Bind the multi-run hub server."""
    ports = [port] if port is not None else [DEFAULT_HUB_PORT + step for step in range(PORT_TRIES)]
    server = _bind_viewer_socket(_HubServer, _HubHandler, ports, bind_host=bind_host)
    assert isinstance(server, _HubServer)
    server.extra_roots = tuple(Path(os.path.abspath(os.fspath(item))) for item in extra_roots)
    server.cache = {}
    server.state_cache = {}
    server.detail_cache = {}
    server._lock = threading.RLock()
    server._run_map = {}
    server._run_entries = {}
    server.viewer_info = {
        "pid": os.getpid(),
        "host": server.display_host_name,
        "bind_host": server.bind_host,
        "scope": server.scope_desc,
        "port": server.server_address[1],
        "url": f"http://{server.display_host_name}:{server.server_address[1]}",
        "mode": "hub",
    }
    return server


def serve_hub(
    *,
    extra_roots: Sequence[Path | str] = (),
    port: int | None = None,
    bind_host: str | None = None,
    out: Callable[[str], None] | None = None,
    managed_by: str = "user",
    idle_timeout: float = 1800.0,
    auto_grace: float = 20.0,
    require_lock: bool = False,
) -> int:
    """Serve the multi-run ShipLoop hub until interrupted or auto-watchdog triggers."""
    import shiploop_registry as registry

    pre_lock_fd: int | None = None
    if require_lock:
        try:
            pre_lock_fd = registry.acquire_viewer_lock()
        except OSError:
            pre_lock_fd = None
        if pre_lock_fd is None:
            return 0

    combined_roots: list[Path | str] = list(extra_roots)
    for root in registry.default_cwd_roots():
        if root not in combined_roots:
            combined_roots.append(root)
    try:
        server = bind_hub(extra_roots=combined_roots, port=port, bind_host=bind_host)
    except Exception:
        _release_viewer(pre_lock_fd)
        raise
    actual_port = server.server_address[1]
    server.viewer_info["port"] = actual_port
    server.viewer_info["url"] = f"http://{server.display_host_name}:{actual_port}"
    server.viewer_info["managed_by"] = managed_by
    try:
        registry.prune_registry()
    except Exception:  # noqa: BLE001
        pass
    lock_fd = _write_viewer_record(
        pre_lock_fd,
        "hub",
        actual_port,
        managed_by=managed_by,
        host_name=server.display_host_name,
        bind_host=server.bind_host,
        scope=server.scope_desc,
    )

    started_at = time.monotonic()
    watchdog_state = {"last_activity": started_at, "last_version": "", "promoted": False}

    def _auto_watchdog() -> bool:
        if watchdog_state["promoted"]:
            return False
        info = registry._read_json_file(registry.viewer_info_path())
        if info and info.get("pid") == os.getpid() and info.get("managed_by") == "user":
            server.viewer_info["managed_by"] = "user"
            watchdog_state["promoted"] = True
            return False
        try:
            payload = server.get_runs_payload()
        except Exception:  # noqa: BLE001 - an unreadable tick is an idle tick, never a reason to run forever
            # A tick that cannot read the runs counts as one with no activity: ``last_activity`` stays, so the hub
            # stops ``idle_timeout`` after the last change it read, or after its start if it never read one.  Seen
            # 2026-12-08: a hub started from a package copy that a test deleted before the first reading failed every
            # reading (ModuleNotFoundError: shiploop_hub_model) and, with the error swallowed below, never stopped.
            return (time.monotonic() - watchdog_state["last_activity"]) >= idle_timeout
        active_runs = any(row.get("status") not in ("done", "halted") for row in payload.get("runs", ()))
        now_mono = time.monotonic()
        if active_runs:
            runs_version = str(payload.get("runs_version") or "")
            if runs_version != watchdog_state["last_version"]:
                watchdog_state["last_version"] = runs_version
                watchdog_state["last_activity"] = now_mono
            return (now_mono - watchdog_state["last_activity"]) >= idle_timeout
        return (now_mono - started_at) >= auto_grace

    say = out or (lambda text: print(text, flush=True))
    say(f"ShipLoop hub: http://{server.display_host_name}:{actual_port}/ (read-only, all runs, {server.scope_desc}; Ctrl-C stops it)")
    try:
        _serve_with_wakeup(
            server,
            watch_tick=_auto_watchdog if managed_by == "auto" else None,
            watch_interval=5.0,
        )
    finally:
        # Close listening socket BEFORE releasing viewer.lock so port is free once lock clears.
        server.server_close()
        _release_viewer(lock_fd)
    return 0


if __name__ == "__main__":
    sys.exit("run it through `shiploop view --serve`")
