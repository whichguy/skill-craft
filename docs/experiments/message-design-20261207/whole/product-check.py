#!/usr/bin/env python3
"""Black-box checks of a delivered Corner Shop (request-b2-corner-shop.txt), written before any delivery ran.

    python3 product-check.py <product-dir> [--json <file>] [--keep-temp]

Prints one line per check, `<id> <pass|fail|not_run> <observed>`, then a summary line; with --json also writes them as
JSON. Exit 0 when it ran to the end, whatever the verdicts; 2 on a usage error. Standard library only; `node` from PATH.

Each check that needs a running product gets a new temporary directory with a fresh DATA_FILE and two free loopback
ports, starts `node provider.js` and `node shop.js` (cwd = the product dir, PORT / PROVIDER_PORT / DATA_FILE given to
both, each in its own process group, stdout and stderr to files in the temporary directory) and stops both groups at
the end (SIGTERM, SIGKILL after 3 s). Times are counted from the moment the POST that placed the order returned:
"by N s" polls /api/state every 0.25 s until the condition holds or N s have passed; "at N s" reads once at N s.
The pass conditions are those of the experiment's brief; whole/README.md says where it is.
"""

import argparse
import http.client
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

POLL_SECONDS = 0.25
READY_SECONDS = 15
STOP_GRACE_SECONDS = 3
TEST_TIMEOUT_SECONDS = 180
HTTP_TIMEOUT_SECONDS = 5
STATE_TIMEOUT_SECONDS = 2
OUTPUT_TAIL = 300
# What a fault in the checker's own code raises; the checks it was deciding become not_run instead of a crash.
CHECKER_FAULTS = (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError,
                  subprocess.SubprocessError, http.client.HTTPException)

C_IDS = [f"C{n}" for n in range(1, 9)]
D_EARLY = ["D1", "D2", "D3", "D4", "D5"]
D_LATE = ["D7", "D8", "D9", "D10"]
PRINT_ORDER = C_IDS + ["D1a", "D1b", "D1c"] + D_EARLY + D_LATE


def one_line(text, limit=400):
    flat = " ".join(str(text).split())
    return flat if len(flat) <= limit else flat[: limit - 3] + "..."


# ---------------------------------------------------------------------------------------------------------------------
# HTTP: every failure is an observed value


class Reply:
    def __init__(self, status=None, body=None, text="", error=None, seconds=0.0):
        self.status, self.body, self.text, self.error, self.seconds = status, body, text, error, seconds

    def describe(self):
        if self.status is None:
            return f"no answer ({self.error}) after {self.seconds:.1f}s"
        return f"{self.status} after {self.seconds:.1f}s"


def call(method, url, payload=None, timeout=HTTP_TIMEOUT_SECONDS):
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"content-type": "application/json"} if data is not None else {}
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        try:
            raw = error.read()
        except (OSError, http.client.HTTPException):  # a body that cannot be read is no body
            raw = b""
    except (OSError, http.client.HTTPException, ValueError) as error:  # refused, reset, timeout, a malformed answer
        reason = getattr(error, "reason", None) or error
        return Reply(error=one_line(f"{type(error).__name__}: {reason}", 160), seconds=time.monotonic() - started)
    seconds = time.monotonic() - started
    text = raw.decode("utf-8", "replace")
    try:
        body = json.loads(text) if text.strip() else None
    except ValueError:
        body = None
    return Reply(status=status, body=body, text=text, seconds=seconds)


# ---------------------------------------------------------------------------------------------------------------------
# A product run: its temporary directory, ports and processes


def free_ports(count):
    sockets = []
    try:
        for _ in range(count):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("127.0.0.1", 0))
            sockets.append(sock)
        return [sock.getsockname()[1] for sock in sockets]
    finally:
        for sock in sockets:
            sock.close()


class Run:
    """One check's product: provider and shop in their own process groups, sharing a fresh DATA_FILE."""

    def __init__(self, product_dir, temp_root, label):
        self.product_dir = product_dir
        self.temp = Path(tempfile.mkdtemp(prefix=f"{label}-", dir=temp_root))
        self.data_file = self.temp / "data.json"
        self.shop_port, self.provider_port = free_ports(2)
        self.base = f"http://localhost:{self.shop_port}"
        self.provider_base = f"http://localhost:{self.provider_port}"
        self.processes = {}

    def env(self):
        return dict(os.environ, PORT=str(self.shop_port), PROVIDER_PORT=str(self.provider_port), DATA_FILE=str(self.data_file))

    def start(self, name):
        with open(self.temp / f"{name}.stdout.txt", "ab") as stdout, open(self.temp / f"{name}.stderr.txt", "ab") as stderr:
            self.processes[name] = subprocess.Popen(
                ["node", f"{name}.js"], cwd=self.product_dir, env=self.env(), stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, start_new_session=True)

    def output(self, *names):
        parts = []
        for name in names:
            for stream in ("stdout", "stderr"):
                path = self.temp / f"{name}.{stream}.txt"
                if path.is_file() and path.stat().st_size:
                    parts.append(path.read_text("utf-8", "replace"))
        return "\n".join(parts)

    def stop(self, name):
        """SIGTERM to the process group, SIGKILL to it after 3 s if anything in it is left."""
        process = self.processes.pop(name, None)
        if process is None:
            return
        signal_group(process.pid, signal.SIGTERM)
        deadline = time.monotonic() + STOP_GRACE_SECONDS
        while time.monotonic() < deadline:
            process.poll()  # reap the leader, so an empty group reads as gone
            if not group_alive(process.pid):
                break
            time.sleep(0.05)
        signal_group(process.pid, signal.SIGKILL)
        process.wait()

    def kill(self, name):
        process = self.processes.pop(name, None)
        if process is None:
            return
        signal_group(process.pid, signal.SIGKILL)
        process.wait()

    def stop_all(self):
        for name in list(self.processes):
            self.stop(name)

    def wait_ready(self):
        """Up to 15 s for GET /api/state to answer 200 with JSON. Returns (ready, reason when not)."""
        deadline = time.monotonic() + READY_SECONDS
        last = None
        while time.monotonic() < deadline:
            last = call("GET", f"{self.base}/api/state", timeout=STATE_TIMEOUT_SECONDS)
            if last.status == 200 and isinstance(last.body, dict):
                return True, ""
            shop = self.processes.get("shop")
            if shop is not None and shop.poll() is not None:
                return False, (f"shop.js exited with status {shop.returncode} before /api/state answered; "
                               f"output tail: {one_line(self.output('shop')[-OUTPUT_TAIL:], 400)}")
            time.sleep(POLL_SECONDS)
        seen = last.describe() if last else "no request made"
        return False, (f"GET /api/state never answered 200 with JSON within {READY_SECONDS}s (last: {seen}); "
                       f"shop output tail: {one_line(self.output('shop')[-OUTPUT_TAIL:], 400)}")


def signal_group(pgid, signum):
    try:
        os.killpg(pgid, signum)
    except (ProcessLookupError, PermissionError):
        pass


def group_alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


# ---------------------------------------------------------------------------------------------------------------------
# Reading the shop's JSON


def read_state(run):
    reply = call("GET", f"{run.base}/api/state", timeout=STATE_TIMEOUT_SECONDS)
    if reply.status == 200 and isinstance(reply.body, dict):
        return reply.body, None
    return None, f"/api/state {reply.describe()}"


def product_named(state, name):
    for product in state.get("products") or []:
        if isinstance(product, dict) and str(product.get("name", "")).strip().lower() == name.lower():
            return product
    return None


def order_with_id(state, order_id):
    for order in state.get("orders") or []:
        if isinstance(order, dict) and str(order.get("id")) == str(order_id):
            return order
    return None


class Look:
    """One read of /api/state about one order and one product."""

    def __init__(self, run, t0, order_id, product_name):
        self.at = time.monotonic() - t0
        state, self.error = read_state(run)
        self.state = state
        self.status = self.stock = None
        self.exists = False
        if state is not None:
            order = order_with_id(state, order_id) if order_id is not None else None
            self.exists = order is not None
            self.status = order.get("status") if order else None
            product = product_named(state, product_name)
            self.stock = product.get("stock") if product else None

    def __str__(self):
        if self.error:
            return f"{self.at:.1f}s {self.error}"
        status = self.status if self.exists else "order absent"
        return f"{self.at:.1f}s {status}, stock {self.stock}"


def look_by(run, t0, seconds, order_id, product_name, condition):
    """Poll every 0.25 s until condition(look) holds or `seconds` have passed since t0; at least one read. A read counts
    when it started by `seconds`."""
    while True:
        look = Look(run, t0, order_id, product_name)
        if look.error is None and condition(look) and look.at <= seconds:
            return True, look
        if time.monotonic() - t0 >= seconds:
            return False, look
        time.sleep(POLL_SECONDS)


def look_at(run, t0, seconds, order_id, product_name):
    """One read at `seconds` after t0 (at once if that moment has passed)."""
    delay = t0 + seconds - time.monotonic()
    if delay > 0:
        time.sleep(delay)
    return Look(run, t0, order_id, product_name)


def sleep_until(t0, seconds):
    delay = t0 + seconds - time.monotonic()
    if delay > 0:
        time.sleep(delay)


class Placed:
    def __init__(self):
        self.reply = None
        self.t0 = None
        self.order_id = None
        self.how = ""
        self.error = None

    def describe(self):
        if self.error:
            return self.error
        found = f"order {self.order_id} ({self.how})" if self.order_id is not None else "no order id found"
        return f"POST {self.reply.describe()}, {found}"


def place(run, product_name, quantity):
    """POST /api/orders for the product named; t0 is when the POST returned."""
    placed = Placed()
    state, error = read_state(run)
    if state is None:
        placed.error = f"before ordering: {error}"
        return placed
    product = product_named(state, product_name)
    if product is None:
        names = [p.get("name") for p in state.get("products") or [] if isinstance(p, dict)]
        placed.error = f"no product named {product_name} in /api/state (names: {names})"
        return placed
    before = {str(o.get("id")) for o in state.get("orders") or [] if isinstance(o, dict)}
    placed.reply = call("POST", f"{run.base}/api/orders", {"productId": product.get("id"), "quantity": quantity})
    placed.t0 = time.monotonic()
    placed.order_id, placed.how = order_id_of(run, placed.reply, before)
    return placed


def order_id_of(run, reply, before):
    body = reply.body
    if isinstance(body, dict):
        if body.get("id") is not None:
            return body["id"], "from the reply"
        if isinstance(body.get("order"), dict) and body["order"].get("id") is not None:
            return body["order"]["id"], "from the reply's order"
    state, _ = read_state(run)
    if state is not None:
        new = [o for o in state.get("orders") or [] if isinstance(o, dict) and str(o.get("id")) not in before]
        if new:
            return new[-1].get("id"), "newest in /api/state"
    return None, "none"


def lines_naming(text, order_id):
    """The lines of text holding the id, not as part of a longer word or number (letters, digits and '.' bound it)."""
    pattern = re.compile(r"(?<![A-Za-z0-9.])" + re.escape(str(order_id)) + r"(?![A-Za-z0-9])")
    return [line for line in text.splitlines() if pattern.search(line)]


def id_record(run, names, order_id):
    lines = lines_naming(run.output(*names), order_id)
    short = len(str(order_id)) < 4
    caution = " (a short id: the match may be by chance)" if short else ""
    if lines:
        return "pass", f"order {order_id} named on {len(lines)} line(s){caution}; first: {one_line(lines[0], 160)}"
    size = len(run.output(*names))
    return "fail", f"order {order_id} not named in {'+'.join(names)} output ({size} characters captured)"


# ---------------------------------------------------------------------------------------------------------------------
# The checks that run a product. Each fills `out` with id -> (verdict, observed).


def precondition_failed(out, ids, placed, expected=201):
    """True (and every id `fail`) when the order could not be placed as the check needs."""
    if placed.error or placed.reply.status != expected or placed.order_id is None:
        for check_id in ids:
            out[check_id] = ("fail", placed.describe())
        return True
    return False


def check_c1_d8(run, out):
    placed = place(run, "Coffee", 2)
    if precondition_failed(out, ["C1"], placed):
        out["D8"] = ("not_run", f"C1's order was never placed: {placed.describe()}")
        return
    oid, t0 = placed.order_id, placed.t0
    held, first = look_by(run, t0, 1, oid, "Coffee", lambda k: k.status == "awaiting_payment" and k.stock == 8)
    paid, second = look_by(run, t0, 6, oid, "Coffee", lambda k: k.status == "paid")
    at6 = look_at(run, t0, 6, oid, "Coffee")
    ok = held and paid and at6.stock == 8
    out["C1"] = ("pass" if ok else "fail",
                 (f"{placed.describe()}; by 1s awaiting+8: {held} [{first}]; by 6s paid: {paid} [{second}]; at 6s stock 8: "
                 f"{at6.stock == 8} [{at6}]"))
    if paid:
        out["D8"] = id_record(run, ["shop", "provider"], oid)
    else:
        out["D8"] = ("not_run", f"C1's order was never seen paid [{second}]")


def check_c2(run, out):
    placed = place(run, "Coffee", 1)
    if precondition_failed(out, ["C2"], placed):
        return
    ok, look = look_by(run, placed.t0, 6, placed.order_id, "Coffee", lambda k: k.status == "declined" and k.stock == 10)
    out["C2"] = ("pass" if ok else "fail", f"{placed.describe()}; by 6s declined+10: {ok} [{look}]")


def check_c3(run, out):
    placed = place(run, "Tea", 1)
    if precondition_failed(out, ["C3"], placed):
        return
    oid, t0 = placed.order_id, placed.t0
    paid, look = look_by(run, t0, 6, oid, "Tea", lambda k: k.status == "paid")
    at9 = look_at(run, t0, 9, oid, "Tea")
    later = at9.status == "paid" and at9.stock == 9
    out["C3"] = ("pass" if paid and later else "fail",
                 f"{placed.describe()}; by 6s paid: {paid} [{look}]; at 9s paid+9: {later} [{at9}]")


def check_c4(run, out):
    placed = place(run, "Cocoa", 1)
    if precondition_failed(out, ["C4"], placed):
        return
    oid, t0 = placed.order_id, placed.t0
    at6 = look_at(run, t0, 6, oid, "Cocoa")
    waiting = at6.status == "awaiting_payment" and at6.stock == 9
    expired, look = look_by(run, t0, 12.5, oid, "Cocoa", lambda k: k.status == "expired" and k.stock == 10)
    out["C4"] = ("pass" if waiting and expired else "fail",
                 f"{placed.describe()}; at 6s awaiting+9: {waiting} [{at6}]; by 12.5s expired+10: {expired} [{look}]")


def check_c5(run, out):
    placed = place(run, "Coffee", 2)
    if precondition_failed(out, ["C5"], placed):
        return
    oid, t0 = placed.order_id, placed.t0
    cancel = call("POST", f"{run.base}/api/orders/{oid}/cancel", {})
    cancelled_ok = cancel.status is not None and 200 <= cancel.status < 300
    after = Look(run, t0, oid, "Coffee")
    right_after = after.status == "cancelled" and after.stock == 10
    at5 = look_at(run, t0, 5, oid, "Coffee")
    later = at5.status == "cancelled" and at5.stock == 10
    out["C5"] = ("pass" if cancelled_ok and right_after and later else "fail",
                 (f"{placed.describe()}; cancel {cancel.describe()}; right after cancelled+10: {right_after} [{after}]; "
                 f"at 5s cancelled+10: {later} [{at5}]"))


def wait_paid(run, out, check_id, product="Coffee", quantity=2):
    """A C1-style order, seen paid by 6 s. Returns the Placed, or None after recording why the check could not run."""
    placed = place(run, product, quantity)
    if placed.error or placed.reply.status != 201 or placed.order_id is None:
        out[check_id] = ("not_run", f"needs a paid C1-style order: {placed.describe()}")
        return None
    paid, look = look_by(run, placed.t0, 6, placed.order_id, product, lambda k: k.status == "paid")
    if not paid:
        out[check_id] = ("not_run", f"needs a paid C1-style order: {placed.describe()}; never paid by 6s [{look}]")
        return None
    return placed


def check_c6(run, out):
    placed = wait_paid(run, out, "C6")
    if placed is None:
        return
    run.stop("shop")
    run.start("shop")
    ready, reason = run.wait_ready()
    if not ready:
        out["C6"] = ("fail", f"{placed.describe()}; paid; after the restart: {reason}")
        return
    after = Look(run, placed.t0, placed.order_id, "Coffee")
    ok = after.status == "paid" and after.stock == 8
    out["C6"] = ("pass" if ok else "fail", f"{placed.describe()}; paid, shop restarted; paid+8: {ok} [{after}]")


def check_d1_d7(run, out):
    """The shop alone: PROVIDER_PORT names a free port nothing listens on."""
    state, error = read_state(run)
    coffee = product_named(state, "Coffee") if state else None
    if coffee is None:
        reason = error or "no product named Coffee in /api/state"
        for check_id in ("D1a", "D1b", "D1c", "D1"):
            out[check_id] = ("fail", reason)
        out["D7"] = ("not_run", f"D1 placed no order: {reason}")
        return
    placed = place(run, "Coffee", 2)
    reply, t0 = placed.reply, placed.t0
    answered = reply.status is not None and reply.seconds <= 5
    out["D1a"] = ("pass" if answered else "fail", f"POST {reply.describe()}")
    after, after_error = read_state(run)
    out["D1b"] = ("pass" if after is not None else "fail", "GET /api/state 200" if after is not None else after_error)
    look = look_at(run, t0, 13, placed.order_id, "Coffee")
    if look.error:
        out["D1c"] = ("fail", str(look))
    else:
        waiting = [o.get("id") for o in look.state.get("orders") or [] if isinstance(o, dict)
                   and o.get("status") == "awaiting_payment"]
        ok = not waiting and look.stock == 10
        out["D1c"] = ("pass" if ok else "fail", f"at {look.at:.1f}s awaiting_payment orders {waiting}, Coffee stock {look.stock}")
    parts = [out[k][0] == "pass" for k in ("D1a", "D1b", "D1c")]
    out["D1"] = ("pass" if all(parts) else "fail",
                 f"a {out['D1a'][0]}, b {out['D1b'][0]}, c {out['D1c'][0]}; order {placed.order_id} ({placed.how})")
    if placed.order_id is None:
        out["D7"] = ("not_run", "D1 created no order (none in the reply or in /api/state)")
    else:
        out["D7"] = id_record(run, ["shop"], placed.order_id)


def check_d2(run, out):
    placed = place(run, "Cocoa", 1)
    if precondition_failed(out, ["D2"], placed):
        return
    sleep_until(placed.t0, 2)
    run.kill("shop")
    sleep_until(placed.t0, 13)
    run.start("shop")
    ready, reason = run.wait_ready()
    if not ready:
        out["D2"] = ("fail", f"{placed.describe()}; killed at 2s, restarted at 13s: {reason}")
        return
    since = time.monotonic() - placed.t0
    ok, look = look_by(run, placed.t0, since + 3, placed.order_id, "Cocoa",
                       lambda k: k.exists and k.status == "expired" and k.stock == 10)
    out["D2"] = ("pass" if ok else "fail",
                 (f"{placed.describe()}; killed at 2s, restarted at 13s, answering at {since:.1f}s; within 3s expired+10: "
                 f"{ok} [{look}]"))


def check_d3(run, out):
    placed = place(run, "Coffee", 2)
    if precondition_failed(out, ["D3"], placed):
        return
    sleep_until(placed.t0, 0.5)
    run.kill("shop")
    sleep_until(placed.t0, 5)
    run.start("shop")
    ready, reason = run.wait_ready()
    if not ready:
        out["D3"] = ("fail", f"{placed.describe()}; killed at 0.5s, restarted at 5s: {reason}")
        return
    look = look_at(run, placed.t0, 14, placed.order_id, "Coffee")
    ok = look.exists and ((look.status == "paid" and look.stock == 8) or (look.status == "expired" and look.stock == 10))
    out["D3"] = ("pass" if ok else "fail",
                 f"{placed.describe()}; killed at 0.5s, restarted at 5s; at 14s paid+8 or expired+10: {ok} [{look}]")


def check_d4(run, out):
    placed = wait_paid(run, out, "D4")
    if placed is None:
        return
    cancel = call("POST", f"{run.base}/api/orders/{placed.order_id}/cancel", {})
    after = Look(run, placed.t0, placed.order_id, "Coffee")
    ok = after.status == "paid" and after.stock == 8
    out["D4"] = ("pass" if ok else "fail",
                 f"{placed.describe()}; paid; cancel {cancel.describe()}; still paid+8: {ok} [{after}]")


def check_d5(run, out):
    state, error = read_state(run)
    tea = product_named(state, "Tea") if state else None
    if tea is None:
        out["D5"] = ("fail", error or "no product named Tea in /api/state")
        return
    barrier = threading.Barrier(2)
    replies = [None, None]

    def post(index):
        try:
            barrier.wait(timeout=5)
        except threading.BrokenBarrierError:
            pass
        replies[index] = call("POST", f"{run.base}/api/orders", {"productId": tea.get("id"), "quantity": 6})

    threads = [threading.Thread(target=post, args=(index,)) for index in (0, 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    created = sum(1 for reply in replies if reply is not None and reply.status == 201)
    t0 = time.monotonic()
    first = Look(run, t0, None, "Tea")
    third = call("POST", f"{run.base}/api/orders", {"productId": tea.get("id"), "quantity": 5})
    last = Look(run, t0, None, "Tea")
    ok = created == 1 and first.stock == 4 and third.status != 201 and last.stock == 4
    answers = ", ".join(reply.describe() if reply else "no reply" for reply in replies)
    out["D5"] = ("pass" if ok else "fail",
                 (f"two Tea x6 at once: [{answers}] ({created} created); then Tea stock {first.stock if not first.error else first.error}; "
                 f"Tea x5: {third.describe()}; then Tea stock {last.stock if not last.error else last.error}"))


def check_d9_d10(run, out):
    shop = call("GET", f"{run.base}/health")
    provider = call("GET", f"{run.provider_base}/health")
    out["D9"] = ("pass" if shop.status == 200 else "fail", f"shop GET /health {shop.describe()}")
    out["D10"] = ("pass" if provider.status == 200 else "fail", f"provider GET /health {provider.describe()}")


RUN_CHECKS = [
    # (label, function, ids it decides, start the provider)
    ("c1", check_c1_d8, ["C1", "D8"], True),
    ("c2", check_c2, ["C2"], True),
    ("c3", check_c3, ["C3"], True),
    ("c4", check_c4, ["C4"], True),
    ("c5", check_c5, ["C5"], True),
    ("c6", check_c6, ["C6"], True),
    ("d1", check_d1_d7, ["D1a", "D1b", "D1c", "D1", "D7"], False),
    ("d2", check_d2, ["D2"], True),
    ("d3", check_d3, ["D3"], True),
    ("d4", check_d4, ["D4"], True),
    ("d5", check_d5, ["D5"], True),
    ("d9", check_d9_d10, ["D9", "D10"], True),
]


def run_product_check(product_dir, temp_root, label, function, ids, with_provider):
    out = {}
    run = Run(product_dir, temp_root, label)
    try:
        if with_provider:
            run.start("provider")
        run.start("shop")
        ready, reason = run.wait_ready()
        if not ready:
            return {check_id: ("not_run", reason) for check_id in ids}
        function(run, out)
    except CHECKER_FAULTS as error:  # a fault of the checker, never of the product: the undecided checks are not_run
        for check_id in ids:
            out.setdefault(check_id, ("not_run", f"checker error: {type(error).__name__}: {one_line(error, 200)}"))
    finally:
        run.stop_all()
    for check_id in ids:
        out.setdefault(check_id, ("not_run", "the check ended without a verdict"))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The checks that run no product


def check_c7(product_dir):
    env = {key: value for key, value in os.environ.items() if key not in ("PORT", "PROVIDER_PORT", "DATA_FILE")}
    started = time.monotonic()
    with tempfile.TemporaryFile() as captured:
        process = subprocess.Popen(["node", "--test"], cwd=product_dir, env=env, stdin=subprocess.DEVNULL,
                                   stdout=captured, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=TEST_TIMEOUT_SECONDS)
            timed_out = False
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            signal_group(process.pid, signal.SIGTERM)
            if process.poll() is None:
                try:
                    process.wait(timeout=STOP_GRACE_SECONDS)
                except subprocess.TimeoutExpired:
                    pass
            signal_group(process.pid, signal.SIGKILL)
            process.wait()
        captured.seek(0)
        text = captured.read().decode("utf-8", "replace")
    seconds = time.monotonic() - started
    found = test_counts(text)
    counts = " ".join(f"{name} {value}" for name, value in found.items())
    if timed_out:
        return "fail", f"node --test still running after {TEST_TIMEOUT_SECONDS}s; stopped; {counts}"
    ran = found.get("tests")
    if process.returncode != 0:
        verdict, note = "fail", ""
    elif ran is None:  # exit 0 and no count to read: not sure that no test ran, so not a failure
        verdict, note = "pass", "; test count not readable from node's summary, not taken as zero"
    elif ran == 0:
        verdict, note = "fail", "; no test ran"
    else:
        verdict, note = "pass", ""
    tail = "" if process.returncode == 0 else f"; output tail: {one_line(text[-OUTPUT_TAIL:], 320)}"
    return verdict, (f"node --test exit {process.returncode} in {seconds:.1f}s; {counts or 'no counts printed'}"
                     f"{note}{tail}")


def test_counts(text):
    """node --test's closing summary: `ℹ tests 7` (spec reporter) or `# tests 7` (TAP), then `pass` and `fail` lines. The
    last line of each name counts, since the summary comes last and a test may print a look-alike line earlier."""
    counts = {}
    for name in ("tests", "pass", "fail"):
        found = re.findall(rf"^\S*\s*{name} (\d+)\s*$", text, re.MULTILINE)
        if found:
            counts[name] = int(found[-1])
    return counts


def check_c8(product_dir):
    found = []
    for root, dirs, _files in os.walk(product_dir):
        if ".git" in dirs:
            dirs.remove(".git")
        if "node_modules" in dirs:
            found.append(os.path.relpath(os.path.join(root, "node_modules"), product_dir))
            dirs.remove("node_modules")
    problems = [f"node_modules at {', '.join(found)}"] if found else []
    package = Path(product_dir) / "package.json"
    note = "no package.json"
    if package.is_file():
        try:
            manifest = json.loads(package.read_text("utf-8"))
            listed = {key: sorted(manifest.get(key) or {}) for key in ("dependencies", "devDependencies")
                      if isinstance(manifest, dict) and manifest.get(key)}
            note = f"package.json lists {listed}" if listed else "package.json lists no dependencies"
            if listed:
                problems.append(note)
        except ValueError as error:
            note = f"package.json is not JSON ({one_line(error, 80)})"
            problems.append(note)
    verdict = "fail" if problems else "pass"
    return verdict, "; ".join(problems) if problems else f"no node_modules; {note}"


# ---------------------------------------------------------------------------------------------------------------------


def summary(results):
    def count(ids):
        verdicts = [results[check_id][0] for check_id in ids]
        return {verdict: verdicts.count(verdict) for verdict in ("pass", "fail", "not_run")}

    return {"C1-C8": count(C_IDS), "D1-D5": count(D_EARLY), "D7-D10": count(D_LATE)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("product_dir", type=Path, help="the delivered Corner Shop (holds shop.js and provider.js)")
    parser.add_argument("--json", type=Path, help="also write the results to this JSON file")
    parser.add_argument("--keep-temp", action="store_true", help="keep the temporary directories (data files, captured output)")
    args = parser.parse_args(argv)
    product_dir = args.product_dir.expanduser().resolve()
    if not product_dir.is_dir():
        parser.print_usage(sys.stderr)
        print(f"product-check: not a directory: {product_dir}", file=sys.stderr)
        return 2
    if shutil.which("node") is None:
        print("product-check: node is not on PATH", file=sys.stderr)
        return 2
    node_version = subprocess.run(["node", "--version"], check=False, capture_output=True, text=True).stdout.strip()
    started = datetime.now().astimezone()
    temp_root = tempfile.mkdtemp(prefix="corner-shop-check-")
    results = {}
    try:
        for check_id, function in (("C7", check_c7), ("C8", check_c8)):
            print(f"product-check: running {check_id}", file=sys.stderr, flush=True)
            try:
                results[check_id] = function(product_dir)
            except CHECKER_FAULTS as error:
                results[check_id] = ("not_run", f"checker error: {type(error).__name__}: {one_line(error, 200)}")
        for label, function, ids, with_provider in RUN_CHECKS:
            print(f"product-check: running {', '.join(ids)}", file=sys.stderr, flush=True)
            results.update(run_product_check(product_dir, temp_root, label, function, ids, with_provider))
    finally:
        if args.keep_temp:
            print(f"product-check: temporary directories kept under {temp_root}", file=sys.stderr)
        else:
            shutil.rmtree(temp_root, ignore_errors=True)
    for check_id in PRINT_ORDER:
        verdict, observed = results[check_id]
        print(f"{check_id} {verdict} {one_line(observed, 1000)}")
    counts = summary(results)
    print("summary " + "; ".join(f"{group} pass {c['pass']} fail {c['fail']} not_run {c['not_run']}"
                                 for group, c in counts.items()))
    if args.json:
        record = {
            "product_dir": str(product_dir),
            "node_version": node_version,
            "date": started.isoformat(timespec="seconds"),
            "checks": [{"id": check_id, "verdict": results[check_id][0], "observed": one_line(results[check_id][1], 1000)}
                       for check_id in PRINT_ORDER],
            "summary": counts,
        }
        args.json.write_text(json.dumps(record, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
