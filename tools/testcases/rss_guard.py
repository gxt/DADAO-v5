"""rss_guard.py — host-side RSS ceiling for ``qemu-system-dadao`` (m20-infra-039).

Why: on 2026-12-05 one ``qemu-system-dadao`` process grew its anon-rss from
29 GiB to **114.7 GiB** and the host oom-killer killed the machine (lazy guest
RAM is not supposed to grow; an abnormal guest path can make it grow without
bound).  The runners only had a wall-clock deadline and a dump byte cap, so a
runaway qemu could eat the host memory before anything stopped it.

One mechanism, shared by every host-side qemu launcher (the same DRY rule
``runlimit`` follows):

  * ``DADAO_QEMU_RSS_LIMIT_MB`` — the ceiling in MiB, default **16384** (16 GiB;
    measured normal peaks are ~85 MB, so this is ~190x headroom).  A
    non-integer value **fails loudly**; ``0`` or a negative value **disables**
    the guard and returns ``None`` (the caller records "guard disabled").
  * ``matches_qemu(cmd)`` — only a command whose ``argv[0]`` basename is
    ``qemu-system-dadao`` (equal or prefixed) is guarded; gem5, another qemu,
    or any other command is never touched.
  * ``read_rss_kb(pid)`` — ``VmRSS`` from ``/proc/<pid>/status`` in kB, or
    ``None`` when the process is gone (not a Linux host, already exited).
  * ``capture_smaps(pid, out_path)`` — ``smaps_rollup`` in full plus the
    ``VmPeak``/``VmSize``/``VmRSS``/``RssAnon``/``RssFile``/``RssShmem`` lines
    of ``status``, written to *out_path*.  It **must run before the kill**: a
    dead process has no ``/proc`` entry left, so the evidence would be lost.

The guard is polled from the launcher's existing wait loop (a ``/proc`` status
read every 50 ms costs a few microseconds); it never scans for processes by
name -- only the pid the launcher itself started is ever inspected.

Usage::

    from tools.testcases import rss_guard
    limit = rss_guard.limit_mb()          # None => disabled
    if limit and rss_guard.matches_qemu(cmd):
        rss = rss_guard.read_rss_kb(proc.pid)
        if rss is not None and rss > limit * 1024:
            rss_guard.capture_smaps(proc.pid, out)   # first: still readable
            kill_group(proc)                          # then kill
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

QEMU_NAME = "qemu-system-dadao"
LIMIT_ENV = "DADAO_QEMU_RSS_LIMIT_MB"
DEFAULT_LIMIT_MB = 16384
STATUS_FIELDS = ("VmPeak", "VmSize", "VmRSS", "RssAnon", "RssFile", "RssShmem")


class RssGuardError(RuntimeError):
    """``DADAO_QEMU_RSS_LIMIT_MB`` is not an integer (explicit failure)."""


def limit_mb(default: int = DEFAULT_LIMIT_MB) -> int | None:
    """The RSS ceiling in MiB; ``None`` means the guard is disabled.

    Unset/blank => *default* (16384).  ``0``/negative => ``None`` (disabled,
    the caller records it).  A non-integer => :class:`RssGuardError`.
    """
    raw = os.environ.get(LIMIT_ENV, "")
    if not raw.strip():
        return int(default)
    try:
        value = int(raw.strip(), 0)
    except ValueError:
        raise RssGuardError(f"{LIMIT_ENV}={raw!r} is not an integer") from None
    return value if value > 0 else None


def matches_qemu(cmd) -> bool:
    """Only ``qemu-system-dadao`` (argv[0] basename, equal or prefixed)."""
    if not cmd:
        return False
    base = os.path.basename(str(cmd[0]))
    return base == QEMU_NAME or base.startswith(QEMU_NAME)


def console_stdin(cmd):
    """``stdin`` for a launched guest console (m20-qemu-010 defence in depth).

    A qemu with ``-chardev stdio`` that gets ``/dev/null`` sees EOF on its
    read side; an idle guest shell then sat in a read path that (before the
    dadao ``.cpu_exec_halt`` fix) grew host memory without bound.  A pipe kept
    open by the launcher gives it a blocking input instead.  Every other
    command keeps ``DEVNULL`` (``/dev/null`` is the expected EOF for them).
    """
    return subprocess.PIPE if matches_qemu(cmd) else subprocess.DEVNULL


def _read(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as stream:
            return stream.read()
    except OSError:
        return None


def read_rss_kb(pid: int) -> int | None:
    """``VmRSS`` of *pid* in kB; ``None`` when it cannot be read."""
    try:
        with open(f"/proc/{int(pid)}/status", "r", encoding="utf-8",
                  errors="replace") as stream:
            for line in stream:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except (OSError, ValueError):
        return None
    return None


def capture_smaps(pid: int, out_path) -> Path:
    """Write the RSS evidence for *pid* to *out_path* (call **before** killing).

    ``smaps_rollup`` is copied whole; ``status`` is reduced to the six
    accounting fields.  A process that is already gone still gets a file that
    says so (the failure is visible, never silent).
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    smaps = _read(f"/proc/{int(pid)}/smaps_rollup")
    status = _read(f"/proc/{int(pid)}/status")
    lines = [f"# qemu rss-limit snapshot pid={int(pid)} "
             f"at={time.strftime('%Y-%m-%dT%H:%M:%S')}"]
    if smaps is None:
        lines.append(f"## smaps_rollup: could not read /proc/{int(pid)}/smaps_rollup")
    else:
        lines.append("## smaps_rollup")
        lines.append(smaps.rstrip("\n"))
    lines.append("## status summary")
    if status is None:
        lines.append(f"(could not read /proc/{int(pid)}/status: process gone?)")
    else:
        lines.extend(line for line in status.splitlines()
                     if line.split(":", 1)[0] in STATUS_FIELDS)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def _self_test() -> int:
    """Static checks: env parsing, the qemu matcher, a live smaps capture."""
    bad = 0

    def verdict(name: str, ok: bool, detail: str) -> None:
        nonlocal bad
        bad += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    saved = os.environ.pop(LIMIT_ENV, None)
    try:
        verdict("default limit", limit_mb() == DEFAULT_LIMIT_MB,
                f"limit_mb()={limit_mb()}")
        os.environ[LIMIT_ENV] = "64"
        verdict("override", limit_mb() == 64, f"limit_mb()={limit_mb()}")
        os.environ[LIMIT_ENV] = "0"
        verdict("zero disables", limit_mb() is None, f"limit_mb()={limit_mb()}")
        os.environ[LIMIT_ENV] = "-5"
        verdict("negative disables", limit_mb() is None, f"limit_mb()={limit_mb()}")
        os.environ[LIMIT_ENV] = "sixty"
        try:
            limit_mb()
            ok = False
        except RssGuardError:
            ok = True
        verdict("non-integer fails loudly", ok, "RssGuardError raised")
    finally:
        os.environ.pop(LIMIT_ENV, None)
        if saved is not None:
            os.environ[LIMIT_ENV] = saved

    cases = [(["qemu-system-dadao", "-M", "kaiwu-vast"], True),
             (["/opt/bin/qemu-system-dadao"], True),
             (["qemu-system-dadao-debug"], True),
             (["gem5.opt", "config.py"], False),
             (["qemu-system-riscv64"], False),
             (["bash", "-c", "true"], False),
             ([], False)]
    for cmd, want in cases:
        got = matches_qemu(cmd)
        verdict(f"matches_qemu({cmd[:1]})", got == want, f"got={got} want={want}")

    rss = read_rss_kb(os.getpid())
    verdict("read_rss_kb(self)", isinstance(rss, int) and rss > 0, f"rss={rss} kB")

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        path = capture_smaps(os.getpid(), Path(tmp) / "self.smaps.txt")
        text = path.read_text(encoding="utf-8")
        verdict("capture_smaps writes smaps_rollup + VmRSS",
                "## smaps_rollup" in text and "VmRSS:" in text,
                f"{path} ({len(text)} B)")
    print(f"rss-guard: --self-test {'PASS' if bad == 0 else 'FAIL'} "
          f"({bad} unexpected outcome(s))")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(_self_test())
