#!/usr/bin/env python3
"""chipyard_libs.py -- runtime library path for a relocated chipyard harness.

The Verilator harness records the **build machine's** conda libraries as an
absolute DT_RPATH.  The controller builds under
``<repo>/.work/conda/chipyard/{riscv-tools/lib,lib}``; a node that receives the
binary through ``tools/infra/sync_node_artifacts.sh`` keeps the same libraries
under its own checkout at
``<repo>/.work/source/chipyard/.conda-env/{riscv-tools/lib,lib}``.

Without an explicit ``LD_LIBRARY_PATH`` the dynamic loader cannot find
``libriscv.so``/``libdramsim.so`` on a node, the simulator exits 127 before the
guest runs, and the arch driver reads an empty ``+semiout`` stream
(``stream truncated: got 0 slots``).  Both layouts are accepted so a controller
run and a node run use the same code path; only directories that exist are
exported (a missing path never shadows the embedded RPATH).
"""
from __future__ import annotations

import os
import re
import signal

# Repo-relative layouts: controller first, then the node/conda-pack layout.
_LAYOUTS = (
    (".work", "conda", "chipyard", "riscv-tools", "lib"),
    (".work", "conda", "chipyard", "lib"),
    (".work", "source", "chipyard", ".conda-env", "riscv-tools", "lib"),
    (".work", "source", "chipyard", ".conda-env", "lib"),
)


def lib_dirs(repo) -> list[str]:
    """Existing library directories under *repo*, then the inherited ones."""
    dirs: list[str] = []
    for parts in _LAYOUTS:
        path = os.path.join(str(repo), *parts)
        if os.path.isdir(path) and path not in dirs:
            dirs.append(path)
    for old in os.environ.get("LD_LIBRARY_PATH", "").split(":"):
        if old and old not in dirs:
            dirs.append(old)
    return dirs


def env(repo, base=None) -> dict:
    """Environment for launching the harness: inherited env + LD_LIBRARY_PATH."""
    out = dict(os.environ if base is None else base)
    dirs = lib_dirs(repo)
    if dirs:
        out["LD_LIBRARY_PATH"] = ":".join(dirs)
    return out


KEEP_PG_ENV = "DADAO_KEEP_PROCESS_GROUP"


def _ppid_map() -> dict[int, int]:
    out: dict[int, int] = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/status" % name, encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            continue
        m = re.search(r"^PPid:\s+(\d+)", text, re.MULTILINE)
        if m:
            out[int(name)] = int(m.group(1))
    return out


def _descendants(root: int) -> list[int]:
    """All live descendant PIDs of *root* (deepest first, best effort)."""
    kids: dict[int, list[int]] = {}
    for pid, ppid in _ppid_map().items():
        kids.setdefault(ppid, []).append(pid)
    found: list[int] = []
    stack = [root]
    while stack:
        parent = stack.pop()
        for child in kids.get(parent, []):
            found.append(child)
            stack.append(child)
    return list(reversed(found))


def guard_process_group() -> None:
    """Bind the driver and every simulator it spawns into one process group.

    `chipyard_engine.run` only kills its direct child on its **own** timeout; if
    the driver is killed from outside (manual `timeout`, reviewer SIGTERM), the
    Verilator binary inherits the driver's group and would survive as an orphan
    (``ISS-m20-113``: two ``simulator-chipyard.harness-WumingVastConfig``
    processes with PPID=1, ~30 h at 99.9% CPU).  Make the driver its own group
    leader (no-op if already one) and kill that group on SIGTERM/SIGINT/SIGHUP.

    A child driver may call ``setpgrp()`` itself (``check_fence_rtl.py`` is
    spawned by ``check_umon_rtl.py``), so killing only our group would miss it.
    The handler therefore kills **all descendants found via /proc PPID** first
    (while they are still our children), then our own group.  Set
    ``DADAO_KEEP_PROCESS_GROUP=1`` in a child to forbid that child from
    detaching into its own group (the parent then owns the group kill).

    If the driver cannot become its own group leader, no handler is installed:
    killing the caller's group would be worse than a leftover process.
    """
    if os.environ.get(KEEP_PG_ENV) == "1":
        return
    try:
        if os.getpgrp() != os.getpid():
            os.setpgrp()
    except OSError:
        pass
    if os.getpgrp() != os.getpid():
        return

    def _exit_group(signum, _frame):
        for pid in _descendants(os.getpid()):
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        try:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        os._exit(128 + signum)

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        try:
            signal.signal(sig, _exit_group)
        except (OSError, ValueError):
            pass
