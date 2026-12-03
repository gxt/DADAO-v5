"""run_group.py — one process-group runner for simulator drivers (ISS-465/ISS-m20-050).

Why: a driver that starts a simulator with ``subprocess.run`` and a timeout only
kills the *carrier*.  ``qemu-system-dadao -d cpu`` / ``gem5.opt`` keep running as
orphans and keep writing their dump (``ISS-465``: a ``gem5.opt`` trace filled the
work disk in minutes; ``ISS-m20-050``: five ``qemu … -d cpu`` processes were still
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
``RC_DUMP_CAPPED = -3`` when the dump exceeded ``max_dump``.

Usage::

    from tools.testcases import run_group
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
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_KILL_AFTER = 3.0
KILL_AFTER_ENV = "DADAO_KILL_AFTER"
DEFAULT_MAX_DUMP = 128 << 20
DUMP_ENV = "DADAO_ARCH_DUMP_MAX"
POLL_SECONDS = 0.05
SURVIVOR_GRACE = 1.0

RC_TIMEOUT = -2
RC_DUMP_CAPPED = -3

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


def group_members(pgid: int) -> list[int]:
    """Live (non-zombie) pids whose process group is *pgid*."""
    if not HAS_PROC:
        return []
    members = []
    try:
        names = os.listdir("/proc")
    except OSError:
        return []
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
        if len(fields) < 3:
            continue
        state, pgrp = fields[0], fields[2]
        if state == "Z":
            continue
        try:
            if int(pgrp) == pgid:
                members.append(pid)
        except ValueError:
            continue
    return sorted(members)


def start(cmd: list[str], **kwargs) -> subprocess.Popen:
    """``Popen`` in its own session; ``start_new_session`` cannot be overridden."""
    kwargs.pop("start_new_session", None)
    return subprocess.Popen([str(a) for a in cmd], start_new_session=True,
                            **kwargs)


def kill_group(proc: subprocess.Popen, grace: float | None = None) -> list[int]:
    """Kill *proc*'s whole group; return the pids that survived.

    ``SIGTERM`` first (so QEMU/gem5 can flush and exit), ``SIGKILL`` after
    *grace* seconds (``kill_after()``), then a bounded wait on the leader and a
    re-scan of the group.  The driver's own group is never signalled: the child
    was started with ``start_new_session=True``.  When the leader is already
    reaped its group id is the leader pid (it was the session/group leader), so
    the group is still addressable.
    """
    try:
        pgid = os.getpgid(proc.pid)
    except ProcessLookupError:
        pgid = proc.pid
    return kill_pgid(pgid, grace, proc)


def kill_pgid(pgid: int, grace: float | None = None,
              leader: subprocess.Popen | None = None) -> list[int]:
    """Kill one process group; return the pids that survived (ISS-m20-050)."""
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
        preexec_fn=None) -> GroupResult:
    """Run *cmd* in its own group with a hard deadline and a survivor check.

    ``log`` (when given) receives stdout+stderr; ``output`` is then empty and the
    caller reads the file.  Without ``log`` the combined output is returned.
    ``preexec_fn`` is forwarded to ``Popen`` (``runlimit`` uses it for the
    ``RLIMIT_FSIZE`` hard cap that survives an externally killed driver).
    """
    timeout = float(timeout)
    if timeout <= 0:
        raise RunGroupError(f"timeout must be > 0, got {timeout!r}")
    if require_debug_window:
        check_debug_window(cmd)
    dump_path = Path(dump) if dump is not None else None
    if dump_path is not None:
        dump_path.parent.mkdir(parents=True, exist_ok=True)
        if dump_path.exists():
            dump_path.unlink()
    limit = max_dump_bytes() if max_dump is None else max_dump
    timed_out = False
    dump_capped = False
    log_file = None
    if log is not None:
        log_path = Path(log)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_file = open(log_path, "wb")
        out_file = log_file
    else:
        out_file = tempfile.TemporaryFile()
    try:
        proc = start(cmd, stdout=out_file, stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, env=env, cwd=cwd,
                     preexec_fn=preexec_fn)
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = None
        deadline = time.monotonic() + timeout
        while True:
            if proc.poll() is not None:
                break
            if (dump_path is not None and dump_path.is_file()
                    and dump_path.stat().st_size > limit):
                dump_capped = True
                kill_group(proc, kill_after_s)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                kill_group(proc, kill_after_s)
                break
            time.sleep(POLL_SECONDS)
        proc.wait()
        if log_file is None:
            out_file.seek(0)
            output = out_file.read()
        else:
            output = b""
    finally:
        if log_file is None:
            out_file.close()
        else:
            log_file.close()
    survivors = group_members(pgid) if pgid is not None else []
    if survivors:
        # A carrier that exits while its simulator tree is still alive would
        # keep writing its dump; report the pids but do not leave them running
        # (ISS-465/ISS-m20-050).  The caller sees the pre-clean list.
        kill_pgid(pgid)
    rc = proc.returncode
    if dump_capped:
        rc = RC_DUMP_CAPPED
    elif timed_out:
        rc = RC_TIMEOUT
    dump_bytes = (dump_path.stat().st_size
                  if dump_path is not None and dump_path.is_file() else 0)
    return GroupResult(rc=rc, output=output, timed_out=timed_out,
                       dump_capped=dump_capped, dump_bytes=dump_bytes,
                       timeout=timeout, survivors=survivors, pgid=pgid)


def _self_test() -> int:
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

    print(f"run-group: --self-test {'PASS' if bad == 0 else 'FAIL'} "
          f"({bad} unexpected outcome(s))")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(_self_test())
