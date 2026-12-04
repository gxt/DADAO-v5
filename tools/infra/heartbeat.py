#!/usr/bin/env python3
"""heartbeat.py -- JSONL liveness heartbeat for long simulations (m20-infra-037).

A long run that prints nothing until it ends cannot be told apart from a hung
one.  This module writes one JSON object per line, flushed immediately, with the
five fields fixed by ``docs/Process-08`` §1.10::

    ts  task  case  cycles_or_utime  eta

``ts`` is an epoch second, ``cycles_or_utime`` is the engine's simulated cycle
count or the host process CPU time (``/proc/<pid>/stat`` field 14), and ``eta``
is ``n/a`` whenever no honest estimate exists (never guessed).  Two optional
fields are attached when known: ``elapsed`` (wall seconds) and
``semiout_mtime`` (the guest console file's mtime; chipyard calls it
``semi.out``).

The heartbeat is observation only: it writes a side file, never the guest's
stdout/console.  ``write()`` opens the file with ``O_APPEND`` and issues one
small ``os.write`` so several runner processes/threads can share one file.

Judging "slow vs hung" (docs/Process-08 §1.10): with a 60 s cadence, a case is
``stalled`` when the last line is older than ``STALL_SAMPLES`` intervals, or
when the last three counters are identical and span at least two intervals.
A live and progressing run always advances either ticks or host CPU time.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

FIELDS = ("ts", "task", "case", "cycles_or_utime", "eta")
DEFAULT_INTERVAL = 60.0
STALL_SAMPLES = 3


def interval(default: float = DEFAULT_INTERVAL) -> float:
    """Cadence override (seconds); ``DADAO_HEARTBEAT_INTERVAL`` wins."""
    raw = os.environ.get("DADAO_HEARTBEAT_INTERVAL")
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def enabled() -> bool:
    """``DADAO_HEARTBEAT=0`` turns the heartbeat off (slowdown comparison)."""
    return os.environ.get("DADAO_HEARTBEAT", "1") not in ("0", "false", "off")


def heartbeat_path(base, task: str) -> Path:
    """``<base>/<task>-heartbeat.jsonl`` (run directory + task prefix)."""
    return Path(base) / f"{task}-heartbeat.jsonl"


def proc_utime(pid) -> int | None:
    """Field 14 of ``/proc/<pid>/stat`` (utime in clock ticks), or None."""
    try:
        text = Path(f"/proc/{int(pid)}/stat").read_text(encoding="utf-8")
    except (OSError, ValueError, TypeError):
        return None
    # ``comm`` (field 2) may contain spaces and parentheses: split after the
    # last ')'.  The next field is state (3), so utime (14) is index 11.
    try:
        fields = text.rsplit(")", 1)[1].split()
    except IndexError:
        return None
    if len(fields) < 12:
        return None
    try:
        return int(fields[11])
    except ValueError:
        return None


def file_mtime(path) -> int | None:
    if path is None:
        return None
    try:
        return int(os.stat(path).st_mtime)
    except OSError:
        return None


def child_pids(ppid: int, needle: str) -> list[int]:
    """Direct children of ``ppid`` whose cmdline contains ``needle``."""
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text(encoding="utf-8")
            fields = stat.rsplit(")", 1)[1].split()
            if int(fields[1]) != ppid:          # field 4 = ppid
                continue
            cmdline = (entry / "cmdline").read_bytes().replace(b"\0", b" ")
        except (OSError, ValueError, IndexError):
            continue
        if needle.encode() in cmdline:
            found.append(int(entry.name))
    return sorted(found)


class Heartbeat:
    """Append-only JSONL writer for one run directory."""

    def __init__(self, path, task: str, *, interval: float = DEFAULT_INTERVAL):
        self.path = Path(path)
        self.task = task
        self.interval = float(interval)
        self._last = None

    def _due(self) -> bool:
        return self._last is None or time.monotonic() - self._last >= self.interval

    def write(self, *, case: str, pid=None, cycles=None, eta: str = "n/a",
              elapsed=None, semiout=None, extra=None) -> dict:
        value = cycles
        if value is None and pid is not None:
            value = proc_utime(pid)
        row = {
            "ts": int(time.time()),
            "task": self.task,
            "case": case,
            "cycles_or_utime": value if value is not None else "n/a",
            "eta": eta if eta is not None else "n/a",
        }
        if elapsed is not None:
            row["elapsed"] = round(float(elapsed), 1)
        mtime = file_mtime(semiout)
        if mtime is not None:
            row["semiout_mtime"] = mtime
        if pid is not None:
            row["pid"] = int(pid)
        if extra:
            row.update(extra)
        line = json.dumps(row, sort_keys=False, separators=(",", ":")) + "\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
        self._last = time.monotonic()
        return row

    def maybe(self, **kwargs) -> dict | None:
        """Write only when the cadence elapsed; returns the row or None."""
        if not self._due():
            return None
        return self.write(**kwargs)


class Pump(threading.Thread):
    """Daemon thread that samples a snapshot every interval and writes it.

    ``snapshot`` returns a dict of :meth:`Heartbeat.write` kwargs, a list of
    such dicts (one line per live child), or ``None`` to skip this tick.
    """

    def __init__(self, hb: Heartbeat, snapshot, *, interval=None):
        super().__init__(name="heartbeat", daemon=True)
        self.hb = hb
        self.snapshot = snapshot
        self.interval = hb.interval if interval is None else float(interval)
        self._stopped = threading.Event()

    def run(self) -> None:
        while not self._stopped.wait(self.interval):
            try:
                sample = self.snapshot()
            except Exception:                    # observation must not kill a run
                continue
            if not sample:
                continue
            for item in sample if isinstance(sample, list) else [sample]:
                try:
                    self.hb.write(**item)
                except OSError:
                    pass

    def stop(self) -> None:
        self._stopped.set()
        self.join(timeout=2.0)


def parse_lines(lines) -> list[dict]:
    """Parse JSONL rows, skipping blanks/malformed lines (read-only view)."""
    rows = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and all(field in row for field in FIELDS):
            rows.append(row)
    return rows


def judge(rows, *, now=None, interval_s: float = DEFAULT_INTERVAL,
          samples: int = STALL_SAMPLES) -> tuple[str, float | None]:
    """Return ``(state, age_seconds)``: running / stalled / no-data.

    * no rows                     -> ``("no-data", None)``
    * last row older than N beats -> ``("stalled", age)`` (heartbeat stopped)
    * last N counters identical
      and spanning >= N-1 beats   -> ``("stalled", age)`` (no progress)
    * otherwise                   -> ``("running", age)``
    """
    rows = [row for row in rows if isinstance(row.get("ts"), (int, float))]
    if not rows:
        return "no-data", None
    rows.sort(key=lambda row: row["ts"])
    now = time.time() if now is None else now
    age = max(0.0, float(now) - float(rows[-1]["ts"]))
    if age > samples * interval_s:
        return "stalled", age
    last = rows[-samples:]
    if len(last) == samples:
        values = [row.get("cycles_or_utime") for row in last]
        if (values[-1] not in (None, "n/a")
                and len(set(values)) == 1
                and last[-1]["ts"] - last[0]["ts"] >= (samples - 1)
                * interval_s * 0.9):
            return "stalled", age
    return "running", age
