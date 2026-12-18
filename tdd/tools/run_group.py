"""run_group.py — one process-group runner for simulator drivers (ISS-465).

Why: a driver that starts a simulator with ``subprocess.run`` and a timeout only
kills the *carrier*.  ``qemu-system-dadao -d cpu`` / ``gem5.opt`` keep running as
orphans and keep writing their dump (``ISS-465``: a ``gem5.opt`` trace filled the
work disk in minutes; : five qemu … -d cpu processes were still
alive ~4 hours after the task had been merged, writing to deleted files).

What this module guarantees, for drivers that start simulators (not for
arbitrary commands):

1. **One session per run** — the child is started with ``start_new_session=True``
   (``setsid``), so it and everything it spawns share a *new* process group; the
   driver's own group is never signalled.
2. **Group kill with a kill-after deadline** — on timeout (or dump-cap) the whole
   group gets ``SIGTERM``, then ``SIGKILL`` after ``kill_after`` seconds
   (``DADAO_KILL_AFTER``, default 3), so a shim that spawns a second simulator
   (``qemu_gem5_shim`` → gem5) cannot leave the grandchild behind.
3. **Post-kill survivor check** — after the kill the group is re-scanned from
   ``/proc`` (``pgrp == pgid``, zombies excluded); any survivor is returned and
   the driver must report it (a live leftover is a *tooling* failure, not a test
   failure, and it must be visible).
4. **Debug-window assertion** — a debug dump (``-d <items>``/``-D``, or gem5
   ``--debug-flags``) must be bounded: QEMU needs ``-dfilter``, gem5 needs
   ``--debug-start``/``--debug-end``.  ``ISS-465`` is exactly an unbounded
   ``-d cpu`` dump; the check is mechanical (``check_debug_window``) so a new
   driver cannot reintroduce it.

rc convention: the child's exit code; ``RC_TIMEOUT = -2`` when the deadline hit,
``RC_DUMP_CAPPED = -3`` when the dump exceeded ``max_dump``, ``RC_RSS_LIMIT = -4``
when ``qemu-system-dadao`` exceeded ``DADAO_QEMU_RSS_LIMIT_MB`` (default 16384
MiB, ``0``/negative disables) -- the group is killed and ``smaps_out`` (when
given) holds the RSS evidence captured *before* the kill.

Usage::

    from tdd.tools import run_group
    res = run_group.run(cmd, timeout=30, dump=cpu_log)
    if res.timed_out:
        problems.append("simulator timed out")
    if res.survivors:
        problems.append("leftover processes: %s" % res.survivors)
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

try:                                    # imported as ``tdd.tools.run_group``
    from . import rss_guard
except ImportError:                     # executed as ``python3 tdd/tools/run_group.py``
    import rss_guard                    # noqa: F401

DEFAULT_KILL_AFTER = 3.0
KILL_AFTER_ENV = "DADAO_KILL_AFTER"
DEFAULT_MAX_DUMP = 128 << 20
DUMP_ENV = "DADAO_ARCH_DUMP_MAX"
POLL_SECONDS = 0.05
SURVIVOR_GRACE = 1.0

RC_TIMEOUT = -2
RC_DUMP_CAPPED = -3
RC_RSS_LIMIT = -4

HAS_PROC = os.path.isdir("/proc")


class RunGroupError(RuntimeError):
    """The command cannot be run safely (bad arguments, unbounded debug dump)."""


class DebugWindowError(RunGroupError):
    """A debug dump is requested without a window (ISS-465)."""


@dataclass
class GroupResult:
    rc: int
    output: bytes
    timed_out: bool
    dump_capped: bool
    dump_bytes: int
    timeout: float
    survivors: list[int] = field(default_factory=list)
    pgid: int | None = None
    rss_capped: bool = False
    rss_limit_mb: int | None = None


def _env_float(name: str, default: float, minimum: float = 0.0) -> float:
    raw = os.environ.get(name, "")
    if raw == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        raise RunGroupError(f"{name}={raw!r} is not a number") from None
    if value < minimum:
        raise RunGroupError(f"{name}={raw!r} must be >= {minimum}")
    return value


def kill_after(default: float = DEFAULT_KILL_AFTER) -> float:
    """SIGTERM → SIGKILL deadline; an invalid override fails loudly."""
    return _env_float(KILL_AFTER_ENV, default, 0.0)


def max_dump_bytes(default: int = DEFAULT_MAX_DUMP) -> int:
    raw = os.environ.get(DUMP_ENV, "")
    if raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise RunGroupError(f"{DUMP_ENV}={raw!r} is not an integer") from None
    if value <= 0:
        raise RunGroupError(f"{DUMP_ENV}={raw!r} must be > 0")
    return value


def check_debug_window(cmd: list[str]) -> None:
    """Refuse an unbounded debug dump (ISS-465).

    QEMU: ``-d <items>`` (or ``-D <file>``) only makes sense with a PC window
    (``-dfilter``) -- without one every instruction is logged.  gem5:
    ``--debug-flags`` must be paired with ``--debug-start``/``--debug-end``.
    Nothing else is inspected.
    """
    args = [str(a) for a in cmd]
    has_d = "-d" in args
    has_D = "-D" in args
    if (has_d or has_D) and not any(a.startswith("-dfilter") for a in args):
        raise DebugWindowError(
            "debug dump without -dfilter: " + " ".join(args)
            + "  (ISS-465: an unbounded -d/-D dump fills the disk)")
    has_flags = any(a.startswith("--debug-flags") for a in args)
    has_start = any(a.startswith("--debug-start") for a in args)
    has_end = any(a.startswith("--debug-end") for a in args)
    if has_flags and not (has_start and has_end):
        raise DebugWindowError(
            "gem5 --debug-flags without --debug-start/--debug-end: "
            + " ".join(args))


def _proc_rows() -> dict[int, dict]:
    """pid -> {ppid, pgrp, sid, start, state} from /proc (empty without it)."""
    if not HAS_PROC:
        return {}
    rows: dict[int, dict] = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return rows
    for name in names:
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            with open(f"/proc/{pid}/stat", "r") as fh:
                data = fh.read()
        except OSError:
            continue
        close = data.rfind(")")
        if close < 0:
            continue
        fields = data[close + 2:].split()
        if len(fields) < 20:
            continue
        try:
            rows[pid] = {"state": fields[0], "ppid": int(fields[1]),
                         "pgrp": int(fields[2]), "sid": int(fields[3]),
                         "start": int(fields[19])}
        except ValueError:
            continue
    return rows


def group_members(pgid: int) -> list[int]:
    """Live (non-zombie) pids whose process group is *pgid*."""
    return sorted(pid for pid, rec in _proc_rows().items()
                  if rec["pgrp"] == pgid and rec["state"] != "Z")


def start(cmd: list[str], **kwargs) -> subprocess.Popen:
    """``Popen`` in its own session; ``start_new_session`` cannot be overridden."""
    kwargs.pop("start_new_session", None)
    return subprocess.Popen([str(a) for a in cmd], start_new_session=True,
                            **kwargs)


def _tree_targets(pid: int) -> dict[int, dict]:
    """Snapshot *pid*'s descendants plus every process sharing their
    process-group or session.

    A simulator launched with ``setsid`` by its driver has its own pgrp/sid;
    ``killpg(driver)`` alone leaves it alive.  The snapshot is taken before
    any signal so the ancestry is still visible; the caller's own process
    group and session are never included.
    """
    rows = _proc_rows()
    if not rows:
        return {}
    own_pgrp = os.getpgrp()
    try:
        own_sid = os.getsid(os.getpid())
    except OSError:
        own_sid = -1
    children: dict[int, list[int]] = {}
    for p, rec in rows.items():
        children.setdefault(rec["ppid"], []).append(p)
    targets: dict[int, dict] = {}
    stack = [pid]
    while stack:
        cur = stack.pop()
        if cur in targets or cur not in rows:
            continue
        rec = rows[cur]
        if cur == os.getpid() or rec["pgrp"] == own_pgrp \
                or rec["sid"] == own_sid:
            continue
        targets[cur] = rec
        stack.extend(children.get(cur, ()))
    groups = {rec["pgrp"] for rec in targets.values()
              if rec["pgrp"] > 1 and rec["pgrp"] != own_pgrp}
    sessions = {rec["sid"] for rec in targets.values()
                if rec["sid"] > 1 and rec["sid"] != own_sid}
    changed = True
    while changed:
        changed = False
        for p, rec in rows.items():
            if p in targets or p == os.getpid():
                continue
            if rec["pgrp"] in groups or rec["sid"] in sessions:
                if rec["pgrp"] == own_pgrp or rec["sid"] == own_sid:
                    continue
                targets[p] = rec
                changed = True
                if rec["pgrp"] > 1 and rec["pgrp"] != own_pgrp:
                    groups.add(rec["pgrp"])
                if rec["sid"] > 1 and rec["sid"] != own_sid:
                    sessions.add(rec["sid"])
    return targets


def _live_targets(targets: dict[int, dict], groups: set[int],
                  sessions: set[int]) -> list[int]:
    rows = _proc_rows()
    live = []
    for p, rec in rows.items():
        if rec["state"] == "Z":
            continue
        old = targets.get(p)
        if old is not None and old.get("start") != rec["start"]:
            continue
        if old is not None or rec["pgrp"] in groups or rec["sid"] in sessions:
            live.append(p)
    return sorted(live)


def kill_tree(pid: int, grace: float | None = None,
              leader: subprocess.Popen | None = None) -> list[int]:
    """Kill *pid*'s whole descendant group/session tree; return live survivors.

    Every target's process group receives ``SIGTERM`` then ``SIGKILL`` after
    *grace* seconds; individual targets in a group are signalled too.  The
    caller's own group/session is never signalled.
    """
    grace = kill_after() if grace is None else grace
    targets = _tree_targets(pid)
    if not targets:
        if HAS_PROC:
            return []
        try:
            pgid = os.getpgid(pid)
        except ProcessLookupError:
            return []
        return kill_pgid(pgid, grace, leader)
    own_pgrp = os.getpgrp()
    try:
        own_sid = os.getsid(os.getpid())
    except OSError:
        own_sid = -1
    groups = {rec["pgrp"] for rec in targets.values()
              if rec["pgrp"] > 1 and rec["pgrp"] != own_pgrp}
    sessions = {rec["sid"] for rec in targets.values()
                if rec["sid"] > 1 and rec["sid"] != own_sid}
    pids = [p for p in targets if p != os.getpid()]
    for sig, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, 2.0)):
        for pgid in sorted(groups):
            try:
                os.killpg(pgid, sig)
            except OSError:
                pass
        for p in pids:
            try:
                os.kill(p, sig)
            except OSError:
                pass
        deadline = time.monotonic() + max(0.0, wait)
        while time.monotonic() < deadline:
            if leader is not None:
                leader.poll()
            if not _live_targets(targets, groups, sessions):
                break
            time.sleep(min(POLL_SECONDS, 0.1))
    deadline = time.monotonic() + SURVIVOR_GRACE
    survivors = _live_targets(targets, groups, sessions)
    while survivors and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
        survivors = _live_targets(targets, groups, sessions)
    return survivors


def kill_group(proc: subprocess.Popen, grace: float | None = None) -> list[int]:
    """Kill *proc*'s whole group/session tree; return live survivors.

    ``SIGTERM`` first (so QEMU/gem5 can flush and exit), ``SIGKILL`` after
    *grace* seconds (``kill_after()``), then a bounded scan.  The driver's own
    group is never signalled: the child was started with
    ``start_new_session=True``.
    """
    return kill_tree(proc.pid, grace, proc)


def kill_pgid(pgid: int, grace: float | None = None,
              leader: subprocess.Popen | None = None) -> list[int]:
    """Kill one process group; return the pids that survived."""
    grace = kill_after() if grace is None else grace
    if pgid == os.getpgrp() or pgid <= 1:
        # Never signal our own group (or init): start() puts the child in a new
        # session, so this only triggers on a caller mistake.
        return []
    for sig, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, 2.0)):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            break
        if leader is not None:
            try:
                leader.wait(timeout=wait)
                break
            except subprocess.TimeoutExpired:
                continue
        time.sleep(min(wait, 0.1))
    deadline = time.monotonic() + SURVIVOR_GRACE
    survivors = group_members(pgid)
    while survivors and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
        survivors = group_members(pgid)
    return survivors


def run(cmd: list[str], *, timeout: float, kill_after_s: float | None = None,
        dump: str | os.PathLike | None = None,
        max_dump: int | None = None, env: dict | None = None,
        cwd: str | os.PathLike | None = None,
        require_debug_window: bool = True,
        log: str | os.PathLike | None = None,
        preexec_fn=None,
        rss_limit_mb: int | None = None,
        smaps_out: str | os.PathLike | None = None) -> GroupResult:
    """Run *cmd* in its own group with a hard deadline and a survivor check.

    ``log`` (when given) receives stdout+stderr; ``output`` is then empty and the
    caller reads the file.  Without ``log`` the combined output is returned.
    ``preexec_fn`` is forwarded to ``Popen`` (``runlimit`` uses it for the
    ``RLIMIT_FSIZE`` hard cap that survives an externally killed driver).

    ``rss_limit_mb``: the qemu RSS ceiling in MiB; ``None`` (default) reads
    ``DADAO_QEMU_RSS_LIMIT_MB`` (16384, ``0``/negative disables).  The guard
    only applies when ``argv[0]`` is ``qemu-system-dadao``.  On a hit the
    process group is killed, ``rc`` is ``RC_RSS_LIMIT`` and, when ``smaps_out``
    is given, the smaps/status evidence is written **before** the kill.
    """
    timeout = float(timeout)
    if timeout <= 0:
        raise RunGroupError(f"timeout must be > 0, got {timeout!r}")
    if require_debug_window:
        check_debug_window(cmd)
    if rss_limit_mb is None:
        try:
            rss_limit = rss_guard.limit_mb()
        except rss_guard.RssGuardError as exc:
            raise RunGroupError(str(exc)) from exc
    else:
        rss_limit = int(rss_limit_mb)
        rss_limit = rss_limit if rss_limit > 0 else None
    guard = rss_limit is not None and rss_guard.matches_qemu(cmd)
    if rss_limit is None and rss_guard.matches_qemu(cmd):
        # qemu with the guard explicitly disabled: stay visible, not silent.
        print("run_group: RSS guard disabled (DADAO_QEMU_RSS_LIMIT_MB<=0) "
              f"for {cmd[0]}", file=sys.stderr)
    smaps_path = Path(smaps_out) if smaps_out is not None else None
    dump_path = Path(dump) if dump is not None else None
    if dump_path is not None:
        dump_path.parent.mkdir(parents=True, exist_ok=True)
        if dump_path.exists():
            dump_path.unlink()
    limit = max_dump_bytes() if max_dump is None else max_dump
    timed_out = False
    dump_capped = False
    rss_capped = False
    log_file = None
    log_path = None
    if log is not None:
        log_path = Path(log)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_file = open(log_path, "wb")
        out_file = log_file
    else:
        out_file = tempfile.TemporaryFile()
    proc = None
    kill_survivors: list[int] = []
    try:
        # defence in depth: a qemu console stdin that is a closed
        # /dev/null makes an idle guest read hit EOF; ``console_stdin`` keeps a
        # pipe open so the read blocks instead.  The root fix is the dadao
        # ``.cpu_exec_halt``.
        proc = start(cmd, stdout=out_file, stderr=subprocess.STDOUT,
                     stdin=rss_guard.console_stdin(cmd), env=env, cwd=cwd,
                     preexec_fn=preexec_fn)
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = None
        deadline = time.monotonic() + timeout
        while True:
            if proc.poll() is not None:
                break
            if guard:
                # Polled every loop (50 ms): a /proc status read is a few us.
                rss_kb = rss_guard.read_rss_kb(proc.pid)
                if rss_kb is not None and rss_kb > rss_limit * 1024:
                    rss_capped = True
                    if smaps_path is not None:
                        # First the evidence -- a dead process has no /proc.
                        rss_guard.capture_smaps(proc.pid, smaps_path)
                    kill_survivors = kill_group(proc, kill_after_s)
                    break
            if (dump_path is not None and dump_path.is_file()
                    and dump_path.stat().st_size > limit):
                dump_capped = True
                kill_survivors = kill_group(proc, kill_after_s)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                kill_survivors = kill_group(proc, kill_after_s)
                break
            time.sleep(POLL_SECONDS)
        proc.wait()
        if log_file is None:
            out_file.seek(0)
            output = out_file.read()
        else:
            output = b""
    finally:
        if proc is not None and proc.stdin is not None:
            try:
                proc.stdin.close()
            except (OSError, ValueError):
                pass  # the child already closed its read end
        if log_file is None:
            out_file.close()
        else:
            log_file.close()
    group_live = group_members(pgid) if pgid is not None else []
    survivors = sorted(set(kill_survivors) | set(group_live))
    if group_live:
        # A carrier that exits while its simulator tree is still alive would
        # keep writing its dump; report the pids but do not leave them running
        # (ISS-465). The caller sees the pre-clean list.
        kill_pgid(pgid)
    rc = proc.returncode
    if rss_capped:
        rc = RC_RSS_LIMIT
    elif dump_capped:
        rc = RC_DUMP_CAPPED
    elif timed_out:
        rc = RC_TIMEOUT
    if log_path is not None:
        need_note = (timed_out or dump_capped or rss_capped
                     or bool(survivors))
        try:
            empty = (not log_path.is_file()
                     or log_path.stat().st_size == 0)
        except OSError:
            empty = True
        if need_note or (rc != 0 and empty):
            with log_path.open("a", encoding="utf-8", errors="replace") as fh:
                if timed_out:
                    state = "TIMEOUT"
                elif dump_capped:
                    state = "DUMP_CAPPED"
                elif rss_capped:
                    state = "RSS_LIMIT"
                else:
                    state = "EXIT"
                fh.write(f"\nrun_group: {state} rc={rc} timeout={timeout}s "
                         f"survivors={survivors}\n")
    dump_bytes = (dump_path.stat().st_size
                  if dump_path is not None and dump_path.is_file() else 0)
    return GroupResult(rc=rc, output=output, timed_out=timed_out,
                       dump_capped=dump_capped, dump_bytes=dump_bytes,
                       timeout=timeout, survivors=survivors, pgid=pgid,
                       rss_capped=rss_capped, rss_limit_mb=rss_limit)


def _self_test() -> int:  # @gate-fixture
    """Group kill + survivor detection + debug-window gate, on throwaway shells.

    No simulator is started: a shell tree has the same shape (leader + children
    in one session) and is cheap.  Each check has a reachable failure -- the
    "leader-only kill" round *is* the pre-ISS-465 behaviour, and it must show
    survivors; the group kill must show none.
    """
    bad = 0

    def verdict(name: str, ok: bool, detail: str) -> None:
        nonlocal bad
        bad += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    # 1: a leader-only kill leaves the grandchildren alive (the defect).
    proc = start(["bash", "-c", "sleep 300 & sleep 300"])
    try:
        time.sleep(0.3)
        pgid = os.getpgid(proc.pid)
        proc.kill()
        proc.wait()
        time.sleep(0.2)
        survivors = group_members(pgid)
        verdict("leader-only kill leaves survivors (defect reproducible)",
                len(survivors) >= 1, f"survivors={survivors}")
        kill_pgid(pgid, grace=0.2)
        verdict("cleanup of the injected survivors", group_members(pgid) == [],
                f"members={group_members(pgid)}")
    finally:
        if proc.poll() is None:
            kill_group(proc)

    # 2: the group kill removes the whole tree, survivors reported empty.
    proc = start(["bash", "-c", "sleep 300 & sleep 300"])
    try:
        time.sleep(0.3)
        pgid = os.getpgid(proc.pid)
        survivors = kill_group(proc, grace=0.2)
        proc.wait()
        verdict("group kill: no survivors", survivors == []
                and group_members(pgid) == [],
                f"reported={survivors} live={group_members(pgid)}")
    finally:
        if proc.poll() is None:
            kill_group(proc)

    # 3: SIGTERM-ignoring tree still dies (kill-after escalates to SIGKILL).
    proc = start(["bash", "-c", "trap '' TERM; sleep 300 & trap '' TERM; sleep 300"])
    try:
        time.sleep(0.3)
        pgid = os.getpgid(proc.pid)
        survivors = kill_group(proc, grace=0.2)
        proc.wait()
        verdict("kill-after escalates past SIGTERM", survivors == []
                and group_members(pgid) == [], f"live={group_members(pgid)}")
    finally:
        if proc.poll() is None:
            kill_group(proc)

    # 4: timeout path returns RC_TIMEOUT and no survivors.
    res = run(["bash", "-c", "sleep 300 & sleep 300"], timeout=0.6,
              require_debug_window=False)
    verdict("run(): timeout rc + no survivors",
            res.timed_out and res.rc == RC_TIMEOUT and res.survivors == [],
            f"rc={res.rc} timed_out={res.timed_out} survivors={res.survivors}")

    # 5: the debug-window gate refuses an unbounded dump and accepts a window.
    try:
        check_debug_window(["qemu-system-dadao", "-d", "cpu", "-D", "x.log"])
        ok_unbounded = False
    except DebugWindowError:
        ok_unbounded = True
    verdict("unbounded -d cpu refused", ok_unbounded, "DebugWindowError raised")
    try:
        check_debug_window(["qemu-system-dadao", "-d", "cpu", "-D", "x.log",
                            "-dfilter", "0x0+0x100"])
        ok_bounded = True
    except DebugWindowError as exc:
        ok_bounded = False
        print(f"  unexpected: {exc}")
    verdict("bounded dump accepted", ok_bounded, "-dfilter present")
    # 6: a carrier that exits while a child is still alive reports the leak and
    #    cleans the group up (a leftover keeps writing its dump).
    res = run(["bash", "-c", "sleep 300 & exit 0"], timeout=2,
              require_debug_window=False)
    verdict("normal exit with a live child: leak reported and cleaned",
            bool(res.survivors) and group_members(res.pgid) == [],
            f"reported={res.survivors} live={group_members(res.pgid)}")

    # 7/8: RSS guard . A throwaway "qemu-system-dadao" script
    #    grows its RSS past a tiny limit: the run must report RC_RSS_LIMIT and
    #    leave the smaps evidence *taken while the process was alive*.  The
    #    same script under the default ceiling must not be touched (the guard
    #    only trips on the env limit, not on some always-true condition).
    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / "qemu-system-dadao"
        fake.write_text(
            "#!/usr/bin/env python3\n"
            "import time\n"
            "block = bytearray(32 << 20)\n"
            "for offset in range(0, len(block), 4096):\n"
            "    block[offset] = 1\n"
            "time.sleep(30)\n", encoding="utf-8")
        fake.chmod(0o755)
        smaps = Path(tmp) / "rss-limit.smaps.txt"
        res = run([str(fake)], timeout=10, require_debug_window=False,
                  rss_limit_mb=8, smaps_out=smaps)
        text = smaps.read_text(encoding="utf-8") if smaps.is_file() else ""
        rss_value = 0
        for line in text.splitlines():
            if line.startswith("VmRSS:"):
                rss_value = int(line.split()[1])
        verdict("rss guard: qemu over the limit -> RC_RSS_LIMIT + smaps",
                res.rss_capped and res.rc == RC_RSS_LIMIT and not res.timed_out
                and "## smaps_rollup" in text and rss_value > 8 * 1024,
                f"rc={res.rc} capped={res.rss_capped} smaps_VmRSS={rss_value} kB")
        before = time.monotonic()
        res = run([str(fake)], timeout=1, require_debug_window=False,
                  rss_limit_mb=rss_guard.DEFAULT_LIMIT_MB)
        verdict("rss guard: under the default ceiling -> only the timeout",
                res.timed_out and res.rc == RC_TIMEOUT and not res.rss_capped,
                f"rc={res.rc} timed_out={res.timed_out} "
                f"capped={res.rss_capped} after={time.monotonic()-before:.2f}s")

    # 9: the simulator shape -- a driver starts a setsid grandchild; the
    #    outer timeout must kill that session tree and leave a non-empty log.
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        driver = tdir / "driver.py"
        pidfile = tdir / "child.pid"
        driver.write_text(
            "import subprocess, sys, time\n"
            "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
            "open(sys.argv[1], 'w').write(str(child.pid))\n"
            "time.sleep(300)\n", encoding="utf-8")
        log = tdir / "run.log"
        res = run([sys.executable, str(driver), str(pidfile)], timeout=1.0,
                  log=log, require_debug_window=False)
        child_pid = 0
        if pidfile.is_file():
            try:
                child_pid = int(pidfile.read_text().strip())
            except ValueError:
                child_pid = 0
        alive = False
        if child_pid:
            try:
                os.kill(child_pid, 0)
                alive = True
            except (ProcessLookupError, PermissionError):
                alive = False
        if alive:
            try:
                os.kill(child_pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log_size = log.stat().st_size if log.is_file() else 0
        verdict("outer timeout kills setsid grandchild + non-empty log",
                res.timed_out and res.rc == RC_TIMEOUT and child_pid > 0
                and not alive and res.survivors == [] and log_size > 0,
                f"rc={res.rc} timed_out={res.timed_out} child={child_pid} "
                f"alive={alive} survivors={res.survivors} log_bytes={log_size}")

    print(f"run-group: --self-test {'PASS' if bad == 0 else 'FAIL'} "
          f"({bad} unexpected outcome(s))")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(_self_test())
