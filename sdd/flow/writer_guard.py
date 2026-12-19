#!/usr/bin/env python3
"""Shared build-tree / install-root writer registry + fail-closed read guard.

Why (``ISS-373``, P1): several tasks share ``.work/build/**``, ``.work/source/**``
and the install root (``.dadao/**``, ``userland/.manifests.toml 的 [install_dirs]``).
Task worktrees symlink ``.work``/``.dadao`` into the main worktree, so a build
started by one session *replaces binaries another session is reading*:

* rebuilt ``gem5.opt`` while three review batches were reading
  it => 0-byte / half-written / silently replaced binaries => **false FAIL**
  (blamed on the code until the environment was found);
* the mirror image is **false PASS**: a batch that read the *old* binary proves
  nothing about the current source.

gate.lock (sdd/process/Process-07) only serializes make targets inside one
worktree and says nothing to a *reader*: a review runs
``python3 tdd/ee-tiny/run_inst_tiny.py`` directly, takes no lock, and
cannot tell that ``gem5.opt`` is being rewritten.

Two mechanisms, both mechanical:

1. **Writer registry** (``.dadao/writers/<component>.json``, one JSON record per
   active writer; collisions get ``<component>.<pid>.json`` so a second writer
   never clobbers a live record): every guarded build target is wrapped by
   ``writer_guard.py run``, which writes
   ``{schema, component, target, pid, pid_start, host, started, duration,
   expires, git_head, cwd, cmd}`` before the build starts and deletes the file
   after it ends (``finally`` + ``SIGTERM/SIGINT/SIGHUP`` handlers); wrapped
   runs also record ``child_pid``/``child_pid_start`` so a hard-killed wrapper
   leaves a detectable orphan.
   Nested writers (same make tree) pass through: the recorded holder's pid is an
   *ancestor* of this process, so it is the same write in progress.
2. **Read guard** (``ReadGuard`` / ``start_guard``/``finish_guard``): a batch or
   evidence entry (a) refuses to start when a component it is about to read has
   a **live foreign writer** -- rc 75, unless ``--allow-concurrent``
   (``DADAO_ALLOW_CONCURRENT=1``) is given explicitly, which is logged to
   ``<state>/overrides.log``; (b) hashes every binary it uses **at start and at
   end**; any difference => FAIL ("binary was replaced while the batch ran").

Stale records (writer killed with SIGKILL, host rebooted, record garbled) are
detected mechanically -- never by memory:

* ``pid`` no longer exists (``kill(pid, 0)`` => ESRCH) => stale, unless the
  recorded wrapped child (``child_pid`` + matching ``child_pid_start``) is
  still alive => live (orphaned child still writing, fail closed);
* ``pid`` alive but ``/proc/<pid>/stat`` start-time differs from the recorded
  ``pid_start`` => pid reuse => stale;
* record host != this host, or ``/proc`` unavailable => pid cannot be checked,
  so the record is stale only once ``expires`` (``started + duration``) passed;
* unparseable JSON => **treated as active** when reading (fail closed) and
  removable by ``clean``.

An ``expires`` that passed while the pid is still alive is *not* stale (a long
build is not a dead build): it stays live (fail closed for readers) and is
reported as ``overdue``.

Known boundary: the reader guards protect the wired entries only
(``check-writer-guards`` asserts each one still calls the guard); per-task
one-off probes (``tdd/tools/arch/min_rom_probe_*.py``) are not wired and
still rely on their task book's md5 assertions.

The registry path can be overridden for self-tests / diagnosis
(``--state-dir`` or ``DADAO_WRITER_STATE_DIR``).  That hook can bypass the
guard, so whenever it resolves to a non-default path the process prints
``WARNING: writer-state-dir overridden via …; the writer registry (and therefore
the read guard) may be bypassed`` to stderr and appends the same fact to
``<state>/state-dir-override.log`` (never silent).  An explicit path equal to
the default ``<sdk>/writers`` is not an override and stays quiet.

CLI::

    writer_guard.py run --component C [--component C ...] --target T
                        [--duration S] [--state-dir D] -- CMD...
    writer_guard.py begin --component C --target T [--duration S] [--state-dir D]
    writer_guard.py end   --component C [--state-dir D]
    writer_guard.py status [--json] [--state-dir D]
    writer_guard.py clean [--component C] [--state-dir D]
    writer_guard.py check --component C [--allow-concurrent] [--state-dir D]
    writer_guard.py read-run --component C --binary PATH [--binary PATH ...]
                        [--allow-concurrent] [--state-dir D] -- CMD...
    writer_guard.py [--refresh-digests] <mode> ...
    writer_guard.py --self-test [--keep]

Content digests (``md5_of``/``snapshot``) are **cached**: the
key is ``(realpath, size, mtime_ns, inode)``, so any change to the file's
identity or metadata forces a recompute; an unchanged file is hashed once and
served from ``<writer-state>/digests/cache.json`` afterwards (in-process memory
+ cross-process).  The semantics are unchanged -- the guard still judges the
*current* content, the cache only avoids re-reading an unchanged multi-GiB
toolchain binary per item -- the read-guard start/finish comparison still
re-stats and re-hashes whenever the key moved.  A missing/corrupt cache is
fail-open (recompute + log, never crash).  Writers of the cache hold a
``flock`` and publish through an atomic ``os.replace``.  ``--refresh-digests``
(env ``DADAO_REFRESH_DIGESTS=1``) forces a full recompute, for the first run
after a toolchain changed out-of-band.

Exit codes: ``check``/``read-run`` refuse with 75 (``EX_TEMPFAIL``, same code as
``gate_lock.py`` busy) when a live writer exists; the read guard fails with 1
when a snapshot differs; unusable state dir => 69 (never silently skipped).
"""
from __future__ import annotations

import argparse
import errno
import fcntl
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

EXIT_BUSY = 75          # a live writer holds the component (EX_TEMPFAIL)
EXIT_UNAVAILABLE = 69   # state dir unusable (EX_UNAVAILABLE)
SIGNAL_GRACE = 2.0      # bounded wait for the child tree after TERM/INT/HUP
EXIT_MISMATCH = 1       # binary changed between start and finish
SCHEMA = "dadao-writer/1"
ENV_STATE_DIR = "DADAO_WRITER_STATE_DIR"
ENV_ALLOW_CONCURRENT = "DADAO_ALLOW_CONCURRENT"
ENV_REFRESH_DIGESTS = "DADAO_REFRESH_DIGESTS"
DEFAULT_DURATION = 4 * 3600
DIGEST_SCHEMA = "dadao-digest-cache/1"
PROC_AVAILABLE = Path("/proc/self/stat").is_file()

# Components and the trees each one owns (repo-relative).  Longest prefix wins,
# so the QEMU binaries inside the shared install-root ``bin/`` map to ``qemu``
# while the rest of that ``bin/`` maps to ``llvm``.
COMPONENTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "llvm": ("LLVM build tree + install-root LLVM tools",
             (".work/build/llvm",
              ".dadao/cross-toolchain/bin",
              ".dadao/host-tools/bin")),
    "qemu": ("QEMU build tree + install-root qemu binaries",
             (".work/build/qemu",
              ".dadao/cross-toolchain/bin/qemu-system-dadao",
              ".dadao/cross-toolchain/bin/qemu-dadao")),
    "gem5": ("gem5 source/build tree (gem5.opt)",
             (".work/source/gem5", ".work/build/gem5")),
    "chipyard": ("chipyard source/build tree (Verilator harness)",
                 (".work/source/chipyard",)),
    "bootrom": ("SEE bootrom images under the artifacts root",
                (".dadao/tests/bootrom",)),
    "sysroot": ("target sysroots + the musl/picolibc build trees they are built from",
                (".dadao/dadao-linux-musl", ".dadao/dadao-unknown-elf",
                 ".work/source/musl", ".work/source/picolibc")),
    # The tree itself is fixed here; the `run` path narrows the component to the
    # *actual* build root before registering (private `DADAO_LINUX_BUILD` root =>
    # component_of is None => nothing registered).
    "linux": ("Linux kernel build tree",
              (".work/build/linux",)),
    # the busybox build is in-tree (kbuild), so the source tree
    # itself is written as well as the product root.
    "busybox": ("busybox source/build tree (static musl busybox)",
                (".work/source/busybox", ".work/build/busybox")),
}


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _say(message: str) -> None:
    print(f"writer-guard: {message}", file=sys.stderr, flush=True)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    except ValueError:
        return None


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError as exc:
        return exc.errno == errno.EPERM
    return True


def _pid_start(pid: int) -> int | None:
    """The process start time (``/proc/<pid>/stat`` field 22), or None.

    Used to tell "the recorded pid is still the same process" from "the pid was
    recycled after a crash/reboot".
    """
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8",
                                                   errors="replace")
    except OSError:
        return None
    try:
        fields = stat.rsplit(")", 1)[1].split()
        return int(fields[19])          # starttime is field 22 overall
    except (IndexError, ValueError):
        return None


def _ancestors() -> list[int]:
    out: list[int] = []
    pid = os.getpid()
    for _ in range(64):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8",
                                                       errors="replace")
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            return out
        if ppid <= 1:
            return out
        out.append(ppid)
        pid = ppid
    return out


def _default_state_dir() -> Path:
    try:
        sys.path.insert(0, str(_REPO / "sdd" / "flow"))
        import paths  # noqa: WPS433 (local import keeps --help independent)

        return (paths.sdk_dir() / "writers").resolve()
    except (Exception, SystemExit):  # manifest missing/corrupt
        return (_REPO / ".dadao" / "writers").resolve()


def state_dir_source(override: str | os.PathLike | None = None) -> tuple[Path, str]:
    """Resolve the writer state dir and report where it came from.

    The override is a *test/diagnostic* hook only: pointing the registry
    somewhere else silently weakens the read guard, so every user of it warns
    (``_warn_state_override``).  A path equal to the SDK default is reported as
    ``sdk default`` so callers passing the default explicitly stay quiet.
    """
    default = _default_state_dir()
    if override:
        path = Path(override).resolve()
        return path, ("sdk default" if path == default else "--state-dir")
    env = os.environ.get(ENV_STATE_DIR, "")
    if env:
        path = Path(env).resolve()
        return path, ("sdk default" if path == default else f"env {ENV_STATE_DIR}")
    return default, "sdk default"


_WARNED_OVERRIDE = False


def _warn_state_override(path: Path, source: str) -> None:
    """Loud, once-per-process warning when the registry path is overridden."""
    global _WARNED_OVERRIDE
    if _WARNED_OVERRIDE:
        return
    _WARNED_OVERRIDE = True
    _say(f"WARNING: writer-state-dir overridden via {source} -> {path}; the "
         f"writer registry (and therefore the read guard) may be bypassed — "
         f"test/diagnostic hook only (ISS-373)")
    try:
        path.mkdir(parents=True, exist_ok=True)
        with open(path / "state-dir-override.log", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": _fmt(_utc_now()), "pid": os.getpid(),
                                 "source": source, "state_dir": str(path),
                                 "argv": sys.argv, "cwd": os.getcwd()},
                                sort_keys=True) + "\n")
    except OSError:
        pass                     # already warned; unwritable is reported elsewhere


def state_dir(override: str | os.PathLike | None = None) -> Path:
    """Writer state directory: ``--state-dir`` > env > ``<sdk>/writers``."""
    path, source = state_dir_source(override)
    if source != "sdk default":
        _warn_state_override(path, source)
    return path


def _real(path: str | os.PathLike) -> str:
    return os.path.realpath(os.path.abspath(os.fspath(path)))


def component_of(path: str | os.PathLike) -> str | None:
    """Which component owns ``path`` (longest matching root), or None."""
    target = _real(path)
    best: tuple[int, str] | None = None
    for name, (_desc, roots) in COMPONENTS.items():
        for root in roots:
            real_root = _real(_REPO / root)
            if target == real_root or target.startswith(real_root + os.sep):
                if best is None or len(real_root) > best[0]:
                    best = (len(real_root), name)
    return best[1] if best else None


def derive_components(paths: list[str]) -> list[str]:
    """Components behind the binaries a reader is about to use (sorted)."""
    found = {component_of(p) for p in paths}
    return sorted(c for c in found if c)


def _hash_file(path: str) -> str:
    """Stream one file and return ``md5:<hex>`` / ``missing`` / ``unreadable``."""
    try:
        with open(path, "rb") as fh:
            digest = hashlib.md5()
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
        return "md5:" + digest.hexdigest()
    except FileNotFoundError:
        return "missing"
    except OSError as exc:
        return "unreadable:%s" % (exc.errno,)


# ---------------------------------------------------------------------------
# content-digest cache
#
# Every item of a batch hashes the same multi-GiB toolchain binaries twice
# (read-guard start + finish); with ~20 concurrent items that is the bulk of
# the batch CPU (12 GiB toolchain => ~1092 s/batch).  The guard's *semantics*
# stay "the current content": the key carries every cheap identity field of the
# file, so a replaced/rebuilt binary (new size/mtime/inode) always misses and
# is re-read.  Only an unchanged file is served from the cache.
# ---------------------------------------------------------------------------

_DIGEST_MEM: dict[tuple[str, int, int, int], str] = {}
_DIGEST_DIR: Path | None = None
_DIGEST_NOTES: set[str] = set()
_FORCE_REFRESH_DIGESTS = False


def digest_cache_dir() -> Path:
    """``<writer-state>/digests`` -- never ``<state>/*.json``.

    ``_record_paths`` globs ``<state>/*.json``: a cache file sitting directly
    there would be read as a garbled *writer record* and (fail closed) block
    every reader.  A subdirectory keeps the two namespaces apart, and it lives
    under ``.dadao/writers/`` as the task requires.
    """
    global _DIGEST_DIR
    if _DIGEST_DIR is None:
        _DIGEST_DIR = state_dir() / "digests"
    return _DIGEST_DIR


def _reset_digest_state(cache_dir: Path | None = None) -> None:
    """Drop in-process cache state and re-resolve the cache dir (self-test)."""
    global _DIGEST_DIR
    _DIGEST_MEM.clear()
    _DIGEST_NOTES.clear()
    _DIGEST_DIR = cache_dir


def _digest_refresh_requested() -> bool:
    if _FORCE_REFRESH_DIGESTS:
        return True
    raw = os.environ.get(ENV_REFRESH_DIGESTS, "").strip().lower()
    return raw not in ("", "0", "false", "no")


def _digest_note(kind: str, message: str) -> None:
    """One log line per process for a cache problem; fail-open, never raise."""
    if kind in _DIGEST_NOTES:
        return
    _DIGEST_NOTES.add(kind)
    _say(f"digest-cache: {message} (recomputing; fail-open)")


def _load_digest_cache(cache: Path) -> dict[str, dict]:
    """Parsed ``entries`` map; missing/corrupt => empty map + one log line."""
    try:
        raw = cache.read_text(encoding="utf-8")
    except FileNotFoundError:
        _digest_note("missing", f"{cache} not found")
        return {}
    except OSError as exc:
        _digest_note("unreadable", f"cannot read {cache}: {exc}")
        return {}
    try:
        data = json.loads(raw)
    except ValueError as exc:
        _digest_note("corrupt", f"cannot parse {cache}: {exc}")
        return {}
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, dict):
        _digest_note("corrupt", f"{cache} has no 'entries' object")
        return {}
    return {k: v for k, v in entries.items() if isinstance(v, dict)}


def _cache_hit(entries: dict[str, dict],
               key: tuple[str, int, int, int]) -> str | None:
    """Digest from the cache only when *every* key field still matches."""
    path, size, mtime_ns, inode = key
    entry = entries.get(path)
    if not isinstance(entry, dict):
        return None
    if (entry.get("size") != size or entry.get("mtime_ns") != mtime_ns
            or entry.get("inode") != inode):
        return None
    digest = entry.get("digest")
    if isinstance(digest, str) and len(digest) == 36 and digest.startswith("md5:"):
        return digest
    return None


def _write_digest_cache(cache: Path, entries: dict[str, dict]) -> None:
    """Atomic publish: temp file in the same dir, then ``os.replace``."""
    tmp = cache.with_name(f".{cache.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    payload = {"schema": DIGEST_SCHEMA, "entries": entries}
    try:
        tmp.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                       encoding="utf-8")
        os.replace(tmp, cache)
    except OSError as exc:
        _digest_note("unwritable", f"cannot write {cache}: {exc}")
        try:
            tmp.unlink()
        except OSError:
            pass


def _prune_digest_entries(entries: dict[str, dict]) -> None:
    """Drop entries whose file no longer exists (cheap stat, bounded map)."""
    for cached_path in list(entries):
        try:
            os.stat(cached_path)
        except OSError:
            entries.pop(cached_path, None)


def _compute_and_store(key: tuple[str, int, int, int], refresh: bool) -> str:
    """Hash one file under the cross-process cache lock, then publish it.

    A single lock (not per path) also prevents lost updates from concurrent
    read-modify-write of the JSON map, and makes the 20 concurrent items of a
    batch hash a binary *once*: the others wait, then hit the fresh entry.
    """
    real = key[0]
    cache_dir = digest_cache_dir()
    cache = cache_dir / "cache.json"
    lock_path = cache_dir / "cache.lock"
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        lock_fh = open(lock_path, "a+", encoding="utf-8")
    except OSError as exc:
        _digest_note("unwritable", f"cannot open {lock_path}: {exc}")
        return _hash_file(real)          # fail-open: recompute, skip the cache
    with lock_fh:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        try:
            entries = _load_digest_cache(cache)
            if not refresh:
                hit = _cache_hit(entries, key)
                if hit is not None:
                    return hit
            try:
                before = os.stat(real)
            except FileNotFoundError:
                return "missing"
            except OSError as exc:
                return "unreadable:%s" % (exc.errno,)
            digest = _hash_file(real)
            if digest.startswith("md5:"):
                try:
                    after = os.stat(real)
                except OSError:
                    after = None
                # Cache only a stable read: a file being rewritten while we hash
                # (size/mtime/inode moved) must not poison the entry.
                if after is not None and (
                        (after.st_size, after.st_mtime_ns, after.st_ino)
                        == (before.st_size, before.st_mtime_ns, before.st_ino)):
                    entries[real] = {
                        "size": after.st_size,
                        "mtime_ns": after.st_mtime_ns,
                        "inode": after.st_ino,
                        "digest": digest,
                        "computed_at": _fmt(_utc_now()),
                    }
                    _prune_digest_entries(entries)
                    _write_digest_cache(cache, entries)
            return digest
        finally:
            fcntl.flock(lock_fh, fcntl.LOCK_UN)


def md5_of(path: str | os.PathLike) -> str:
    """``md5:<hex>`` / ``missing`` / ``unreadable:<errno>`` (never raises).

    Cached on ``(realpath, size, mtime_ns, inode)``: identical
    file => same digest without re-reading it; any key field moved => recompute
    from the file.  ``--refresh-digests`` / ``DADAO_REFRESH_DIGESTS=1`` skips
    the cache reads and rewrites every entry.
    """
    real = _real(path)
    try:
        st = os.stat(real)
    except FileNotFoundError:
        return "missing"
    except OSError as exc:
        return "unreadable:%s" % (exc.errno,)
    key = (real, st.st_size, st.st_mtime_ns, st.st_ino)
    refresh = _digest_refresh_requested()
    if not refresh:
        hit = _DIGEST_MEM.get(key)
        if hit is not None:
            return hit
        hit = _cache_hit(_load_digest_cache(digest_cache_dir() / "cache.json"),
                         key)
        if hit is not None:
            _DIGEST_MEM[key] = hit
            return hit
    digest = _compute_and_store(key, refresh)
    if digest.startswith("md5:"):
        _DIGEST_MEM[key] = digest
    return digest


def snapshot(paths: list[str]) -> dict[str, str]:
    """Map path -> content fingerprint (the start/finish comparison unit)."""
    return {p: md5_of(p) for p in paths}


def snapshot_diff(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Human-readable differences (empty = identical)."""
    out = []
    for path in sorted(set(before) | set(after)):
        old = before.get(path, "<absent-at-start>")
        new = after.get(path, "<absent-at-finish>")
        if old != new:
            out.append(f"{path}: {old} -> {new}")
    return out


# ---------------------------------------------------------------------------
# writer registry
# ---------------------------------------------------------------------------

def _record_paths(state: Path) -> list[Path]:
    try:
        return sorted(p for p in state.glob("*.json") if p.is_file())
    except OSError:
        return []


def read_record(path: Path) -> dict | None:
    """Parsed record, or None when unparseable/missing."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _orphan_child(record: dict) -> int | None:
    """The recorded wrapped child pid if it is still alive (not recycled)."""
    child = record.get("child_pid")
    if not isinstance(child, int) or not _pid_alive(child):
        return None
    recorded_start = record.get("child_pid_start")
    if PROC_AVAILABLE and isinstance(recorded_start, int):
        actual = _pid_start(child)
        if actual is None or actual != recorded_start:
            return None
    return child


def evaluate(record: dict | None, path: Path, now: datetime | None = None) -> dict:
    """Mechanical status of one record: ``live`` / ``stale`` / ``unknown``."""
    now = now or _utc_now()
    if record is None:
        return {"state": "unknown", "reason": "record unreadable/garbled",
                "record": {}, "path": path}
    pid = record.get("pid")
    expires = _parse(record.get("expires")) or _parse(record.get("started"))
    host = record.get("host")
    this_host = socket.gethostname()
    if not isinstance(pid, int):
        return {"state": "unknown", "reason": "record has no integer pid",
                "record": record, "path": path}
    if host and host != this_host:
        if expires and now > expires:
            return {"state": "stale",
                    "reason": f"record from host {host!r} expired {_fmt(expires)}",
                    "record": record, "path": path}
        return {"state": "live",
                "reason": f"record from host {host!r} (pid not checkable here)",
                "record": record, "path": path}
    if not _pid_alive(pid):
        orphan = _orphan_child(record)
        if orphan is not None:
            return {"state": "live",
                    "reason": f"writer pid {pid} is gone; orphaned child pid {orphan} "
                              f"is still running",
                    "record": record, "path": path}
        return {"state": "stale", "reason": f"pid {pid} is gone",
                "record": record, "path": path}
    recorded_start = record.get("pid_start")
    actual_start = _pid_start(pid) if PROC_AVAILABLE else None
    if isinstance(recorded_start, int) and actual_start is not None \
            and recorded_start != actual_start:
        return {"state": "stale",
                "reason": f"pid {pid} was recycled (start-time {actual_start} != "
                          f"{recorded_start})",
                "record": record, "path": path}
    if actual_start is None and expires and now > expires:
        return {"state": "stale",
                "reason": f"pid {pid} unverifiable and record expired {_fmt(expires)}",
                "record": record, "path": path}
    overdue = bool(expires and now > expires)
    return {"state": "live",
            "reason": "writer is running" + (
                f" (overdue: declared duration ended {_fmt(expires)})"
                if overdue else ""),
            "record": record, "path": path}


def describe(status_entry: dict) -> str:
    rec = status_entry.get("record") or {}
    parts = []
    if rec.get("component"):
        parts.append(f"component={rec['component']}")
    if rec.get("target"):
        parts.append(f"target={rec['target']}")
    if rec.get("pid") is not None:
        parts.append(f"pid={rec['pid']}")
    if rec.get("started"):
        parts.append(f"since {rec['started']}")
    if rec.get("host"):
        parts.append(f"host={rec['host']}")
    if rec.get("git_head"):
        parts.append(f"git={rec['git_head']}")
    return ", ".join(parts) if parts else "record fields unknown"


def all_status(state: Path, components: list[str] | None = None) -> list[dict]:
    wanted = set(components or [])
    out = []
    for path in _record_paths(state):
        record = read_record(path)
        comp = (record or {}).get("component")
        # A garbled record has no component: it cannot be attributed, so it is
        # kept for every query (fail closed) instead of being filtered away.
        if wanted and comp is not None and comp not in wanted:
            continue
        out.append(evaluate(record, path))
    return out


def live_records(state: Path, components: list[str] | None = None,
                 exclude_ancestors: bool = False) -> list[dict]:
    """Live (non-stale) records for ``components``.

    ``exclude_ancestors`` drops writers this process descends from (same make
    tree: the write already happened or is this pipeline's own prerequisite).
    Unreadable records count as live (fail closed).
    """
    ancestors = set(_ancestors()) if exclude_ancestors else set()
    out = []
    for entry in all_status(state, components):
        if entry["state"] == "stale":
            continue
        pid = (entry["record"] or {}).get("pid")
        if exclude_ancestors and isinstance(pid, int) and pid in ancestors:
            continue
        out.append(entry)
    return out


def purge_stale(state: Path, components: list[str] | None = None) -> list[str]:
    """Remove stale records; returns the removed file names (never live ones)."""
    removed = []
    for entry in all_status(state, components):
        if entry["state"] != "stale":
            continue
        try:
            entry["path"].unlink()
            removed.append(entry["path"].name)
        except OSError:
            pass
    return removed


def _git_head() -> str:
    try:
        out = subprocess.run(["git", "-C", str(_REPO), "rev-parse", "--short",
                              "HEAD"], capture_output=True, text=True,
                             timeout=10)
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def _write_record(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    os.replace(tmp, path)


def begin(state: Path, components: list[str], target: str,
          duration: float = DEFAULT_DURATION,
          cmd: list[str] | None = None) -> list[Path]:
    """Register this process as writer of ``components``; returns record paths.

    Nested writers (a recorded holder is an ancestor of this process) register
    nothing -- their write is already covered by the ancestor's record.
    """
    state.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    purged = purge_stale(state, components)
    if purged:
        _say(f"cleaned {len(purged)} stale record(s) for "
             f"{','.join(components)}: {' '.join(purged)}")
    for comp in components:
        live = live_records(state, [comp])
        if any(isinstance((e["record"] or {}).get("pid"), int)
               and (e["record"]["pid"] in set(_ancestors())) for e in live):
            _say(f"nested: component {comp} is already being written by an "
                 f"ancestor ({describe(live[0])}); not registering a second record")
            continue
        name = f"{comp}.json"
        path = state / name
        if path.exists():
            name = f"{comp}.{os.getpid()}.json"
            path = state / name
            _say(f"WARN concurrent writer for component {comp}: {describe(live[0]) if live else 'record present'}"
                 f"; registering {name} instead of clobbering it")
        now = _utc_now()
        record = {
            "schema": SCHEMA,
            "component": comp,
            "target": target,
            "pid": os.getpid(),
            "pid_start": _pid_start(os.getpid()),
            "host": socket.gethostname(),
            "started": _fmt(now),
            "duration": int(duration),
            "expires": _fmt(now + timedelta(seconds=max(0, int(duration)))),
            "git_head": _git_head(),
            "cwd": os.getcwd(),
            "cmd": cmd or [],
            "token": uuid.uuid4().hex,
        }
        _write_record(path, record)
        created.append(path)
    return created


def end(paths: list[Path]) -> None:
    for path in paths:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            _say(f"WARN cannot remove writer record {path}: {exc}")


def register_writer(component: str | None, target: str,
                    duration: float = DEFAULT_DURATION) -> list[Path]:
    """Fail-closed writer registration for an entry *not* wrapped by ``make``.

    Parse-level entries (``make_defconfig.py`` / ``make_vmlinux.py`` /
    ``make_initramfs.py``, ISS-462) are also reachable directly from probes and
    suite drivers, bypassing the ``make`` wrapper that would have registered the
    write.  A live **foreign** writer for the component therefore refuses the
    entry (rc 75, the same code as the ``make``-side ``run``); a record this
    process already holds (the entry called itself again) is nested and
    registers nothing.  The records are removed at interpreter exit -- a hard
    kill leaves a stale record, which the next reader/writer purges by
    pid/start-time.

    ``component=None`` means the target is **not** in a shared guarded tree
    (``writer_guard.component_of(<build root>)`` returned None: e.g. a private
    ``DADAO_LINUX_BUILD`` root exported by ``private_source.sh``).  Nothing is
    registered and the entry is not refused, so different build roots run in
    parallel instead of colliding on the shared component name.
    """
    if component is None:
        _say(f"target {target!r}: build root is not a shared guarded tree; "
             f"not registering a component writer (private build roots are "
             f"parallel-safe)")
        return []
    state = state_dir()
    live = live_records(state, [component], exclude_ancestors=True)
    mine = [entry for entry in live
            if isinstance((entry["record"] or {}).get("pid"), int)
            and entry["record"]["pid"] == os.getpid()]
    foreign = [entry for entry in live if entry not in mine]
    if foreign:
        lines = [f"REFUSED: a writer is active for {component}:"]
        lines += [f"  - {describe(entry)} [{entry['reason']}]"
                  for entry in foreign]
        lines.append("  wait for it to finish; a second writer would leave a "
                     "half-rewritten build tree (ISS-373/ISS-462)")
        for line in lines:
            print(f"writer-guard: {line}", file=sys.stderr, flush=True)
        raise SystemExit(EXIT_BUSY)
    if mine:
        _say(f"nested: component {component} is already registered by this "
             f"process; not registering a second record")
        return []
    records = begin(state, [component], target, duration=duration)
    if records:
        atexit.register(end, records)
    return records


# ---------------------------------------------------------------------------
# reader side
# ---------------------------------------------------------------------------

class ReadGuard:
    """Fail-closed guard around one batch/evidence run.

    ``start()`` refuses (rc 75) when a component it reads has a live foreign
    writer; ``finish()`` re-hashes the binaries and returns False (=> the entry
    must exit non-zero) when anything changed mid-run.
    """

    def __init__(self, paths: list[str], allow_concurrent: bool = False,
                 label: str = "", state: Path | None = None):
        self.paths = [p for p in (str(x) for x in paths if x)]
        self.allow_concurrent = allow_concurrent
        self.label = label or Path(sys.argv[0]).name
        self.state = state or state_dir()
        self.components: list[str] = []
        self.before: dict[str, str] = {}
        self._started = False
        self._finished = False

    # -- lifecycle ----------------------------------------------------------
    def start(self) -> "ReadGuard":
        self.components = derive_components(self.paths)
        state = self.state
        if state.exists() and not os.access(state, os.W_OK):
            _say(f"UNAVAILABLE {state}: not writable -- refusing to run "
                 f"'{self.label}' without a readable writer registry "
                 f"(rc={EXIT_UNAVAILABLE})")
            raise SystemExit(EXIT_UNAVAILABLE)
        foreign = live_records(state, self.components, exclude_ancestors=True)
        if foreign and not self.allow_concurrent:
            lines = [f"REFUSED: a writer is active for "
                     f"{','.join(self.components)}:"]
            lines += [f"  - {describe(entry)} [{entry['reason']}]"
                      for entry in foreign]
            lines.append("  wait for it to finish, or pass --allow-concurrent "
                         "(DADAO_ALLOW_CONCURRENT=1) to run anyway and accept "
                         "that the binaries are moving")
            for line in lines:
                print(f"writer-guard: {line}", file=sys.stderr, flush=True)
            raise SystemExit(EXIT_BUSY)
        if foreign:
            self._log_override(foreign)
        self.before = snapshot(self.paths)
        self._started = True
        _say(f"start {self.label}: components={','.join(self.components) or '-'} "
             + " ".join(f"{p}={h}" for p, h in self.before.items()))
        _register_atexit(self)
        return self

    def refresh(self) -> None:
        """Re-baseline after this run's own build writes the guarded binaries.

        A batch entry (``run_suite``) builds the kernel *after* ``start()``;
        without this the guard would report its own build as a foreign
        replacement.  The guard still covers the boot window: anything that
        changes after this call is a real mid-run replacement.
        """
        if not self._started or self._finished:
            return
        self.before = snapshot(self.paths)
        _say(f"refresh {self.label}: "
             + " ".join(f"{p}={h}" for p, h in self.before.items()))

    def finish(self) -> bool:
        if not self._started or self._finished:
            return True
        self._finished = True
        after = snapshot(self.paths)
        diff = snapshot_diff(self.before, after)
        _say(f"finish {self.label}: "
             + " ".join(f"{p}={h}" for p, h in after.items()))
        if not diff:
            return True
        print("", file=sys.stderr)
        print("writer-guard: FAIL 二进制在跑批期间被替换 "
              "(binary replaced while the batch ran)", file=sys.stderr)
        for line in diff:
            print(f"  {line}", file=sys.stderr)
        print("  => the observations above cannot be attributed to one binary; "
              "re-run when no writer is active (see sdd/process/Process-07 §2.1)",
              file=sys.stderr, flush=True)
        return False

    # -- internals ----------------------------------------------------------
    def _log_override(self, foreign: list[dict]) -> None:
        now = _fmt(_utc_now())
        for entry in foreign:
            print(f"writer-guard: WARNING --allow-concurrent: ignoring active "
                  f"writer {describe(entry)} [{entry['reason']}]", file=sys.stderr)
        self.state.mkdir(parents=True, exist_ok=True)
        log = self.state / "overrides.log"
        try:
            with open(log, "a", encoding="utf-8") as fh:
                for entry in foreign:
                    fh.write(json.dumps({
                        "at": now, "reader": self.label, "argv": sys.argv,
                        "cwd": os.getcwd(), "pid": os.getpid(),
                        "components": self.components,
                        "writer": entry["record"],
                    }, sort_keys=True) + "\n")
        except OSError as exc:
            _say(f"WARN cannot append {log}: {exc}")
        else:
            _say(f"override recorded in {log}")


_GUARDS: list[ReadGuard] = []


def _register_atexit(guard: ReadGuard) -> None:
    _GUARDS.append(guard)


def _atexit_verify() -> None:
    """Safety net: an entry that returns/exits without ``finish_guard``.

    A mismatch must not slip through as a green run, so print the report and
    force the process status with ``os._exit`` (the interpreter is already
    shutting down at this point).
    """
    pending = [g for g in _GUARDS if g._started and not g._finished]
    if not pending:
        return
    failed = [g for g in pending if not g.finish()]
    if failed:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(EXIT_MISMATCH)


import atexit  # noqa: E402  (kept next to its only use)

atexit.register(_atexit_verify)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--allow-concurrent`` switch to an entry's parser."""
    parser.add_argument(
        "--allow-concurrent", action="store_true",
        default=os.environ.get(ENV_ALLOW_CONCURRENT, "") not in ("", "0", "false"),
        help="run even though a build writer is active for a binary this entry "
             "reads; the override is logged to <state>/overrides.log (ISS-373)")


def start_guard(args: argparse.Namespace, paths: list[str],
                label: str = "") -> ReadGuard:
    """Construct + start the read guard (refusal exits 75)."""
    guard = ReadGuard(paths, allow_concurrent=bool(
        getattr(args, "allow_concurrent", False)), label=label)
    return guard.start()


def finish_guard(guard: ReadGuard | None) -> bool:
    """Finish the guard; False => the entry must exit non-zero."""
    return True if guard is None else guard.finish()


def default_reader_paths() -> list[str]:
    """Canonical binaries a whole-suite run (L3 / night) consumes."""
    rel = [
        ".dadao/cross-toolchain/bin/qemu-system-dadao",
        ".dadao/cross-toolchain/bin/qemu-dadao",
        ".work/build/qemu/qemu-system-dadao",
        ".work/source/gem5/build/DADAO/gem5.opt",
        ".work/source/chipyard/sims/verilator/simulator-chipyard.harness-WumingTinyConfig",
        # L2/L3 now consume both chipyard configs and the fixed
        # bootroms, so a rebuild of either must block/flag a running reader.
        ".work/source/chipyard/sims/verilator/simulator-chipyard.harness-WumingVastConfig",
        ".dadao/tests/bootrom/tiny/bootrom_tiny.bin",
        ".dadao/tests/bootrom/step5/bootrom_step5.bin",
    ]
    return [str(_REPO / r) for r in rel]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _clean_components(values: list[str]) -> list[str]:
    unknown = [v for v in values if v not in COMPONENTS]
    if unknown:
        _say(f"unknown component(s) {unknown}; known: {sorted(COMPONENTS)}")
        raise SystemExit(2)
    return values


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


def _run_child(cmd: list[str], env: dict, close_fds: bool = False,
               on_spawn=None) -> tuple[int, int | None]:
    """Run CMD in its own process group; forward TERM/INT/HUP to the child tree.

    Signals inherited as SIG_IGN (e.g. SIGHUP under ``nohup``) stay ignored.
    Returns (child_rc, signal_received); the caller removes the writer record
    only after the whole descendant tree (nested sessions included) has drained
    or been force-killed after SIGNAL_GRACE.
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
        if on_spawn is not None:
            on_spawn(proc)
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


def cmd_run(args: argparse.Namespace) -> int:
    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        _say("run: no command given")
        return 2
    comps = _clean_components(args.component)
    # : the Makefile keeps `linux` in WRITER_TARGET_COMPONENTS for the
    # three kernel targets (one table, no Makefile change), but what gets
    # *registered* must follow the build root the command actually writes --
    # the same grain as the three self-registering entries (ISS-462): shared
    # tree (`.work/build/linux`) => "linux"; a private `DADAO_LINUX_BUILD` root
    # => component_of() is None => register nothing, so a private build runs in
    # parallel with the shared writer/reader instead of faking a conflict.  The
    # import is lazy (no writer_guard -> kernel.tools.linux dependency; `--help` /
    # `--self-test` stay standalone) and any failure keeps the shared component
    # (fail closed, never silently unguarded).  An empty list registers nothing:
    # `begin` is skipped and the registry is not touched at all, the command
    # still runs.
    if "linux" in comps:
        try:
            if str(_REPO) not in sys.path:
                sys.path.insert(0, str(_REPO))
            from kernel.tools.linux import paths as linux_paths  # noqa: WPS433

            derived = component_of(linux_paths.linux_build_dir())
        except (Exception, SystemExit) as exc:   # no kernel.tools.linux / manifest unusable
            _say(f"WARNING: cannot derive the linux build root ({exc}); keeping "
                 f"the shared 'linux' component (fail closed)")
            derived = "linux"
        if derived != "linux":
            _say(f"linux build root is not the shared guarded tree "
                 f"(component_of -> {derived}); not registering a writer for "
                 f"'linux' (private build roots are parallel-safe)")
        comps = [c for c in comps if not (c == "linux" and derived != "linux")]
    state = state_dir(args.state_dir)
    paths: list[Path] = []
    if comps:                       # nothing to register => registry untouched
        try:
            paths = begin(state, comps, args.target or cmd[0], args.duration, cmd)
        except OSError as exc:
            _say(f"UNAVAILABLE {state}: {exc} -- refusing to run '{args.target}' "
                 f"without a writer registry (rc={EXIT_UNAVAILABLE})")
            return EXIT_UNAVAILABLE
    def remember_child(proc: subprocess.Popen) -> None:
        for path in paths:
            record = read_record(path)
            if not record:
                continue
            record["child_pid"] = proc.pid
            record["child_pid_start"] = _pid_start(proc.pid)
            try:
                _write_record(path, record)
            except OSError as exc:
                _say(f"warning: cannot record child pid in {path}: {exc}")

    try:
        # close_fds=False keeps make's jobserver pipe alive for the re-entered
        # make (same reason as gate_lock.py).
        try:
            rc, received = _run_child(cmd, dict(os.environ), close_fds=False,
                                      on_spawn=remember_child)
        except FileNotFoundError:
            _say(f"cannot run {cmd[0]!r}: not found (rc={EXIT_UNAVAILABLE})")
            return EXIT_UNAVAILABLE
        return 128 + received if received is not None else rc
    finally:
        end(paths)


def cmd_begin(args: argparse.Namespace) -> int:
    comps = _clean_components(args.component)
    paths = begin(state_dir(args.state_dir), comps, args.target, args.duration)
    for path in paths:
        print(path)
    return 0


def cmd_end(args: argparse.Namespace) -> int:
    comps = _clean_components(args.component)
    state = state_dir(args.state_dir)
    removed = 0
    for path in _record_paths(state):
        record = read_record(path)
        if not record or record.get("component") not in comps:
            continue
        if record.get("pid") != os.getpid() and args.force_pid is False:
            continue
        try:
            path.unlink()
            removed += 1
        except OSError:
            pass
    print(f"removed {removed} record(s)")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    state = state_dir(args.state_dir)
    comps = _clean_components(args.component) if args.component else None
    entries = all_status(state, comps)
    if args.json:
        print(json.dumps([{k: (str(v) if k == "path" else v)
                           for k, v in entry.items()} for entry in entries],
                         indent=1, sort_keys=True))
    else:
        if not entries:
            print(f"writer-guard: no writer records in {state}")
        for entry in entries:
            print(f"{entry['state']:<8} {entry['path'].name}  "
                  f"{describe(entry)}  [{entry['reason']}]")
    return 0


def cmd_clean(args: argparse.Namespace) -> int:
    state = state_dir(args.state_dir)
    comps = _clean_components(args.component) if args.component else None
    removed = []
    for entry in all_status(state, comps):
        if entry["state"] == "live":
            continue
        try:
            entry["path"].unlink()
            removed.append(entry["path"].name)
        except OSError:
            pass
    print(f"removed {len(removed)} record(s): {' '.join(removed) or '-'}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    comps = _clean_components(args.component)
    state = state_dir(args.state_dir)
    foreign = live_records(state, comps, exclude_ancestors=True)
    if not foreign:
        print(f"writer-guard: no active writer for {','.join(comps)}")
        return 0
    for entry in foreign:
        _say(f"ACTIVE {describe(entry)} [{entry['reason']}]")
    if args.allow_concurrent:
        _say("--allow-concurrent: proceeding anyway (override logged)")
        probe = ReadGuard([], allow_concurrent=True, label="check",
                          state=state)
        probe.components = comps
        probe._log_override(foreign)
        return 0
    _say(f"REFUSED: component(s) {','.join(comps)} being written (rc={EXIT_BUSY})")
    return EXIT_BUSY


def cmd_read_run(args: argparse.Namespace) -> int:
    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        _say("read-run: no command given")
        return 2
    binaries = [p for p in args.binary]
    guard = ReadGuard(binaries, allow_concurrent=args.allow_concurrent,
                      label=args.label or cmd[0], state=state_dir(args.state_dir))
    guard.start()
    proc = subprocess.run(cmd, close_fds=False)
    ok = guard.finish()
    return proc.returncode if ok else (proc.returncode or EXIT_MISMATCH)


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _selftest_tmpdir() -> str:
    for candidate in (os.environ.get("TMPDIR", ""), "/tmp/opencode"):
        if candidate and Path(candidate).is_dir():
            return candidate
    return tempfile.gettempdir()


def cmd_self_test(keep: bool) -> int:  # @gate-fixture
    tmp = Path(tempfile.mkdtemp(prefix="writer-guard-selftest-",
                                dir=_selftest_tmpdir()))
    state = tmp / "writers"
    fake = tmp / "gem5.opt"
    fake.write_bytes(b"v1")
    checks = 0
    failures = 0

    def report(name: str, ok: bool, detail: str) -> None:
        nonlocal checks, failures
        checks += 1
        print(f"self-test {name}: {'PASS' if ok else 'FAIL'} ({detail})",
              flush=True)
        if not ok:
            failures += 1

    env = {k: v for k, v in os.environ.items() if k != ENV_STATE_DIR}
    env[ENV_STATE_DIR] = str(state)

    def reset_signals() -> None:
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sig, signal.SIG_DFL)

    def run(args: list[str], **kw) -> subprocess.CompletedProcess:
        kw.setdefault("preexec_fn", reset_signals)
        return subprocess.run([sys.executable, str(Path(__file__).resolve())]
                              + args, capture_output=True, text=True, env=env,
                              **kw)

    def spawn_writer(component: str, seconds: float) -> subprocess.Popen:
        """A *live* writer: ``run`` holds the record while it sleeps."""
        proc = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "run",
             "--component", component, "--target", "holder", "--",
             sys.executable, "-c", f"import time; time.sleep({seconds})"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if any(p.name.startswith(component) for p in state.glob("*.json")):
                return proc
            time.sleep(0.05)
        proc.kill()
        raise RuntimeError("writer record never appeared")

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

    def wait_child_record(path: Path, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            record = read_record(path) or {}
            if isinstance(record.get("child_pid"), int):
                return True
            time.sleep(0.02)
        return False

    cleanup: list[tuple[int, int]] = []

    def note_pid(path: Path) -> tuple[int, int]:
        raw = path.read_text().split()
        pid, pgid = int(raw[0]), int(raw[1])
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
        # 1) registry lifecycle: record present while the writer runs, gone after.
        holder = spawn_writer("gem5", 2.0)
        record = state / "gem5.json"
        data = json.loads(record.read_text()) if record.is_file() else {}
        report("writer-record-while-running",
               record.is_file() and data.get("target") == "holder"
               and data.get("component") == "gem5"
               and isinstance(data.get("pid"), int) and data.get("host")
               and data.get("started") and data.get("git_head") is not None,
               f"fields={sorted(data)}, exists={record.is_file()}")

        # 2) reader refuses while a live writer exists, green once it is gone.
        p = run(["check", "--component", "gem5"])
        p2 = run(["check", "--component", "gem5", "--allow-concurrent"])
        refused = p.returncode == EXIT_BUSY and "ACTIVE" in p.stderr
        allowed = p2.returncode == 0
        holder.wait(timeout=15)
        report("end-clears-record", not record.exists(),
               f"exists-after-end={record.exists()}, writer-rc={holder.returncode}")
        p3 = run(["check", "--component", "gem5"])
        report("reader-refuses-live-writer",
               refused and allowed and p3.returncode == 0,
               f"refuse rc={p.returncode} (want {EXIT_BUSY}), "
               f"allow rc={p2.returncode}, cleared rc={p3.returncode}")

        # 3) stale (pid gone) is ignored by readers and removable by clean.
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        stale = {"schema": SCHEMA, "component": "gem5", "target": "crashed",
                 "pid": dead.pid, "pid_start": 1, "host": socket.gethostname(),
                 "started": _fmt(_utc_now()), "duration": 60,
                 "expires": _fmt(_utc_now() + timedelta(seconds=60)),
                 "git_head": "deadbeef", "cwd": str(tmp), "cmd": []}
        (state / "gem5.json").write_text(json.dumps(stale))
        p = run(["status"])
        p2 = run(["check", "--component", "gem5"])
        p3 = run(["clean"])
        p4 = run(["clean"])
        report("stale-detected-and-cleaned",
               "stale" in p.stdout and p2.returncode == 0
               and "removed 1 record" in p3.stdout
               and "removed 0 record" in p4.stdout,
               f"status-stale={'stale' in p.stdout}, read rc={p2.returncode}, "
               f"clean={p3.stdout.strip()!r}/{p4.stdout.strip()!r}")

        # 4) garbled record: readers fail closed, clean removes it.
        (state / "gem5.json").write_text("{not json")
        p = run(["check", "--component", "gem5"])
        p2 = run(["clean"])
        report("garbled-record-fails-closed",
               p.returncode == EXIT_BUSY and "removed 1 record" in p2.stdout,
               f"rc={p.returncode} (want {EXIT_BUSY}), clean={p2.stdout.strip()!r}")

        # 5) read guard: unchanged binary => green; replaced mid-run => FAIL.
        p = run(["read-run", "--component", "gem5", "--binary", str(fake),
                 "--", sys.executable, "-c", "print('batch-ran')"])
        report("read-run-green-when-unchanged",
               p.returncode == 0 and "batch-ran" in p.stdout,
               f"rc={p.returncode}")
        p = run(["read-run", "--component", "gem5", "--binary", str(fake), "--",
                 sys.executable, "-c",
                 "open(%r,'wb').write(b'v2')" % str(fake)])
        report("read-run-fails-on-replacement",
               p.returncode == EXIT_MISMATCH
               and "二进制在跑批期间被替换" in p.stderr,
               f"rc={p.returncode} (want {EXIT_MISMATCH}), "
               f"msg={'二进制在跑批期间被替换' in p.stderr}")

        # 6) read-run refuses while a writer is live.
        fake.write_bytes(b"v3")
        holder = spawn_writer("gem5", 2.0)
        p = run(["read-run", "--component", "gem5", "--binary", str(fake),
                 "--", sys.executable, "-c", "print('batch-ran')"])
        holder.wait(timeout=15)
        report("read-run-refuses-live-writer",
               p.returncode == EXIT_BUSY and "batch-ran" not in p.stdout,
               f"rc={p.returncode} (want {EXIT_BUSY}), "
               f"ran={'batch-ran' in p.stdout}")

        # 7) nested writer does not clobber the ancestor's record.
        outer = Path(__file__).resolve()
        inner = [sys.executable, str(outer), "begin", "--component", "gem5",
                 "--target", "inner"]
        p = run(["run", "--component", "gem5", "--target", "outer", "--",
                 *inner])
        report("nested-writer-passes-through",
               p.returncode == 0 and "nested:" in p.stderr
               and not (state / "gem5.json").exists(),
               f"rc={p.returncode}, nested={'nested:' in p.stderr}, "
               f"leftover={(state / 'gem5.json').exists()}")

        # 8) content-digest cache : warm hit, invalidation on
        #    content change, touch (metadata only) keeps the digest, corrupt
        #    cache falls back, forced refresh bypasses a poisoned entry.
        _reset_digest_state(state / "digests")
        cached = tmp / "digest-cache-probe.bin"
        cached.write_bytes(b"A" * 4096)
        d1 = md5_of(cached)
        cache_file = digest_cache_dir() / "cache.json"
        d2 = md5_of(cached)
        report("digest-cache-warm-hit",
               d1 == d2 and cache_file.is_file()
               and d1 in cache_file.read_text(encoding="utf-8"),
               f"d1={d1} d2={d2} cache={cache_file.is_file()}")

        cached.write_bytes(b"B" * 4096)
        d3 = md5_of(cached)
        report("digest-cache-invalidates-on-content", d3 != d1,
               f"{d1} -> {d3}")
        entry = json.loads(cache_file.read_text(encoding="utf-8"))["entries"]
        probe_entry = entry.get(_real(cached), {})
        report("digest-cache-key-fields",
               {"size", "mtime_ns", "inode", "digest"} <= set(probe_entry),
               f"fields={sorted(probe_entry)}")

        stamp = os.stat(cached).st_mtime_ns
        os.utime(cached, ns=(stamp + 2_000_000_000, stamp + 2_000_000_000))
        d4 = md5_of(cached)
        report("digest-cache-touch-keeps-digest", d4 == d3,
               f"content-digest {d3} -> {d4} after touch")

        _reset_digest_state(state / "digests")   # force a real cache read
        cache_file.write_text("{not json", encoding="utf-8")
        d5 = md5_of(cached)
        report("digest-cache-corrupt-falls-back", d5 == d3,
               f"digest after corrupt cache={d5} (want {d3}), raised=False")

        data = json.loads(cache_file.read_text(encoding="utf-8"))
        data["entries"][_real(cached)]["digest"] = "md5:" + "0" * 32
        cache_file.write_text(json.dumps(data), encoding="utf-8")
        _DIGEST_MEM.clear()
        poisoned = md5_of(cached)
        os.environ[ENV_REFRESH_DIGESTS] = "1"
        refreshed = md5_of(cached)
        os.environ.pop(ENV_REFRESH_DIGESTS, None)
        report("digest-cache-refresh-bypasses",
               poisoned == "md5:" + "0" * 32 and refreshed == d3,
               f"cached({poisoned}) refreshed({refreshed}) want {d3}")

        # 9) TERM to the wrapper: the record stays until the child tree exits.
        record = state / "qemu.json"
        ready1 = tmp / "sig-delay-ready"
        exited1 = tmp / "sig-delay-exited"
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
            [sys.executable, str(Path(__file__).resolve()), "run",
             "--component", "qemu", "--target", "sig-delay", "--",
             sys.executable, "-c", delay_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready1)
        if started:
            child_pid, child_pgid = note_pid(ready1)
        else:
            child_pid = child_pgid = 0
        holder.send_signal(signal.SIGTERM)
        time.sleep(0.25)
        still_holding = holder.poll() is None and record.is_file() and not exited1.exists()
        check = run(["check", "--component", "qemu"])
        holder_rc = holder.wait(timeout=10)
        child_exited = exited1.exists()
        pid_gone = (child_pid > 0 and not _pid_alive(child_pid)
                    and not _group_alive(child_pgid))
        report("signal-forward-record-held-until-child-exit",
               started and still_holding
               and check.returncode == EXIT_BUSY and "ACTIVE" in check.stderr
               and holder_rc == 128 + signal.SIGTERM
               and child_exited and pid_gone and not record.exists(),
               f"started={started}, holding={still_holding}, "
               f"check-rc={check.returncode} (want {EXIT_BUSY}), "
               f"holder-rc={holder_rc} (want {128 + signal.SIGTERM}), "
               f"child-exited={child_exited}, child-gone={pid_gone}, "
               f"record-gone={not record.exists()}")
        p = run(["check", "--component", "qemu"])
        report("signal-cleanup-record-removed",
               p.returncode == 0,
               f"rc={p.returncode} (want 0)")

        # 10) child ignoring TERM keeps the record until bounded SIGKILL.
        ready2 = tmp / "sig-ignore-ready"
        ignore_code = (
            "import os, signal, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "open(%r, 'w').write('%%d %%d' %% (os.getpid(), os.getpgrp()))\n"
            "time.sleep(30)\n"
        ) % str(ready2)
        holder = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "run",
             "--component", "qemu", "--target", "sig-ignore", "--",
             sys.executable, "-c", ignore_code],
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
        holding = holder.poll() is None and record.is_file()
        check = run(["check", "--component", "qemu"])
        holder_rc = holder.wait(timeout=10)
        elapsed = time.monotonic() - t0
        child_dead = (child_pid2 > 0 and not _pid_alive(child_pid2)
                      and not _group_alive(pgid2))
        report("term-ignoring-child-escalates-after-grace",
               started and holding
               and check.returncode == EXIT_BUSY
               and holder_rc == 128 + signal.SIGTERM
               and child_dead and not record.exists() and elapsed < 8.0,
               f"started={started}, holding={holding}, "
               f"check-rc={check.returncode} (want {EXIT_BUSY}), "
               f"holder-rc={holder_rc} (want {128 + signal.SIGTERM}), "
               f"child-gone={child_dead}, record-gone={not record.exists()}, "
               f"elapsed={elapsed:.2f}s")

        # 11) SIGHUP is forwarded too.
        ready3 = tmp / "sig-hup-ready"
        hup_code = (
            "import os, signal, sys, time\n"
            "stop = []\n"
            "signal.signal(signal.SIGHUP, lambda *_: stop.append(1))\n"
            "open(%r, 'w').write('%%d %%d' %% (os.getpid(), os.getpgrp()))\n"
            "t0 = time.monotonic()\n"
            "while not stop and time.monotonic() - t0 < 20: time.sleep(0.02)\n"
            "sys.exit(0)\n"
        ) % str(ready3)
        holder = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "run",
             "--component", "qemu", "--target", "sig-hup", "--",
             sys.executable, "-c", hup_code],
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
        report("sighup-forwarded-to-child",
               started and holder_rc == 128 + signal.SIGHUP
               and gone3 and not record.exists(),
               f"started={started}, holder-rc={holder_rc} (want {128 + signal.SIGHUP}), "
               f"child-gone={gone3}, record-gone={not record.exists()}")

        # 12) normal exit-code propagation is unchanged.
        p = run(["run", "--component", "qemu", "--target", "rc", "--",
                 sys.executable, "-c", "import sys; sys.exit(7)"])
        report("normal-exit-code-preserved",
               p.returncode == 7 and not record.exists(),
               f"rc={p.returncode} (want 7), record-gone={not record.exists()}")

        # 13) hard-killed wrapper: the recorded orphan child keeps the record
        # live (fail closed) until it exits, then the record turns stale.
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
            [sys.executable, str(Path(__file__).resolve()), "run",
             "--component", "qemu", "--target", "sig-kill", "--",
             sys.executable, "-c", kill_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready4) and wait_child_record(record)
        if started:
            child_pid4, pgid4 = note_pid(ready4)
        else:
            child_pid4 = pgid4 = 0
        holder.kill()
        holder.wait(timeout=10)
        while_alive = run(["check", "--component", "qemu"])
        child_done = (wait_for(exited4, 5.0) and child_pid4 > 0
                      and wait_pid_gone(child_pid4, pgid4))
        while_dead = run(["check", "--component", "qemu"])
        status = run(["status"])
        clean = run(["clean"])
        report("hard-killed-wrapper-orphan-child-keeps-record-live",
               started and while_alive.returncode == EXIT_BUSY
               and "orphaned child" in while_alive.stderr
               and child_done and while_dead.returncode == 0
               and "stale" in status.stdout
               and "removed 1 record" in clean.stdout and not record.exists(),
               f"started={started}, alive-rc={while_alive.returncode} "
               f"(want {EXIT_BUSY}), orphan-msg={'orphaned child' in while_alive.stderr}, "
               f"child-done={child_done}, dead-rc={while_dead.returncode}, "
               f"stale-status={'stale' in status.stdout}, "
               f"clean={clean.stdout.strip()!r}")

        # 14) inherited SIG_IGN (nohup) is preserved: SIGHUP is not forwarded.
        # Launcher ignores SIGHUP before exec; child + delayed grandchild must
        # inherit SIG_IGN and survive SIGHUP to the wrapper's session group.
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
            [sys.executable, str(launcher5), sys.executable,
             str(Path(__file__).resolve()), "run",
             "--component", "qemu", "--target", "sig-nohup", "--",
             sys.executable, "-c", nohup_code5],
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
        exited_ok = ("ignored=True" in exited_text
                     and "gc_rc=0" in exited_text)
        child_info = _proc_stat(pid5) if pid5 > 0 else None
        child_gone = child_info is None or child_info[0] in ("Z", "X")
        gc_info = _proc_stat(gc_pid5) if gc_pid5 > 0 else None
        gc_gone = gc_info is None or gc_info[0] in ("Z", "X")
        report("inherited-sigignore-sighup-preserved",
               started and survived and beat1 > beat0 and holder_rc == 0
               and exited_ok and child_gone and gc_gone and not record.exists(),
               f"started={started}, survived-hup={survived}, "
               f"beats={beat0}->{beat1}, holder-rc={holder_rc} (want 0), "
               f"exited={exited_text!r}, child-gone={child_gone}, "
               f"gc-gone={gc_gone}, record-gone={not record.exists()}")

        # 15) a descendant that starts its own session is cleaned up too; the
        # task exits early so the writer is reparented before the wrapper's
        # grace expires.
        ready6 = tmp / "sig-tree-ready"
        bg_ready6 = tmp / "sig-tree-bg-ready"
        beats = tmp / "sig-tree-beats"
        child_code = (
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
        tree_code = (
            "import os, signal, subprocess, sys, time\n"
            "got = []\n"
            "signal.signal(signal.SIGTERM, lambda *_: got.append(1))\n"
            "signal.signal(signal.SIGINT, lambda *_: got.append(1))\n"
            f"child_code = {child_code!r}\n"
            f"bg = subprocess.Popen([sys.executable, '-c', child_code, "
            f"{str(beats)!r}, {str(bg_ready6)!r}], start_new_session=True)\n"
            "t0 = time.monotonic()\n"
            f"while not os.path.exists({str(bg_ready6)!r}) and "
            "time.monotonic() - t0 < 5:\n"
            "    time.sleep(0.01)\n"
            f"if not os.path.exists({str(bg_ready6)!r}):\n"
            "    sys.exit(9)\n"
            f"open({str(ready6)!r}, 'w').write('%d %d %d' % "
            "(os.getpid(), bg.pid, os.getpgrp()))\n"
            "while not got:\n"
            "    time.sleep(0.01)\n"
            "time.sleep(0.5)\n"
        )
        holder = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "run",
             "--component", "qemu", "--target", "sig-tree", "--",
             sys.executable, "-c", tree_code],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=reset_signals)
        started = wait_for(ready6)
        child_pid6 = bg_pid6 = child_pgid6 = 0
        if started:
            child_pid6, bg_pid6, child_pgid6 = (
                int(x) for x in ready6.read_text().split())
            cleanup.append((child_pid6, child_pgid6))
            cleanup.append((bg_pid6, bg_pid6))
        beat_start = beats.stat().st_size if beats.exists() else 0
        t0 = time.monotonic()
        holder.send_signal(signal.SIGTERM)
        reparent_ok = False
        while time.monotonic() - t0 < 1.8:
            tinfo = _proc_stat(child_pid6) if child_pid6 > 0 else None
            binfo = _proc_stat(bg_pid6) if bg_pid6 > 0 else None
            if (tinfo is None or tinfo[0] in ("Z", "X")) and binfo is not None \
                    and binfo[0] not in ("Z", "X") and binfo[1] != child_pid6:
                reparent_ok = True
                break
            time.sleep(0.02)
        holder_rc = holder.wait(timeout=15)
        elapsed = time.monotonic() - t0
        beat1 = beats.stat().st_size if beats.exists() else 0
        time.sleep(0.3)
        beat2 = beats.stat().st_size if beats.exists() else 0
        info = _proc_stat(bg_pid6) if bg_pid6 > 0 else None
        bg_alive = info is not None and info[0] not in ("Z", "X")
        report("term-kills-reparented-descendant-session",
               started and reparent_ok and holder_rc == 128 + signal.SIGTERM
               and not bg_alive and beat_start > 0 and beat1 == beat2
               and beat1 >= beat_start and elapsed < 8.0 and not record.exists(),
               f"started={started}, reparented={reparent_ok}, "
               f"holder-rc={holder_rc} (want {128 + signal.SIGTERM}), "
               f"bg-alive={bg_alive}, beats={beat_start}->{beat1}->{beat2}, "
               f"elapsed={elapsed:.2f}s, record-gone={not record.exists()}")
    finally:
        for pid, pgid in cleanup:
            reap(pid, pgid)
        _reset_digest_state()
        if keep:
            print(f"self-test tmp kept: {tmp}", flush=True)
        else:
            shutil.rmtree(tmp, ignore_errors=True)

    print(f"self-test: {checks - failures}/{checks} PASS", flush=True)
    return 0 if failures == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="writer_guard.py",
        description="Shared build-tree / install-root writer registry + read "
                    "guard (ISS-373; sdd/process/Process-07 §2.1).")
    parser.add_argument("--self-test", action="store_true",
                        help="run the injection self-test and exit")
    parser.add_argument("--keep", action="store_true",
                        help="keep the self-test temp dir")
    parser.add_argument("--refresh-digests", action="store_true",
                        help="recompute every content digest instead of serving "
                             "it from the cache (same as "
                             f"{ENV_REFRESH_DIGESTS}=1); use after a toolchain "
                             "change that did not move size/mtime/inode")
    sub = parser.add_subparsers(dest="mode")

    def add_state(p):
        p.add_argument("--state-dir", default=None,
                       help=f"registry dir (default: ${ENV_STATE_DIR} or "
                            f"<sdk>/writers)")

    run_p = sub.add_parser("run", help="register as writer, run CMD, deregister")
    run_p.add_argument("--component", action="append", required=True)
    run_p.add_argument("--target", default="")
    run_p.add_argument("--duration", type=float, default=DEFAULT_DURATION)
    add_state(run_p)
    run_p.add_argument("cmd", nargs=argparse.REMAINDER)

    begin_p = sub.add_parser("begin", help="register as writer (manual)")
    begin_p.add_argument("--component", action="append", required=True)
    begin_p.add_argument("--target", default="manual")
    begin_p.add_argument("--duration", type=float, default=DEFAULT_DURATION)
    add_state(begin_p)

    end_p = sub.add_parser("end", help="deregister this process' records")
    end_p.add_argument("--component", action="append", required=True)
    end_p.add_argument("--force-pid", action="store_true",
                       help="remove records of other pids too")
    add_state(end_p)

    status_p = sub.add_parser("status", help="list writer records + status")
    status_p.add_argument("--component", action="append", default=None)
    status_p.add_argument("--json", action="store_true")
    add_state(status_p)

    clean_p = sub.add_parser("clean", help="remove stale/garbled records")
    clean_p.add_argument("--component", action="append", default=None)
    add_state(clean_p)

    check_p = sub.add_parser("check", help="exit 75 if a live writer exists")
    check_p.add_argument("--component", action="append", required=True)
    check_p.add_argument("--allow-concurrent", action="store_true")
    add_state(check_p)

    rr_p = sub.add_parser("read-run", help="guard a read batch around CMD")
    rr_p.add_argument("--component", action="append", default=None,
                      help="informational; components are derived from --binary")
    rr_p.add_argument("--binary", action="append", required=True)
    rr_p.add_argument("--allow-concurrent", action="store_true")
    rr_p.add_argument("--label", default="")
    add_state(rr_p)
    rr_p.add_argument("cmd", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    if args.refresh_digests:
        global _FORCE_REFRESH_DIGESTS
        _FORCE_REFRESH_DIGESTS = True
    if args.self_test:
        return cmd_self_test(args.keep)
    dispatch = {
        "run": cmd_run, "begin": cmd_begin, "end": cmd_end,
        "status": cmd_status, "clean": cmd_clean, "check": cmd_check,
        "read-run": cmd_read_run,
    }
    handler = dispatch.get(args.mode or "")
    if handler is None:
        parser.print_help()
        return 2
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
