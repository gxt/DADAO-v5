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
