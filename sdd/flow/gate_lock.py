#!/usr/bin/env python3
"""Per-worktree gate lock: turn "run the gates serially" into a mechanical mutex.

Why (``ISS-229`` /): running ``make check-modules`` (L2) and
``make check-full`` (L3) concurrently in one worktree gave a *false* FAIL
(``L3_EXIT=2``, Embench 37/38, ``stddef.h not found``) because one gate read
the install root while the other was re-staging it; earlier, a manual
``make build-mc`` concurrent with L2's ``install-host -> build-mc`` corrupted
the build tree (``clang-23`` bloated / segfault).  Until now the only defence
was the ``NOTE (concurrency)`` comment in the Makefile.

Mechanism: every target listed in the Makefile's ``GATE_LOCKED_TARGETS`` is a
*gate*: its body (prerequisites included) lives in ``_locked-<target>`` and is
run by this script under one ``flock(2)`` on ``<repo>/.dadao/gate.lock``.

Semantics:

* **Nested calls pass through.**  A locked target started from inside another
  locked target (``check-modules -> test-semihost -> install-host -> build-mc``)
  inherits ``DADAO_GATE_LOCK_HELD`` and skips re-acquisition -- the ancestor
  already holds the lock.  The pass-through is *verified*: the holder pid
  recorded in the lock file must be an ancestor of this process, so a stale or
  spoofed environment marker cannot switch the mutex off.  (Where ``/proc`` is
  unavailable the ancestry cannot be checked and the marker is trusted --
  without that fallback a nested call would deadlock on its own lock; the
  self-test reports that case as SKIP.)
* **Independent processes wait**, bounded by ``--wait`` (``GATE_LOCK_WAIT``,
  default 3600 s).  On timeout the diagnosis names the lock file and the holder
  (pid / start time / target / command) and exits 75 -- never blocks forever.
* ``--failfast`` (``GATE_LOCK_FAILFAST=1``): one non-blocking attempt, rc 75.
* **Lock unusable** (parent missing/unwritable, ``flock(2)`` unavailable) =>
  rc 69 and the target does not run.  Silently skipping the mutex is not an
  option.

The lock file content is a one-line JSON holder record, rewritten on acquire
and cleared on release; it exists only to make *waiting* diagnosable.

CLI::

    gate_lock.py run --lock <path> [--wait S] [--failfast 0|1] --target NAME -- CMD...
    gate_lock.py --self-test [--keep]

``--self-test`` injects the three required classes -- same-tree nesting
allowed / independent process rejected / lock unavailable reported -- plus the
controls that keep each of them reachable (marker without an ancestral holder
must still acquire; a bounded wait must proceed once the holder releases).
"""
from __future__ import annotations

import argparse
import errno
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

try:  # POSIX only; a missing flock(2) is a hard error, not a silent pass
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX host
    fcntl = None  # type: ignore[assignment]

EXIT_BUSY = 75          # lock held / wait bound exhausted (EX_TEMPFAIL)
EXIT_UNAVAILABLE = 69   # lock unusable (EX_UNAVAILABLE)
ENV_HELD = "DADAO_GATE_LOCK_HELD"
ENV_VERBOSE = "DADAO_GATE_LOCK_VERBOSE"
POLL_INTERVAL = 0.2
SIGNAL_GRACE = 2.0      # bounded wait for the child tree after TERM/INT/HUP
# Ancestor inspection needs /proc; without it the nesting check degrades to the
# environment marker only (documented in the docstring) -- otherwise a nested
# call could never prove it is nested and would deadlock on its own lock.
PROC_AVAILABLE = Path("/proc/self/stat").is_file()


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _say(message: str) -> None:
    print(f"gate-lock: {message}", file=sys.stderr, flush=True)


def _verbose() -> bool:
    return os.environ.get(ENV_VERBOSE, "") not in ("", "0")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_holder(lock_path: Path) -> dict:
    """Read the holder record; tolerate an empty/garbled file (diagnostics only)."""
    try:
        raw = lock_path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return {}
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {"raw": raw}
    return data if isinstance(data, dict) else {"raw": raw}


def describe(holder: dict) -> str:
    """Human-readable holder, e.g. ``pid=4242, since ..., target=check``."""
    if not holder:
        return "holder unknown (lock file empty or unreadable)"
    if "raw" in holder:
        return f"raw={holder['raw']!r}"
    parts = []
    if holder.get("pid") is not None:
        stale = PROC_AVAILABLE and not _pid_alive(holder["pid"])
        parts.append(f"pid={holder['pid']}" + (" [stale: process gone]" if stale else ""))
    if holder.get("started"):
        parts.append(f"since {holder['started']}")
    if holder.get("target"):
        parts.append(f"target={holder['target']}")
    cmd = holder.get("cmd")
    if cmd:
        parts.append("cmd=" + (" ".join(map(str, cmd)) if isinstance(cmd, list) else str(cmd)))
    return ", ".join(parts) if parts else "holder unknown (no fields)"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError as exc:
        return exc.errno == errno.EPERM
    return True


def ancestor_pids() -> list[int]:
    """This process' ancestors (nearest first), via /proc; [] when unavailable."""
    out: list[int] = []
    pid = os.getpid()
    for _ in range(64):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return out
        # `comm` may contain spaces/parens -> parse the fields after the last ')'
        try:
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
        except (IndexError, ValueError):
            return out
        if ppid <= 1:
            return out
        out.append(ppid)
        pid = ppid
    return out


def _same_path(value: str, lock_path: Path) -> bool:
    try:
        return Path(value).resolve() == lock_path
    except OSError:
        return False


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _signal_group(pgid: int, signum: int) -> None:
    try:
        os.killpg(pgid, signum)
    except (ProcessLookupError, PermissionError):
        pass


def _proc_stat(pid: int) -> tuple[str, int, int] | None:
    """(state, ppid, pgrp) from /proc/<pid>/stat, or None when gone/unreadable."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        fields = stat.rsplit(")", 1)[1].split()
        return fields[0], int(fields[1]), int(fields[2])
    except (OSError, IndexError, ValueError):
        return None


def _descendant_tree(root_pid: int) -> set[int]:
    """Live processes below ROOT_PID or inside its process group.

    A nested wrapper starts its own session (``start_new_session=True``), so
    signalling only ROOT_PID's process group misses those descendants.
    """
    if not PROC_AVAILABLE:
        return set()
    try:
        entries = os.listdir("/proc")
    except OSError:
        return set()
    children: dict[int, list[int]] = {}
    members: list[int] = []
    for name in entries:
        if not name.isdigit():
            continue
        pid = int(name)
        info = _proc_stat(pid)
        if info is None:
            continue
        state, ppid, pgrp = info
        if state in ("Z", "X"):
            continue
        children.setdefault(ppid, []).append(pid)
        if pgrp == root_pid:
            members.append(pid)
    found: set[int] = set()
    stack = [root_pid] + members
    while stack:
        pid = stack.pop()
        for child in children.get(pid, ()):
            if child not in found and child != root_pid:
                found.add(child)
                stack.append(child)
    found.update(pid for pid in members if pid != root_pid)
    return found


def _signal_tree(root_pid: int, signum: int, extra: set[int] | None = None) -> set[int]:
    """Signal ROOT_PID's group, its descendants and ``extra`` pids."""
    found = _descendant_tree(root_pid)
    if extra:
        found = found | extra
    _signal_group(root_pid, signum)
    for pid in found:
        try:
            os.kill(pid, signum)
        except OSError:
            pass
    return found


def _tree_alive(root_pgid: int, tracked: set[int]) -> bool:
    if _group_alive(root_pgid):
        return True
    for pid in tracked:
        if PROC_AVAILABLE:
            info = _proc_stat(pid)
            if info is not None and info[0] not in ("Z", "X"):
                return True
        elif _pid_alive(pid):
            return True
    return False


def _run_child(cmd: list[str], env: dict, close_fds: bool = False) -> tuple[int, int | None]:
    """Run CMD in its own process group; forward TERM/INT/HUP to the child tree.

    Signals inherited as SIG_IGN (e.g. SIGHUP under ``nohup``) stay ignored.
    The wrapper keeps the lock held until the whole descendant tree (nested
    sessions included) has drained or been force-killed after SIGNAL_GRACE.
    Returns (child_rc, signal_received).
    """
    received: list[int | None] = [None]
    deadline = [0.0]
    proc: subprocess.Popen | None = None

    def forward(signum, _frame):
        if received[0] is None:
            received[0] = signum
            deadline[0] = time.monotonic() + SIGNAL_GRACE
        if proc is not None and proc.returncode is None:
            _signal_tree(proc.pid, signum)

    previous = {}
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        current = signal.getsignal(sig)
        if current == signal.SIG_IGN:
            continue
        previous[sig] = current
        signal.signal(sig, forward)
    try:
        proc = subprocess.Popen(cmd, env=env, close_fds=close_fds,
                                start_new_session=True)
        if received[0] is not None:
            _signal_tree(proc.pid, received[0])
        escalated = False
        tracked: set[int] = set()
        while True:
            if received[0] is not None:
                tracked.update(_descendant_tree(proc.pid))
            try:
                rc = proc.wait(timeout=0.05)
                break
            except subprocess.TimeoutExpired:
                pass
            if (received[0] is not None and not escalated
                    and time.monotonic() >= deadline[0]):
                escalated = True
                tracked |= _signal_tree(proc.pid, signal.SIGKILL, tracked)
        if received[0] is not None:
            tracked.update(_descendant_tree(proc.pid))
            kill_sent = False
            drain_deadline = time.monotonic() + SIGNAL_GRACE
            while True:
                tracked.update(_descendant_tree(proc.pid))
                if not _tree_alive(proc.pid, tracked):
                    break
                if time.monotonic() >= drain_deadline:
                    if kill_sent:
                        _say(f"warning: child process tree {proc.pid} still alive "
                             f"after SIGKILL; continuing cleanup")
                        break
                    tracked |= _signal_tree(proc.pid, signal.SIGKILL, tracked)
                    kill_sent = True
                    drain_deadline = time.monotonic() + SIGNAL_GRACE
                time.sleep(0.02)
        return rc, received[0]
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def _spawn(cmd: list[str], env: dict, lock_path: Path) -> int:
    env = dict(env)
    env[ENV_HELD] = str(lock_path)
    try:
        # close_fds=False keeps the parent make's jobserver pipe (an fd > 2 that
        # make marked inheritable) alive for the re-entered make; otherwise a
        # `make -jN` gate degenerates into "jobserver unavailable: using -j1".
        # The lock fd is marked inheritable by the caller so a hard-killed
        # wrapper cannot silently release the flock while the child writes.
        rc, received = _run_child(cmd, env, close_fds=False)
    except FileNotFoundError:
        _say(f"cannot run {cmd[0]!r}: not found (rc={EXIT_UNAVAILABLE})")
        return EXIT_UNAVAILABLE
    return 128 + received if received is not None else rc


def _open_lock(lock_path: Path, target: str):
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        return os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    except OSError as exc:
        _say(
            f"UNAVAILABLE {lock_path}: {exc.strerror or exc} -- refusing to run target "
            f"'{target}' without the worktree mutex (rc={EXIT_UNAVAILABLE})"
        )
        return None


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------

def cmd_run(args: argparse.Namespace) -> int:
    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        _say("run: no command given")
        return 2
    lock_path = Path(args.lock).resolve()
    failfast = str(args.failfast).strip().lower() in ("1", "true", "yes", "on")
    target = args.target or cmd[0]

    if fcntl is None or not hasattr(fcntl, "flock"):
        _say(
            f"UNAVAILABLE: flock(2) is not available on this platform -- refusing to run "
            f"target '{target}' without the worktree mutex (rc={EXIT_UNAVAILABLE})"
        )
        return EXIT_UNAVAILABLE

    # Nested (same make tree)?  The marker alone is not trusted: the recorded
    # holder must be an *ancestor* of this process.
    marker = os.environ.get(ENV_HELD, "")
    if marker and _same_path(marker, lock_path):
        holder = read_holder(lock_path)
        nested = isinstance(holder.get("pid"), int) and (
            not PROC_AVAILABLE or holder["pid"] in ancestor_pids()
        )
        if nested:
            if _verbose():
                _say(f"nested: {lock_path} already held by an ancestor ({describe(holder)}); not re-acquiring")
            return _spawn(cmd, os.environ, lock_path)
        _say(
            f"warning: {ENV_HELD}={marker} but no ancestor holds {lock_path} "
            f"({describe(holder)}); acquiring the lock normally"
        )

    fd = _open_lock(lock_path, target)
    if fd is None:
        return EXIT_UNAVAILABLE

    deadline = time.monotonic() + max(0.0, args.wait)
    waited_from = None
    holder: dict = {}
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError as exc:
            if exc.errno not in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES):
                _say(f"UNAVAILABLE {lock_path}: flock failed: {exc} -- refusing to run target '{target}' (rc={EXIT_UNAVAILABLE})")
                os.close(fd)
                return EXIT_UNAVAILABLE
        holder = read_holder(lock_path)
        if failfast:
            _say(
                f"BUSY {lock_path} is held by {describe(holder)}; GATE_LOCK_FAILFAST=1 so "
                f"target '{target}' is refused immediately (rc={EXIT_BUSY}; re-run without "
                f"GATE_LOCK_FAILFAST to wait, or wait for the holder to finish)"
            )
            os.close(fd)
            return EXIT_BUSY
        if waited_from is None:
            waited_from = time.monotonic()
            _say(
                f"WAIT {lock_path} is held by {describe(holder)}; target '{target}' waits up "
                f"to {args.wait:g}s (GATE_LOCK_WAIT)"
            )
        if time.monotonic() >= deadline:
            _say(
                f"BUSY wait bound exhausted after {args.wait:g}s (GATE_LOCK_WAIT) for target "
                f"'{target}'; {lock_path} is still held by {describe(holder)} (rc={EXIT_BUSY}; "
                f"raise GATE_LOCK_WAIT for a longer hold, e.g. a full L3 run)"
            )
            os.close(fd)
            return EXIT_BUSY
        time.sleep(POLL_INTERVAL)

    record = {
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "target": target,
        "started": _utc_now(),
        "cwd": os.getcwd(),
        "cmd": cmd,
    }
    try:
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, (json.dumps(record) + "\n").encode("utf-8"))
    except OSError as exc:  # diagnostics only; the lock itself is held
        _say(f"warning: cannot record holder info in {lock_path}: {exc}")
    if waited_from is not None:
        _say(
            f"ACQUIRED {lock_path} after {time.monotonic() - waited_from:.1f}s "
            f"(previous holder: {describe(holder)})"
        )

    try:
        try:
            # Inherited fd keeps the flock held by the child tree even if this
            # wrapper is SIGKILLed; the lock frees only when the tree exits.
            os.set_inheritable(fd, True)
        except OSError as exc:
            _say(f"warning: cannot make lock fd inheritable: {exc}")
        return _spawn(cmd, os.environ, lock_path)
    finally:
        try:
            os.ftruncate(fd, 0)
        except OSError:
            pass
        os.close(fd)  # releases the flock


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _selftest_tmpdir() -> str:
    for candidate in (os.environ.get("TMPDIR", ""), "/tmp/opencode"):
        if candidate and Path(candidate).is_dir():
            return candidate
    return tempfile.gettempdir()


def cmd_self_test(keep: bool) -> int:
    script = str(Path(__file__).resolve())
    py = sys.executable
    tmp = Path(tempfile.mkdtemp(prefix="gate-lock-selftest-", dir=_selftest_tmpdir()))
    lock = tmp / "gate.lock"
    env = {k: v for k, v in os.environ.items() if k not in (ENV_HELD,)}
    env[ENV_VERBOSE] = "1"
    failures = 0
    checks = 0

    def report(name: str, ok: bool, detail: str) -> None:
        nonlocal failures, checks
        checks += 1
        print(f"self-test {name}: {'PASS' if ok else 'FAIL'} ({detail})", flush=True)
        if not ok:
            failures += 1

    def reset_signals() -> None:
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sig, signal.SIG_DFL)

    def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
        kw.setdefault("preexec_fn", reset_signals)
        return subprocess.run(cmd, capture_output=True, text=True, env=env, **kw)

    def wait_for(path: Path, timeout: float = 10.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if path.exists():
                return True
            time.sleep(0.02)
        return False

    def wait_pid_gone(pid: int, pgid: int = 0, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not _pid_alive(pid) and (pgid <= 0 or not _group_alive(pgid)):
                return True
            time.sleep(0.02)
        return (not _pid_alive(pid)
                and (pgid <= 0 or not _group_alive(pgid)))

    def read_pid_group(path: Path) -> tuple[int, int]:
        raw = path.read_text().split()
        return int(raw[0]), int(raw[1])

    cleanup: list[tuple[int, int]] = []

    def note_pid(path: Path) -> tuple[int, int]:
        pid, pgid = read_pid_group(path)
        cleanup.append((pid, pgid))
        return pid, pgid

    def reap(pid: int, pgid: int) -> None:
        if pgid == pid:
            try:
                os.killpg(pgid, signal.SIGKILL)
            except OSError:
                pass
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass

    try:
        # S1 -- same-tree nesting is allowed (and verified as such).
        inner = [py, script, "run", "--lock", str(lock), "--wait", "0",
                 "--target", "inner", "--", py, "-c", "print('inner-ran')"]
        outer = [py, script, "run", "--lock", str(lock), "--wait", "5",
                 "--target", "outer", "--"] + inner
        p = run(outer)
        report(
            "S1 same-tree-nesting-allowed",
            p.returncode == 0 and "inner-ran" in p.stdout and "nested:" in p.stderr,
            f"rc={p.returncode}, inner-ran={'inner-ran' in p.stdout}, nested-marker={'nested:' in p.stderr}",
        )

        # S1b -- the marker alone must NOT disable the mutex (no ancestral holder).
        # Needs /proc to tell "not an ancestor"; without it the marker is trusted
        # by design, so the case is reported as SKIP instead of a false FAIL.
        if PROC_AVAILABLE:
            spoof_env = dict(env)
            spoof_env[ENV_HELD] = str(lock)
            p = subprocess.run(
                [py, script, "run", "--lock", str(lock), "--wait", "1", "--target", "spoof",
                 "--", py, "-c", "print('spoof-ran')"],
                capture_output=True, text=True, env=spoof_env,
            )
            report(
                "S1b stale-marker-still-acquires",
                p.returncode == 0 and "no ancestor holds" in p.stderr and "spoof-ran" in p.stdout,
                f"rc={p.returncode}, warning={'no ancestor holds' in p.stderr}",
            )
        else:
            print("self-test S1b stale-marker-still-acquires: SKIP (no /proc: marker is trusted)", flush=True)

        # S2 -- an independent process is rejected while the lock is held.
        holder = subprocess.Popen(
            [py, script, "run", "--lock", str(lock), "--wait", "10", "--target", "holder",
             "--", py, "-c", "import time; time.sleep(2.0)"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals,
        )
        recorded = False
        t0 = time.monotonic()
        while time.monotonic() - t0 < 5.0:
            if read_holder(lock).get("pid"):
                recorded = True
                break
            time.sleep(0.05)
        t0 = time.monotonic()
        intruder = run([py, script, "run", "--lock", str(lock), "--wait", "0.6",
                        "--target", "intruder", "--", py, "-c", "print('intruder-ran')"])
        elapsed = time.monotonic() - t0
        report(
            "S2 independent-process-rejected",
            intruder.returncode == EXIT_BUSY
            and "held by" in intruder.stderr
            and "pid=" in intruder.stderr
            and "intruder-ran" not in intruder.stdout
            and elapsed < 2.0,
            f"rc={intruder.returncode} (want {EXIT_BUSY}), elapsed={elapsed:.2f}s, "
            f"holder-reported={'pid=' in intruder.stderr}",
        )
        t0 = time.monotonic()
        fast = run([py, script, "run", "--lock", str(lock), "--wait", "60", "--failfast", "1",
                    "--target", "failfast", "--", py, "-c", "print('failfast-ran')"])
        fast_elapsed = time.monotonic() - t0
        report(
            "S2b failfast-immediate",
            fast.returncode == EXIT_BUSY and fast_elapsed < 1.0 and "GATE_LOCK_FAILFAST=1" in fast.stderr,
            f"rc={fast.returncode} (want {EXIT_BUSY}), elapsed={fast_elapsed:.2f}s",
        )
        # S4 -- bounded wait proceeds once the holder releases.
        t0 = time.monotonic()
        waiter = run([py, script, "run", "--lock", str(lock), "--wait", "10",
                      "--target", "waiter", "--", py, "-c", "print('waiter-ran')"])
        wait_elapsed = time.monotonic() - t0
        holder_rc = holder.wait(timeout=10)
        report(
            "S4 bounded-wait-then-proceed",
            waiter.returncode == 0 and "waiter-ran" in waiter.stdout and wait_elapsed >= 0.3,
            f"rc={waiter.returncode}, elapsed={wait_elapsed:.2f}s, holder-rc={holder_rc}",
        )
        report(
            "S2c holder-record-written",
            recorded,
            f"holder pid recorded={'yes' if recorded else 'no'}",
        )

        # S3 -- an unusable lock path is a hard, explicit failure (command not run).
        blocker = tmp / "not-a-dir"
        blocker.write_text("x")
        p = run([py, script, "run", "--lock", str(blocker / "gate.lock"), "--wait", "1",
                 "--target", "unavailable", "--", py, "-c", "print('unavailable-ran')"])
        report(
            "S3 lock-unavailable-fails-closed",
            p.returncode == EXIT_UNAVAILABLE
            and "UNAVAILABLE" in p.stderr
            and "unavailable-ran" not in p.stdout,
            f"rc={p.returncode} (want {EXIT_UNAVAILABLE}), refused-to-run="
            f"{'unavailable-ran' not in p.stdout}",
        )

        # Green restore: the lock is free again after every holder exited.
        p = run([py, script, "run", "--lock", str(lock), "--wait", "1",
                 "--target", "final", "--", py, "-c", "print('final-ran')"])
        report(
            "S5 released-lock-reacquired",
            p.returncode == 0 and "final-ran" in p.stdout,
            f"rc={p.returncode}",
        )

        # S6 -- TERM to the wrapper: lock held until the delayed child exits.
        lock_sig = tmp / "sig.lock"
        ready1 = tmp / "delay-ready"
        exited1 = tmp / "delay-exited"
        delay_code = (
            "import os, signal, sys, time\n"
            "ready, exited = %r, %r\n"
            "got = []\n"
            "signal.signal(signal.SIGTERM, lambda *_: got.append(1))\n"
            "open(ready, 'w').write('%%d %%d' %% (os.getpid(), os.getpgrp()))\n"
            "t0 = time.monotonic()\n"
            "while not got and time.monotonic() - t0 < 20: time.sleep(0.02)\n"
            "time.sleep(1.5)\n"
            "open(exited, 'w').write('1')\n"
        ) % (str(ready1), str(exited1))
        holder = subprocess.Popen(
            [py, script, "run", "--lock", str(lock_sig), "--wait", "10",
             "--target", "sig-delay", "--", py, "-c", delay_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready1)
        if started:
            child_pid, child_pgid = note_pid(ready1)
        else:
            child_pid = child_pgid = 0
        holder.send_signal(signal.SIGTERM)
        time.sleep(0.25)
        still_holding = holder.poll() is None and not exited1.exists()
        intruder = run([py, script, "run", "--lock", str(lock_sig), "--wait", "0.5",
                        "--target", "intruder", "--", py, "-c", "print('intruder-ran')"])
        holder_rc = holder.wait(timeout=10)
        child_exited = exited1.exists()
        pid_gone = (child_pid > 0 and not _pid_alive(child_pid)
                    and not _group_alive(child_pgid))
        report(
            "S6 signal-forward-lock-held-until-child-exit",
            started and still_holding
            and intruder.returncode == EXIT_BUSY
            and "intruder-ran" not in intruder.stdout
            and holder_rc == 128 + signal.SIGTERM
            and child_exited and pid_gone,
            f"started={started}, holding={still_holding}, "
            f"intruder-rc={intruder.returncode} (want {EXIT_BUSY}), "
            f"holder-rc={holder_rc} (want {128 + signal.SIGTERM}), "
            f"child-exited={child_exited}, child-gone={pid_gone}",
        )
        after = run([py, script, "run", "--lock", str(lock_sig), "--wait", "5",
                     "--target", "after", "--", py, "-c", "print('after-ran')"])
        report(
            "S6b lock-reacquired-after-sigterm-cleanup",
            after.returncode == 0 and "after-ran" in after.stdout,
            f"rc={after.returncode}",
        )

        # S7 -- a child ignoring TERM keeps the lock held until bounded SIGKILL.
        lock_ign = tmp / "ign.lock"
        ready2 = tmp / "ign-ready"
        ignore_code = (
            "import os, signal, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "open(%r, 'w').write('%%d %%d' %% (os.getpid(), os.getpgrp()))\n"
            % str(ready2)
            + "time.sleep(30)\n"
        )
        holder = subprocess.Popen(
            [py, script, "run", "--lock", str(lock_ign), "--wait", "10",
             "--target", "sig-ignore", "--", py, "-c", ignore_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready2)
        if started:
            child_pid2, pgid2 = note_pid(ready2)
        else:
            child_pid2 = pgid2 = 0
        t0 = time.monotonic()
        holder.send_signal(signal.SIGTERM)
        time.sleep(0.3)
        holding = holder.poll() is None
        intruder = run([py, script, "run", "--lock", str(lock_ign), "--wait", "0.4",
                        "--target", "intruder", "--", py, "-c", "print('intruder-ran')"])
        holder_rc = holder.wait(timeout=10)
        elapsed = time.monotonic() - t0
        child_dead = (child_pid2 > 0 and not _pid_alive(child_pid2)
                      and not _group_alive(pgid2))
        report(
            "S7 term-ignoring-child-escalates-after-grace",
            started and holding
            and intruder.returncode == EXIT_BUSY
            and "intruder-ran" not in intruder.stdout
            and holder_rc == 128 + signal.SIGTERM
            and child_dead and elapsed < 8.0,
            f"started={started}, holding={holding}, "
            f"intruder-rc={intruder.returncode} (want {EXIT_BUSY}), "
            f"holder-rc={holder_rc} (want {128 + signal.SIGTERM}), "
            f"child-gone={child_dead}, elapsed={elapsed:.2f}s",
        )
        p = run([py, script, "run", "--lock", str(lock_ign), "--wait", "2",
                 "--target", "after-ign", "--", py, "-c", "print('after-ign-ran')"])
        report(
            "S7b lock-reacquired-after-escalation",
            p.returncode == 0 and "after-ign-ran" in p.stdout,
            f"rc={p.returncode}",
        )

        # S8 -- SIGHUP is forwarded too.
        lock_hup = tmp / "hup.lock"
        ready3 = tmp / "hup-ready"
        hup_code = (
            "import os, signal, sys, time\n"
            "stop = []\n"
            "signal.signal(signal.SIGHUP, lambda *_: stop.append(1))\n"
            "open(%r, 'w').write('%%d %%d' %% (os.getpid(), os.getpgrp()))\n"
            % str(ready3)
            + "t0 = time.monotonic()\n"
            "while not stop and time.monotonic() - t0 < 20: time.sleep(0.02)\n"
            "sys.exit(0)\n"
        )
        holder = subprocess.Popen(
            [py, script, "run", "--lock", str(lock_hup), "--wait", "10",
             "--target", "sig-hup", "--", py, "-c", hup_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready3)
        if started:
            child_pid3, pgid3 = note_pid(ready3)
        else:
            child_pid3 = pgid3 = 0
        holder.send_signal(signal.SIGHUP)
        holder_rc = holder.wait(timeout=10)
        gone3 = (child_pid3 > 0 and not _pid_alive(child_pid3)
                 and not _group_alive(pgid3))
        report(
            "S8 sighup-forwarded-to-child",
            started and holder_rc == 128 + signal.SIGHUP and gone3,
            f"started={started}, holder-rc={holder_rc} (want {128 + signal.SIGHUP}), "
            f"child-gone={gone3}",
        )

        # S9 -- normal exit-code propagation is unchanged.
        p = run([py, script, "run", "--lock", str(tmp / "rc.lock"), "--wait", "1",
                 "--target", "rc", "--", py, "-c", "import sys; sys.exit(7)"])
        report(
            "S9 normal-exit-code-preserved",
            p.returncode == 7,
            f"rc={p.returncode} (want 7)",
        )

        # S10 -- hard-killed wrapper: the inherited fd keeps the flock held
        # until the orphaned child exits (no silent early release).
        lock_kill = tmp / "kill.lock"
        ready4 = tmp / "kill-ready"
        exited4 = tmp / "kill-exited"
        kill_code = (
            "import os, time\n"
            "ready, exited = %r, %r\n"
            "open(ready, 'w').write('%%d %%d' %% (os.getpid(), os.getpgrp()))\n"
            "time.sleep(1.5)\n"
            "open(exited, 'w').write('1')\n"
        ) % (str(ready4), str(exited4))
        holder = subprocess.Popen(
            [py, script, "run", "--lock", str(lock_kill), "--wait", "10",
             "--target", "sig-kill", "--", py, "-c", kill_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready4)
        if started:
            child_pid4, pgid4 = note_pid(ready4)
        else:
            child_pid4 = pgid4 = 0
        holder.kill()
        holder.wait(timeout=10)
        intruder = run([py, script, "run", "--lock", str(lock_kill), "--wait", "0.5",
                        "--target", "intruder", "--", py, "-c", "print('intruder-ran')"])
        child_exited4 = (wait_for(exited4, 5.0) and child_pid4 > 0
                         and wait_pid_gone(child_pid4, pgid4))
        after = run([py, script, "run", "--lock", str(lock_kill), "--wait", "5",
                     "--target", "after-kill", "--", py, "-c", "print('after-kill-ran')"])
        report(
            "S10 hard-killed-wrapper-keeps-lock-until-child-exit",
            started
            and intruder.returncode == EXIT_BUSY
            and "intruder-ran" not in intruder.stdout
            and child_exited4
            and after.returncode == 0 and "after-kill-ran" in after.stdout,
            f"started={started}, intruder-rc={intruder.returncode} (want {EXIT_BUSY}), "
            f"child-exited={child_exited4}, after-rc={after.returncode}",
        )

        # S11 -- inherited SIG_IGN (nohup) is preserved: SIGHUP is not forwarded.
        # The launcher ignores SIGHUP before exec; the child and a delayed
        # grandchild must both inherit SIG_IGN and survive SIGHUP to the
        # wrapper's session group.
        lock_nohup = tmp / "nohup.lock"
        ready5 = tmp / "nohup-ready"
        gc_ready5 = tmp / "nohup-gc-ready"
        exited5 = tmp / "nohup-exited"
        beats5 = tmp / "nohup-beats"
        launcher5 = tmp / "nohup_launcher.py"
        launcher5.write_text(
            "import os, signal, sys\n"
            "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
            "os.execv(sys.argv[1], sys.argv[1:])\n",
            encoding="utf-8",
        )
        gc_code5 = (
            "import signal, sys, time\n"
            "if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:\n"
            "    sys.exit(6)\n"
            "out = open(sys.argv[1], 'ab', buffering=0)\n"
            "out.write(b'.')\n"
            "open(sys.argv[2], 'w').write('ignored')\n"
            "t0 = time.monotonic()\n"
            "while time.monotonic() - t0 < 1.5:\n"
            "    out.write(b'.')\n"
            "    time.sleep(0.05)\n"
            "sys.exit(0)\n"
        )
        nohup_code5 = (
            "import os, signal, subprocess, sys, time\n"
            "ready, gc_ready, beats, exited = %r, %r, %r, %r\n"
            % (str(ready5), str(gc_ready5), str(beats5), str(exited5))
            + f"gc_code = {gc_code5!r}\n"
            "if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:\n"
            "    sys.exit(5)\n"
            "gc = subprocess.Popen([sys.executable, '-c', gc_code, beats, gc_ready])\n"
            "t0 = time.monotonic()\n"
            "while not os.path.exists(gc_ready) and time.monotonic() - t0 < 5:\n"
            "    time.sleep(0.01)\n"
            "if not os.path.exists(gc_ready):\n"
            "    sys.exit(7)\n"
            "open(ready, 'w').write('%d %d %d' % (os.getpid(), os.getpgrp(), gc.pid))\n"
            "time.sleep(1.2)\n"
            "gc_rc = gc.wait(timeout=5)\n"
            "open(exited, 'w').write('ignored=%s gc_rc=%d' % "
            "(signal.getsignal(signal.SIGHUP) == signal.SIG_IGN, gc_rc))\n"
            "sys.exit(0 if gc_rc == 0 else 8)\n"
        )
        holder = subprocess.Popen(
            [py, str(launcher5), py, script, "run", "--lock", str(lock_nohup),
             "--wait", "10", "--target", "sig-nohup", "--", py, "-c", nohup_code5],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            start_new_session=True)
        started = wait_for(ready5)
        pid5 = pgid5 = gc_pid5 = 0
        if started:
            pid5, pgid5, gc_pid5 = (int(x) for x in ready5.read_text().split())
            cleanup.append((pid5, pgid5))
            cleanup.append((gc_pid5, 0))
        beat0 = beats5.stat().st_size if beats5.exists() else 0
        try:
            os.killpg(holder.pid, signal.SIGHUP)
        except OSError:
            pass
        time.sleep(0.3)
        survived = holder.poll() is None
        beat1 = beats5.stat().st_size if beats5.exists() else 0
        holder_rc = holder.wait(timeout=10)
        exited_text = exited5.read_text() if exited5.is_file() else ""
        exited_ok = "ignored=True" in exited_text and "gc_rc=0" in exited_text
        child_info = _proc_stat(pid5) if pid5 > 0 else None
        child_gone = child_info is None or child_info[0] in ("Z", "X")
        gc_info = _proc_stat(gc_pid5) if gc_pid5 > 0 else None
        gc_gone = gc_info is None or gc_info[0] in ("Z", "X")
        report(
            "S11 inherited-sigignore-sighup-preserved",
            started and survived and beat1 > beat0 and holder_rc == 0
            and exited_ok and child_gone and gc_gone,
            f"started={started}, survived-hup={survived}, "
            f"beats={beat0}->{beat1}, holder-rc={holder_rc} (want 0), "
            f"exited={exited_text!r}, child-gone={child_gone}, gc-gone={gc_gone}",
        )

        # S12 -- nested gate_lock -> writer_guard -> task: an outer TERM must
        # clean the inner wrapper's descendants before returning.  The task
        # exits early and leaves a new-session (reparented) writer that ignores
        # TERM; only the tracked descendant set can still reach it.
        lock_nested = tmp / "nested.lock"
        shared = tmp / "nested-shared"
        shared.mkdir()
        writer_code = (
            "import os, signal, sys, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
            "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
            "out = open(sys.argv[1], 'ab', buffering=0)\n"
            "out.write(b'.')\n"
            "open(sys.argv[2], 'w').write('%d' % os.getpid())\n"
            "t0 = time.monotonic()\n"
            "while time.monotonic() - t0 < 20:\n"
            "    out.write(b'.')\n"
            "    time.sleep(0.05)\n"
        )
        task_py = tmp / "nested_task.py"
        task_py.write_text(
            "import os, signal, subprocess, sys, time\n"
            "shared = sys.argv[1]\n"
            "got = []\n"
            "signal.signal(signal.SIGTERM, lambda *_: got.append(1))\n"
            "signal.signal(signal.SIGINT, lambda *_: got.append(1))\n"
            f"writer_code = {writer_code!r}\n"
            "bg = subprocess.Popen([sys.executable, '-c', writer_code, "
            "shared + '/beats', shared + '/bg-ready'], start_new_session=True)\n"
            "t0 = time.monotonic()\n"
            "while not os.path.exists(shared + '/bg-ready') and time.monotonic() - t0 < 5:\n"
            "    time.sleep(0.01)\n"
            "if not os.path.exists(shared + '/bg-ready'):\n"
            "    sys.exit(9)\n"
            "open(shared + '/pids', 'w').write("
            "'%d %d %d\\n' % (os.getpid(), bg.pid, os.getpgrp()))\n"
            "while not got:\n"
            "    time.sleep(0.01)\n"
            "time.sleep(0.5)\n",
            encoding="utf-8",
        )
        holder = subprocess.Popen(
            [py, script, "run", "--lock", str(lock_nested), "--wait", "10",
             "--target", "nested-outer", "--",
             py, str(Path(__file__).resolve().with_name("writer_guard.py")),
             "run", "--component", "gem5", "--target", "nested-inner",
             "--state-dir", str(tmp / "nested-writers"), "--",
             py, str(task_py), str(shared)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(shared / "pids")
        task_pid = bg_pid = task_pgid = 0
        if started:
            task_pid, bg_pid, task_pgid = (
                int(x) for x in (shared / "pids").read_text().split())
            cleanup.append((task_pid, task_pgid))
            cleanup.append((bg_pid, bg_pid))
        beats = shared / "beats"
        beat_start = beats.stat().st_size if beats.exists() else 0
        t0 = time.monotonic()
        holder.send_signal(signal.SIGTERM)
        reparent_ok = False
        while time.monotonic() - t0 < 1.8:
            tinfo = _proc_stat(task_pid) if task_pid > 0 else None
            binfo = _proc_stat(bg_pid) if bg_pid > 0 else None
            if (tinfo is None or tinfo[0] in ("Z", "X")) and binfo is not None \
                    and binfo[0] not in ("Z", "X") and binfo[1] != task_pid:
                reparent_ok = True
                break
            time.sleep(0.02)
        holder_rc = holder.wait(timeout=15)
        elapsed = time.monotonic() - t0
        beat1 = beats.stat().st_size if beats.exists() else 0
        time.sleep(0.3)
        beat2 = beats.stat().st_size if beats.exists() else 0
        info = _proc_stat(bg_pid) if bg_pid > 0 else None
        bg_alive = info is not None and info[0] not in ("Z", "X")
        report(
            "S12 nested-term-kills-reparented-descendant",
            started and reparent_ok and holder_rc == 128 + signal.SIGTERM
            and not bg_alive and beat_start > 0 and beat1 == beat2
            and beat1 >= beat_start and elapsed < 8.0,
            f"started={started}, reparented={reparent_ok}, "
            f"holder-rc={holder_rc} (want {128 + signal.SIGTERM}), "
            f"bg-alive={bg_alive}, beats={beat_start}->{beat1}->{beat2}, "
            f"elapsed={elapsed:.2f}s",
        )
    finally:
        for pid, pgid in cleanup:
            reap(pid, pgid)
        if keep:
            print(f"self-test tmp kept: {tmp}", flush=True)
        else:
            import shutil

            shutil.rmtree(tmp, ignore_errors=True)

    print(f"self-test: {checks - failures}/{checks} PASS", flush=True)
    return 0 if failures == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gate_lock.py",
        description="Per-worktree gate lock (ISS-229).",
    )
    parser.add_argument("--self-test", action="store_true", help="run the injection self-test and exit")
    parser.add_argument("--keep", action="store_true", help="keep the self-test temp dir")
    sub = parser.add_subparsers(dest="mode")

    run_p = sub.add_parser("run", help="run CMD under the worktree lock")
    run_p.add_argument("--lock", required=True, help="lock file path (Makefile: $(GATE_LOCK))")
    run_p.add_argument("--wait", type=float, default=3600.0, help="wait bound in seconds (GATE_LOCK_WAIT)")
    run_p.add_argument("--failfast", nargs="?", const="1", default="0", help="1 = one non-blocking attempt")
    run_p.add_argument("--target", default="", help="target name (for the holder record / diagnostics)")
    run_p.add_argument("cmd", nargs=argparse.REMAINDER, help="-- command to run")

    args = parser.parse_args(argv)
    if args.self_test:
        return cmd_self_test(args.keep)
    if args.mode == "run":
        return cmd_run(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
