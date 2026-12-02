"""ShipLoop Hub web server lifecycle and desktop browser auto-open."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Mapping
import urllib.error
import urllib.request

HARNESS = Path(__file__).resolve().parents[1]
ROOT = HARNESS.parents[1]
_URL_RE = re.compile(r"https?://[A-Za-z0-9.\[\]:-]+:\d+")


def _viewer_env(base_env: Mapping[str, str], viewer_state_home: Path) -> dict[str, str]:
    env = dict(base_env)
    env["SHIPLOOP_STATE_HOME"] = str(viewer_state_home)
    env["SHIPLOOP_PROGRESS"] = "watch"
    return env


def _cli_path(repo_root: Path) -> Path:
    return Path(repo_root) / "skills" / "shiploop" / "scripts" / "shiploop"


def probe_hub_alive(url: str | None, *, timeout: float = 2.0) -> bool:
    """Return True when the ShipLoop Hub HTTP server answers on ``url``."""
    if not url or not isinstance(url, str):
        return False
    target = url.rstrip("/") + "/"
    try:
        with urllib.request.urlopen(target, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 500
    except (OSError, ValueError, urllib.error.URLError):
        return False


def read_viewer_url(viewer_state_home: Path) -> str | None:
    viewer_json = viewer_state_home / "viewer.json"
    if not viewer_json.is_file():
        return None
    try:
        data = json.loads(viewer_json.read_text(encoding="utf-8"))
        url = data.get("url")
        return url.rstrip("/") if isinstance(url, str) and url.strip() else None
    except (OSError, ValueError):
        return None


def start_hub(
    live_root: Path,
    viewer_state_home: Path,
    *,
    repo_root: Path = ROOT,
    port: int = 0,
) -> str | None:
    """Start detached ShipLoop Hub with cwd=repo_root so rung listener reaping never touches it."""
    viewer_state_home.mkdir(parents=True, exist_ok=True)
    cli = _cli_path(repo_root)
    if not cli.is_file():
        return None
    env = _viewer_env(os.environ, viewer_state_home)
    done = subprocess.run(
        [
            sys.executable, "-B", str(cli), "view", "--serve", "--background",
            "--port", str(port), "--runs-root", str(live_root), "--interval", "2",
        ],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    if done.returncode != 0:
        return None
    url = read_viewer_url(viewer_state_home)
    if url:
        return url
    match = _URL_RE.search(done.stdout)
    return match.group(0).rstrip("/") if match else None


def ensure_hub(
    live_root: Path,
    viewer_state_home: Path,
    *,
    repo_root: Path = ROOT,
    port: int = 0,
    probe_fn=probe_hub_alive,
    start_fn=start_hub,
) -> str | None:
    """Reuse an already-live Hub on resume, or start a fresh Hub."""
    existing = read_viewer_url(viewer_state_home)
    if existing and probe_fn(existing):
        return existing
    return start_fn(live_root, viewer_state_home, repo_root=repo_root, port=port)


def stop_hub(viewer_state_home: Path, *, repo_root: Path = ROOT) -> bool:
    cli = _cli_path(repo_root)
    if not cli.is_file():
        return False
    env = _viewer_env(os.environ, viewer_state_home)
    done = subprocess.run(
        [sys.executable, "-B", str(cli), "view", "--stop-server"],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    return done.returncode == 0


def should_auto_open(
    open_flag: bool | None,
    *,
    env: Mapping[str, str] | None = None,
    isatty: bool | None = None,
    platform: str | None = None,
) -> tuple[bool, str]:
    """Decide whether to auto-open the ShipLoop Hub URL in a graphical desktop browser."""
    if open_flag is False:
        return False, "disabled by --no-open"
    env_map = os.environ if env is None else env
    plat = sys.platform if platform is None else platform
    tty = sys.stdout.isatty() if isatty is None else bool(isatty)

    if env_map.get("CI"):
        return False, "CI environment"
    if env_map.get("SSH_CONNECTION") or env_map.get("SSH_TTY"):
        return False, "SSH session"
    if open_flag is None and not tty:
        return False, "non-TTY stdout"
    if plat.startswith("linux") and not (env_map.get("DISPLAY") or env_map.get("WAYLAND_DISPLAY")):
        return False, "headless Linux (no DISPLAY or WAYLAND_DISPLAY)"
    if plat != "darwin" and not plat.startswith("linux"):
        return False, f"unsupported auto-open platform {plat}"
    return True, "interactive graphical session"


def open_url(
    url: str,
    *,
    platform: str | None = None,
    timeout: float = 5.0,
) -> tuple[bool, str]:
    """Open ``url`` in the platform desktop browser with bounded timeout and closed stdio."""
    plat = sys.platform if platform is None else platform
    target = url.rstrip("/") + "/"
    opener = "open" if plat == "darwin" else "xdg-open"
    try:
        done = subprocess.run(
            [opener, target],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return False, f"{opener} not found"
    except subprocess.TimeoutExpired:
        return False, f"{opener} timed out after {timeout}s"
    except OSError as exc:
        return False, f"{opener} failed: {exc}"
    return (done.returncode == 0), ("" if done.returncode == 0 else f"{opener} exited {done.returncode}")
