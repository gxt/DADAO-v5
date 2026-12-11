#!/usr/bin/env python3
"""board_common -- the per-case protocol shared by the FPGA board runners.

`board_inst_run.py` (tests/inst `.S` carriers), `board_app_run.py` (arbitrary
Tiny programs, flat images), `board_cfx_run.py` and `board_vast_smoke.py` all
go through this module.  They must execute a case the same way
(m19-chipyard-025 multi-release flow), and they share one physical board:
`Board.lock()` is a process/kernel `flock` that serializes every task's
JTAG/UART session (including the bitstream identity between cases).

  1. **one bitstream per session**: program the bitstream (+ `PROGRAM OK`) and
     **settle-probe** (`--settle-probe=0x0@8`, a measured poll read) only for
     the first case, or again after a TIMEOUT/DESYNC;
  2. after a program: clear `tohost`/`fromhost`, probe `VERSION@0x0` (zero);
     subsequent cases skip both -- `--rearm` owns those clears;
  3. `--rearm --load=<image>@0x2000` for every case: revoke (`MAILBOX`/`VERSION`/
     `EXIT_BLOCK`/`tohost`/`fromhost`), write the payload, `VERSION=1`, then the
     `MAILBOX` halves (the first case is a plain `--load` after the reset);
  4. optionally `--read=<offset>@<length>` for an SRAM signature (separate
     host invocation);
  5. classify a transport failure (UART timeout / closed tty / bad `VERSION` /
     a failed settle probe) as DESYNC and recover by re-programming, at most
     `max_reburn` attempts.  A guest that neither exits nor answers within the
     per-case budget is a **live link** timeout: the caller decides whether
     that is FAIL (`board_inst_run.py`) or TIMEOUT (`board_app_run.py`); the
     next case re-programs.

Keeping this block in one module is deliberate: two copies drift, and a drifted
copy silently changes what a board result means (ISS-548).  This module owns
only the protocol/transport; the oracle and the verdict stay with each runner.

Batch rule (user 2026-12-05): never toggle
`/sys/bus/usb/devices/.../authorized` inside a batch.  On 2026-12-05 10:42 that
toggle dropped the USB-serial link mid-batch (dmesg); recovery is a bitstream
re-program plus tty re-enumeration, never a sysfs poke.  The host reports a
transport loss as DESYNC (exit 4) and is never asked to retry a half frame.

`run_loaded_case` returns a `CaseRun` instead of printing, so callers keep
their own record/JSON shape.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "tools" / "testcases" / "lib"))
import machine_profile  # noqa: E402

# The board loads a flat image at SRAM + 0x2000 (= the fixed application
# entry).  Its only legal extent is the profile's application image window
# (`tests/ee-tiny/runtime.yaml`, spec/Kaiwu).  Read the value once from the
# profile; do not hardcode 128/200 KiB here.
IMAGE_WINDOW = machine_profile.load("tiny").image_window


def check_image_size(path, window: int | None = None) -> int:
    """Reject a flat image that would leave the application window.

    The board loader (`--load=<image>@0x2000`) would otherwise place the tail
    of an oversized image outside the window and the core would execute
    whatever lands there.  This is the board's loader-side rejection; it runs
    before the upload so a bad case never reaches the FPGA.
    """
    limit = IMAGE_WINDOW if window is None else window
    size = Path(path).stat().st_size
    if size > limit:
        raise SetupError(
            f"{path}: {size} bytes exceeds the {limit:#x}-byte Tiny image "
            f"window (entry+{limit:#x}); refusing to load")
    return size

READ_RE = re.compile(r"^READ 0x([0-9a-fA-F]+) ([0-9]+) ([0-9a-fA-F]*)$")
TRANSPORT_MARKERS = ("timed out", "tty closed", "uart: send", "uart: receive",
                     "DESYNC", "unsupported target command",
                     "response overrun")


def md5(blob: bytes) -> str:
    return hashlib.md5(blob).hexdigest()


def profile_args(profile: str = "tiny", window: str | None = None) -> str:
    """Host CLI flags that select a profile/window (empty for Tiny)."""
    if profile not in ("tiny", "vast"):
        raise SetupError(f"unknown board profile {profile!r}")
    args = "" if profile == "tiny" else f"--profile={profile} "
    if window:
        args += f"--window={window} "
    return args


class SetupError(RuntimeError):
    pass


class DesyncError(RuntimeError):
    """Transport-level failure: the TSI link lost frame sync (ISS-548)."""


class RemoteTimeout(RuntimeError):
    """The guest did not finish within the per-case process budget.

    ``stdout``/``stderr`` are the bytes captured before the timeout killed the
    host process (or the remote ``timeout`` fired).  They are kept so a TIMEOUT
    still leaves the partial console / diagnostic on disk for the next
    investigation instead of throwing it away (m19-chipyard-035).
    """

    def __init__(self, message: str, stdout: bytes = b"",
                 stderr: bytes = b"") -> None:
        super().__init__(message)
        self.stdout = stdout or b""
        self.stderr = stderr or b""


class BoardLockTimeout(SetupError):
    """Another task held the shared board lock past our deadline."""


# ---------------------------------------------------------------------------
# Shared board lock
# ---------------------------------------------------------------------------
# One Genesys2 is shared by the board runners of several tasks.  Each runner
# must own the JTAG/UART (bitstream + TSI transactions) exclusively for its
# batch; otherwise a concurrent task can reprogram the FPGA between two cases
# and the next case silently reads the other task's bitstream (observed
# 2026-12-11 with m22-testcases-006).  The lock is a kernel `flock` on
# `<repo>/.dadao/board.lock`; `.dadao` is a symlink to the main worktree in
# every task worktree, so all tasks contend on the same inode.
#
# `_ProcessLock` is reentrant **inside one process** (RLock + depth): a runner
# can hold the batch lock and the per-operation lock nested without
# self-deadlocking.  A second process polls `LOCK_EX | LOCK_NB` until the
# configurable deadline (default 900 s) and then raises `BoardLockTimeout`.
DEFAULT_LOCK_TIMEOUT_S = 900.0
DEFAULT_LOCK_PATH = _REPO / ".dadao" / "board.lock"

_LOCKS: "dict[str, _ProcessLock]" = {}
_LOCKS_GUARD = threading.Lock()


class _ProcessLock:
    def __init__(self, path: str, timeout: float):
        self.path = path
        self.timeout = timeout
        self._rlock = threading.RLock()
        self._depth = 0
        self._fd: int | None = None

    def __enter__(self):
        if not self._rlock.acquire(timeout=self.timeout):
            raise BoardLockTimeout(
                f"board lock busy for {self.timeout:.0f}s: {self.path}")
        try:
            if self._depth == 0:
                try:
                    fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o664)
                except OSError as exc:
                    raise SetupError(
                        f"cannot open shared board lock {self.path}: {exc}") from exc
                deadline = time.monotonic() + self.timeout
                while True:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= deadline:
                            os.close(fd)
                            raise BoardLockTimeout(
                                f"board lock busy for {self.timeout:.0f}s: "
                                f"{self.path}")
                        time.sleep(0.05)
                self._fd = fd
            self._depth += 1
            return self
        except BaseException:
            self._rlock.release()
            raise

    def __exit__(self, exc_type, exc, tb):
        self._depth -= 1
        if self._depth == 0 and self._fd is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            finally:
                os.close(self._fd)
                self._fd = None
        self._rlock.release()
        return False


def _lock_for(path: str | os.PathLike, timeout: float) -> _ProcessLock:
    real = os.path.realpath(str(path))
    with _LOCKS_GUARD:
        lock = _LOCKS.get(real)
        if lock is None:
            lock = _ProcessLock(real, timeout)
            _LOCKS[real] = lock
        return lock


def board_lock(board):
    """Hold the board for a batch/session; fake boards in selftests pass through."""
    lock = getattr(board, "lock", None)
    return lock() if lock is not None else contextlib.nullcontext()


# ---------------------------------------------------------------------------
# Board access
# ---------------------------------------------------------------------------
class Board:
    def __init__(self, remote: str, directory: str, timeout: int = 240,
                 *, lock_timeout: float | None = None,
                 lock_path: str | os.PathLike | None = None):
        self.remote = remote
        self.dir = directory.rstrip("/")
        self.timeout = timeout
        # Shared physical-board lock (see `_ProcessLock`).  A task may point
        # both at another file/timeout for isolated bring-up, but the default
        # is the repo-wide `.dadao/board.lock`.
        if lock_timeout is None:
            lock_timeout = float(os.environ.get("DADAO_BOARD_LOCK_TIMEOUT",
                                                DEFAULT_LOCK_TIMEOUT_S))
        if lock_path is None:
            lock_path = os.environ.get("DADAO_BOARD_LOCK", str(DEFAULT_LOCK_PATH))
        self.lock_timeout = lock_timeout
        self.lock_path = os.path.realpath(str(lock_path))
        self._lock = _lock_for(self.lock_path, lock_timeout)
        # Multi-release session state (m19-chipyard-025): True once the current
        # bitstream has been programmed and the hart is sitting in power_wait.
        # Cleared by a timeout/desync so the next attempt re-programs.
        self.programmed = False
        self.last_settle_ms: float | None = None
        # `cd '~/x'` would not expand the tilde; keep $HOME unquoted.
        if self.dir == "~" or self.dir.startswith("~/"):
            self._cd = f'cd "$HOME"/{self.dir[2:]}' if self.dir != "~" else 'cd "$HOME"'
        else:
            self._cd = f"cd {shlex.quote(self.dir)}" if self.dir else ""

    def lock(self):
        """Reentrant shared-board lock (context manager)."""
        return self._lock

    def _ssh(self, cmd: str, timeout: int | None = None,
             cd: bool = True,
             timeout_exc=SetupError) -> subprocess.CompletedProcess:
        full = f"{self._cd} && {cmd}" if cd and self._cd else cmd
        try:
            # `stdin=DEVNULL`: ssh must never consume the caller's stdin (a
            # `while read case; do runner; done < list` loop would otherwise
            # lose all but the first case, m19-chipyard-025 B-phase).
            return subprocess.run(["ssh", self.remote, full],
                                  stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=timeout or self.timeout)
        except subprocess.TimeoutExpired as exc:
            out = getattr(exc, "stdout", None) or b""
            err = getattr(exc, "stderr", None) or b""
            if timeout_exc is RemoteTimeout:
                raise RemoteTimeout(f"ssh timed out: {cmd}: {exc}", out, err) from exc
            raise timeout_exc(f"ssh timed out: {cmd}: {exc}") from exc

    def run(self, cmd: str, timeout: int | None = None) -> subprocess.CompletedProcess:
        with self.lock():
            res = self._ssh(cmd, timeout)
            if res.returncode == 255:
                raise SetupError("ssh transport failed (rc=255): "
                                 + res.stderr.decode("utf-8", "replace")[-400:])
            return res

    def run_timed(self, cmd: str, seconds: int) -> subprocess.CompletedProcess:
        """Run under a remote `timeout` so a hung guest cannot outlive us.

        If ssh itself outlives the remote ``timeout`` budget (a guest that
        wedged the UART can keep the channel open), that is still a *guest*
        timeout -- the module docstring's "live link timeout" -- not a setup
        error that must abort the whole batch (m19-fpga-014 test-raise:
        ``timeout 120s`` fired but ssh hung, and the batch stopped at case
        37).  The caller then drains/probes and re-programs the next case.
        """
        with self.lock():
            return self._run_timed_locked(cmd, seconds)

    def _run_timed_locked(self, cmd: str, seconds: int) -> subprocess.CompletedProcess:
        res = self._ssh(f"timeout {seconds}s {cmd}", timeout=seconds + 30,
                        timeout_exc=RemoteTimeout)
        if res.returncode in (124, 137):
            # Keep whatever the host printed before `timeout` killed it: the
            # partial console (guest semihosting writes go straight to stdout)
            # and the host diagnostics are the only evidence of the hang.
            raise RemoteTimeout(f"guest did not finish within {seconds}s",
                                res.stdout, res.stderr)
        if res.returncode == 255:
            raise SetupError("ssh transport failed (rc=255): "
                             + res.stderr.decode("utf-8", "replace")[-400:])
        return res

    def make_dir(self) -> None:
        # `shlex.quote("~/x")` would stop the remote shell from expanding the
        # tilde; build the same `$HOME` form `_cd` uses.  Run **without** the
        # `cd` prefix: the directory does not exist yet, so `cd <dir> && ...`
        # would fail before mkdir could create it (m19-fpga-016).
        if self.dir == "~":
            cmd = 'mkdir -p "$HOME"'
        elif self.dir.startswith("~/"):
            cmd = f'mkdir -p "$HOME"/{shlex.quote(self.dir[2:])}'
        else:
            cmd = f"mkdir -p {shlex.quote(self.dir)}"
        res = self._ssh(cmd, cd=False)
        if res.returncode != 0:
            raise SetupError("cannot create board directory: "
                             + res.stderr.decode("utf-8", "replace")[-400:])

    def _remote_md5(self, name: str) -> str:
        res = self._ssh(f"md5sum {shlex.quote(name)} 2>/dev/null | cut -d' ' -f1")
        return res.stdout.decode().strip() if res.returncode == 0 else ""

    def stage(self, local, name: str, *, check_window: bool = False) -> None:
        """Upload only when the board copy differs (keeps the payload minimal).

        ``check_window`` applies the Tiny application image window to a *case
        payload*.  Host tools, bitstreams, TCL scripts and zero files are not
        application images and must not be measured against it.
        """
        if check_window:
            check_image_size(local)
        blob = local.read_bytes()
        if self._remote_md5(name) == md5(blob):
            return
        res = subprocess.run(["scp", "-q", str(local),
                              f"{self.remote}:{self.dir}/{name}"],
                             stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=self.timeout)
        if res.returncode != 0:
            raise SetupError(f"scp {local} failed: "
                             + res.stderr.decode("utf-8", "replace")[-400:])

    # -- board operations ---------------------------------------------------
    def reburn(self, vivado_lab: str, tcl: str, bit: str, tag: str) -> str:
        """Program the bitstream: this is the per-case reset (measured)."""
        log = f"program-{tag}.log"
        cmd = (f"{shlex.quote(vivado_lab)} -mode batch -nojournal -log {log} "
               f"-source {shlex.quote(tcl)} -tclargs {shlex.quote(bit)} "
               f">program-{tag}.stdout 2>&1; "
               f"grep -q 'PROGRAM OK' {log}")
        res = self.run(cmd, timeout=300)
        if res.returncode != 0:
            raise SetupError(f"bitstream programming failed (rc={res.returncode})")
        return log

    def settle(self, host: str, tty: str, baud: int, timeout_ms: int,
               settle_timeout_ms: int = 120000,
               settle_interval_ms: int = 20,
               profile: str = "tiny", window: str | None = None) -> float:
        """Probe the TSI link after a bitstream program; return elapsed ms.

        Replaces the old fixed sleep: the host polls one read (VERSION) until
        it succeeds and prints ``SETTLE <ms> <hex>``.  A failed probe is a
        transport failure (DESYNC); the caller may re-program.
        """
        res = self.run(
            f"{host} {profile_args(profile, window)}--transport=uart:{tty}:{baud} "
            f"--settle-probe=0x0@8 "
            f"--settle-timeout-ms={settle_timeout_ms} "
            f"--settle-interval-ms={settle_interval_ms} "
            f"--uart-timeout-ms={min(timeout_ms, 500)}",
            timeout=max(30, settle_timeout_ms // 1000 + 10))
        if res.returncode == 3:
            # The host polled until its deadline: the FPGA is not answering
            # yet.  This is a transport/settle failure, not a setup error.
            raise DesyncError("settle probe timed out")
        if res.returncode != 0:
            raise desync_from(res.stderr)
        for line in res.stdout.decode("utf-8", "replace").splitlines():
            if line.startswith("SETTLE "):
                parts = line.split()
                if len(parts) == 3 and int(parts[1]) >= 0:
                    self.last_settle_ms = float(parts[1])
                    return self.last_settle_ms
        raise DesyncError("settle probe returned no SETTLE line")

    def clear_tohost(self, host: str, tty: str, baud: int,
                     timeout_ms: int, profile: str = "tiny",
                     window: str | None = None) -> subprocess.CompletedProcess:
        return self.run(f"{host} {profile_args(profile, window)}"
                        f"--transport=uart:{tty}:{baud} "
                        f"--write=zero8.bin@0x110 --write=zero8.bin@0x118 "
                        f"--uart-timeout-ms={timeout_ms}")

    def drain_tty(self, tty: str, baud: int) -> None:
        """Drop stale reply bytes after a killed host so the next probe can sync."""
        with self.lock():
            self._ssh(f"stty -F {shlex.quote(tty)} raw -echo {baud} 2>/dev/null; "
                      f"timeout 0.5 cat {shlex.quote(tty)} >/dev/null 2>&1; true",
                      timeout=20)

    def probe_version(self, host: str, tty: str, baud: int, timeout_ms: int,
                      expect_zero: bool = True, profile: str = "tiny",
                      window: str | None = None) -> bytes:
        res = self.run(f"{host} {profile_args(profile, window)}"
                       f"--transport=uart:{tty}:{baud} "
                       f"--read=0x0@8 --uart-timeout-ms={timeout_ms}")
        if res.returncode != 0:
            raise desync_from(res.stderr)
        m = READ_RE.match(res.stdout.decode("utf-8", "replace").strip())
        if not m or int(m.group(2)) != 8:
            raise DesyncError("VERSION probe returned no READ line")
        data = bytes.fromhex(m.group(3))
        if expect_zero and data != b"\x00" * 8:
            raise DesyncError("VERSION probe after reset is not zero: " + data.hex())
        return data

    def load(self, host: str, tty: str, baud: int, image: str, timeout_ms: int,
             proc_timeout_s: int, rearm: bool = False,
             profile: str = "tiny", window: str | None = None,
             exit_after_release: bool = False, offset: int = 0x2000,
             wait_exit_off: int | None = None, wait_exit_ms: int = 0):
        extra = "--rearm " if rearm else ""
        exit_flag = "--exit-after-release " if exit_after_release else ""
        wait = (f"--wait-exit=0x{wait_exit_off:x}@{wait_exit_ms} "
                if wait_exit_off is not None else "")
        return self.run_timed(f"{host} {profile_args(profile, window)}"
                              f"--transport=uart:{tty}:{baud} "
                              f"{extra}{exit_flag}"
                              f"--load={shlex.quote(image)}@0x{offset:x} "
                              f"{wait}"
                              f"--uart-timeout-ms={timeout_ms}", proc_timeout_s)

    def read_sram_multi(self, host: str, tty: str, baud: int,
                        reads: "list[tuple[int, int]]", timeout_ms: int,
                        proc_timeout_s: int, profile: str = "tiny",
                        window: str | None = None) -> "dict[int, bytes]":
        """Read several SRAM regions in one host invocation.

        The host's ``--read`` is repeatable and prints one ``READ`` line per
        region; reading the signature and ``EXIT_BLOCK`` together keeps the
        per-case UART round trips down and makes both results come from the
        same live link.
        """
        spec = " ".join(f"--read=0x{off:x}@{length}" for off, length in reads)
        res = self.run_timed(f"{host} {profile_args(profile, window)}"
                             f"--transport=uart:{tty}:{baud} "
                             f"{spec} --uart-timeout-ms={timeout_ms}",
                             proc_timeout_s)
        if res.returncode != 0:
            raise desync_from(res.stderr)
        lines = [m for m in (READ_RE.match(line.strip())
                             for line in res.stdout.decode("utf-8", "replace").splitlines())
                 if m]
        if len(lines) != len(reads):
            raise DesyncError(
                f"{len(reads)} --read region(s) requested, {len(lines)} READ line(s)")
        out: dict[int, bytes] = {}
        for (off, length), m in zip(reads, lines):
            if int(m.group(2)) != length:
                raise DesyncError(f"--read=0x{off:x}@{length} returned "
                                  f"{m.group(2)} bytes")
            out[off] = bytes.fromhex(m.group(3))
        return out

    def read_sram(self, host: str, tty: str, baud: int, offset: int, length: int,
                  timeout_ms: int, proc_timeout_s: int,
                  profile: str = "tiny", window: str | None = None) -> bytes:
        return self.read_sram_multi(host, tty, baud, [(offset, length)],
                                    timeout_ms, proc_timeout_s,
                                    profile, window)[offset]


def desync_from(stderr: bytes) -> Exception:
    text = stderr.decode("utf-8", "replace")
    if any(marker in text for marker in TRANSPORT_MARKERS):
        return DesyncError(text.strip().splitlines()[-1] if text.strip() else "uart error")
    # A host-level error while addressing/loading is a setup problem, not a
    # guest result; never silently turn it into "case failed".
    return SetupError("dadao_tsi_host error: " + text.strip()[-400:])


# ---------------------------------------------------------------------------
# One case (protocol only; verdict is the caller's)
# ---------------------------------------------------------------------------
@dataclass
class CaseRun:
    # DONE      : the guest produced an exit code / console / optional signature
    # TIMEOUT   : the guest neither exited nor answered, but the link is alive
    # DESYNC    : transport failed on every attempt
    status: str
    attempts: int = 0
    program_log: str | None = None
    exit: int | None = None
    console: bytes = b""
    sig: bytes = b""
    reads: dict = field(default_factory=dict)  # offset -> bytes (incl. sig)
    stderr: bytes = b""
    desync_events: list[str] = field(default_factory=list)
    error: str = ""
    settle_ms: float | None = None  # measured after a bitstream program


def run_loaded_case(board, cfg, *, image: str, tag: str,
                    sig_read: tuple[int, int] | None = None,
                    extra_reads: "list[tuple[int, int]] | None" = None,
                    on_load=None) -> CaseRun:
    """One case under the shared board lock (whole rearm/load/read sequence)."""
    with board_lock(board):
        return _run_loaded_case(board, cfg, image=image, tag=tag,
                                sig_read=sig_read, extra_reads=extra_reads,
                                on_load=on_load)


def _run_loaded_case(board, cfg, *, image: str, tag: str,
                     sig_read: tuple[int, int] | None = None,
                     extra_reads: "list[tuple[int, int]] | None" = None,
                     on_load=None) -> CaseRun:
    """Run one payload through the shared per-case protocol.

    `image` is the payload **file name already staged in the board directory**.
    `sig_read=(offset, length)` asks for one separate `--read` after the load;
    `None` skips it.  `tag` names the per-attempt program log.  `on_load` is
    called with the completed `--load` process as soon as it returns, before
    the signature read, so callers can persist console/stderr on the exact
    attempt that produced them (including a later signature-read desync).

    Raises `SetupError` for anything that is not a guest/transport result
    (build/staging errors, a failed bitstream program, an ssh failure).
    """
    last_error = ""
    desync_events: list[str] = []
    program_log = None
    settle_ms = None
    all_reads = ([sig_read] if sig_read is not None else []) + list(extra_reads or [])

    def fetch_reads():
        if not all_reads:
            return b"", {}
        got = board.read_sram_multi(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                    all_reads, cfg["uart_timeout_ms"],
                                    cfg["proc_timeout_s"])
        sig = got[sig_read[0]] if sig_read is not None else b""
        return sig, got

    for attempt in range(1, cfg["max_reburn"] + 1):
        try:
            # One bitstream per session (m19-chipyard-025): program + settle
            # only when no live release is available; every following case
            # just revokes and re-releases the same bitstream.
            fresh = not getattr(board, "programmed", False)
            if fresh:
                try:
                    program_log = board.reburn(
                        cfg["vivado_lab"], cfg["program_tcl"],
                        cfg["bit_name"], f"{tag}-{attempt}")
                except SetupError as exc:
                    # A transient JTAG/program failure is not a guest result:
                    # retry the program up to the same max-reburn cap, then
                    # surface the setup error (user: 自动重烧 ≤3，全失败才停).
                    last_error = f"bitstream program failed: {exc}"
                    desync_events.append(f"attempt {attempt}: {last_error}")
                    setattr(board, "programmed", False)
                    if attempt < cfg["max_reburn"]:
                        continue
                    raise
                settle_ms = board.settle(
                    cfg["host_remote"], cfg["tty"], cfg["baud"],
                    cfg["uart_timeout_ms"],
                    cfg.get("settle_timeout_ms", 120000),
                    cfg.get("settle_interval_ms", 20))
                board.clear_tohost(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                   cfg["uart_timeout_ms"])
                board.probe_version(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                    cfg["uart_timeout_ms"])
            try:
                load = board.load(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                  image, cfg["load_timeout_ms"],
                                  cfg["proc_timeout_s"], rearm=not fresh)
            except RemoteTimeout as exc:
                # The guest neither exited nor answered semihosting.  A live
                # link (VERSION still readable) means a guest hang; a dead link
                # means the timeout wedged the frame.
                board.drain_tty(cfg["tty"], cfg["baud"])
                try:
                    board.probe_version(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                        cfg["uart_timeout_ms"], expect_zero=False)
                except DesyncError:
                    raise DesyncError(str(exc) + " (link probe failed after timeout)")
                # Live link after the timeout: hand the raw state back.  For an
                # inst case the signature may already be complete (all checks
                # ran, only the final dump/exit hung); read it if asked so the
                # caller can say "hang, signature matches" instead of guessing.
                sig, got_reads = b"", {}
                try:
                    sig, got_reads = fetch_reads()
                except (RemoteTimeout, DesyncError):
                    pass
                setattr(board, "programmed", False)
                err_text = str(exc)
                if exc.stderr:
                    err_text += " | stderr=" + exc.stderr.decode(
                        "utf-8", "replace")[-400:].strip()
                return CaseRun(status="TIMEOUT", attempts=attempt,
                               program_log=program_log, exit=None,
                               console=exc.stdout, sig=sig, reads=got_reads,
                               stderr=exc.stderr,
                               desync_events=desync_events,
                               error=err_text, settle_ms=settle_ms)
            console = load.stdout
            if on_load is not None:
                on_load(load)
            if load.returncode != 0:
                # A clean transport with a non-zero rc is a guest result and is
                # compared with the oracle; transport markers are a desync.
                err = desync_from(load.stderr)
                if isinstance(err, DesyncError):
                    raise err
                if "ERROR:" in load.stderr.decode("utf-8", "replace"):
                    raise err
            try:
                sig, got_reads = fetch_reads()
            except RemoteTimeout as exc:
                raise DesyncError(f"result read timed out: {exc}")
            setattr(board, "programmed", True)
            return CaseRun(status="DONE", attempts=attempt,
                           program_log=program_log, exit=load.returncode,
                           console=console, sig=sig, reads=got_reads,
                           desync_events=desync_events, settle_ms=settle_ms)
        except DesyncError as exc:
            last_error = str(exc)
            setattr(board, "programmed", False)
            desync_events.append(f"attempt {attempt}: {last_error}")
            if attempt < cfg["max_reburn"]:
                continue
            return CaseRun(status="DESYNC", attempts=attempt,
                           program_log=program_log, desync_events=desync_events,
                           error=last_error, settle_ms=settle_ms)
    raise SetupError(f"{image}: no result after {cfg['max_reburn']} attempts")
